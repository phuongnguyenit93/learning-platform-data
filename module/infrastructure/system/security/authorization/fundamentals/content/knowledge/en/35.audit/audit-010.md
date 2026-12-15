# Protecting Audit Records: Integrity, Confidentiality, and Traceability of Authorization Evidence

## 1. How Must Audit Records Be Protected?

In the **Audit** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an **audit record** is a structured record capturing an auditable event: who requested which action, on which resource, in which tenant and context, whether the system allowed or denied it, and whether the actual effect occurred.

For example, Alice, administrator of tenant A, requests granting the Billing Admin role to Bob. For future investigations, the system needs evidence of Alice's identity, authority to grant roles, applied policy, step-up/approval outcomes if applicable, committed mutation, and timestamp. However, if Alice herself or someone with database privileges can silently edit or delete the record, that evidence loses value. Conversely, if the audit record contains passwords, tokens, or customer data and is shared broadly, auditing itself introduces a new vulnerability.

**Protecting audit records** is therefore not just calling a log function. It is designing the entire record lifecycle to ensure:

- **Integrity:** detecting unauthorized changes to content, ordering, and event links within committed guarantees.
- **Authenticity/provenance:** identifying which component generated the event and why the data is trustworthy.
- **Completeness within committed scope:** detecting omitted events, pipeline drops, or uninstrumented execution paths.
- **Confidentiality and privacy:** restricting who and which services can view, search, export, or manage audit data.
- **Availability and retention:** retrieving evidence during investigations, even after failures or restores.
- **Traceability:** linking authorization decisions, actions, approvals, and execution outcomes.

This lesson focuses on **protecting evidence**, not merely writing events. It aligns with module goals: separating authentication from authorization, enforcing RBAC/ABAC, object-level and tenant permissions server-side, policy management, and testing access control flaws.

### Learning Objectives

After this lesson, you can:

1. Identify threats to audit records from ordinary users, administrators, services, and infrastructure.
2. Design protection layers from event creation, durable storage, transport, verification, and reads through retention and policy-compliant deletion.
3. Apply append-only storage, separation of duties, encryption, signatures/HMACs, hash chains, and checkpoints while understanding their limits.
4. Ensure mandatory audits are never silently lost when business mutations commit or messages are redelivered.
5. Design dedicated authorization for audit query, export, and management APIs by tenant and object.
6. Test integrity, event loss, unauthorized edits, tenant isolation, redaction, outages, and recovery.

## 2. Audit Records vs. Operational Logs and Authorization Decisions

Many products treat all log lines as the same data type, leading to poor protection choices.

| Data type | Primary goal | Example | Typical protection requirements |
| --- | --- | --- | --- |
| **Operational log** | Error diagnosis, performance, observability | Database timeout, request latency | Secret filtering, restricted access, may aggregate/sample |
| **Authorization decision log** | Reconstruct policy evaluations | PERMIT/DENY/INDETERMINATE for `report:export` | Actor, tenant, action, resource, policy version, reason, scope |
| **Admin/action audit record** | Prove actions and effects actually occurred | Bob's role changed from Viewer to Billing Admin | Transaction-bound evidence, durable storage, tamper resistance, traceability |
| **Security alert** | Flag situations needing investigation | Spike in unusual grant requests | Linked to evidence, low false positives, never replaces raw records |

A **PERMIT** is an allow decision at evaluation time, not proof that the operation committed. Emit distinct events or linked states:

~~~text
ADMIN_ACTION_REQUESTED   operation=op-41
AUTHORIZATION_DECISION  PERMIT  decision=dec-17  policy=v12
STEP_UP_VERIFIED         challenge=ch-8
ADMIN_ACTION_APPROVED    approval=ap-5
ADMIN_ACTION_COMMITTED   operation=op-41  version=6
~~~

Policy may not require every event type in all cases. What matters is never recording **COMMITTED** when only checking permissions, and never leaving sensitive actions untracked merely because an API returned HTTP 200.

## 3. Threat Model: Who or What Can Compromise Evidence?

To protect audit records, understand which parts an adversary might control.

| Threat source | Capability | Consequence |
| --- | --- | --- |
| External-tenant user | Guesses audit ID, calls read/export API | Leaks another tenant's activity |
| Application administrator | Alters permissions, disables auditing | Conceals privileged actions |
| DBA or storage-privileged user | Edits, deletes, reorders, rolls back database | Falsifies history |
| Compromised application service | Sends fake events, drops events, alters actor/resource | Authentic-looking source with untruthful evidence |
| Message/log pipeline infrastructure | Drops, duplicates, reorders, or delays events | Missing, duplicated, or out-of-order history |
| Observability/log viewer tools | Exposes tokens, overly broad read access | Audit becomes a data-leakage vector |
| Server/disk/network failures | Loses uncommitted events, restores stale backups | Gaps or misplaced evidence |
| Process and schema changes | New APIs fail to emit events | Coverage blind spots |
| Retention expiry or deletion bugs | Deletes too early or retains too long | Fails audit or privacy obligations |

Ask explicit questions:

1. Can someone authorized to **edit business data** also edit the audit trail of that edit?
2. Can someone with **database admin privileges** silently delete both records and integrity proofs?
3. If an application produces **validly signed fake events**, who reconciles them against actual business state?
4. If **no event was emitted at all**, how can hashing detect the gap?
5. If the audit collector loses network or a worker retries, what prevents losing or duplicating events?
6. Can someone view or export another tenant's audits simply by changing `tenantId` in the URL?

