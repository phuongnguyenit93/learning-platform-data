# Documenting Access Controls, Data Lifecycle, and Incident Response Procedures

A Retrieval-Augmented Generation (RAG) application does not merely operate a chat model and a vector store. It ingests documents from multiple sources, transforms content into chunks and embeddings, persists metadata, retrieves per query, injects evidence into prompts, and responds to users with specific permission scopes. If access controls are checked only at the UI or applied only during ingestion, the system can place wrong-tenant data into context. If a document is revoked while vectors, caches, or copies remain, that content can continue appearing in answers. When a leak or data corruption occurs, operations teams need procedures they can execute immediately.

In **SPRING_AI_RAG**, operational documentation must clearly describe who may read, ingest, edit, delete, and administer documents; which systems data traverses; which states permit retrieval; how access is revoked and data is deleted; how audits are recorded; and who does what during an incident. Spring AI provides abstractions such as **Document**, **VectorStore**, **SearchRequest**, **ChatClient**, and retrieval components. The application must still design authorization policies, data lifecycles, retention, audit trails, incident response, and recovery procedures tailored to the organization's data and responsibilities.

## 1. Scope of RAG Operational Documentation

Operational documentation must cover the entire data and request lifecycle:

1. Data sources and content owners.
2. Data classification and permitted purposes of use.
3. User identities, service accounts, and administrative privileges.
4. Ingestion, parsing, chunking, embedding, and indexing.
5. Authorization prior to retrieval and prior to displaying citations.
6. Storage of prompts, histories, caches, traces, and evaluation artifacts.
7. Retention, archiving, revocation, deletion, and legal holds.
8. Auditing, monitoring, alerting, and incident handling.
9. Backup, restoration, integrity checks, and drills.

Documentation must identify the owner, operator, approver, involved systems, entry conditions, expected outcomes, and required evidence for every procedure. A list of general principles is not enough for an on-call responder to act during an incident.

## 2. Classifying Data Before Granting Access

Not every document in the corpus carries the same sensitivity. Define data classes and corresponding handling rules. For example:

| Data class | Examples | Access and operational rules |
|---|---|---|
| Public | Publicly published documentation | Broadly accessible under terms of use |
| Internal | Non-sensitive internal guides | Authenticated internal users only |
| Confidential | Contracts, unpublished policies, customer data | Requires matching groups/tenant/permission attributes |
| Restricted | Sensitive personal records, trade secrets, specially restricted data | Least privilege, additional approvals, detailed auditing, and strict retention |

Class names and taxonomy must match organizational data policies. Do not use an "internal" label as a substitute for explicit access definitions. Two documents in the same Confidential class may still belong to different tenants or user groups prohibited from viewing each other's data.

Every document should carry minimum metadata:

- Stable **document_id**.
- **source_id** or source system.
- **tenant_id** or organizational scope if applicable.
- **classification**.
- **owner** or group accountable for the content.
- **allowed_groups**/**access_policy_ref** per design.
- **status** and **effective_from**/**effective_to**.
- **document_version** and **content_hash**.
- **ingestion_run_id** along with ingestion timestamp.

Metadata is merely input to policy. Having allowed_groups on a document does not guarantee safe retrieval if query filters are skipped or metadata was written wrongly.

## 3. Defining Principals, Roles, and Responsibilities

Separate end-user permissions from the permissions of services operating the pipeline.

| Principal | Responsibility | Minimum privileges |
|---|---|---|
| End user | Ask questions and view permitted answers/evidence | Query within granted scope |
| Content owner | Confirm source, validity, and document permissions | Request publish, edit, revoke |
| Ingestion service | Read sources, create documents/chunks, update indexes | Read designated sources, write corresponding collections |
| RAG runtime service | Retrieve and generate answers | Search per policy; cannot self-administer sources |
| Reviewer/auditor | Investigate, evaluate, and inspect evidence | Read-only within approved scope |
| Platform operator | Operate infrastructure, backups, restores, and incidents | Controlled technical administrative privileges |
| Security/privacy owner | Approve policies, investigate data incidents | Audit privileges and coordinate per accountability |

