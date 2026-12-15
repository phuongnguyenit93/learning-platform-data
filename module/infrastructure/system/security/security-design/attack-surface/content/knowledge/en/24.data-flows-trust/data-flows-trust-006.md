# Cross-boundary data flow

## Learning Objectives

After this lesson, you will be able to:

- Explain cross-boundary data flows and distinguish internal data flows from flows crossing trust boundaries.
- Identify trust boundaries across services, tenants, accounts, networks, clouds, regions, data stores, and organizations.
- Model data, identities, context, and permissions as they traverse multiple components.
- Assess risks when data is shared, forwarded, copied, transformed, or exported.
- Protect provenance, integrity, confidentiality, and tenant isolation throughout the flow lifecycle.
- Design authentication, authorization, encryption, key management, and egress controls per boundary.
- Control identity propagation, delegated access, service accounts, and confused deputies.
- Manage schema transformations, data classification, minimization, retention, and data residency.
- Detect risks arising from replay, duplicates, stale permissions, TOCTOU, partial failures, and policy drift.
- Establish lineage, auditing, monitoring, and end-to-end testing for cross-boundary data flows.

## 1. What Is a Cross-Boundary Data Flow?

A **cross-boundary data flow** is a data flow that moves across one or more boundaries where trust levels, control authority, identities, security policies, or operational responsibilities differ. Boundaries can lie between two services, two tenants, two cloud accounts, two network zones, two regions, two organizations, or between internal systems and external vendors.

Data can cross boundaries via API calls, messages/events, file transfers, database replication, ETL, backups, log exports, telemetry, object storage sharing, or service meshes. Every time data crosses a boundary, the system must determine what data is allowed through, who may send/receive it, whether it is protected in transit and at rest, what the consumer can trust, and who owns enforcement.

Cross-boundary data flows are central to the **data flow and trust attack surface**. A system may secure each individual service yet still suffer incidents when identity context is lost, sensitive data moves into a zone with weaker policies, or consumers trust self-asserted producer metadata.

### 1.1. Boundaries Are Not Only Network Boundaries

Two services inside the same VPC can still belong to different trust domains. Two workloads in the same cluster can belong to different tenants or teams. Conversely, two different regions or cloud accounts can be connected via identity federation and strict policies. Define boundaries by control authority and policy, not solely by network diagrams.

### 1.2. Why Boundary-Crossing Flows Are Sensitive

- Data may leave its original zone of control.
- Consumers may misinterpret the producer's classification or permissions.
- Identity and tenant context can be lost or spoofed.
- Transformations can alter semantics or strip security metadata.
- Copies may outlive the source data.
- Policies at the destination may be weaker than at the source.
- An intermediate service may exercise its own privileges on behalf of a caller.
- Failures or retries can cause duplicates, stale data, or writes to the wrong destination.

### 1.3. Scope of This Lesson

This lesson focuses on data flows after data has entered the system and how to protect them as they traverse multiple trust domains. Topics include API/service integrations, messages/events, shared storage, cross-account transfers, tenant-to-tenant sharing, replication, analytics, vendor exchanges, and data exports.

## 2. Boundary Classification

Identify the boundary type because each type requires different policies and protection mechanisms.

| Boundary | Example | Security Questions |
|---|---|---|
| Service | API between two microservices | Are caller identity and resource scope preserved? |
| Tenant | Data from tenant A to tenant B | Are proper authorization and consent in place? |
| Network zone | Internal to DMZ or Internet | Are egress and destinations controlled? |
| Cloud account | Production account to analytics | Are roles, bucket policies, and key scopes accurate? |
| Organization | Company to vendor/partner | Are contract, purpose, and data handling clear? |
| Region/country | Domestic region to another region | Are data residency and transfer requirements met? |
| Classification | Confidential to internal/public | Is downgrading classification permitted? |
| Privilege | User context to service identity | Is there confused deputy or privilege amplification risk? |

### 2.1. Trust Boundaries vs. Policy Boundaries

A trust boundary describes where trust assumptions change. A policy boundary describes where a different rule set applies. The two often overlap but need not be identical. For example, a data lake may sit in the same cloud account yet enforce different access policies than the application database.