No single technique solves every threat. **Signatures verify origin and content**, **append-only/WORM restricts alterations**, **outboxes bind to transactions**, **reconciliation spots completeness gaps**, and **authorization protects reads and administration**.

## 4. Audit Record Lifecycle and Trust Boundaries

~~~mermaid
flowchart TD
    A[API, worker, or service performs sensitive action] --> B[Principal and tenant authenticated]
    B --> C[Policy/PEP checks permissions and obligations]
    C --> D[Normalize event from trusted data]
    D --> E[Commit business change and audit outbox if mandatory]
    E --> F[Publisher with retry and deduplication]
    F --> G[Ingestion verifies schema, source, eventId]
    G --> H[Protected, append-only/immutable audit store]
    H --> I[Integrity checkpoints, backups, monitoring]
    I --> J[Authorized query API]
    J --> K[Auditor/investigator within exact scope]
    H --> L[Retention / legal hold / controlled deletion]
~~~

Controls apply at every boundary:

- **At creation:** actor/tenant identities never come from client-supplied bodies; action, resource, and outcome come from authoritative server layers.
- **Before writing:** fixed schema, minimized data, no tokens/secrets logged, untrusted fields sanitized.
- **Persistence:** transactions/outboxes or durable storage aligned with criticality.
- **Transport:** verified workload identity, protected channels, `eventId`, retries, duplicate and latency monitoring.
- **Long-term storage:** write privileges separated from admin privileges, immutable retention where needed, encryption, and integrity checks.
- **Read/export:** authorization per subject–action–resource–context, tenant boundaries, and data classification.
- **End of lifecycle:** retention, legal hold, destruction or redaction per policy, with auditing of those operations themselves.

**An audit record alone never provides absolute proof that the underlying event was honest.** A cryptographically valid record can still carry false claims if the emitting service was compromised. Protection requires combining business-layer checks with reconciliation against resource state.

## 5. Safe Schema: Provenance, Content, and Traceability

Protecting records starts with a stable structure.

| Field | Meaning | Notes |
| --- | --- | --- |
| `eventId`, `eventType`, `schemaVersion` | Event identifier and category | Server-generated, unique, schema-versioned |
| `occurredAt`, `ingestedAt` | Emitter and store receipt timestamps | Server clocks; track late-arriving events |
| `requestId`, `decisionId`, `operationId` | Links request, decision, business intent | Never treat IDs as authorization proof |
| `actorId`, `effectiveSubjectId`, `principalType` | Actual actor, subject whose rights applied | Separate in delegation/impersonation |
| `tenantId`, `resourceTenantId` | Actor's and resource's tenants | Record verified data only |
| `action`, `resourceType`, `resourceRef` | Protected action and target | Use safe reference tokens if IDs are sensitive |
| `decision`, `reasonCode` | Decision and standardized reason | Distinguish PERMIT/DENY/INDETERMINATE |
| `policyId`, `policyVersion` | Rule version rendering decision | Trace policy changes |
| `approvalRef`, `stepUpRef` | Supplementary evidence | Never store OTPs, cookies, raw challenges |
| `resourceVersionBefore/After` | State transition markers | Avoid dumping raw sensitive snapshots |
| `result`, `failureStage` | COMMITTED/FAILED/REJECTED/UNKNOWN | Never mark COMMITTED when only sending a network call |
| `sourceService`, `sourceInstance` | Emitting component | From verified service identity |
| `integrityVersion`, `keyId`, `recordDigest` | Record verification metadata | Never expose signing/HMAC keys |

### Minimal Audit Record Example

~~~json
{
  "eventType": "ADMIN_ACTION_COMMITTED",
  "schemaVersion": 1,
  "eventId": "evt-a921",
  "operationId": "op-41",
  "decisionId": "dec-17",
  "occurredAt": "2026-11-28T09:20:00Z",
  "sourceService": "admin-api",
  "actorId": "user-alice",
  "effectiveSubjectId": "user-alice",
  "tenantId": "tenant-a",
  "action": "user:grant-role",
  "resourceType": "user",
  "resourceRef": "user-bob",
  "decision": "PERMIT",
  "reasonCode": "ROLE_GRANT_APPROVED",
  "policyId": "role-management",
  "policyVersion": "v12",
  "approvalRef": "approval-5",
  "stepUpRef": "stepup-8",
  "resourceVersionBefore": 5,
  "resourceVersionAfter": 6,
  "result": "COMMITTED"
}
~~~

This record intentionally **omits** passwords, API keys, secrets, full user profiles, and access tokens. When before/after states are needed, pick allowlisted fields (e.g., old/new role, old/new policy version) rather than stringifying an entire database row.

### Never Trust Caller-Claimed Data

Clients can send fields like `actorId=admin`, `tenantId=tenant-b`, or `decision=PERMIT`. Such values carry zero evidentiary weight; the server takes actor/tenant from the authenticated principal, resource/owner from controlled queries, and decisions from a trusted authorization engine. When logging user-entered justification text, separate `businessJustification` from `policyReasonCode`.

## 6. Protecting Records at Creation: Normalization and Data Minimization

### 6.1. Structured Logging and Preventing Log Injection

Never build audits by concatenating arbitrary strings from URLs, resource names, or user descriptions:

~~~typescript
// Unsafe: userText may include newlines, secrets, or
// strings forging a new audit event.
logger.info("ADMIN_ACTION " + req.body.description);
~~~