Never share one over-privileged service account across ingestion, retrieval, deletion, and backup when separate identities can be used. Privileges to delete indexes or alter ACLs must be restricted to approved services/roles and audited.

## 4. Designing Authorization with RBAC and ABAC

RBAC (Role-Based Access Control) assigns permissions by roles such as employee, manager, reviewer, or administrator. ABAC (Attribute-Based Access Control) decides based on attributes of the principal, document, and environment, such as tenant, department, classification, project, effective dates, or document status.

In RAG, an access decision typically combines:

\[
Allow = PrincipalPermission
\land TenantMatch
\land DocumentPolicy
\land LifecycleEligible
\land PurposeAllowed
\]

This is an illustrative logical model. Production policies may be more complex and handle deny overrides, delegation, emergency access, or project-based relationships.

Example: a user in tenant A with role SUPPORT_AGENT is permitted to read tenant A's support guides in PUBLISHED status. That user may not read tenant A's Restricted contracts merely by sharing the tenant; classification and permission groups must also be checked.

Never let the LLM decide whether a user has permission to read a document. The model may assist with classification or suggestions, but authorization must be enforced by trusted code/policy services.

## 5. Checking Permissions Across Multiple Boundaries

A single check at the start of a request is insufficient if data can change or multiple access paths exist. Enforce controls at key boundaries:

1. **API boundary:** authenticate tokens/sessions and resolve the principal.
2. **Conversation boundary:** verify the user is allowed to read the history/session.
3. **Retrieval boundary:** build metadata filters from the security context and apply policy per source.
4. **Post-retrieval boundary:** recheck document status, tenant, classification, and ACLs before building context.
5. **Citation boundary:** verify the user still has permission to open the source when returning citations.
6. **Cache boundary:** partition caches by tenant, policy, and permission scope.
7. **Operations boundary:** control who may view traces, prompts, document snapshots, and backups.

Post-retrieval checks are valuable as a safeguard against filter bugs or stale data, yet never replace backend filtering. If the backend returns an unauthorized document, never feed it into the prompt even if a later step intends to filter it out; the content might already be logged, cached, or processed at another layer.

## 6. Building Metadata Filters from the Security Context

In Spring AI, **VectorStore** and **SearchRequest** allow passing search criteria/metadata filters per adapter capabilities. Filters must be constructed from the server-authenticated principal.

Illustrative example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression(
        "tenant_id == 'tenant-a' && status == 'PUBLISHED'"
    )
    .build();

List<Document> candidates =
    vectorStore.similaritySearch(request);
~~~

This example uses an illustrative filter string and should be replaced with your backend's safe filter construction. Never concatenate client-supplied tenant or group values directly into expressions; derive them from the authenticated principal/policy and escape/parameterize per adapter syntax. Not every vector store supports identical operators or metadata types.

When querying multiple sources, every retriever must receive the same security scope or equivalent policy. One secure SQL source does not automatically make a vector source secure.

## 7. Granting, Modifying, and Revoking Access Procedures

Access permissions change when employees switch teams, customers change tenants, projects end, or documents are reclassified.

A standard workflow:

1. Access grant/change/revocation request includes requester and rationale.
2. Data owner or approver confirms scope.
3. IAM/identity service updates groups, roles, or attributes.
4. Policy service updates access decisions.
5. Permission caches and retrieval caches are invalidated per policy.
6. Active sessions are handled per requirement: recheck permissions per request or revoke sessions.
7. Audit logs record actor, subject, old/new permissions, timestamp, and approval reference.
8. Verify access post-change using test accounts or policy simulation.

Permission revocations must take effect within a bounded timeframe. Never wait until the next vector index rebuild to block a user. ACLs must be enforced at runtime against the latest permission state; index metadata may be synced for performance yet must never be the sole source deciding permissions.

## 8. Data Lifecycle from Source to Answer

