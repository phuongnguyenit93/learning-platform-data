# Retention and access control for audit logs

## 1. Why do audit logs need dedicated retention and access policies?

Audit logs record who performed which action, on which resource, at what time, and with what result. Events such as role changes, API key creation or revocation, sensitive data access, security configuration changes, refunds, or webhook updates must be retained long enough for investigation, reconciliation, and accountability.

Audit logs are also sensitive data. They can reveal user identities, tenants, system architecture, administrative privileges, activity timestamps, and critical operations. If those with application administrative privileges can erase their own tracks, or too many employees can search/export logs, the audit system loses its value and becomes a new leak source.

Two questions must be designed together:

- **Retention:** which events are kept for how long, in which storage tier, when are they archived/deleted, and when must they be placed on hold?
- **Access control:** who is allowed to write, read, search, export, administer policies, modify retention, or request deletion?

No single retention period fits every type of audit log. Retention periods must be based on purpose, risk level, applicable legal/contractual obligations, incident detection timeframes, and data minimization principles. Likewise, log read permissions should not automatically accompany application or infrastructure admin privileges.

## 2. Defining scope and classifying audit events

Before setting retention, identify which events are genuinely audit records and determine their criticality. Do not lump all debug messages, access logs, and business events together under one generic TTL.

| Audit event class | Examples | Typical protection level required |
|---|---|---|
| Identity and credentials | Privileged logins, MFA resets, API key creation/rotation/revocation, certificate changes. | High; used to investigate account takeovers and credential misuse. |
| Authorization and policy | Changes to roles/scopes, policies, tenant memberships, object access permissions. | High; requires actor, target, appropriate before/after state, and approval reference. |
| Data access | Reading/exporting personal data, financial records, sensitive documents. | Based on data classification and access purpose; avoid logging data contents. |
| Data modification | Creating, updating, deleting critical records, changing transaction states. | Requires linked transaction/object ID, actor, and outcome. |
| Security configuration | Changing CORS allowlists, gateway routes, firewalls, webhook destinations, or secret policies. | High; requires version, modifier, and approval source. |
| Administrative operations | Changing tenant configuration, locking accounts, modifying retention, or exporting audits. | High; requires separation of duties and auditing of log system operations too. |
| Integration/system events | Webhook delivery, service identity changes, provider key rotation. | Based on integration risk and reconciliation needs. |

For each event type, document its purpose, data owner, sensitivity, source system, investigative consumers, and required retention. If a field serves no specific purpose, do not collect it simply because you can.

## 3. Building a purpose-driven retention schedule

A retention schedule is an auditable set of rules defining retention periods by log class and lifecycle conditions. A policy table can include:

| Attribute | Question to answer |
|---|---|
| Event class | Is this an identity, authorization, data access, admin, or security event? |
| Purpose | Is it used for operations, investigation, internal audit, reconciliation, or a specific obligation? |
| Data owner | Which team is responsible for approval and review? |
| Classification | Does it contain PII, financial data, tenant identifiers, or security information? |
| Hot retention | How long must it remain fast-queryable in online systems? |
| Archive retention | After the hot phase, must it be archived, and for how long? |
| Legal/contract basis | Which regulations, contracts, or internal policies apply? |
| Hold conditions | When must deletion pause due to incidents, disputes, investigations, or legal holds? |
| Deletion method | How is it deleted from primary stores, replicas, archives, and backups? |
| Review date | When must the owner review retention periods and purposes? |

Illustrative tiering example (not legal retention advice):

| Tier | Purpose | Handling |
|---|---|---|
| Hot | Active incident investigation and frequent queries. | Bounded indices, fast search, strict read permissions. |
| Warm | Medium-term investigation, less frequent queries. | Lower-cost storage, potentially reduced indices/fields. |
| Archive | Long-term evidence preservation per policy. | Encrypted, immutable/object lock if needed, approval-gated restores. |
| Expired | Purpose fulfilled and all valid holds lifted. | Deleted or anonymized per procedure, recording proof of completion. |

Do not pick an arbitrary number of days and apply it uniformly across everything. Owners must validate retention against real organizational laws and regulations, data types, customer contracts, incident detection windows, and costs. When legal requirements are unclear, escalate to authorized teams for assessment rather than guessing.