Use a controlled schema instead:

~~~typescript
await auditSink.append({
  eventType: "ADMIN_ACTION_REQUESTED",
  requestId: requestContext.requestId,
  actorId: principal.userId,
  tenantId: principal.tenantId,
  action: "policy:update",
  resourceRef: policy.id,
  businessJustificationRef:
    await justificationStore.saveFiltered(req.body.description)
});
~~~

Records must reject unexpected client-injected fields. Validate types, cap lengths, normalize/escape control characters, isolate raw inputs from audit payloads, and guard sinks against **log injection**. Even with JSON, logging libraries must be configured so objects never fall back to unsafe text formatting.

### 6.2. Data Minimization

| Data | What to log? | What to avoid? |
| --- | --- | --- |
| API key created | Key ID, owner, scopes, expiration, action | Key value or token |
| Password/MFA change | User ID, change type, actor, outcome | Passwords, TOTP seeds, recovery codes |
| Ownership transfer | Resource, protected old/new owner IDs | Full profiles of both users |
| Data export | Dataset, scope, count if permitted, export ID | Contents of the exported file |
| Approval | Approval ID, approver ID, decision, timestamp | OTPs, raw proofs, unnecessary confidential details |
| Policy edit | Policy ID/version, sanitized diff, scope | Full policy trace containing sensitive attributes |

Storing less data limits blast radius if the audit store leaks. Encryption at rest never replaces the rule: **do not log unnecessary secrets**.

## 7. Ensuring Durability: Committing Business Changes and Audits Together

For sensitive actions, a common flaw is writing business changes first and publishing audits afterward:

~~~typescript
await userRepo.grantRole(targetUserId, "BillingAdmin");
await externalAuditService.send(event);
// If send fails, permissions were granted without
// durable audit evidence.
~~~

**Transactional outbox** is a solid pattern when business mutations and outbox records live in the same database:

1. Check subject, action, resource, tenant, and step-up/approval obligations.
2. Open transaction, read/lock or check versions of relevant records.
3. **Re-verify required permissions immediately before commit** at an appropriate consistency level.
4. Write business changes and **append the audit outbox event** inside the same transaction.
5. If any step fails, **roll back both the change and the event**.
6. Post-commit, a worker delivers events to the audit store, safely retrying and deduplicating by `eventId`.

~~~mermaid
sequenceDiagram
    participant S as Admin service
    participant DB as Business DB
    participant O as Outbox publisher
    participant A as Audit store

    S->>DB: BEGIN, lock/version-check
    S->>DB: Update role + INSERT audit outbox
    alt Transaction error
        DB-->>S: ROLLBACK
    else Transaction succeeded
        DB-->>S: COMMIT
        O->>DB: Read undelivered event
        O->>A: Send event with stable eventId
        A-->>O: Acknowledge
        O->>DB: Mark delivery status
    end
~~~

An outbox prevents **losing events across the data-update and message-publish boundary**, yet **does not automatically ensure** the audit store received the event immediately upon commit. Monitor backlogs, lag, retries, dead letters, and recovery. If policy demands **audit store acknowledgment before an effect takes place**, a plain transactional outbox is insufficient; build a dedicated synchronous/blocking protocol satisfying that rule.

### Do Not Forget Denied Events

A `DENY` occurring before a mutation transaction usually has no business outbox. If denials must be audited, the system needs a dedicated **attempt-recording path**. If that path fails, still never allow the denied action—and alert via another healthy channel.

## 8. Append-Only and Immutable Storage

**Append-only** means normal clients and services can only add records, with no edit/delete operations exposed on the interface. **Immutable/WORM (write once, read many)** enforces tamper/deletion prevention at the storage layer per retention policies when properly configured and operated.

Additional controls:

- Application accounts hold **append** privileges only, never arbitrary UPDATE/DELETE on audit records.
- Separate duties among application admins, DBAs, audit store operators, and key administrators.
- Use storage retention locks or immutability mechanisms aligned with the threat model.
- Maintain replicas/backups outside the source system administrators' control.
- Restrict and audit changes to storage configurations, retention, and audit protection policies.
- Restrict deletion of encryption/signing keys so one person cannot render the entire history unreadable or unverifiable.

**Never equate code-level append-only with absolute tamper-proofing.** A DBA or cloud administrator with high privileges can alter underlying storage unless corresponding infrastructure and organizational controls exist.

**WORM does not guarantee incoming events are truthful or complete.** A forged event can be preserved immutably, while an unemitted event never enters the store. Provenance checks, reconciliation, and write-path monitoring remain mandatory.

## 9. Hashes, HMACs, Digital Signatures, and Hash Chains

Cryptographic mechanisms aim to detect modified records or invalid origins. Different primitives offer different guarantees:

| Mechanism | What it protects | What it does not guarantee |
| --- | --- | --- |
| **Record SHA-256 hash** | Detects edits if original digest is stored safely | Anyone able to edit both record and digest can recompute it |
| **HMAC with secret key** | Verifies record was created/authenticated by a key holder | Anyone holding or stealing the key can forge MACs |
| **Digital signature** | Public-key holders verify signature from private key | Does not prove truthfulness of claims or prevent omissions |
| **Hash chain** | Links record order, detecting edits/insertions/deletions mid-chain given a trusted anchor | Does not detect tail truncation or full chain rewrites if anchor/keys are compromised |
| **External checkpoint/anchor** | Anchors digest/sequence in an independent system against rewriting anchored history | Does not prove uncreated events |
| **Immutable storage** | Restricts or blocks post-write edits/deletes per policy | Does not guarantee accuracy or completeness at creation |