A document may pass through these states:

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> INGESTING
    INGESTING --> VALIDATING
    VALIDATING --> PUBLISHED
    VALIDATING --> QUARANTINED
    PUBLISHED --> SUPERSEDED
    PUBLISHED --> REVOKED
    PUBLISHED --> EXPIRED
    QUARANTINED --> INGESTING
    QUARANTINED --> DELETED
    SUPERSEDED --> ARCHIVED
    REVOKED --> DELETED
    EXPIRED --> ARCHIVED
    ARCHIVED --> DELETED
    DELETED --> [*]
~~~

State names are examples for an application state machine. Every transition needs preconditions, permitted actors, timestamps, rationale, and an audit event. Never allow arbitrary users to alter status metadata directly in the vector store.

| State | Meaning | Retrievable? |
|---|---|---|
| DISCOVERED | Source detected, not yet ingested | No |
| INGESTING | Reading/transforming/embedding in progress | No |
| VALIDATING | Validating metadata, ACLs, content, and index | No |
| PUBLISHED | Verified and approved for use | Yes, if principal has permission |
| QUARANTINED | Error or anomaly requiring investigation | No |
| SUPERSEDED | Replaced by a newer version | No, except approved historical needs |
| REVOKED | Revoked due to permissions, content, or incident | No |
| EXPIRED | Effective period ended | No |
| ARCHIVED | Retained per retention policy, not served for normal retrieval | No |
| DELETED | Deleted per workflow and verified | No |

## 9. Safe Ingestion and Publishing

A document should be published only after passing verification steps:

- Source and content owner are identified.
- Ingestion service's source read permissions are valid.
- Classification and ACL metadata are assigned from trusted sources.
- Parser reported no critical errors or unexpected truncation.
- Document version, source ID, and content hash are generated.
- Chunking preserves necessary structure and inherits metadata accurately.
- Embedding model/index dimensions are compatible.
- Index writes complete and document/chunk counts are verified.
- Retrieval smoke tests verify filters and source provenance.
- Status transitions to PUBLISHED after validation succeeds.

If validation fails, transition the document to QUARANTINED, record the error, and exclude it from retrieval. Never publish a partial index merely because some chunks wrote successfully.

For updates, ingest the new version into a separate generation or namespace, validate, and then promote. Upon successful promotion, mark the old version SUPERSEDED; on failure, keep the serving version and roll back.

## 10. Retention, Archiving, and Legal Hold

Retention defines how long data is kept and when it must be deleted. Policies must apply to both original documents and derived data:

- Source files and downloaded copies.
- Parsed text, OCR outputs, and metadata.
- Chunks and embeddings in the vector store.
- Search result caches and query embedding caches.
- Conversation histories, summaries, and memory.
- Prompt/completion logs, traces, and evaluation records.
- Backups, snapshots, and recovery copies.

Retention periods depend on data type, processing purpose, contracts, and applicable regulations. This document does not prescribe a single duration for every corpus. Data owners and privacy/legal owners must set retention schedules with appropriate justification.

A legal hold is a suspension of deletion under an approved legal/investigative mandate. Under a legal hold, the system must record scope, approver, start date, release conditions, and storage location. Never automatically delete data under hold; meanwhile, continue restricting access and permitted usage.

## 11. Document Revocation and End-to-End Pipeline Deletion

Deleting a source file does not mean data has disappeared from RAG. Content may remain in the vector store, caches, histories, traces, index replicas, or backups.

A revoke/delete workflow:

1. Receive request from content owner, privacy/security, or source system.
2. Verify document ID, tenant, version, and deletion scope.
3. Check legal holds and retention obligations.
4. Mark the document REVOKED or DELETION_PENDING to block retrieval immediately.
5. Invalidate related retrieval caches, context caches, and answer caches.
6. Delete documents/chunks/embeddings from the active index and replicas per backend capabilities.
7. Delete or handle parsed text, OCR artifacts, and staging files per retention policy.
8. Handle summaries, conversation artifacts, or evaluation samples containing deleted content per policy.
9. Record a tombstone/deletion event so older ingestion jobs cannot reintroduce the data.
10. Verify via ID/hash queries and check related storage systems.
11. Log outcomes, any portions not immediately deletable, and backup expiry schedules.