## 4. Hot, warm, archive, and log lifecycle

A common architecture transitions audit records across storage tiers as query frequency declines:

```mermaid
flowchart LR
    A[Application / Security Event] --> B[Authenticated Collector]
    B --> C[Hot Store - Fast Search]
    C -->|Retention threshold| D[Warm Store]
    D -->|Archive threshold| E[Immutable Archive]
    E -->|Retention expires and no hold| F[Approved Deletion]
    H[Legal Hold / Investigation] -. suspend deletion .-> C
    H -. suspend deletion .-> D
    H -. suspend deletion .-> E
```

Each tier transition must preserve event identity, timestamp, source, schema version, and integrity metadata. If archives compress or bundle multiple events, store manifests, checksums, creation timestamps, and verification metadata so integrity can be checked after restore.

Key points to define:

- Which fields must the hot store index for investigations? Never index raw payloads or secrets.
- Do warm/archive tiers keep identical data or only an approved subset of fields?
- Who is authorized to restore archives, into which environment, and for how long?
- Do restores create temporary copies that must be deleted after investigation?
- When tier transitions fail, are logs lost or retained indefinitely?
- Does the retention clock start at event time, ingest time, or case closure? Define this clearly and prevent unintended TTL resets.

Do not use archive time as the start of a new retention clock if doing so keeps logs beyond original policy limits. Store `event_time`, `ingested_at`, `archived_at`, and `retention_expiry` separately when lifecycle auditing is required.

## 5. Legal holds and preservation during incidents

A legal hold or investigation hold suspends deletion of relevant records for an approved duration. Holds can target a specific case, time range, tenant, actor, service, or event set.

The process requires:

1. An authenticated hold request specifying case/reference ID, scope, reason, and authorizing person.
2. Identifying affected logs via reproducible criteria; avoid holding the entire system unnecessarily.
3. Storing hold metadata separately from event payloads so original records are never modified.
4. Preventing lifecycle jobs from deleting held records across hot, warm, archive, and related copies.
5. Auditing who created, modified, extended, and lifted holds; lifting a hold also requires approval.
6. Reviewing holds periodically; once lifted, resume retention for the remaining period per applicable policy.

Never allow an individual under investigation to create or lift holds. Never let holds become indefinite data retention; every hold requires an owner, reason, review date, and termination criteria. When multiple policies overlap, apply the longer valid preservation rule within the necessary scope after confirmation by authorized personnel.

## 6. Secure deletion and backup handling

Expiring retention does not mean merely deleting one row in a hot database. Audit records may persist in replicas, search indices, object archives, export files, backups, snapshots, disaster recovery sites, or caches.

A deletion process should:

- Verify records have passed retention expiry and have no legal/investigation holds.
- Identify all copies via lineage/manifests: primary, replicas, indices, archives, exports, and backups.
- Delete or crypto-erase according to storage capabilities; do not merely mark `deleted=true` if data remains accessible.
- For immutable backups where individual records cannot be deleted, define clear backup expiry, control restores, and ensure expired records are not reintroduced into active systems after recovery.
- Purge caches and temporary copies once investigations/restores conclude.
- Record a deletion receipt containing policy version, scope, timestamp, outcome, and job ID, without repeating deleted payloads.
- Implement retries and alerts if any deletion layer fails; status must indicate incomplete deletion.

Crypto-erasure is meaningful only when keys are isolated, properly lifecycle-managed, and no copy of a decrypting key remains. Never claim data is completely deleted if backups or replicas can still restore it outside policy.

## 7. Immutable storage, WORM, and tamper evidence

Audit logs must resist unauthorized modification or deletion, especially by principals who may themselves be subjects of logging. Common techniques include:

| Mechanism | Protection provided | Limitations to understand |
|---|---|---|
| Append-only permissions | Writing service only has append permission; no update/delete. | High-level storage admins could still alter policies without extra controls. |
| WORM/object lock | Storage blocks overwrites/deletions during configured retention. | Mode/retention must be configured properly; admin access and keys still need protection. |
| Hash/checksum | Detects content alteration when compared against a trusted digest. | If an attacker alters both logs and digests in the same location, checksums alone fail. |
| Hash chain | Each record links the previous record's digest to detect tampering/deletion in sequence. | Must handle partitioning, concurrency, checkpoints, and protecting the final anchor. |
| Digital signature | Signs batches/manifests with a protected signing key. | Requires key management, rotation, revocation, and signature verification. |
| External checkpoint | Periodically sends digests to another trust domain or immutable ledger. | Requires checkpoint operations and reconciliation; does not prove source events were truthful. |

### Conceptual hash chain

For record (i), one can compute:

\[
H_i = SHA256(H_{i-1} \parallel Canonical(Event_i))
\]

where `Canonical(Event_i)` is a deterministic canonical byte representation of the event. If an event is altered or deleted mid-chain, subsequent hashes no longer match. The system must periodically sign or transmit checkpoint (H_n) to an independent administrative domain so an attacker cannot rewrite the entire chain and swap out the final digest.

In distributed systems, a single global chain is not strictly required. Streams/partitions can be separated and batch manifests signed alongside sequence ranges, event counts, first/last timestamps, and previous checkpoints. Define how to detect missing batches, duplicates, reordering, and clock skew.

A hash chain proves only the integrity of bytes recorded under that mechanism. It does not prove the application emitted every required event, that the initial actor identity was accurate, or that the event payload reflected truth. Combine source authentication, workload identity, collector controls, audit coverage, and reconciliation.

## 8. Access control: separating write, read, and admin privileges

There should never be a single broad `LOG_ADMIN` role that can read all audit events, alter retention, delete logs, and manage signing keys. Separate duties by risk and grant least privilege.

| Role | Appropriate permissions | Permissions not granted by default |
|---|---|---|
| Application writer | Send events via authenticated collector, append to assigned stream. | Read system-wide logs, edit/delete records, change retention or holds. |
| Security analyst | Search security events within assigned scope. | Change retention policies, delete evidence, or manage keys. |
| Auditor | Read audit records and metadata needed for audits. | Edit records, change own role, or export without limits. |
| Service owner | Read operational logs for own service; optionally view security summaries per policy. | Read other tenants'/services' audits or delete logs involving own service. |
| Privacy/data steward | Review data classification, retention, and deletion requests. | Alter original events or approve own holds. |
| Log platform operator | Operate collectors, storage, indices, and backups. | Read sensitive audit contents by default or unilaterally delete evidence. |
| Retention administrator | Configure lifecycle per approved policies. | Self-approve retention changes or perform unaudited deletions. |
| Security/key custodian | Manage signing/encryption keys per procedure. | Read all logs unilaterally or modify retention. |

These are logical responsibilities; smaller organizations may need role consolidation. Where full separation is infeasible, use dual approval, session recording, just-in-time access, and independent reviews to reduce risk.

## 9. Combining RBAC and ABAC

RBAC works well for assigning base permission groups like analyst, auditor, or platform operator. ABAC adds attribute-based conditions: team, environment, tenant, event class, case assignment, data classification, time, and approval status.

Policy example:

```text
ALLOW read audit_event IF
    principal.role IN [security_analyst, auditor]
    AND principal.environment_scope CONTAINS event.environment
    AND principal.event_class_scope CONTAINS event.event_class
    AND (event.classification <= principal.clearance)
    AND (event.tenant_id IN principal.allowed_tenants)
    AND request.purpose IS APPROVED
```

Attributes such as tenant, event class, and classification must come from trusted metadata assigned by collectors/policy engines, never from reader query parameters. If an attribute is missing or policy evaluation is indeterminate, deny access to sensitive logs.

Do not enforce permissions solely in the UI. Search APIs, export APIs, direct storage access, archive restores, and query consoles must all enforce policy. A user denied log read access in the UI must not be able to fetch the same object via signed URLs, raw bucket endpoints, or alternate database credentials.

## 10. Controlling search, queries, and exports

Log read access can allow inferring user activity, system architecture, and security events. Limit both how searches run and how much data is returned.