### 9.1. Canonicalization Before Hashing/Signing

If one record serializes into multiple JSON shapes (field ordering, Unicode forms, number formatting, time zones), two verifiers may compute different digests for equivalent information. Specify a versioned **canonical representation**:

- Exact list, order, and data types of authenticated fields.
- UTF-8, Unicode normalization, null, integer, decimal, and timestamp encoding.
- Handling of optional fields, defaults, and array ordering.
- Size caps, schema versions, and domain separation across event types.
- Ban non-deterministic data or unstandardized serialization during signing.

**Never treat unnormalized `JSON.stringify` of arbitrary objects as a durable signing format** for long-term or cross-language verification.

### 9.2. Simple Hash Chain Example

For each canonicalized record in an ordered stream:

~~~text
recordHash[i] = SHA-256(canonicalRecord[i])
chainHash[i]  = SHA-256(
  "AUDIT-CHAIN-V1" ||
  streamId ||
  sequenceNumber[i] ||
  chainHash[i-1] ||
  recordHash[i]
)
~~~

**Signed or HMAC checkpoints** can capture `streamId`, sequence number, latest `chainHash`, timestamp, and `keyId`. A trailing digest sitting **inside the same mutable database** cannot stop someone who can rewrite the entire database; store checkpoints across an **independent trust boundary** or in a system unreachable by the same privilege group.

For distributed systems, one global hash chain creates a serialization bottleneck. Use **per-partition/tenant/source chains**, per-stream sequence numbers, and aggregated/reconciled checkpoints. Never assert strict global ordering across microservices from timestamps alone.

### 9.3. TypeScript Chain Verification Illustration

~~~typescript
type AuditChainEntry = {
  streamId: string;
  sequence: number;
  previousHash: string;
  recordHash: string;
  chainHash: string;
};

async function verifyAuditChain(
  entries: AuditChainEntry[],
  trustedCheckpoint: {
    streamId: string;
    fromSequence: number;
    expectedPreviousHash: string;
    toSequence: number;
    expectedFinalHash: string;
  }
) {
  let previousHash = trustedCheckpoint.expectedPreviousHash;
  let expectedSequence = trustedCheckpoint.fromSequence;

  for (const entry of entries) {
    if (entry.streamId !== trustedCheckpoint.streamId) {
      throw new Error("WRONG_AUDIT_STREAM");
    }
    if (entry.sequence !== expectedSequence) {
      throw new Error("MISSING_OR_REORDERED_EVENT");
    }
    if (entry.previousHash !== previousHash) {
      throw new Error("BROKEN_AUDIT_CHAIN");
    }
    if (entry.recordHash !==
        await recomputeCanonicalRecordHash(entry)) {
      throw new Error("CHANGED_AUDIT_RECORD");
    }
    const calculated = await computeChainHash(entry);
    if (!constantTimeDigestMatch(calculated, entry.chainHash)) {
      throw new Error("INVALID_CHAIN_HASH");
    }
    previousHash = entry.chainHash;
    expectedSequence += 1;
  }

  if (expectedSequence - 1 !== trustedCheckpoint.toSequence ||
      !constantTimeDigestMatch(
        previousHash, trustedCheckpoint.expectedFinalHash
      )) {
    throw new Error("CHECKPOINT_MISMATCH");
  }
}
~~~

This is **pseudocode**; in production, `recomputeCanonicalRecordHash` must inspect the **original record contents** using versioned canonicalization rather than trusting digests inside `AuditChainEntry`. Checkpoints must have their signatures/HMACs verified and come from a trusted store beforehand. Chain verification cannot prove completeness if an emitter skipped an action; independent reconciliation is still required.

### 9.4. Key Management

Encryption, HMAC, and signing keys require dedicated lifecycle governance: generation inside KMS/HSM or equivalent secret vaults as required, least-privilege access, rotation, tracking `keyId` and algorithms/versions, compromise response, and retaining verification keys for unexpired records. Never store private keys or shared secrets in code, audit records, or logs.

For digital signatures, retaining historical **verification keys** lets old records validate after rotation. For HMAC, maintain controlled retention/recovery of verification keys; premature key deletion destroys verifiability. Key compromise requires assessing which historical ranges could have been forged and how checkpoints were anchored.

## 10. Detecting Tampering, Loss, or Injection of Events

Three distinct failure modes are often conflated:

1. **Tampering:** stored record contents are altered after persistence.
2. **Omission/loss:** an action happened, yet no record was emitted or it dropped in transit.
3. **Duplication/reordering:** a record was delivered multiple times or arrived out of emission order.

| Mechanism | Tampering | Omission/loss | Duplicate/reorder |
| --- | --- | --- | --- |
| Record signature/HMAC | Detects if keys and original data remain trusted | Does not detect | Insufficient alone |
| Hash chain + independent checkpoint | Detects changes to anchored data | Detects mid-chain gaps; cannot prove uncreated events | Detects reordering within chain |
| Sequence numbers + watermarks | Can assist | Finds gaps among emitted sequences | Detects duplicates/late arrivals |
| Transactional outbox | Limits post-commit loss within same database | Covers instrumented transactions | Publishers can still redeliver |
| Unique `eventId` + idempotent consumer | Does not prove contents | Insufficient alone | Deduplicates |
| Business state reconciliation | Detects state diverging from history | Finds changes lacking audits | Reconciles actual effect counts |