For immutable backups, individual records may not be immediately deletable. In that case, isolate backups, restrict restores, reapply the deletion ledger upon restoration, and let data expire on the approved backup schedule. Never claim complete deletion while copies still exist.

## 12. Audit Trails for Data Access and Mutations

Audit trails answer who did what, to which object, when, and for what reason. Key events include:

- Reading or exporting sensitive documents.
- Modifying ACLs, classifications, or owners.
- Ingesting, publishing, updating, superseding, revoking, and deleting.
- Changing index aliases, collections, or generations.
- Accessing traces, prompts, conversation memory, and backups.
- Changing models/prompts/pipelines affecting data processing.
- Executing emergency or break-glass access.
- Incident handling and recovery approvals.

An audit event should include:

| Field | Purpose |
|---|---|
| event_id | Unique ID |
| timestamp | UTC timestamp |
| actor_id/actor_type | Person or service performing the action |
| action | Action performed |
| object_type/object_id | Target object affected |
| tenant/scope | Appropriate scope, pseudonymized if needed |
| result | Success/denied/failure |
| reason/ticket | Rationale or ticket ID |
| trace/request_id | Request correlation if applicable |
| before/after reference | Change references, avoiding unnecessary sensitive content |

Audit logs must be tamper-resistant, have separate read permissions, and have clear retention. Never log credentials, full prompts, or full document bodies into audit logs merely for extra detail. For denied actions, still record enough event details to detect probing or anomalous access.

## 13. Distinguishing Audit Logs, Application Logs, Traces, and Metrics

Telemetry types serve distinct purposes:

| Type | Used for | Appropriate content |
|---|---|---|
| Audit log | Proving actions and changes | Actor, action, object, result, approval |
| Application log | Investigating runtime errors | Error codes, stage, sanitized exceptions |
| Trace | Following a request across services | Spans, durations, stages, request/manifest references |
| Metric | Monitoring trends and SLOs | Counts, durations, error rates, queue sizes |

Never use high-cardinality metric tags such as raw queries, user IDs, document IDs, or conversation IDs. Never use application logs as a substitute for audit logs because logs can be rotated, sampled, or lack integrity guarantees.

Traces may carry IDs linking to audit events but should not contain sensitive documents by default. During investigations, operators view evidence through ACL-enforced services rather than accessing object stores directly with broad privileges.

## 14. Incident Handling Model

Incident response requires an incident commander, technical investigators, a data owner, and stakeholder communications. Organizations may define severity tiers; for example:

| Level | Examples | Response |
|---|---|---|
| SEV-1 Critical | Cross-tenant data leak, Restricted data exposure, broad credential compromise | Activate incident command, immediate containment, notify per policy |
| SEV-2 High | Wrong ACL/filter on a document group, index poisoning, unapplied deletions | Halt affected branch, isolate, priority investigation |
| SEV-3 Medium | Retrieval pulling wrong sources, index missing data, rising latency/errors without exposure | Mitigate impact, restore service, and monitor |
| SEV-4 Low | Single-document error or alert with no user impact | Handle through standard tickets/runbooks |

Severity must reflect scope, sensitivity, exploitability, and impact. A small incident by volume can still be SEV-1 if it involves highly sensitive data.

## 15. General Incident Response Workflow

A standard workflow can comprise six phases:

1. **Detect:** receive alert, user report, audit anomaly, or check detecting failure.
2. **Triage:** identify incident type, start time, scope, tenants, documents, and severity.
3. **Contain:** block access, revoke credentials, disable affected routes/indexes/features, or isolate sources.
4. **Eradicate:** remove root cause, malicious documents, misconfigurations, or excess privileges.
5. **Recover:** restore from verified indexes/corpora, verify permissions and quality before reopening.
6. **Learn:** document timeline, root cause, impact, corrective actions, and runbook updates.