### 2.2. Boundary Mapping

For each flow, map the source, intermediaries, destination, and boundaries. Record identity, protocol, data classification, encryption, authorization, and owner at every segment. Never just draw an arrow between two boxes while ignoring brokers, caches, temporary storage, or export jobs.

### 2.3. Boundaries Can Shift

A service may transition from private to public, a new tenant may onboard, a vendor may change processing regions, or a data lake may open to a new group. Whenever policies or topology change, existing flows must be re-evaluated.

## 3. Inventorying Cross-Boundary Flows

An inventory must document both the data and the permissions traveling with the flow.

### 3.1. Minimum Information Fields

For each data flow, record:

- Flow ID, owner, and business purpose.
- Source system, producer identity, and source resource.
- Intermediaries: gateways, brokers, ETL, caches, or storage.
- Destination system, consumer identity, and destination resource.
- Boundary type and trust levels on both sides.
- Data classification, fields, and record scope.
- Protocol, format, schema, and version.
- Authentication, authorization, and integrity controls.
- Encryption in transit/at rest and key owner.
- Transformations, masking, tokenization, or aggregation.
- Retention, replication, backup, and deletion behavior.
- Network route, egress policy, and region.
- Audit, monitoring, incident owner, and review date.

### 3.2. Discovering Undeclared Flows

Look for data transfer paths outside API specifications:

- Scheduled exports and batch transfers.
- Object storage replication or notifications.
- Database links, CDC, and read replicas.
- Message bridges and cross-account subscriptions.
- Vendor support bundles or diagnostic uploads.
- Analytics SDKs, telemetry, and crash reporting.
- Backup copies, snapshots, and disaster recovery.
- Manual downloads, spreadsheets, and shared folders.
- Service mesh egress and proxy routes.
- Admin console exports or support impersonation.

### 3.3. Data Flow Register

Maintain a register with owners and status. New flows should only be enabled after defining source, destination, purpose, data classification, identity, policy, and retention. Decommissioned flows must revoke credentials, delete subscriptions, and handle copies per retention policy.

### 3.4. Do Not Confuse Endpoint Inventory with Flow Inventory

A single API endpoint can spawn multiple data flows to databases, queues, analytics, and vendors. Conversely, a single flow may pass through multiple endpoints and workers. The inventory must capture end-to-end relationships rather than just a list of URLs.

## 4. Source, Intermediary, and Destination

Each component in a flow plays a distinct role with its own trust level.

### 4.1. Source

Determine who creates the data, whether the source is authenticated, whether data can be modified after creation, and whether the source is authorized to emit that data type. Producer identity does not replace content validation.

### 4.2. Intermediaries

Gateways, brokers, ETL pipelines, caches, proxies, and temporary storage can read, modify, route, or store data. Include them in the threat model. An intermediary with plaintext access can become a leakage point or confused deputy.

### 4.3. Destination

Consumers must verify the data contract, source identity, tenant context, and authorization before using data. The destination must enforce access policies, encryption, retention, and deletion matching the received classification.

### 4.4. Shared Responsibility

In cloud or vendor integrations, protection responsibilities may be split between provider and customer. Explicitly document who manages networking, encryption keys, access policies, logs, backups, deletion, and incident notification. Never assume a provider automatically protects every copy of your data.

## 5. Data Classification and Policy Propagation

Classification must be preserved as data crosses boundaries and undergoes transformations.

### 5.1. Data Classification

Use levels such as public, internal, confidential, restricted, or your organization's taxonomy. Beyond overall levels, tag fields such as PII, payment, credentials, health, security telemetry, or regulated data.

### 5.2. Do Not Automatically Downgrade Classification

When data is aggregated, masked, or tokenized, classification may change only if supported by evidence and policy. Copying to analytics or changing file formats does not make data public. Downgrade classification only through an approved process that evaluates re-identification risk.

### 5.3. Policy Propagation

Metadata for classification, tenant, purpose, retention, and sensitivity should travel with the data flow or be mapped via trusted metadata. Consumers should never have to guess protection requirements from filenames, topic names, or bucket names.

### 5.4. Field-Level Policies