- Require explicit time ranges; cap maximum query windows by role/use case.
- Cap record counts, page sizes, query complexity, regex/wildcards, and execution timeouts.
- Block queries that scan full indices or impose heavy load without an approved reason.
- Enforce row/field-level filtering by tenant, event class, and classification.
- Mask or tokenize PII by default; reveal specific fields only with an approved purpose and elevated permission.
- Gate exports behind dedicated permissions, record/size caps, link expirations, encryption, and audit events.
- Never send exports over public email or generate non-expiring URLs.
- Monitor downloads, anomalous queries, searches across many actors/tenants, and after-hours queries against baselines.
- Ensure query audit logs do not themselves record raw search terms containing PII/secrets; audit query metadata at the appropriate level.

Exports create copies outside the retention engine. Every export needs an owner, purpose, expiry, storage location, and deletion mechanism; otherwise, downloaded CSVs can outlive the source audit store.

## 11. Break-glass and just-in-time access

During severe incidents, responders may need log access beyond normal privileges. Break-glass must be a controlled exception, never a shared admin account.

An appropriate flow:

1. Requester strongly authenticates and provides incident/case ID, justification, and needed log scope.
2. System checks eligibility and requires independent approval if circumstances allow.
3. Grants temporary, read-only access scoped strictly to what is needed with a short expiration.
4. Emits audit events capturing requester, approver, scope, start/end times, and actions performed.
5. Automatically revokes access upon expiry; old privileged sessions or tokens cannot persist longer.
6. Conducts post-incident review: which queries ran, what data was exported, and whether notifications/remediation are needed.

If an emergency cannot wait for approval, require an emergency access flow with mandatory justification, immediate alerts, and subsequent independent review. Never permit users to delete logs of their own break-glass session.

## 12. Auditing access to audit logs themselves

The audit system must record actions performed on the audit system itself. If an analyst searches sensitive data, an operator changes retention, or an admin exports all logs, those actions must also be logged.

Events to audit:

- Logins/logouts and strong authentication into the log platform.
- Searches/queries, filter scopes, returned record counts, and purpose/references.
- Viewing/revealing sensitive fields or opening high-classification records.
- Exports/downloads/archive restores and signed URL generation.
- Changes to roles, policies, tenant scopes, or data classifications.
- Changes to retention, legal holds, deletion schedules, and archive configurations.
- Changes to collectors, source allowlists, signing keys, encryption keys, or integrity checkpoints.
- Direct storage/database access, break-glass usage, and denied actions.

Audit-of-audit logs should flow to an independent stream or trust boundary sufficient to investigate if the primary log platform is compromised. Never let the same admin role alter original audit records and also delete the events recording that alteration.

## 13. Multi-tenant isolation and data partitioning

In multi-tenant platforms, audit logs may contain events from many customers. A reader belonging to tenant A must never be able to search or export tenant B's logs simply by swapping `tenantId` in a query.

- Attach tenant context from verified identity/resource mappings at the source or collector.
- Enforce tenant filters in query services and at storage boundaries; never rely solely on frontend filtering.
- Separate encryption keys or storage partitions per tenant if risk/data residency requires it.
- Avoid global indices/dashboards that inadvertently expose sensitive cross-tenant fields.
- Service writers may append only to assigned streams/namespaces; they must not self-declare arbitrary tenants.
- Test search, export, archive restore, backup recovery, and support tooling.
- Require tickets/purposes, approvals, and dedicated audits for cross-tenant support access.

Tenant IDs in events must be assigned by authoritative sources. If events originate from clients or partners, do not trust a `tenantId` field in the payload before binding it to an authenticated principal.

## 14. Reference architecture

An architecture can separate the write path and read path:

```mermaid
flowchart TD
    A[API / Service] -->|Authenticated append| B[Log Collector]
    B --> C[Schema validation and redaction]
    C --> D[Append-only ingest stream]
    D --> E[Hot search store]
    D --> F[Integrity batch signer]
    E --> G[Policy-enforced query API]
    G --> H[Analyst / Auditor]
    E --> I[Lifecycle manager]
    I --> J[Warm storage]
    J --> K[Immutable archive]
    L[Identity and approval service] --> G
    L --> I
    H --> M[Audit-of-audit stream]
    G --> M
    I --> M
    F --> N[Independent checkpoint store]
```