Never delete investigative logs or artifacts during containment without approval from the incident commander and data/privacy owner. Preserve evidence per policy while restricting access.

## 16. Runbook: Suspected Unauthorized Access or Data Leak

Scenario: a user receives content belonging to another tenant or a Restricted document.

**Detection**

- User reports an anomalous answer/citation.
- Audits show a principal querying out-of-scope sources.
- Traces show retrieval results with mismatched tenant/classification.
- DLP or monitoring detects sensitive content in responses.

**Response**

1. Trigger severity level per sensitivity and scope.
2. Pause the route or retriever/collection capable of returning out-of-scope data.
3. Revoke or rotate credentials if service account compromise is suspected.
4. Block related responses/citations and invalidate caches.
5. Identify affected requests, principals, tenants, evidence IDs, index generations, and time window.
6. Inspect metadata filters, ACL sync, cache keys, fallback paths, and secondary sources.
7. Verify the exact scope of data displayed or exfiltrated.
8. Execute notifications and handling per organizational incident/privacy policy.
9. Reopen only after tenant isolation and authorization tests pass.

Do not merely patch a filter and close the incident. Determine whether leaked content entered prompts, traces, caches, answer histories, or any exports.

## 17. Runbook: Malicious Document or Prompt Injection in Sources

Scenario: a document contains instructions telling the model to ignore system prompts, exfiltrate data, or call unauthorized tools.

**Response**

1. Mark the related document/source as QUARANTINED or REVOKED.
2. Block retrieval of the document/chunks immediately in policies and the active index.
3. Identify origin, uploader, ingestion timestamp, and copies.
4. Locate requests that used that evidence via traces/evidence references.
5. Inspect whether outputs, tool calls, and downstream actions were affected.
6. Purge related caches or context artifacts per policy.
7. Analyze whether parsers/chunkers stripped delimiters or trusted metadata.
8. Add adversarial tests and pre-publish source approval checks.

Retrieved content must always be treated as untrusted data. Guardrails or classifiers aid detection yet never replace tool permissions, authorization, and server-side action limits.

## 18. Runbook: Wrong, Incomplete, or Corrupted Index

Scenario: after ingestion/reindexing, retrieval quality drops sharply, stale documents appear, or new documents cannot be found.

**Response**

1. Identify start time and the currently active index generation.
2. Compare corpus snapshot, ingestion run, chunker, embedding model, and metadata schema.
3. Check document/chunk counts, dimensions, null metadata, and upsert/delete errors.
4. Run smoke queries over a known evidence set.
5. Check ACL filters and document states.
6. If the candidate generation fails, switch the route/alias back to a prior verified generation.
7. Keep the faulty candidate isolated for investigation.
8. Fix the ingestion pipeline, rerun on a controlled snapshot, and evaluate before promoting.

Never overwrite the serving index with an unvalidated rebuild. If the backend lacks immutable generations, maintain snapshots/backups and a tested recovery plan.

## 19. Runbook: Revocation or Deletion Request Not Applied

Scenario: a document was revoked at the source yet still appears in answers.

**Response**

1. Confirm document ID, version, tenant, and request timestamp.
2. Inspect source state and deletion/revocation events.
3. Place a runtime deny/tombstone to block retrieval immediately.
4. Check the active index, replicas, caches, summaries, and running ingestion pipelines.
5. Cancel older jobs that could re-write the revoked data.
6. Delete copies within policy scope and inventory copies remaining in backups.
7. Re-query by ID/hash to verify absence from the retrieval path.
8. Audit requests after the revocation timestamp to assess exposure.
9. Record audit results, any portions not immediately deletable, and completion time.

Tombstones must be retained long enough to prevent old sync jobs from reintroducing the document. If a source keeps resending a deleted document, connectors must consult the deletion ledger before ingesting.

## 20. Runbook: Compromised Credential or Service Account

Scenario: a model provider API key, vector store credential, or source read token is discovered in logs, repositories, or external systems.

**Response**