A single record may contain fields with different sensitivities. Split fields, mask, or project before sending to a destination. Never send the full record if the consumer needs only a subset.

## 6. Identity Propagation and Delegated Access

One of the biggest risks in cross-boundary flows is losing or altering identity context.

### 6.1. End-User Context

When service A calls service B on behalf of a user, determine whether B needs the original user identity or only the service identity. If delegated access is needed, pass context via an explicitly designed token or delegation mechanism with appropriate audience, scope, and lifetime.

### 6.2. Service Identity

Service-to-service authentication verifies the calling workload. It does not automatically prove the workload is allowed to read every resource. The destination still must authorize the principal for the specific action and resource.

### 6.3. Confused Deputy

A broadly privileged service can be tricked by a caller into exercising those privileges on data outside the caller's scope. Preserve caller context, enforce delegated permissions, and scope service identities per task. Never use a single catch-all service account to serve all tenants.

### 6.4. Token Audience and Scope

A token issued for service B must not be accepted by service C. Verify issuer, audience, subject, expiration, scope, and delegation chain. Never forward raw access tokens blindly to every downstream service out of convenience.

### 6.5. Cross-Organization Identity Mapping

For partners or vendors, map external identities to internal principals using allowlists and purpose restrictions. Never treat emails, usernames, or payload fields as identity proof unless verified through a trusted mechanism.

## 7. Cross-Boundary Authorization

Authorization must be evaluated at the source, intermediaries, and destination according to each layer's responsibilities.

### 7.1. Source Authorization

The source may emit only data the caller or workload is authorized to access. If a user requests an export, verify tenant, record, and field permissions before generating the file.

### 7.2. Destination Authorization

The destination verifies which resources a producer is allowed to write to. Never assume that because a request was authorized at the source, the destination can skip checks. Policies may change between creation and processing time.

### 7.3. Tenant Boundaries

Tenant context must be verified via identity or server-side mapping. Never treat a tenant ID inside a payload as authoritative. For batch or multi-tenant flows, declare tenant scope explicitly and validate per record if datasets can mix tenants.

### 7.4. Purpose Limitation

A consumer authorized to receive data for analytics is not necessarily allowed to use it for advertising, profiling, or other purposes. Bind purpose to the flow and enforce it at the destination where possible.

### 7.5. Least Privilege

Separate read, write, publish, subscribe, export, decrypt, and administer permissions. Segregate identities for transfer jobs, consumers, and operators. Revoke permissions when a flow ends.

## 8. Confidentiality and Encryption

Data must be protected in transit and while stored in intermediaries or destinations.

### 8.1. Encryption in Transit

Use TLS or platform-supported encryption for APIs, brokers, database replication, and file transfers. Verify certificates, hostnames, trust chains, and protocol versions. Never disable certificate validation as a workaround for transient connection errors.

### 8.2. Encryption at Rest

Encrypt databases, object storage, queues, backups, staging, and caches when classification requires it. Verify that replicas, snapshots, and exports use equivalent encryption.

### 8.3. Key Ownership

Define who controls keys, who holds encrypt/decrypt permissions, rotation schedules, and revocation procedures. Cross-account flows must verify whether key policies grant access strictly to intended destination principals. Avoid sharing one broad administrative key across many tenants or services where separation is feasible.

### 8.4. End-to-End Encryption

In some flows, intermediaries do not need plaintext access. Data can be encrypted at the source and decrypted at the consumer. Evaluate key distribution, metadata leakage, search/processing requirements, and recovery before adopting this approach.

### 8.5. Encryption Does Not Replace Authorization

A principal holding decryption rights can still read all decrypted data. Restrict both key permissions and resource permissions, audit decryption events, and never use encryption as an excuse to skip access controls.

## 9. Integrity, Authenticity, and Provenance

Data traversing multiple intermediaries can be altered, replayed, or misattributed.

### 9.1. Integrity Controls

Use TLS, checksums, message authentication codes, or digital signatures according to the threat model. Checksums detect transit corruption but do not prove trusted origin if an attacker can modify both data and checksum.

### 9.2. Digital Signatures

Signatures can verify producer identity and payload integrity if keys are properly managed. Validate canonical representation, algorithm, key identity, and key status. Handle rotation and revocation on key compromise.