Reconciliation example: compare role mutations in the grant/version table against `ADMIN_ACTION_COMMITTED` events via `operationId`, `resourceVersion`, and `tenant`. Naturally, if one attacker controls both business data and audits, independent checkpoints/backups or external reconciliation sources are needed.

### Preventing Replays at Audit Ingestion

Message brokers typically provide **at-least-once delivery**, so an event may arrive multiple times. For each **(trustedSourceId, eventId)**, ingestion should store once and preserve the processing outcome. If the same `eventId` arrives with a different payload, raise a conflict alert rather than silently overwriting with the newer arrival.

~~~sql
CREATE TABLE audit_ingest_index (
  source_id TEXT NOT NULL,
  event_id TEXT NOT NULL,
  payload_digest TEXT NOT NULL,
  ingested_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (source_id, event_id)
);
~~~

This shows only the **deduplication key**. Persist the actual audit payload in a protected store within an atomic transaction/consistency boundary alongside the index; otherwise you risk recording a dedup marker while failing to save the record.

## 11. Confidentiality: Encryption, Read Authorization, and Tenant Isolation

Audit records contain details about users, privileges, tenant activities, and privileged operations. **Reading logs is itself an action requiring authorization.**

### RBAC, ABAC, and Object-Level Access for Audits

Example:

| Subject | Allowed | Not allowed |
| --- | --- | --- |
| Tenant A Auditor | View filtered audits of Tenant A | View Tenant B, view secrets |
| Audit Team Security Analyst | View audit subset matching job scope | Edit/delete raw records |
| Application Service | Append events per source identity | Query arbitrary audits beyond its needs |
| Audit Pipeline | Ingest, verify, handle retries | Elevate self to tenant admin |
| Platform Security Admin | View/configure under controlled privileged policy | Silently disable all auditing without trace |

Read APIs must evaluate **subject, action=`audit:read`, resource=record or set, context=tenant, sensitivity, purpose**. Exporting audits is a separate action that may require step-up/approval for large volumes or high sensitivity. **Never trust `tenantId` from query strings as authorization proof**; verify the actor holds permissions for that tenant.

### Enforcing Scope at the Data Layer

~~~sql
SELECT event_id, occurred_at, actor_id, action,
       resource_type, resource_ref, decision, result
FROM audit_records
WHERE tenant_id = $1
  AND occurred_at >= $2
  AND occurred_at < $3
ORDER BY occurred_at, event_id
LIMIT $4;
~~~

Take tenant from the verified principal/policy, never straight from the client. When an auditor can read multiple tenants, compute the permitted tenant list from policy and inject it into the query; never drop the tenant predicate when the scope list is empty. If using database row-level security, safely manage tenant context across connection pooling/transactions and test thoroughly.

### Encryption and Data Copies

- Encrypt in transit (TLS/mTLS where appropriate) and at rest (disk/object/database encryption).
- Separate key-read permissions from object read/write permissions when the threat model calls for it.
- Consider per-tenant or per-classification encryption keys for high-isolation environments.
- Encrypt backups, snapshots, export files, and search/log analytics indexes—not just primary tables.
- Never return records containing unauthorized fields; apply field-level redaction or dedicated customer views.

Encryption fails to help if a single compromised account holds both ciphertext-read and decryption privileges. Combine authorization, key management, monitoring, and export-surface limits.

## 12. Protecting Audit Search, Export, and Management APIs

Risks frequently hide in **secondary access paths**:

- Detail views check tenant, yet search endpoints misfilter.
- Bulk exports use a broad service account and ignore the requester's scope.
- Admin consoles allow downloading full raw events, including accidentally logged tokens.
- Delete/retention endpoints lack approval requirements or fail to audit themselves.
- Email-report jobs send audits to recipients whose access expired.
- Object-storage download links live too long and aren't bound to user/tenant.

APIs should define crisp actions:

| Action | Target | Example conditions |
| --- | --- | --- |
| `audit:list` | Set of scoped records | Tenant scope, time window, field filtering |
| `audit:read` | Specific record | Tenant and classification authorization |
| `audit:export` | Record batch/output file | Separate export privilege, volume caps, step-up when needed |
| `audit:verify` | Checkpoints, hash chains, signatures | Permission to run/receive verification results |
| `audit:configure` | Retention, sinks, key policies | Special admin privilege, independent approval |
| `audit:hold` | Legal holds and hold releases | Authorized legal/audit authority |
| `audit:purge` | Retention/policy-based deletion | Strict conditions, never overrides holds |

Calling an endpoint with a guessable audit record ID must never replace **tenant + object-level authorization**. Reading, searching, and exporting audits may themselves need to emit **dedicated evidence-access audit events**, especially when sensitive records are viewed or exported.

## 13. Retention, Legal Hold, Deletion, and Privacy

No single retention period fits every organization. Base retention on legal/contractual obligations, event types, incident detection dwell times, and investigative needs.

**Typical lifecycle:**

1. Assign data classification, processing purpose, and retention category at creation.
2. Keep in hot storage for operational search as needed.
3. Move to controlled cold/immutable storage if policy dictates.
4. At expiration, verify no **legal hold**, active investigation, or approved exception applies.
5. If permitted, purge or redact/anonymize per policy; retain an appropriate process trail.
6. Verify backups, indexes, exports, and external replicas also adhere to policy.