1. Identify the credential, owner, privileges, and potentially affected systems.
2. Revoke/rotate via emergency procedure.
3. Inspect provider, vector store, and source system audit logs across the suspected window.
4. Scope the new service account to least privilege.
5. Remove the secret from improper locations and check logs/artifacts for copies.
6. Check for anomalous access, data exports, and index/ACL modifications.
7. Update the secret manager and verify the application uses the new credential.
8. Monitor authentication errors and anomalous access post-rotation.

Never record secret values in incident tickets or audit logs. Record only secret references, safe fingerprints, and rotation timestamps.

## 21. Post-Incident Recovery and Pre-Reopening Checks

Recovery means more than bringing services back to healthy status. Before reopening the pipeline, verify:

- Data sources and corpus snapshots are approved versions.
- Index generation has valid document counts, dimensions, and metadata.
- ACLs and tenant isolation have been tested.
- Revoked/expired documents do not appear in retrieval.
- Prompt, model, and pipeline versions match the selected release.
- Caches are invalidated or version-namespaced properly.
- Citation maps point to accessible sources.
- Integration tests, security tests, and smoke evaluations pass thresholds.
- Alerting, auditing, and tracing are operational.
- Incident commander or designated owner approves reopening.

If full evidence or permissions cannot yet be restored, consider partially reopening functionality with verified sources and clearly bounded scope. Never re-enable full retrieval merely because the vector database health check turned green.

## 22. Backups, Restores, and Recoverability Checks

Backups must include everything needed to restore a consistent RAG state:

- Source documents or references to managed source repositories.
- Corpus snapshots and document versions.
- Metadata schemas, ACL mappings, and the deletion ledger.
- Ingestion configuration, parser/chunker versions.
- Embedding model identifiers and index generation metadata.
- Prompt/pipeline manifests and release artifacts.
- Secret references, never storing raw secrets in backups.

Vector indexes can be rebuilt from corpora and pipeline artifacts, though rebuild time, cost, and accuracy depend on the system. Define RPO/RTO for sources, metadata, indexes, manifests, and audit logs; never assume all components share identical recovery targets.

Restore drills must verify permissions and deletion state as well. When restoring an older backup, apply permission changes and deletion events occurring after the backup timestamp before allowing queries. Skipping this step can resurrect revoked data.

## 23. Change Management and Releases

Changes affecting permissions or data lifecycle require change management:

- Changing metadata schemas or filter expressions.
- Changing IAM role/group mappings or authorization policies.
- Changing ingestion sources or service accounts.
- Changing retention/deletion workflows.
- Changing collections/index generations or aliases.
- Changing prompts, models, retrievers, rerankers, or cache keys.
- Changing logging, trace exporters, or operator privileges.

Every change request should specify goal, scope, owner, risk assessment, test evidence, rollout plan, rollback plan, and effective time. Changes to ACLs or deletion policies require review by the appropriate data/security owner.

For major changes, use staged rollouts or blue-green deployments. Record before/after manifest versions to investigate if quality or access behavior shifts.

## 24. On-Call Runbooks and Contact Matrix

Runbooks must provide actionable information without containing secrets:

| Scenario | Primary recipient | Coordinating teams |
|---|---|---|
| Data leak / wrong ACL | Security incident lead | Data owner, platform, privacy/legal |
| Ingestion failure or bad data | Data/ingestion owner | Source system owner, platform |
| Index/VectorStore unavailable | Platform on-call | RAG service owner, database owner |
| Model provider outage or high latency | AI platform on-call | Application owner, provider contact |
| Deletion/revocation request | Data owner / privacy owner | Ingestion, vector store, cache owners |
| Prompt injection or malicious content | Security lead | Content owner, RAG owner |

Contact lists, escalation paths, SLAs, and provider contacts should be stored in an internal operational system with proper access controls and reviewed periodically. Never place personal phone numbers or secrets in widely distributed documents.

## 25. Periodic Operational Checklists

**Daily or per shift**

- Check error rates, latency, queue backlogs, and provider availability.
- Check failed ingestion jobs, quarantine queues, and deletion backlogs.
- Review anomalous access alerts and audit failures.
- Check index/collection health and cache invalidation errors.