### 9.3. Provenance Metadata

Record producer, source resource, event ID, timestamp, schema version, transformations, artifact digests, and transfer job IDs. Metadata must be protected from tampering or signed/verified where required.

### 9.4. Replay Protection

Use event IDs, nonces, timestamps, sequence numbers, or idempotency keys. Enforce replay windows and processed-state tracking. Never rely on timestamps alone if clock drift or delayed delivery is normal.

### 9.5. Transformation Integrity

When ETL or services transform data, record transformation versions and validation outcomes. For critical flows, use hashes/manifests or reconciliation to verify record counts and business invariants.

## 10. Data Transformation and Semantic Drift

Data is frequently transformed across boundaries: changing schemas, encodings, timezones, field names, precision, or business meaning.

### 10.1. Schema Mapping

Document source-to-target mappings and versions. Check required fields, defaults, null handling, enums, numeric precision, and date/time formats. Never equate successful parsing with correct mapping.

### 10.2. Semantic Drift

A field may keep the same name while changing meaning between systems—for example, status codes or timestamps interpreted differently. Contracts must define semantics, units, timezones, and state transitions.

### 10.3. Data Minimization and Projection

Transfer only needed fields. Strip credentials, debug fields, or PII not serving the purpose. Mask or tokenize data when the destination does not need raw values.

### 10.4. Reconciliation

Compare record counts, keys, checksums, aggregates, and business invariants after transformations. Track rejected or quarantined records. Never silently drop data without reporting and ownership.

### 10.5. Transformation Code

ETL scripts, mapping rules, and schema converters are code that directly affects confidentiality and integrity. Review source, dependencies, permissions, and release versions like any other production component.

## 11. Network Paths and Egress Controls

Cross-boundary data flows require defined and constrained network routes.

### 11.1. Egress Inventory

Record destination hostnames/resource IDs, ports, protocols, regions, accounts, service identities, and data types. Monitor outbound traffic from workloads, proxies, workers, and managed integrations.

### 11.2. Allowlists

Permit only required destinations. Restrict wildcard domains, unrestricted Internet egress, and client-chosen dynamic URLs. Check redirects and DNS resolution to prevent destination drift.

### 11.3. Segmentation

Separate application, data, management, and integration zones by policy. Use private endpoints or private links where appropriate. Network segmentation complements identity and authorization; it does not replace them.

### 11.4. Proxies and Service Meshes

Proxies may terminate TLS, rewrite headers, or route traffic. Identify where TLS terminates, who can read plaintext, and which metadata is forwarded. Service mesh identities and policies must be evaluated alongside application authorization.

### 11.5. DNS and Destination Integrity

Monitor changes to DNS, certificates, and endpoints. A valid hostname may resolve to a different resource over time. For sensitive flows, pin or validate destination identity as supported by the platform.

## 12. Cross-Tenant and Cross-Account Transfers

Moving data between tenants or accounts carries high risk because ownership and policies may differ.

### 12.1. Tenant-to-Tenant

Identify who requested the share, which tenant owns the data, which tenant receives it, and the purpose. Require explicit authorization, consent, or approval where needed. Never let consumers switch tenant context via payload fields.

### 12.2. Cross-Account Cloud

Inspect resource policies, role trust policies, bucket policies, KMS key policies, network paths, and audits in both source and destination accounts. Avoid wildcard principals or broad decryption permissions merely for transfer convenience.

### 12.3. Account Boundaries Are Not the Only Security Boundary

Two accounts in the same organization may still carry different classifications. Conversely, cross-account access can be tightly controlled via identity federation and resource policies. Define boundaries based on actual ownership and policies.

### 12.4. Destination Validation

Before transferring, verify resource ID, account, region, owner, classification, and retention. Never rely on operator- or client-entered display names or URLs without resolving and authorizing them.

## 13. Cross-Organization and Third-Party Sharing

When data leaves the organization, direct control is partially lost.

### 13.1. Purpose and Data Sharing Agreements

Define purpose, data fields, recipients, retention, onward transfer, deletion, incident notification, and audit evidence. Never send data beyond agreed scope.

### 13.2. Vendor Due Diligence