The write path allows only authenticated workloads to append events into appropriate namespaces. Collectors validate schemas, attach trusted metadata, redact disallowed fields, and write to append-only storage. The read path passes through a query API enforcing RBAC/ABAC, masking, and export policies. The lifecycle manager handles tier transitions, holds, and deletions. Audit-of-audit streams and integrity checkpoints are protected in an independent administrative domain.

This is a logical architecture; it can be implemented with SIEMs, log analytics platforms, object storage, or databases. Regardless of product choice, verify actual permissions at every API/storage endpoint and prevent admin consoles from becoming policy bypasses.

## 15. Configuration example for retention policy

An internal policy can be expressed as:

```yaml
policy_version: 3
event_classes:
  privileged_access:
    owner: security-governance
    hot_days: 30
    archive_days: 365
    immutable: true
    legal_hold_supported: true
    classification: restricted
  routine_access_audit:
    owner: api-platform
    hot_days: 14
    archive_days: 180
    immutable: true
    legal_hold_supported: true
    classification: confidential
  operational_debug:
    owner: service-team
    hot_days: 7
    archive_days: 0
    immutable: false
    legal_hold_supported: false
    classification: internal
```

The day counts are configuration examples illustrating event class separation. Do not copy them into production without approval from data owners, security, privacy/legal, and service owners. Define whether `archive_days` is measured from event time or after hot retention, along with backup expiry, hold behavior, and deletion SLAs. Policies must be versioned, reviewed, and audited upon every change.

## 16. Anti-patterns to avoid

| Anti-pattern | Risk | Fix |
|---|---|---|
| One TTL for all log types | Keeps unneeded data or deletes evidence too soon. | Retention by event class, purpose, and owner. |
| Keeping logs indefinitely | Increases PII exposure risk, cost, and breach blast radius. | Retention schedules, reviews, and enforceable deletion. |
| Application admins can delete audit logs | Attackers/insiders can erase traces of their actions. | Role separation, append-only/WORM, and independent approvals. |
| One role can read, export, alter policies, and delete | Lacks separation of duties. | Separate privileges and dual control for high-risk actions. |
| Tenant filtering only in the frontend | Query/export APIs can be called directly for cross-tenant reads. | Enforce tenant scope at backend and storage boundaries. |
| Checksums stored alongside logs under the same admin privilege | Attackers can alter both data and checksums. | Sign manifests, use external checkpoints, and separate key/admin domains. |
| Legal hold is only a UI flag | Lifecycle jobs can still delete archive/backup copies. | Enforce holds across every storage tier and test them. |
| Deleting hot indices while forgetting archives/exports/backups | Data persists outside policy. | Data lineage and cross-copy deletion workflows. |
| Break-glass using shared accounts | Cannot identify individual actors and actions. | Individual identities, JIT, approvals, and audit-of-audit. |
| Non-expiring exports | Creates uncontrolled copies of logs. | Export TTLs, encryption, access audits, and deletion. |
| Audit queries are not logged | Readers can search sensitive data without leaving traces. | Audit-of-audit in a separate trust domain. |

## 17. Testing retention and access control

Testing must verify policies at storage, query APIs, archives, and backups—not merely UI permissions.

| Test case | Action | Expected result |
|---|---|---|
| Writer isolation | Service A tries to append to another service/tenant's stream. | Collector rejects; denial event recorded. |
| Read least privilege | Service owner tries to read out-of-scope restricted audit events. | Denied at query/storage API. |
| Tenant isolation | Tenant A analyst switches filter to tenant B. | No records or metadata for B returned. |
| Field masking | Analyst searches events containing restricted PII. | Fields are masked; revealing requires separate permission/purpose. |
| Export permission | Search-only user tries bulk export. | Denied; no file/signed URL created. |
| Privileged role change | Operator elevates own log read permissions. | Blocked or requires independent approval; action audited. |
| Break-glass expiry | Grant emergency access with TTL and let it expire. | Access revokes automatically; old tokens/sessions no longer work. |
| Audit-of-audit | Analyst searches/exports, admin modifies retention. | Corresponding events recorded in independent stream. |
| Hot-to-warm transition | Transition events past hot retention threshold. | Records and integrity metadata preserved; query/restore follow policy. |
| Archive restore | Unauthorized user requests restricted archive restore. | Denied; valid restores require approval and auditing. |
| Legal hold | Place hold then run lifecycle deletion. | In-scope records are not deleted at any tier. |
| Hold release | Unauthorized principal tries to lift hold. | Denied; valid releases are audited and retention resumes. |
| Expired deletion | Run deletion on expired, unheld records. | Deleted/anonymized per policy; receipt logs outcome without payloads. |
| Backup recovery | Restore backup containing records expired before restore time. | Records are not reintroduced into searchable active stores out of policy. |
| Tamper detection | Modify/delete events or manifests in a test. | Hash/signature/checkpoint verification detects discrepancies. |
| Clock and ordering | Send skewed timestamps or batches with missing sequences. | System flags anomaly; does not silently mark integrity valid. |
| Log platform outage | Collector/storage temporarily unavailable. | Buffer/failure policy activates; does not report durable write before persistence. |