**A legal hold is not a user-toggled checkbox.** Creators, approvers, and releasers of holds require explicit authority; every hold change must be audited. Never let someone under investigation release a hold or shorten retention to wipe history.

### Redaction and Integrity

Editing sensitive fields directly inside a signed/hashed record invalidates its digest. Approaches depend on requirements:

- Keep **protected raw records**, exposing redacted views to lower-privileged groups.
- Replace sensitive payloads with **encrypted references**; enforce separate authorization upon dereferencing.
- When erasure is legally required, emit an **audited redaction/tombstone event** and adjust verification semantics rather than silently editing old records and claiming the chain remains intact.
- With **cryptographic erasure** (destroying data encryption keys), recognize that ciphertext remains and historical events may still need non-identifying metadata for accountability; key deletion can break readability/verifiability if key separation isn't designed carefully.

Retention and privacy must be evaluated against actual governing laws/regulations; this lesson presents technical principles rather than establishing specific legal mandates.

## 14. Fail Closed and Resilience Under Audit Failures

Audit write failures must never become **access grants**. Meanwhile, distinguish:

1. **Authorization decision:** is the user allowed to perform the action?
2. **Audit precondition:** does policy allow proceeding when mandatory evidence cannot be saved?

| Failure | Recommended behavior |
| --- | --- |
| PDP unresponsive | Do not execute sensitive actions; mark INDETERMINATE/UNAVAILABLE |
| Cannot write audit outbox in role-grant transaction | Roll back the role change |
| Publisher lags while event is durable in outbox | May proceed per policy; alert, retry, and reconcile |
| Audit store unresponsive when policy requires direct ack | Do not mark complete until condition is satisfied |
| Ingestion sees same `eventId` with different payload | Quarantine event, raise conflict alert |
| Integrity verification fails | Preserve evidence, alert, investigate; never auto-rewrite chains |
| Checkpoint signature invalid or key unverifiable | Treat records as unverified; investigate keys/configuration |
| Retention job attempts purge under legal hold | Block purge, audit failure, alert |
| Backup/restore loses newer events | Reconcile watermarks/checkpoints; recover from independent source if available |

Privileged admin operations may require **durable audit before commit**. Low-risk reads might ship operational logs asynchronously per policy. Never apply a single fail-closed rule to routine operational metrics that brings down the whole product over a dropped counter; conversely, never weaken mandatory auditing just to keep an endpoint green.

### Recovery and RPO/RTO

Designs must specify:

- **RPO:** maximum tolerable event loss by audit category? For mandatory privileged changes, the target usually prevents committed changes lacking durable audit events.
- **RTO:** how long to restore audit ingestion and queryability to acceptable levels?
- **Backlog:** how many outbox events are pending, oldest event age, and dead-letter status?
- **Checkpoints:** do snapshots/backups align with anchored sequences and digests?
- **Reconciliation:** how to confirm current resource states align with history post-restore?

Never mark **DELIVERED** merely upon queuing; never emit **COMMITTED** when external business effects remain uncertain.

## 15. Practical Example: Role Change with Durable Auditing

Suppose a SaaS platform has **tenant A**; Alice is Tenant Admin permitted to grant Billing Admin but not Tenant Owner. Bob is the recipient. The operation requires step-up auth and independent approval. Audits must persist durably before returning success.

### Sample TypeScript Flow

~~~typescript
type Principal = {
  userId: string;
  tenantId: string;
  sessionId: string;
};

type GrantRoleRequest = {
  targetId: string;
  targetRole: string;
  expectedVersion: number;
  operationId: string;
};

async function grantRoleSafely(
  actor: Principal,
  request: GrantRoleRequest,
  requestId: string
) {
  validateCommand(request);

  // Operations inside the transaction must use consistent
  // database/storage; versions/locks guard permissions and target.
  return database.transaction(async tx => {
    const target = await tx.users.findForUpdate(
      request.targetId, actor.tenantId
    );
    if (!target) throw new Error("RESOURCE_NOT_VISIBLE");
    if (target.version !== request.expectedVersion) {
      throw new Error("RESOURCE_VERSION_CONFLICT");
    }

    const decision = await authz.assertCanGrantRole({
      actor, target, role: request.targetRole, transaction: tx
    });
    await obligations.assertStepUpAndApproval({
      actor, target,
      role: request.targetRole,
      operationId: request.operationId,
      transaction: tx
    });

    const before = auditSafeRoleSummary(target);
    const updated = await tx.users.grantRoleVersionChecked({
      target,
      role: request.targetRole,
      expectedVersion: target.version
    });
    const after = auditSafeRoleSummary(updated);

    const event = makeValidatedAuditEvent({
      eventType: "ADMIN_ACTION_COMMITTED",
      operationId: request.operationId,
      requestId,
      actorId: actor.userId,
      tenantId: actor.tenantId,
      action: "user:grant-role",
      resourceType: "user",
      resourceRef: target.id,
      decision: "PERMIT",
      policyVersion: decision.policyVersion,
      beforeSummary: before,
      afterSummary: after,
      result: "COMMITTED"
    });

    // INSERT enforces UNIQUE(eventId) and binds operation intent.
    // Failure must roll back the role change too.
    await tx.auditOutbox.insertUnique(event);
    return {
      operationId: request.operationId,
      resourceVersion: updated.version
    };
  });
}
~~~