Assess identity, encryption, access controls, regions, subprocessors, backups, deletion, and incident response. Specify required evidence and review cycles.

### 13.3. Secure Transfer Channels

Use approved APIs, managed file transfers, or sanctioned channels. Authenticate recipients, encrypt files, sign manifests, and avoid sending sensitive data via email or public shared links.

### 13.4. Onward Transfers

Require recipients not to share data beyond policy. If subprocessors exist, inventory them and apply corresponding controls. Track where data is stored and processed.

### 13.5. End-of-Purpose Deletion

When the purpose ends, revoke access, delete copies per agreement/retention, and obtain evidence where required. Account for backups, archives, staging, and support exports.

## 14. Region, Residency, and Data Sovereignty

Data flows across regions or countries may be subject to differing legal and contractual requirements.

### 14.1. Data Location Inventory

Record the regions of sources, intermediaries, backups, logs, keys, and destinations. A service may process data across multiple regions even if the primary database resides in one place.

### 14.2. Residency Policies

Define which fields or classifications may leave a region or country. Enforce at transfer services and storage policies. Never rely solely on bucket or account naming conventions.

### 14.3. Replication and Failover

Geo-replication, disaster recovery, and backup copies are also data flows. Define data residency, encryption key locations, access principals, and retention periods for replicas.

### 14.4. Legal Hold and Deletion

Retention, legal holds, and deletion requests can conflict with replication or backups. Establish clear policies for source/destination deletion, tombstone propagation, and backup expiration windows.

## 15. Storage, Caches, Queues, and Temporary Copies

Data is routinely buffered or persisted temporarily during transit.

### 15.1. Temporary Storage

Temporary files, staging buckets, spool directories, and worker workspaces can hold plaintext. Restrict permissions, encryption, retention, and cleanup. Never assume temporary files vanish automatically when a job finishes.

### 15.2. Caches

Caches can retain data after permissions are revoked or tenant context changes. Cache keys must include appropriate scope; purge caches when policies or source data change. Never use shared caches without tenant isolation.

### 15.3. Queues and Brokers

Message retention, dead-letter queues, replays, and exports all create copies. Restrict consumer ACLs, encryption, retention, and payload visibility. Never let broker metadata become the sole source of authority.

### 15.4. Backups and Snapshots

Backup copies require access policies, keys, regions, retention, and audits equivalent to primary data. Restore tests must preserve tenant boundaries and classifications. Never use backups to bypass deletion or data-sharing restrictions.

### 15.5. Temporary Copy Inventory

Track every copy created by transfers, transformations, retries, error handling, and troubleshooting. Delete or expire them per policy and log completion.

## 16. Consistency, Ordering, and Partial Failures

Cross-boundary flows can fail mid-flight or update asynchronously.

### 16.1. Delivery Semantics

Identify platform guarantees: at-most-once, at-least-once, or other semantics. Do not infer end-to-end exactly-once semantics solely from broker guarantees. External side effects require idempotency and reconciliation.

### 16.2. Ordering

Events can arrive out of order or delayed. Use sequence numbers/versions and business rules to reject stale updates where needed. For partitioned streams, determine the exact scope within which ordering is guaranteed.

### 16.3. Partial Failures

The source may send successfully while the destination fails to commit, or the destination commits while the acknowledgment is lost. Record transfer IDs, checkpoints, and per-batch status. Maintain resume/reconcile procedures.

### 16.4. Idempotency

Use stable event IDs or idempotency keys scoped by source, destination, and operation. Deduplication stores must be protected and retain keys for at least the replay window.

### 16.5. Compensation

A transfer can trigger multiple downstream side effects. Define compensating actions when one step fails. Never assume deleting a copy at the destination automatically reverses downstream impacts.

## 17. Policy Enforcement and Data Loss Prevention

Policies must be enforced across the entire flow, not merely at the source or destination.

### 17.1. Policy Decision Points

Place controls at API gateways, data access layers, brokers, transfer services, storage policies, DLP engines, and destination consumers. Define which policies are authoritative and how versions stay synchronized.

### 17.2. DLP and Sensitive Data Detection