Verify audit events generated by the test actions themselves. If tests modify retention, export data, or use break-glass without audit-of-audit recording it, controls are incomplete even if the business operation succeeded.

## 18. Continuous monitoring and operations

Monitor at a minimum:

- Ingested event counts, dropped events, ingest latency, and collector authentication failures.
- Event rates by classification, tenant, and source; detect sources suddenly sending anomalous volumes.
- Storage growth, hot/warm/archive transition lag, and cost by event class.
- Overdue undeleted records, deletion job failures, backup expiry, and legal hold backlogs.
- Search/export volume, query duration, field reveals, and after-hours access against baselines.
- Changes to roles/policies/retention, signing key rotations, and integrity verification failures.
- Archive restores, break-glass activations, hold creations/releases, and direct storage access.
- Log pipeline lag, checkpoint gaps, signature verification failures, and clock drift.

Set alerts for failed deletion jobs, bypassed holds, unusually large exports, analysts querying multiple tenants, out-of-process admin privilege changes, and integrity checkpoint mismatches. Runbooks must specify owners, how to halt lifecycle jobs, evidence preservation, session/credential revocation, archive recovery, and organizational notification workflows.

Review permissions periodically and whenever personnel or teams change. Revoke access upon team transfers or task completion; never let temporary privileges become permanent. Base access reviews on actual query/export usage data, not merely assigned role lists.

## 19. Retention and access control checklist for audit logs

- [ ] Are audit events classified by purpose, owner, and data sensitivity?
- [ ] Does the retention schedule define hot, warm, archive, expiry, and review dates?
- [ ] Are retention periods justified and approved rather than applying one arbitrary TTL to all logs?
- [ ] Do legal/investigation holds have scope, owner, expiry/review, and enforcement across all tiers?
- [ ] Does deletion cover primary stores, indices, replicas, archives, exports, and backups per policy?
- [ ] Are immutable/WORM or tamper-evident controls matched to risk levels?
- [ ] Are integrity keys/checkpoints protected separately from log storage admin privileges?
- [ ] Are writer, reader, auditor, operator, retention admin, and key custodian roles separated?
- [ ] Is RBAC/ABAC enforced at query APIs, exports, archive restores, and direct storage?
- [ ] Are tenant/event-class/field-level scopes enforced in the backend, not just the UI?
- [ ] Do searches/exports enforce time ranges, volume caps, masking, and expirations?
- [ ] Does break-glass/JIT enforce individual identities, TTLs, approvals, and reviews?
- [ ] Are reading, searching, revealing, exporting, restoring, policy changes, and deletions all audited?
- [ ] Does the log platform enforce encryption, RBAC, access reviews, and pipeline monitoring?
- [ ] Are there tests for holds, deletions, backup restores, tamper detection, and tenant isolation?
- [ ] Do alerts/runbooks cover access anomalies, retention failures, and integrity mismatches?

Retention and access control are two halves of the same audit design. Retaining data too long increases the volume of sensitive data to protect; retaining it too briefly risks losing evidence. Granting overly broad permissions allows users or attackers to read, export, or erase tracks. Classify events by purpose, establish enforceable lifecycles, check permissions across every access path, and protect integrity while auditing operations on the log platform itself.