**Limitations of the example:** functions describe contracts, not standalone runnable implementations. You must maintain consistency across dependent policies/grants, bind obligations to exact transactions, control retries sharing `operationId` and payload, and record trusted timestamps. If the audit sink requires direct synchronous confirmation, an outbox alone does not satisfy that constraint. Never use a written record as proof of authorization: **the PEP must check permissions prior to execution**.

### Verified Ingestion Pipeline

~~~typescript
async function ingestAuditEvent(
  sourceIdentity: VerifiedServiceIdentity,
  rawEvent: unknown
) {
  const event = parseAndValidateAuditSchema(rawEvent);
  assertSourceMayEmitEvent(sourceIdentity, event.eventType);
  assertSourceTenantScope(sourceIdentity, event.tenantId);
  assertEventTimeWithinAcceptedPolicy(event);

  // Source identity, event ID, and payload digest are bound
  // within one transaction alongside the stored record.
  return auditDatabase.transaction(async tx => {
    const digest = digestCanonicalAuditEvent(event);
    const prior = await tx.events.findBySourceAndEventId(
      sourceIdentity.id, event.eventId
    );

    if (prior) {
      if (prior.payloadDigest !== digest) {
        throw new Error("DUPLICATE_ID_DIFFERENT_CONTENT");
      }
      return { status: "ALREADY_STORED" };
    }

    await tx.events.append({
      ...event,
      sourceId: sourceIdentity.id,
      payloadDigest: digest
    });
    await tx.integrityQueue.enqueueCheckpointWork(event.eventId);
    return { status: "STORED" };
  });
}
~~~

In production, enforce a unique constraint on **(sourceId, eventId)** so concurrent ingests cannot insert duplicates. When integrity chaining runs asynchronously, a newly stored event is not yet anchored; **STORED** differs from **INTEGRITY_VERIFIED**. Claim the higher guarantee only for records verified against a trusted checkpoint.

## 16. Observing and Detecting Audit Integrity Anomalies

Monitor not only event counts, but the **health of the evidence system itself**:

| Metric/check | Meaning |
| --- | --- |
| Audit outbox backlog and oldest event age | Risk of events not yet reaching sink |
| Rate of events rejected for invalid schema/source | Integration bug or spoofing attempt |
| Duplicate `eventId` with matching/mismatched digest | Distinguishes normal retries from content conflicts |
| Sequence gaps per stream and checkpoint | Signs of lost/missing events within emitted range |
| Signature/HMAC/hash-chain verification failures | Suspected tampering, wrong key, or canonicalization bug |
| Frequency of `audit:export`, `audit:configure`, `audit:purge` | Tracks sensitive operations on the audit store |
| Rate of role changes lacking matching events | Detects instrumentation gaps or lost audits |
| Latency from `occurredAt` to `ingestedAt` | Identifies pipeline outages and late arrivals |
| Legal-hold violation attempts | Detects unauthorized deletion attempts |
| Restore/backup mismatch against trusted checkpoint | Detects history rollbacks or bad backups |

**Alerts need operational response procedures**: who investigates, what thresholds isolate a writer, when to block sensitive actions, and how to preserve evidence. Never delete events with bad digests to make dashboards “green” again. Quarantine suspect records safely and emit an investigative event.

## 17. Case Study Exercise: Auditing Privileged Role Grants

A system has two tenants, **T-A** and **T-B**. Alice is Tenant Admin of T-A; Bob belongs to T-A; Carol is Security Approver of T-A; Dave is Tenant Admin of T-B. Policy allows Alice to propose granting Billing Admin to Bob after step-up and Carol's approval. Auditing uses a transactional outbox, `eventId`-deduplicated ingestion, and immutable-retention storage.

**Prompt:** Explain the safety of each scenario.

1. Alice grants access to Bob. The database updates the role, yet the audit outbox insert fails inside the same transaction.
2. The outbox sends event E100 three times due to network timeouts.
3. Two events share `eventId=E100` but have different `afterSummary` contents.
4. Dave guesses a T-A audit record ID and calls the `audit:read` API.
5. A database administrator alters an old event's content and recomputes hashes within the same table.
6. The system stores a hash chain without independent checkpoints, and the entire tail is truncated.
7. A legacy CLI API changes roles without emitting audit events; existing records all carry valid signatures.
8. An audit record contains a token because a logger accidentally dumped the raw request body.
9. An operator attempts to purge history while a legal hold is active.
10. The policy engine loses connectivity when Alice requests granting Tenant Owner.

### Solution Hints

1. **Transaction rolls back:** the role must not be granted if mandatory audit outbox persistence fails.
2. **Deduplicate by `(sourceId, eventId)`** and digest; store one event while monitoring retries/lag.
3. **Conflict alert, quarantine, or reject**; never silently overwrite the prior record.
4. **DENY** at the audit API due to cross-tenant/insufficient rights; knowing an ID never grants read access.
5. In-table hashes alone are insufficient. Independent checkpoints/keys/trust boundaries are required to detect rewrites.
6. Tail truncation can go undetected without sequences/watermarks or externally anchored digests.
7. **Valid signatures do not prove completeness**; reconcile against role states and test entry-point coverage.
8. Stop the leak at the source, assess secret exposure, revoke/rotate tokens per procedure, and handle records via lawful retention/redaction—never silently edit history and claim integrity.
9. **Block the purge** and audit the attempt; only authorized roles can alter legal holds.
10. **Fail closed** and do not grant the role. Never turn PDP errors into special permissions.