DLP can detect patterns such as credentials, PII, or regulated data before export. Findings can block, quarantine, redact, or require approval. Manage false positives/negatives and exception workflows.

### 17.3. Policy Drift

Source and destination may enforce differing policies or update asynchronously. Track policy versions, effective dates, and exceptions. When a policy service is unavailable, decisions involving sensitive data should fail closed or queue as pending.

### 17.4. Data Usage Controls

Some flows require restrictions on purpose, onward transfer, downloads, or retention. Policy metadata can help consumers enforce rules, provided it is protected against tampering.

### 17.5. Exceptions

Exceptions require scope, owner, justification, approval, compensating controls, and expiration. Never let an exception at the source automatically relax policies at every destination.

## 18. Monitoring, Auditing, and Cross-Boundary Lineage

### 18.1. Audit Fields

Record:

- Flow ID and boundaries crossed.
- Source/destination resources and identities.
- Actor or workload principal.
- Data classification, tenant, and purpose.
- Protocol, schema, and transformation version.
- Transfer ID, batch/event ID, and correlation ID.
- Bytes/records, timestamps, and outcomes.
- Encryption/key references and policy decisions.
- Approval/exception references.
- Retry, replay, quarantine, and deletion events.

Avoid logging raw payloads or secrets unless strictly necessary.

### 18.2. Monitoring Signals

- Egress to unapproved destinations.
- Unusual spikes in data volume or record counts.
- Cross-tenant/cross-account transfers outside baseline.
- Encryption or certificate failures.
- Signature/provenance mismatches.
- Schema drift and spikes in rejected records.
- Queue lag, duplicates, replays, or partial failures.
- Access/decryption events from unfamiliar principals.
- Changes in destination regions or resource IDs.
- Temporary copies exceeding retention limits.

### 18.3. End-to-End Correlation

Use flow IDs, transfer IDs, and correlation IDs across source, intermediaries, and destination. Never use a correlation ID as a secret or access credential. Ensure logs across systems can be linked while respecting data minimization.

### 18.4. Data Lineage

Lineage must answer where data originated, which transformations it passed through, where copies live, who accessed it, and who the final consumers are. In data lakes or analytics, lineage helps locate downstream datasets requiring action when a source is compromised or a deletion request arrives.

## 19. Incident Response for Cross-Boundary Flows

When data is sent to the wrong destination, exposed, or tampered with, respond across both the flow and all copies.

### 19.1. Scoping

- Identify flow ID, source, intermediaries, and destination.
- Identify data classification, fields, tenants, and record counts.
- Identify used identities, tokens, keys, and principals.
- Determine timeframe, volume, and existing copies.
- Check downstream consumers and onward transfers.
- Preserve logs, manifests, hashes, signatures, and audit evidence.

### 19.2. Response

1. Halt or throttle the flow if possible without destroying evidence.
2. Revoke related credentials, tokens, or trust relationships.
3. Block unauthorized destinations or network routes.
4. Isolate/quarantine data copies and active jobs.
5. Determine whether data was read, exported, or forwarded further.
6. Notify owners, security, privacy, and vendors per procedure.
7. Delete or recall copies per legal/retention policies.
8. Rotate keys and inspect encryption/decryption access.
9. Restore the flow from verified configurations and identities.
10. Reconcile source/destination data and verify integrity.
11. Update inventories, policies, and alerts.
12. Retest boundaries and confirm no legacy routes or credentials remain.

### 19.3. Do Not Only Stop the Transfer

Stopping a job does not delete copies already created. Inventory destinations, caches, queues, backups, exports, and downstream datasets to scope remediation fully.

## 20. Scoped Testing of Cross-Boundary Data Flows

Testing must define the flow, source, destination, identity, data class, tenant, region, and transfer limits. Use test datasets and approved destinations; never move production data into out-of-scope environments.