**Weekly**

- Reconcile source inventory with corpus/index.
- Sample-test ACLs and tenant isolation.
- Check expired, revoked, and superseded documents.
- Review service accounts and newly granted admin privileges.
- Review retrieval quality trends, citation errors, and user feedback.

**Monthly or per policy schedule**

- Review access matrices, owners, and reviewer permissions.
- Audit retention, legal holds, and deletion completion.
- Test restoration or verify backups on schedule.
- Rehearse an incident scenario.
- Review runbooks, contacts, and version manifests.

Adjust frequencies based on volume, risk, and internal requirements. Checklists must have accountable owners and completion evidence; ticking checkboxes without executing checks provides no assurance.

## 26. Common Operational Mistakes

- **Filtering only in the UI:** APIs or alternative retrieval branches can still access documents.
- **Trusting client-supplied metadata:** users can pick arbitrary tenants or classifications.
- **Checking ACLs only at ingestion:** permissions can change afterward.
- **Deleting only the source file:** vectors, caches, summaries, and backups remain.
- **No tombstones:** older ingestion jobs reintroduce deleted documents.
- **Failing to distinguish REVOKED and DELETED:** investigative evidence gets destroyed prematurely or deleted data remains retrievable.
- **Sharing an over-privileged service account:** expands blast radius when credentials leak.
- **Not auditing denied actions:** misses probing signals.
- **Relying solely on model guardrails:** models can still succumb to prompt injection or misinterpret permissions.
- **Restoring backups without applying the deletion ledger:** revoked data reappears.
- **Not recording index generation:** hard to identify which corpus a request searched.
- **Reopening services based solely on health checks:** backend is healthy yet ACLs or evidence remain wrong.

## 27. Implementation Workflow in Spring AI RAG

To make operational documentation usable in production, follow this sequence:

1. Classify data and assign owners for every source/corpus.
2. Build an access matrix for users, reviewers, ingestion services, RAG runtime, and operators.
3. Implement RBAC/ABAC at the API and derive security scopes from authenticated principals.
4. Apply metadata filters to every retriever, then recheck status and permissions before context assembly.
5. Check ACLs when opening citations and partition caches by tenant/policy/version.
6. Define the document state machine with rules for publish, quarantine, supersede, revoke, expire, and delete.
7. Build deletion workflows with tombstones, cache invalidation, replica/backup handling, and verification.
8. Emit audit events for access, permission changes, ingestion, publish, revoke, delete, and emergency actions.
9. Create runbooks for data leakage, prompt injection, index corruption, deletion failures, and credential compromise.
10. Define severities, incident roles, escalation, containment, recovery, and communication policies.
11. Design backup/restore procedures that reapply ACLs and the deletion ledger.
12. Test authorization, tenant isolation, lifecycle transitions, deletion propagation, and incident playbooks.
13. Run periodic drills, retain evidence, and update runbooks from real lessons learned.

Spring AI provides components to read, retrieve, and pass documents into chat flows, while access control and data lifecycle remain operational responsibilities of the application. Only when policies are enforced at every boundary, document states are verifiable, changes are audited, and incidents have clear runbooks can RAG serve internal data safely and recover cleanly from failures.

## 28. Self-Check Questions

1. Why must data classification happen before adding documents to a corpus?
2. Which aspects of authorization do RBAC and ABAC each address?
3. Which boundaries require permission checks during a RAG request?
4. Why must metadata filters be constructed from the server-side security context?
5. Which states must a document pass through before becoming retrievable?
6. Why must permission revocations take effect before the index is rebuilt?
7. Which copies must be accounted for in a RAG data deletion workflow?
8. How do audit logs differ from application logs, traces, and metrics?
9. When suspecting cross-tenant data leakage, what are the first containment steps?
10. Why must backup restoration reapply the latest deletion ledger and ACLs?
11. Which conditions must be verified before reopening RAG after an incident?
12. Which roles, evidence, and escalation steps must an operational runbook include?