## 18. Audit Record Protection Test Matrix

| Test | Expected result |
| --- | --- |
| App service attempts UPDATE/DELETE on stored records | Denied by storage privileges |
| Privileged DBA alters an anchored record | Verification against independent checkpoint detects mismatch |
| Flip one byte in signed/HMAC record | Verification fails |
| Reorder or omit a record mid-hash-chain | Sequence/hash-chain check detects |
| Truncate tail before final checkpoint | Trusted checkpoint/watermark detects omission |
| Two concurrent ingests with same `eventId` | Only one record saved; identical payload is idempotent |
| Same `eventId` with different payload | Quarantined/alerted, never silently overwritten |
| Publisher crashes before acknowledgment | Redelivery produces no duplicate records |
| Outbox insert fails during role grant | Mutation rolls back |
| Ingestion temporarily disconnected | Outbox buffers event, retries, and raises backlog alert |
| Bulk/migration route bypasses audit | Reconciliation/integration tests detect gap |
| Tenant B user lists/searches/exports Tenant A audits | Denied without leaking metadata |
| Audit viewer permitted select fields | Unauthorized fields redacted and queries scoped |
| Logging API receives string with newline forging events | No log injection occurs |
| API key, OTP, or token appears in request | Absent from sanitized audit record |
| Unauthorized user invokes `audit:purge`/`audit:configure` | DENY and appropriate attempt recorded |
| Purge attempted while legal hold active | Record preserved |
| Signing/HMAC key rotation | Historical records still verify with valid metadata/keys |
| Restoring an older backup | Divergence from checkpoint/watermark detected, reconciled |
| Large skew between emitter and ingest clocks | Flagged as late/clock skew without breaking logical ordering |
| Compromised service sends validly signed fake events | Caught via provenance controls and business reconciliation; never assume signatures prove truth |

### Integration Test Example

~~~typescript
it("rolls back a privileged mutation if audit outbox insert fails", async () => {
  const grant = await fixture.approvedBillingAdminGrant({
    tenantId: "tenant-a",
    actorId: "alice",
    targetId: "bob"
  });
  await fixture.failNextAuditOutboxInsert();

  await expect(
    api.commitGrantAs("alice", grant.operationId)
  ).rejects.toBeDefined();

  const bob = await fixture.loadUser("bob");
  expect(bob.roles).not.toContain("BillingAdmin");
});

it("detects a changed event against an independent checkpoint", async () => {
  const stream = await fixture.appendSeveralAuditRecords();
  const checkpoint = await trustedCheckpointStore.get(stream.id);
  await fixture.simulateUnauthorizedRecordMutation(stream.id, 2);

  await expect(
    integrityVerifier.verify(stream.id, checkpoint)
  ).rejects.toThrow();
});

it("does not expose tenant A audit records to tenant B", async () => {
  const event = await fixture.auditRecord({ tenantId: "tenant-a" });
  const response = await api.readAuditAs("dave-from-tenant-b", event.id);

  expect([403, 404]).toContain(response.status);
  expect(JSON.stringify(response.body)).not.toContain(event.actorId);
});
~~~

These tests are illustrative code; helpers must be implemented using storage/transactions with production semantics. The last test must also verify zero metadata leaks through list, search, export, and API error paths—not just detail endpoints. Integrity tests must ensure the checkpoint is captured from a **trusted source prior to tampering**.

## 19. Design and Operations Checklist

- [ ] Classify audit records by risk tier, purpose, retention, and durability requirements.
- [ ] Record actor/effective subject, action, resource, tenant, policy, decision, and outcome from server-verified sources.
- [ ] Enforce explicit schemas/versions, field allowlists, log-injection protection, and zero secrets/raw bodies.
- [ ] For privileged actions requiring mandatory auditing, write mutations and audit outboxes in the same transaction or equivalent guarantee.
- [ ] Ingestion authenticates source identity, validates schemas, enforces `eventId` and digests, and protects against duplicates/replays.
- [ ] Audit storage separates append/read/admin permissions with immutable retention where required.
- [ ] Provide integrity verification (HMAC/signatures/hash chains) with proper key management and trusted checkpoints.
- [ ] Never confuse cryptographic integrity with truthfulness or completeness; maintain reconciliation.
- [ ] Audit read/list/search/export APIs enforce dedicated authorization by tenant, sensitivity, and scope.
- [ ] Encrypt data in transit, at rest, in backups, in exports, and protect keys per threat model.
- [ ] Define audited retention, legal holds, redaction/purge workflows, and clear privacy policies.
- [ ] Monitor backlogs, sequence gaps, integrity failures, duplicate events, missing events, and abnormal audit access.
- [ ] Establish recovery plans, checkpoint/backup reconciliation, and handling for `UNKNOWN_OUTCOME`.
- [ ] Test authorized paths, DENYs, cross-tenant isolation, races/retries, storage failures, tampering, restores, and legal holds.

**Takeaway:** An audit record has value when it is **generated from trustworthy events, durably stored, protected against unauthorized alteration or deletion, read only by authorized principals, and verifiable/reconcilable**. Neither signatures nor WORM alone prove all events were captured; encryption never replaces tenant isolation. Audit protection is an end-to-end chain of controls spanning server-side authorization, storage, verification, access control, retention, and investigation.