| Category | Scenario to Verify | Expected Outcome |
|---|---|---|
| Inventory | New destination added | Flow register and owner updated |
| Identity | Caller context lost between services | Destination rejects or requires valid delegation |
| Authorization | Principal sends data outside resource scope | Rejected |
| Tenant | Tenant A records routed to tenant B destination | No cross-tenant transfer unless authorized |
| Classification | Confidential data sent to public destination | Blocked or requires approval |
| Purpose | Consumer uses data outside purpose | Policy denies |
| Encryption | Invalid TLS/certificate/key | Transfer fails safely |
| Integrity | Tampered payload/manifest | Signature/hash mismatch detected |
| Provenance | Spoofed source metadata | Not treated as trusted |
| Egress | Destination outside allowlist | Network/policy blocks |
| Region | Transfer to disallowed region | Rejected |
| Transformation | Mapping shifts timezone/precision/status | Contract and reconciliation catch it |
| Minimization | Unnecessary fields included | Projection/masking strips them |
| Replay | Old transfer/event replayed | Idempotency or replay control blocks side effects |
| Ordering | Stale event arrives after newer event | Version/state check prevents invalid overwrite |
| Partial failure | Destination commits but ACK lost | Reconciliation avoids duplicates |
| Cache | Access revoked while cache holds data | Cache invalidation/policy enforced |
| Backup | Backup copy placed in wrong region | Policy detects and blocks |
| Retention | Flow ended but temporary copy persists | Cleanup/expiry verified |
| Audit | Cross-boundary transfer succeeds/fails | Source, destination, actor, and result logged |
| Incident | Destination compromised | Flow halted, trust revoked, copies traced |

### 20.1. Post-Change Testing

Re-evaluate whenever:

- Adding or changing sources, intermediaries, or destinations.
- Changing cloud accounts, tenants, regions, or vendors.
- Changing workload identities, federation, or token audiences.
- Changing data classifications, purposes, or sharing agreements.
- Changing schemas, transformations, masking, or tokenization.
- Changing encryption keys, certificates, or signing mechanisms.
- Changing network routes, proxies, egress, or private endpoints.
- Changing queues, replication, caches, or backups.
- Changing retention, deletion, legal hold, or DLP policies.
- Changing retry, replay, checkpoint, or consistency models.

Every finding must cite flow ID, boundary, source/destination, principal, data class, policy, evidence, and retest result.

## 21. Example: Sharing Order Data to an Analytics Account

An e-commerce application stores orders in a production account. The analytics team needs data for reporting in a separate cloud account. A transfer job reads data, strips sensitive fields, transforms schemas, and writes to a data lake.

### 21.1. Risky Design

- The transfer job uses administrative production database credentials.
- The analytics bucket grants read access to many principals.
- The job copies entire records, including emails and payment references.
- Tenant ID is taken from a producer-supplied field.
- Encryption keys are broadly shared across both accounts.
- Neither transformation version nor transfer manifest is recorded.
- Destination region is unverified.
- Retries can create duplicate partitions.
- Temporary export files have no retention limit.

These flaws can cause PII exposure, cross-tenant leaks, overly broad access, and difficulty locating copies when deletion is required.

### 21.2. Safer Design

1. The data owner approves purpose, fields, and destination.
2. Source identity has read-only access restricted to the required field projection.
3. Tenant scope is determined from trusted metadata.
4. The transfer job uses a dedicated workload identity and short-lived credentials.
5. Destination account/resource ID and region are verified before execution.
6. Export only necessary fields; mask/tokenize identifiers where appropriate.
7. TLS and encryption at rest use key policies scoped to the transfer principal.
8. A manifest records flow ID, source snapshot, transformation version, record count, and hash.
9. The destination validates schema, provenance, and policy before publishing the dataset.
10. Idempotency keys and partition versions prevent duplicates.
11. Audits record actor, source/destination, data class, key reference, and result.
12. Temporary copies and staging data expire per retention policy.
13. Lineage identifies downstream datasets when sources or policies change.

### 21.3. Reference Data Flow

~~~text
Production order database
          |
          v
Scoped read identity
          |
          v
Approved field projection
          |
          v
Transform + mask/tokenize
          |
          v
Encrypted transfer + signed manifest
          |
          v
Destination account/region validation
          |
          v
Analytics data lake
          |
          v
Schema + provenance + access policy check
          |
          v
Approved analytics consumers
~~~

### 21.4. Layered Controls

| Layer | Controls |
|---|---|
| Governance | Purpose, owner, data sharing approval |
| Source | Read-only projection and tenant scope |
| Identity | Workload identity, short-lived credentials |
| Transfer | TLS, signature, manifest, and egress allowlist |
| Data | Minimization, masking, and classification |
| Destination | Account/region validation, KMS, and RBAC |
| Reliability | Idempotency, checkpoints, and reconciliation |
| Operations | Audit, lineage, retention, and incident response |

## 22. Common Mistakes

- **Mapping only network flows:** overlooks identity, tenant, purpose, and data classification.
- **Trusting internal boundaries:** services on the same network can still belong to different trust domains.
- **Authorizing only at the source:** the destination may receive data after policies have changed.
- **Using overly broad service identities:** creates confused deputies and expands blast radius.
- **Forwarding raw access tokens:** tokens may carry inappropriate audiences/scopes downstream.
- **Treating encryption as sufficient:** principals holding decryption rights can still read or export data.
- **Not inventorying intermediaries:** caches, brokers, staging, and temp files retain unexpected copies.
- **Downgrading classification on format change:** data remains sensitive after serialization or copying.
- **Not restricting purpose:** data shared for one purpose gets reused for another.
- **Trusting self-asserted producer metadata:** tenant/source fields can be spoofed.
- **Not verifying regions:** replication and backups can move data outside permitted jurisdictions.
- **Assuming exactly-once delivery:** side effects can still duplicate when ACKs or checkpoints fail.
- **Not invalidating caches after revocation:** data stays accessible after permissions are revoked.
- **Only stopping jobs during incidents:** copies in destinations, backups, and downstream stores remain.
- **Not maintaining lineage:** makes it impossible to tell who received or transformed data.
- **Non-expiring exceptions:** temporary flows turn into permanent sharing paths.

## 23. Cross-Boundary Data Flow Review Checklist

- [ ] Every data flow has an ID, owner, purpose, source, intermediaries, and destination.
- [ ] Boundaries are categorized by service, tenant, network, account, organization, region, and data classification.
- [ ] Producer/consumer identities and delegated contexts are verified.
- [ ] Authorization is enforced at source and destination by action/resource/tenant.
- [ ] Confused deputies and token audiences/scopes are controlled.
- [ ] Data classification, field sensitivity, and purpose travel with the flow.
- [ ] Classification is never automatically downgraded on copy, transformation, or aggregation.
- [ ] Data minimization, masking, or tokenization is applied.
- [ ] TLS, certificate validation, and encryption at rest are configured.
- [ ] Key owners, decrypt permissions, rotation, and revocation are defined.
- [ ] Integrity, signatures, checksums, and provenance fit the threat model.
- [ ] Schemas, transformation versions, and semantic mappings are managed.
- [ ] Egress destinations, DNS, proxies, and network routes are allowlisted.
- [ ] Cross-account/tenant/region transfers are approved and validate resource IDs.
- [ ] Vendor/partner flows specify purpose, retention, onward transfer, and deletion terms.
- [ ] Caches, queues, staging, temp files, backups, and snapshots are inventoried.
- [ ] Replay, duplicates, ordering, partial failures, and idempotency are handled.
- [ ] Retention, legal hold, deletion, and replica cleanup have owners.
- [ ] DLP/policy enforcement defines decision points and exception expirations.
- [ ] Audits log flow, source, destination, principal, data class, and outcome.
- [ ] Lineage/correlation allows tracing from source to downstream consumers.
- [ ] Alerts exist for destination drift, egress spikes, policy mismatches, and integrity failures.
- [ ] Incident response can halt flows, revoke trust, and locate all copies.
- [ ] Testing is conducted within approved scope and after changes.

## Conclusion

Cross-boundary data flows are where data, identities, and policies cross domains with differing trust levels or responsibilities. Protecting these flows requires an end-to-end inventory, clear source/intermediary/destination definitions, preserved provenance, accurate identity context propagation, and authorization on both sides. Encryption, integrity, data minimization, purpose limitation, egress control, and key management must match actual classification and boundaries. Caches, queues, staging, backups, and downstream copies are all part of the data lifecycle. When retries, partial failures, deletion, and incident response are engineered alongside lineage and auditing, organizations can share data for legitimate purposes while maintaining continuous control and traceability.
