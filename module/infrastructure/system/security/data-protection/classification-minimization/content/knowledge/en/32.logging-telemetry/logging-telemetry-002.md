# Audit trail

## 1. Opening scenario: “Who downloaded this grade transcript?”

A learning platform uses Spring Boot, PostgreSQL, object storage, and analytics services. A partner reports receiving a grade transcript containing personal information they were not authorized to view. The security team needs to know:

- Who created the export, using which identity or service account?
- On which asset/tenant/course, and what categories of data were accessed?
- What were the permissions and classification labels at that exact time?
- Was the action blocked by policy, allowed, or executed under an exception?
- Which recipient received the file, and through which channel?
- Were classification or sharing rules changed prior to the export?
- Did the system actually deliver the data or merely receive a request?
- Where do copies, logs, tickets, and recipients currently reside?

Suppose application logs contain only:

```text
2026-11-30 08:30:12 INFO Download requested
2026-11-30 08:30:13 INFO 200 OK
```

These two lines cannot account for identity, resource, permissions, decisions, purpose, or scope. Conversely, if operations log the raw request, authentication tokens, and the entire CSV, they have created another copy of sensitive data—potentially retained longer than the source and readable by far more people.

An **audit trail** is a structured sequence of records covering events and decisions requiring accountability, designed with traceability, integrity protection, access control, retention, and verifiability. The goal is not “record everything,” but to **record enough to reconstruct security- and business-significant actions without duplicating unnecessary data**.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the **Audit trail** lesson belongs to the **Logging and telemetry** chapter. The module aims at classifying and minimizing data from inventory, sensitivity labeling, and defining purpose/sharing scope through masking, collection limits, retention, deletion, and protecting logs/copies/test data across the entire lifecycle. The audit trail is the evidence layer supporting those controls, yet the audit itself must also comply with data protection.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish **audit trails**, application/diagnostic logs, access logs, security events, metrics, and distributed tracing.
2. Design audit events that answer **who – what action – which asset – when – under what context/purpose – what decision/outcome**.
3. Apply **data minimization, classification, and masking/redaction** to audit payloads, metadata, IDs, and logs produced by the pipeline itself.
4. Evaluate **actor identity, delegation, workload identity, authenticated subjects, on-behalf-of, tenants, resources, and transaction boundaries**.
5. Design an audit path that is **reliable, integrity-checked, tamper-resistant, and detects gaps**, without overstating the capabilities of hash chains or write-once storage.
6. Explain at-least-once delivery, transactional outboxes, idempotency, event ordering, clock skew, replay, and failure modes.
7. Manage **retention, legal holds, data deletion, evidence viewing permissions, and separation of duties**.
8. Build audit events for data classification, masking, exports, public sharing, retention/deletion, and privileged operations.
9. Write examples in **JSON/YAML, SQL/PostgreSQL, Java/Spring Boot, and Mermaid** with explicit technical limitations.
10. Build a test matrix, evaluate false-success/false-negative cases, handle missing or tampered audits, and apply an operational checklist.

## 2. What is an audit trail and how does it differ from ordinary logs?

### 2.1. Signals to distinguish

| Signal | Primary purpose | Example | What not to infer |
| --- | --- | --- | --- |
| **Audit event/trail** | Account for actions, permissions, changes, and outcomes | `DATA_EXPORT_APPROVED` by workload S | One record covers the entire system |
| **Application log** | Diagnose bugs and program behavior | `connection pool exhausted` | Contains sufficient policy and actor evidence |
| **Security event** | Identify/investigate security threats | `ACCESS_DENIED`, `POLICY_TAMPER_ATTEMPT` | Every alert is a confirmed incident |
| **HTTP/access log** | Request/response metadata | Method, path template, status | 200 means the recipient read the content |
| **Metrics** | Quantify trends/SLOs | Count of denied export requests | Retains who/which subject for each case |
| **Trace/span** | Chain distributed processing steps | Span API -> policy -> storage | Span sampling covers every audit-critical event |
| **Business ledger** | Record business/financial-meaningful events | Certificate record issued | Replaces full access-permission auditing |

An audit event may be sent to a SIEM and also used to generate metrics, yet auditing should never be replaced by a 1%-sampled distributed trace or unstructured exception logs.

### 2.2. An audit trail is a chain of evidence, not just a “text list”

An audit trail is valuable when relationships exist:

```text
AUTHENTICATION_SUCCEEDED
  -> ACCESS_POLICY_EVALUATED
  -> CLASSIFICATION_CHANGE_REQUESTED
  -> CLASSIFICATION_CHANGE_APPROVED
  -> DATA_EXPORT_REQUESTED
  -> DATA_EXPORT_ALLOWED
  -> FILE_EXPORT_CREATED
  -> SHARE_LINK_ISSUED
  -> DELIVERY_OR_ACCESS_OBSERVED
```

Not every step occurs in every workflow. Clearly distinguish **request**, **decision**, **execution**, and **observed outcome**. If only `DATA_EXPORT_REQUESTED` exists, do not conclude the file was created/delivered. If only `HTTP_200` exists, you do not know who received the actual content or where permissions were checked.

### 2.3. Range of questions an audit should answer

A mature system may need to answer:

- Who changed the label `CONFIDENTIAL` to `PUBLIC_APPROVED`?
- Under which policy was the label-change permission granted?
- Who approved the learner export exception?
- Which asset groups did a service account read?
- Did anyone access records outside their assigned tenant/learners?
- Which retention rule triggered data deletion?
- Did a deletion handler complete, and where did the verifier check?
- Did a new public ACL appear on object storage?
- Did an audit viewer open an investigation record outside their role?
- Are there gaps, late events, or changes in audit policy/schema?

### 2.4. “Sufficient” does not mean “recording raw payloads”

For example, exporting a grade transcript needs:

```json
{
  "eventType": "DATA_EXPORT_DECISION",
  "actorRef": "WORKLOAD-REPORTER-TEST",
  "tenantRef": "TENANT-TEST-07",
  "assetRef": "COURSE-GRADES-C07-Q4",
  "dataCategory": "ASSESSMENT_RESULT",
  "classification": "CONFIDENTIAL",
  "purposeRef": "APPROVED_AGGREGATE_REPORTING",
  "decision": "DENY",
  "reasonCode": "RAW_PERSONAL_DATA_OUTSIDE_PURPOSE",
  "policyRef": "EXPORT-POLICY-v3"
}
```

There is no need to record emails, full grades, access tokens, file bytes, or SQL bind values. References can still link to individuals, so metadata also requires access control and retention.

## 3. Core principles: accountability alongside minimization

### 3.1. Principles

1. **Purpose-bound:** Record to meet specific security, compliance, incident, and accountability needs.
2. **Event-driven:** Record meaningful actions/decisions, do not “dump every request”.
3. **Trusted context:** Source actor, tenant, resource classification, and authority from trusted origins.
4. **Minimum necessary:** Only fields and granularity needed for investigation.
5. **Tamper-evident:** Able to detect unauthorized modification/omission within protected scope.
6. **Durable and observable:** Signals when events are lost, queues backlog, or sinks become unavailable.
7. **Least privilege:** Producers cannot delete history; viewers see only authorized cases.
8. **Lifecycle-aware:** Retention, holds, disposition/deletion, and backups apply to audits.
9. **Versioned:** Event schemas and decision policies are versioned so history remains interpretable.
10. **Evidence-honest:** State only what records actually support; disclose gaps/limitations.

### 3.2. Audits can be personal data

Even without storing emails, a trail containing `subjectRef`, IP, account, timestamp, course ID, and access behavior can still identify a person. An “opaque ID” does not automatically anonymize data. You must:

- Classify the audit dataset.
- Define processing purposes.
- Restrict viewers and query types.
- Justify retention and deletion/hold rules.
- Protect exports/screenshots/incident tickets.
- Prohibit secondary analytics from using audits outside approved purposes.

### 3.3. Do not confuse “must audit” with “may keep forever”

Some audit events may need retention for legal, investigative, or security obligations. However, duration and granularity must be grounded in applicable duties and risks—never cite “security” to collect and store all PII forever. Separate **minimal event metadata** from **raw evidence** retained only with an active case and authority.

### 3.4. Record audits before data crosses a trust boundary

For sensitive operations:

```mermaid
flowchart TD
    REQ["Authorized request"]
    AUTH["Authenticated actor + trusted context"]
    POL["Policy decision for asset/purpose"]
    A1["Durable decision audit"]
    ACT["Apply privileged action"]
    A2["Durable outcome audit"]
    VERIFY["Verify applied state"]
    A3["Verification/evidence event"]
    REQ --> AUTH --> POL --> A1 --> ACT --> A2 --> VERIFY --> A3
```

This is a conceptual diagram. If an event is recorded before the action, `ATTEMPTED/APPROVED` does not yet prove the action succeeded. If recorded only after the action, an audit sink failure leaves no evidence; select a **risk-appropriate reliability strategy** (transactional outbox, synchronous guard, durable queue, fail closed/fail restricted).

### 3.5. Evaluating trade-offs

- Too little auditing: missing traceability, blind to actors/data access.
- Too much auditing: leakage, cost, cardinality, retention complexity.
- Synchronous auditing on every operation: can degrade availability.
- Asynchronous auditing without durability: can lose events.
- Hashing every event without protecting keys/checkpoints: creates an illusion of integrity.

Design must balance accountability, privacy, durability, performance, and business risk.

## 4. Audit event model: who – did what – to what – when – why – outcome

### 4.1. Core fields

| Field | Meaning | Trusted source |
| --- | --- | --- |
| `eventId` | Unique ID for dedup/lookup | Audit producer/server |
| `eventType` | Versioned action type | Event taxonomy registry |
| `schemaVersion` | Format for decoding history | Schema registry |
| `occurredAt` | Occurrence time per source clock | Governed clock |
| `observedAt` | Time collector/sink received it | Collector/sink |
| `actorRef` | Executing person/workload | Verified auth context |
| `actorType` | Human/service/automation/delegated | Identity provider/workload identity |
| `onBehalfOfRef` | Represented principal if any | Trusted delegation context |
| `tenantRef` | Tenant boundary | Authorized server context |
| `resourceRef` | Target object | Trusted data catalog/DB |
| `resourceType` | File, record, report, policy, classification... | Resource schema |
| `dataCategory` | PII/grades/secrets... | Trusted classification/catalog |
| `classification` | Sensitivity level at action time | Versioned label source |
| `action` | READ/EXPORT/SHARE/DELETE/CHANGE_LABEL... | Server action registry |
| `purposeRef` | Approved purpose | Trusted policy/workflow |
| `decision` | ALLOW/DENY/REVIEW/HOLD | Authorization/policy engine |
| `outcome` | SUCCEEDED/FAILED/PARTIAL/UNKNOWN | Executor/verifier |
| `policyRef` | Deciding rule/policy version | Policy engine |
| `reasonCode` | Reason without raw data | Normalized code |
| `requestRef` | Correlate API request | Server-generated context |
| `traceRef` | Link distributed trace when safe | Verified tracing context |
| `evidenceRef` | Link separate evidence if needed | Protected evidence store |

Not every event needs every field. A `LOGIN_FAILED` may lack `resourceRef`; a `CLASSIFICATION_CHANGED` needs old/new labels and an approved version. Events should follow **use-case-specific schemas** rather than a 100-field DTO prone to over-logging.

### 4.2. General JSON template

```json
{
  "eventId": "AUD-TEST-000017",
  "schemaVersion": "1.0",
  "eventType": "DATA_ACCESS_DECISION",
  "occurredAt": "2026-11-30T08:15:00Z",
  "observedAt": "2026-11-30T08:15:01Z",
  "actor": {
    "actorRef": "USER-OPAQUE-017",
    "actorType": "HUMAN",
    "authenticationStrength": "VERIFIED_SESSION"
  },
  "scope": {
    "tenantRef": "TENANT-TEST-07",
    "resourceRef": "ASSESSMENT-OPAQUE-021",
    "resourceType": "ASSESSMENT_RESULT",
    "dataCategory": "ACADEMIC_RECORD",
    "classification": "CONFIDENTIAL"
  },
  "action": "READ",
  "purposeRef": "AUTHORIZED_GRADING",
  "policyRef": "LEARNER-DATA-ACCESS-v4",
  "decision": "DENY",
  "outcome": "NOT_EXECUTED",
  "reasonCode": "RESOURCE_OUTSIDE_ACTOR_SCOPE",
  "requestRef": "REQ-TEST-021"
}
```

This is an **illustrative schema**, not built into cloud services or Spring Boot. All references are synthetic; data producers must verify identity/scope from trusted sources instead of accepting client-sent JSON.

### 4.3. Four timestamps to distinguish

| Timestamp name | Question |
| --- | --- |
| `requestedAt` | When did the actor make the request? |
| `decisionAt` | When did policy allow/deny? |
| `executedAt` | When was the action executed or committed? |
| `observedAt` | When did the audit sink see the event? |

Do not use `observedAt` as definitive proof of processing order when collectors have queues, retries, and clock skew. Separate event time, ingestion time, and logical ordering/sequence.

### 4.4. Decision is not outcome

Examples:

```text
decision = ALLOW
outcome = FAILED
reasonCode = STORAGE_UNAVAILABLE
```

Or:

```text
decision = DENY
outcome = NOT_EXECUTED
reasonCode = CLASSIFICATION_RESTRICTED
```

Never record `ACCESS_GRANTED` merely because policy returned ALLOW if the operation did not execute; and do not conclude data leaked from a blocked request.

### 4.5. Actors are not always end users

A batch system may run under `SERVICE_ACCOUNT_REPORTER` for users; a support admin may assist a learner; a delegated OAuth workflow has distinct `initiating actor`, `workload identity`, and `on-behalf-of subject`. Recording only `system` or `admin` renders many investigations useless.

Audits should record:

- Actual authenticated principal.
- Issuing workload/service.
- Initiating requesting actor (if applicable).
- Verified delegation/impersonation evidence.
- Minimal auth assurance/role details.

Never trust an `X-User-Id` header from the Internet as the acting identity.

### 4.6. Resource identity and version

A document has multiple versions. If policy changed from private to public at v3, auditing `resourceRef` is insufficient without:

- `resourceVersion` or content digest (when appropriate).
- Tenant/project.
- Label and policy version at that moment.
- Specific target (file, folder, group, object version).

Do not store filenames containing learner names if an opaque `assetRef` suffices for authorized lookup.

## 5. Event taxonomy by data protection purpose

### 5.1. An illustrative taxonomy

| Group | Event type | Key items to record |
| --- | --- | --- |
| Identity | `AUTHENTICATION_SUCCEEDED/FAILED` | Actor, mechanism, outcome; avoid credentials |
| Authorization | `DATA_ACCESS_ALLOWED/DENIED` | Resource/action/policy/context |
| Classification | `CLASSIFICATION_ASSIGNED/CHANGED` | Old/new label, approver, asset version |
| Minimization | `DATA_EXPORT_POLICY_EVALUATED` | Purpose, category, allowed field set ref |
| Masking | `MASKING_POLICY_APPLIED/BYPASSED` | View/policy, actor authority; no raw values |
| External sharing | `SHARE_REQUESTED/APPROVED/REVOKED` | Actual audience scope, channel, expiry |
| Public publishing | `PUBLICATION_REQUESTED/ENABLED` | Asset/version, classification, approval |
| Retention | `RETENTION_POLICY_CHANGED` | Affected category, old/new policy version |
| Deletion | `DELETION_REQUESTED/AUTHORIZED/EXECUTED/VERIFIED` | Case/target/verification scope |
| Backup/restore | `RESTORE_STARTED/VERIFIED` | Snapshot/epoch, policy reconciliation |
| Incident/evidence | `EVIDENCE_CREATED/VIEWED/EXPORTED` | Case scope, actor, purpose |
| Privileged actions | `ROLE_GRANTED/REVOKED`, `AUDIT_SETTING_CHANGED` | Delegation, policy, outcome |
| Audit integrity | `AUDIT_GAP_DETECTED`, `SIGNATURE_INVALID` | Segment/checkpoint ref, incident |

Avoid logging every HTTP GET unnecessarily; choose access points for **sensitive resources, privileged actions, policy/permission changes, exports, downloads, deletions, and audit access** based on risk.

### 5.2. Risk-tiered coverage

| Risk tier | Example | Recommended properties |
| --- | --- | --- |
| High | RESTRICTED exports, DLP overrides, admin access, deletion, audit changes | Mandatory durable audit, strict failure policy, periodic review |
| Medium | CONFIDENTIAL reads, named partner shares | Sufficient events to identify actor/action/scope, appropriate retention |
| Lower | Public catalog view counts, routine health checks | Aggregate metrics/access logs, limit per-user capture |

No single sampling rate suits every organization. Audit-critical events must not be randomly dropped by trace telemetry sampling configurations.

### 5.3. Data access audits can generate high volume

If an API reads 10,000 records row-by-row, writing 10,000 events with user IDs may exceed purpose. Consider:

- Emitting one `BULK_READ` event with data category, scope, authorized query/report ref, range/count, and policy.
- Recording per-record access separately for ultra-sensitive data if required by the threat model and supported by the platform.
- Never logging raw row contents.
- Maintaining an authorized way to trace the exact asset under investigation without storing all values.

Design granularity by purpose and threat; **never let “batch auditing” hide out-of-scope access**.

### 5.4. Denial audits matter too

A burst of `DENY` events may indicate probing, BOLA/IDOR, credential misuse, or a policy bug. Yet rising denials can also stem from a UI bug. Separate:

`DENY_EXPECTED`, `DENY_INVALID_SCOPE`, `DENY_CLASSIFICATION`, `DENY_RATE_LIMIT`, `DENY_ERROR_UNKNOWN`

and alert with context rather than treating every denial as a confirmed attack.

### 5.5. Label and permission change audits require old/new state

```json
{
  "eventType": "CLASSIFICATION_CHANGE_APPLIED",
  "assetRef": "COURSE-GRADES-OPAQUE",
  "oldClassification": "CONFIDENTIAL",
  "newClassification": "INTERNAL",
  "decisionRef": "LABEL-REVIEW-TEST-009",
  "actorRef": "PUBLISHER-TEST",
  "approverRef": "DATA-OWNER-TEST",
  "assetVersionRef": "v3",
  "outcome": "SUCCEEDED"
}
```

This event only reflects the label change; it does not prove downgrading from CONFIDENTIAL to INTERNAL is valid if the approver, purpose, or policy is illegitimate.

## 6. Trusted context: identity, tenant, purpose, and actor delegation

### 6.1. Data trust boundaries

```mermaid
flowchart LR
    USER["Browser / API client"]
    EDGE["Authenticated API gateway"]
    APP["Spring Boot service"]
    IDP["Identity and workload authority"]
    CAT["Trusted classification/data catalog"]
    POL["Authorization/purpose policy"]
    AUD["Audit event producer"]
    SINK[("Protected audit sink")]
    USER -->|"Untrusted request fields"| EDGE --> APP
    IDP --> APP
    CAT --> POL
    APP --> POL
    POL --> AUD --> SINK
```

Not every gateway produces trusted headers; enforce trust-boundary protections (mTLS/network identity, header stripping, signed assertions, or equivalent mechanisms). Never accept `X-Actor`/`X-Tenant` from clients and feed them straight into audits as verified identities.

### 6.2. `actorRef` and `subjectRef` are two different things

For instance, instructor X views learner Y's submission:

- `actorRef = INSTRUCTOR-X`.
- `subjectRef = LEARNER-Y` or a `resourceRef` representing Y's record.
- `action = READ_ASSESSMENT`.
- `purpose = GRADING_C07`.

Recording Y as the actor would mislead investigations into concluding the learner accessed their own data. When a user deletes their own data, actor and subject may coincide, which is a specific case rather than the default.

### 6.3. Delegated actions

A support agent acting “on behalf of a learner” needs:

- Verified support agent identity.
- Affected learner.
- Case/authorization ref.
- Delegated permission and expiry.
- Reason/purpose.
- Execution outcome.

Never log only `actor=user` and hide the support agent's involvement.

### 6.4. Service accounts and workload identity

`actorType=SERVICE` is insufficient to identify which job ran. Record the trusted workload ref, deployment/service identity, and initiating job/campaign/purpose ref if applicable; avoid credentials or private tokens. For a report-generating cron job, audits should distinguish **job requested**, **policy evaluated**, **report generated**, and **recipients sent**.

### 6.5. Tenant/purpose in audits must not come from self-declared bodies

A client sends `tenantId=A` while their authenticated session holds tenant B. If the service queries tenant A yet audits tenant B, evidence is corrupted. Authorize the actual resource scope, and audit using **server-normalized verified tenant/resource values**.

### 6.6. Authentication context also has limits

A valid JWT does not guarantee a user may access every record in a tenant. Audits should record policy decisions evaluated on **actor + action + resource + context**, rather than equating `AUTHENTICATED` with `AUTHORIZED`. For admin overrides, log authority/case, time-bounded scope, and review.

## 7. Keeping PII, secrets, and raw payloads out of audits

### 7.1. Fields that must generally never be logged raw

| Value | Why sensitive | Replacement |
| --- | --- | --- |
| Password, OTP, recovery code | Account takeover | Do not log; event type/reason code |
| Session cookie, bearer/access/refresh token | Replayable access | Non-login token ref, if truly needed |
| API key, client secret, private key | System access | Credential type/rotation ref |
| Email/phone/full name | Direct PII | Controlled opaque subjectRef |
| ID numbers/document images | Sensitive identification data | Category + assetRef |
| Learner grades, notes | Sensitive/business data | Resource category, action, outcome |
| Raw SQL bind values | May hold PII and secrets | Query template ref/operation code |
| Full HTTP URL query | Signed URLs and identifiers may leak | Route template, strip secret queries |
| Request headers/body | Tokens, PII, internal data | Allowlisted safe metadata |
| Stack traces with payloads | Error messages may print data | Error code + protected diagnostic ref |
| IP/device fingerprint | Can identify or link | Keep only when purpose demands, with retention/masking |
| Search query text | Users may enter PII | Query category/ref or local analysis |

### 7.2. Allowlists beat post-write redaction

Wrong:

```java
// Anti-pattern: DTO may contain OTP, grades, email, token.
log.info("Audit {}", requestDto);
```

Better: build an event schema accepting only safe fields rather than serializing full entities or HTTP requests. Pipeline redaction is **defense in depth**, not a substitute for excluding data at the producer.

### 7.3. Redaction/masking does not guarantee anonymization

`l***@example.test`, masked phone numbers, or `HMAC(userId)` can still link to actors/tenants/times. Audit trails still carry sensitive metadata; classify accurately and restrict access. Never mark an audit `PUBLIC` simply because emails were masked.

### 7.4. Store incident details in a separate evidence vault

When investigations need raw files/screenshots, keep payloads out of broad-access audit trails. Structure it as:

```text
audit event:
  caseRef = SEC-TEST-017
  evidenceRef = RESTRICTED-EVID-017
  action = EVIDENCE_CAPTURED
  outcome = COMPLETED

protected evidence store:
  access = case-authorized reviewers only
  retention = approved case/preservation policy
  raw payload = only if necessary and authorized
```

Reading and exporting evidence should also emit dedicated audit events, designed so they do not trigger infinite recursion.

### 7.5. Do not use audits as a secondary analytics warehouse

A team studying learning behavior may be tempted to query all access events. If the approved purpose is strictly security/accountability, reusing audits for marketing/cohort profiling requires separate purpose, minimization, and governance reviews. Never treat “already collected” as a valid processing basis.

### 7.6. Protecting content exported to a SIEM

A SIEM may have broader read access than a database. When shipping events:

- Strip raw PII/secrets at the source.
- Use secure transport and authentication for collectors.
- Enforce tenant boundaries, indexes, and dashboards.
- Apply retention/copies by data class.
- Restrict SIEM exports to CSV/email.
- Monitor privileged search and evidence access.

Do not fix token logging by merely hiding a dashboard column; raw events remain in storage/search.

## 8. Integrity and tamper evidence

### 8.1. Integrity and non-repudiation are not the same

Terms to distinguish:

| Property | Goal | Example |
| --- | --- | --- |
| **Integrity** | Detect unauthorized data changes | Event hash/signature no longer matches |
| **Tamper evidence** | Leaves signs of invalid edit/delete/insert | Broken chain/checkpoint |
| **Durability** | Records survive within designed failure model | Persisted queue/sink replication |
| **Completeness** | Required events were captured | Sequence/gap monitoring + reconciliation |
| **Authenticity** | Trusted producer/origin | Signed authenticated pipeline |
| **Confidentiality** | Only authorized users read events | Encryption + access controls |
| **Availability** | Queryable when needed for investigation | SLOs, backups, and recovery |
| **Non-repudiation** | Hard to deny an action in a specific trust model | Trusted identity and signatures/evidence |

Never claim “SHA-256 guarantees non-repudiation”. An unkeyed hash without a trusted source does not prove who created an event, nor reveal events omitted before writing.

### 8.2. What does an append-only audit mean?

**Append-only** at the application/API layer usually means producers can only insert records, not update or delete them. However, if DB admins or storage owners can still alter everything, add controls:

- Separate roles for producers, readers, administrators, and compliance reviewers.
- Block SQL `UPDATE/DELETE` for the producer role.
- Database/storage permissions and immutable/retention mechanisms where supported.
- Integrity chains/checkpoints or independent replicas.
- Alerts on retention/configuration changes.
- Credential and backup protection.

A table prohibiting edits only in application code does not stop a privileged DB operator or compromised service owner.

### 8.3. Illustrative hash chain

For a canonicalized event sequence:

\[
h_i = H(h_{i-1} \parallel \operatorname{Canonical}(e_i) \parallel s_i),
\]

where \(H\) is a cryptographic hash, \(e_i\) is the event, \(s_i\) is a defined sequence or metadata, and \(\parallel\) is byte concatenation under a specified encoding. If a record in the chain is altered while a trusted checkpoint remains intact, a verifier can detect the hash mismatch.

**Critical limitations:**

- Anyone permitted to modify all events and recompute the chain can forge a new chain absent an independent trusted checkpoint.
- Does not detect events **never emitted** at the producer without coverage/gap controls.
- Does not prove real wall-clock time if clocks/sources are forged.
- Does not prove actor identity if event fields were client-supplied.
- Does not replace encryption, access control, retention, or protected key management.

### 8.4. Chain and checkpoint example

```text
e1 -> h1
e2 -> h2 = H(h1 || canonical(e2) || seq2)
e3 -> h3 = H(h2 || canonical(e3) || seq3)

signed_checkpoint:
  streamRef = audit-stream-A
  lastSequence = 3
  lastDigest = h3
  protectedSignerRef = audit-integrity-key-v2
  checkpointTime = trusted_observed_time
```

To prevent rewriting entire histories, store/publish the latest checkpoint across a separate trust boundary under dedicated protection (or an equivalent anchoring mechanism). Never store signing keys in the same DB/app config an attacker could alter alongside the audit.

### 8.5. Canonicalization is a prerequisite, not decoration

Two JSON objects with identical logic but different key order, timezones, or number formatting produce different bytes. When using hashes/signatures:

- Define canonical serialization and encoding.
- Define field ordering and null representation.
- Exclude mutable ingest-time fields if outside the signed payload.
- Bind `eventId`, `streamRef`, `schemaVersion`, and `sequence`.
- Define duplicate/retry and late-event handling.

Never sign an arbitrary JSON string and expect every parser to produce the same digest.

### 8.6. Signatures/HMACs and key management

- HMAC proves an event/checkpoint came from a principal holding the shared secret in the threat model, though any party with that secret can generate MACs.
- Digital signatures with a protected private signing key separate verifiers from signers.
- Rotation must preserve verification of older records via safely stored key versions.
- Upon key compromise, conduct an incident assessment, rotate keys, review checkpoints, and bound the trusted historical window.
- Key destruction after retention can hinder verifying still-retained history; govern lifecycles with authority.

Never place signing keys/HMAC secrets in logs, exceptions, event payloads, or test artifacts.

### 8.7. Merkle trees and immutable storage

At high volume, systems may use batch digests, Merkle trees, periodic signed roots/checkpoints, or storage with immutability. These are advanced designs; no single configuration fits every threat model. Every mechanism must define scope and how **insertions, edits, deletions, and missing events** are verified.

### 8.8. Chain gaps and producer outages

Suppose sequences `1001, 1002, 1004` appear. Event `1003` could be missing, or the sequence was allocated before a producer transaction rolled back. Define **clear sequence semantics** and reconcile against the source of truth/outbox. Neither declare an incident from one unexplained gap nor ignore gaps lacking evidence.

### 8.9. Audit integrity is a recurring check

Do not verify only at ingest. Verify:

1. Signature/chain validity upon receipt.
2. Periodic batch/checkpoint checks.
3. Prior to exporting evidence for investigations.
4. During backup restores.
5. After migrations/storage policy changes.

Results must record scope/chunk/time and limitations without spawning infinite self-verification event loops.

## 9. Completeness: knowing what was lost or unrecorded

### 9.1. Missing events are a distinct risk from altered events

An application might log audits only on the happy path, skipping all exceptions or HTTP timeouts. The hash chain of received events remains valid, yet **missing operations go completely unnoticed**. Identify which actions **must emit audits** and test all branches.

### 9.2. Event coverage contract

```yaml
audit_coverage_contract:
  contract_ref: learner-data-audit-v3
  critical_actions:
    - READ_RESTRICTED_DOCUMENT
    - EXPORT_ASSESSMENT_RESULTS
    - CHANGE_DATA_CLASSIFICATION
    - GRANT_EXTERNAL_SHARE
    - DISABLE_DLP_POLICY
    - APPLY_RETENTION_EXCEPTION
    - EXECUTE_DATA_DELETION
    - EXPORT_AUDIT_EVIDENCE
  required_stages:
    - REQUEST_OR_ATTEMPT
    - POLICY_DECISION
    - EXECUTION_OUTCOME
  exceptions:
    - action: FAILED_AUTHENTICATION
      stages: [AUTHN_OUTCOME]
  missing_event_behavior: ALERT_AND_RECONCILE
  payload_capture: ALLOWLIST_ONLY
```

This is a hypothetical taxonomy; denied actions lack an execute step, while some operations span multiple stages. Govern coverage contracts by risk rather than demanding meaningless events.

### 9.3. Comparing expected vs. observed

Reconciliation signals include:

- Successful exports in the business ledger vs. audited `EXPORT_CREATED`.
- Privileged IAM changes vs. the `ROLE_CHANGED` audit stream.
- Object ACL change feeds vs. `SHARE_APPLIED` records.
- Deletion ledger outcomes vs. `DELETION_VERIFIED`.
- Transactional outbox pending events vs. published audit sink events.
- DLP enforcement counters vs. audit decisions.

**Do not equate two flawed sources**: if both business code and the audit producer share a bug, comparing them misses it. For high-risk events, consider independent sources (provider control-plane logs, protected DB change capture) within privacy and capacity bounds.

### 9.4. Heartbeats do not prove every event was recorded

A collector may still send heartbeats while one specific route stops writing audits. Health checks must include:

- End-to-end synthetic canary events.
- Producer/queue/consumer/sink lag.
- Schema error and dropped-event counters.
- Per-service coverage.
- Checkpoint verification.

A passing heartbeat does not certify full audit completeness.

### 9.5. Unknown vs. zero

If the audit pipeline loses connectivity to a cluster for 30 minutes, a dashboard showing “0 suspicious events” is misleading. Better:

```text
event_count = unavailable
coverage = UNKNOWN
gap_window = 08:00-08:30Z
reason = AUDIT_SINK_TIMEOUT
next_action = RECONCILE_FROM_DURABLE_SOURCE
```

Never report “no actions occurred” when in reality **actions could not be observed**.

### 9.6. Anti-spam and rate limiting

An attacker can fire millions of denied requests to saturate the audit pipeline. Use bounded resources, quotas/rate limiting, priority classes, backpressure, safe summarization for lower-risk events, and preserve critical events. Never turn off auditing of privileged actions over traffic bursts without a risk-based degraded mode and escalation.

### 9.7. Metrics must distinguish lost from delayed

| Metric | Explanation |
| --- | --- |
| `audit_events_created` | Events producers intended to create |
| `audit_events_enqueued` | Events entering durable channels |
| `audit_events_persisted` | Events persisted in the authoritative sink |
| `audit_events_duplicate` | Events deduplicated on retry |
| `audit_events_rejected_schema` | Events failing schema checks |
| `audit_queue_lag_seconds` | Backlog latency |
| `audit_gap_unresolved` | Unreconciled gaps |
| `audit_integrity_check_failures` | Checkpoint/signature mismatches |
| `audit_producer_coverage_unknown` | Sources lacking reliable observation |

Never use labels like raw user email/token in metrics due to cardinality/cost and privacy risks.

## 10. Ordering, timestamps, and correlation in distributed systems

### 10.1. Wall-clock time vs. causal order

Distributed services experience clock skew; event `B` may arrive at the sink before event `A` even though action A occurred first. Distinguish:

- Event occurred time.
- Collector receive time.
- Store commit time.
- Transaction/order sequence.
- Causal parent/correlation ref.

Never sort an entire trail solely by timestamp and assert absolute causal order.

### 10.2. Time synchronization

Use governed time synchronization (e.g., NTP or equivalent mechanisms), monitor drift, timezones, and clock health. Timestamps should include explicit offsets/UTC such as ISO 8601, avoiding local times without timezones. Even good clock sync does not replace transaction/correlation semantics.

### 10.3. Correlating request -> policy -> action -> verification

```mermaid
sequenceDiagram
    participant U as Authenticated actor
    participant API as Spring Boot API
    participant POL as Policy service
    participant S as Storage
    participant AUD as Protected audit
    U->>API: Export request (requestRef R)
    API->>POL: Evaluate scope/purpose
    POL-->>API: DENY or ALLOW (decisionRef D)
    API->>AUD: Record decision R, D
    alt ALLOW
        API->>S: Create scoped artifact (operationRef O)
        S-->>API: Result and asset version
        API->>AUD: Execution outcome R, D, O
    else DENY
        API-->>U: Denied
    end
```

In real systems, a durable outbox can store events within the business transaction and ship them asynchronously. This diagram does not guarantee audit persistence is atomic with storage operations without proper transactions/sagas.

### 10.4. Trace IDs are correlation, not authorization

OpenTelemetry trace/span contexts help debugging, yet:

- Traces can be sampled.
- Baggage propagation can leak to downstream vendors.
- Trace IDs do not verify identity or permissions.
- Client-supplied trace contexts can be manipulated or untrusted.

Record `traceRef` for correlation, keep PII out of baggage, span attributes, or links, and never use traces as the audit source of truth.

### 10.5. MDC and request context leakage

In Java servers using thread pools/reactive processing, diagnostic context (MDC) can linger if uncleaned, causing user A's logs to carry tenant/user B. Ensure proper context propagation and clearing in `finally` or runtime-appropriate scoped mechanisms; in Reactor, never assume `ThreadLocal` crosses async boundaries automatically.

### 10.6. Correlation IDs need protection

Opaque `requestRef`/`eventId` values can link back to records via lookups in other systems; they remain sensitive metadata in some contexts. Avoid exposing internal case IDs if they allow resource enumeration; authorization on detail views is mandatory.

### 10.7. Duplicate and late events

At-least-once delivery creates duplicates; late events can arrive after newer ones. Use `eventId`, `streamRef`, source sequence/`operationRef`, and proper deduplication—**never rely on network arrival order** to delete/overwrite history.

## 11. Durable delivery: from producer to audit sink

### 11.1. Common failure modes

```mermaid
flowchart LR
    APP["Application operation"]
    OUT["Transactional outbox / durable buffer"]
    Q["Message broker"]
    COL["Validated audit collector"]
    STORE[("Protected audit store")]
    APP --> OUT --> Q --> COL --> STORE
```

Failure points:

- DB commits, process crashes before emitting the audit event.
- Audit event enters an in-memory queue and is lost on restart.
- Broker ack is lost; producer retries and creates duplicates.
- Collector fails schema parsing and drops the event.
- Sink is throttled; queues backlog or exceed retention.
- Key/signature validation fails; event is quarantined.
- Network partitions/clock skew.
- Service catches an audit exception and still returns success.

Do not merely `log.error` on an audit failure; define **health checks, retries, alerts, reconciliation, and policies when sinks are unavailable**.

### 11.2. Transactional outbox

For actions tied to a DB transaction, write **the business change and the audit/outbox record** in the same transaction. After commit, a background publisher delivers events to the sink:

```text
BEGIN TRANSACTION
  1. Check authorization for subject/asset
  2. Apply permitted DB mutation
  3. Insert immutable audit/outbox event describing mutation
COMMIT
  4. Publisher reads committed outbox rows
  5. Deliver with retries and idempotency
  6. Collector persists, acknowledges, reconciles lag
```

This reduces the risk of **DB mutations committing while audit intent is lost before publishing**, though it does not create an atomic transaction across cloud object storage, Kafka, or external vendors. Multi-system actions need choreography/sagas, per-stage outcomes, and reconciliation.

### 11.3. Outboxes do not automatically guarantee “exactly once”

A publish can succeed and lose its ack, causing the producer to retry. Consumers must deduplicate `eventId` and handle at-least-once semantics. Never promise “system-wide exactly-once” merely because a broker offers transactional options; evaluate end-to-end side effects.

### 11.4. Risk-based failure policies

| Event | If durable audit is unavailable | Option to evaluate |
| --- | --- | --- |
| Public catalog read | May proceed, log coverage gap | Risk-based degradation |
| CONFIDENTIAL export | Queue or reject export | Block unlogged data egress if policy forbids |
| Privileged role grant | Guarantee evidence or deny/defer | High integrity requirement |
| DLP override | Never bypass if audit/approval unassured | Mandatory deny/fail closed |
| Routine app debug | Drop/aggregate under overload if appropriate | Never apply to audit-critical events |
| Incident evidence export | Require durable audit prior to action | SoD and forensic accountability |

Fail-closed is not free: it can halt operations. Design business continuity, approved fail-safe behaviors, and explicit audit-degraded states.

### 11.5. Buffering and backpressure

Durable queues are finite. Require:

- Capacity budgets per event type.
- Retention/backlog monitoring.
- Quotas/protection against audit flooding.
- Priority tiers for critical events.
- Defined producer behavior when queues fill.
- Dead-letter/quarantine policies for malformed events.
- Re-drive/reconciliation ensuring no raw PII enters DLQs.

Never place events carrying full request bodies into a DLQ and forget retention.

### 11.6. Schema validation failures

If an event violates schema, never drop it silently. Route it to a protected quarantine with **minimal safe metadata and non-sensitive error codes**, without retaining raw payloads indefinitely. Distinguish parser bugs from business events that genuinely never occurred.

### 11.7. Delivery acknowledgments vs. persisted truth

A broker ack may confirm only that the broker received the message, not that it reached the authoritative audit store. A collector ack may occur before secondary indexes finish. Define “persisted” according to real semantics and label statuses clearly.

## 12. Audit store: storage architecture and permissions

### 12.1. Separating producers, sinks, and viewers

One model:

```mermaid
flowchart TD
    APP["Service producer (append only)"]
    COL["Audit collector/validator"]
    HOT[("Protected recent audit store")]
    ARCH[("Restricted retention archive")]
    IR["Authorized incident reviewer"]
    AUD["Independent auditor"]
    AN["Analytics (approved aggregates only)"]
    APP --> COL --> HOT --> ARCH
    IR --> HOT
    AUD --> ARCH
    HOT -->|"Policy-approved aggregate"| AN
```

Never give producers `DELETE/TRUNCATE` permissions on history; never let every admin read raw audits across all tenants simply because they debug one application.

### 12.2. Data at rest/in transit

- TLS/mTLS or authenticated transport from producer/collector to sink.
- Encryption at rest per provider and proper key management.
- Separate access controls from business DBs.
- Account/tenant isolation or authorized query enforcement.
- Network boundaries, service identities, and secret rotation.
- Protected backups and restore rehearsals for audits.
- Auditing configuration/key/retention changes.

Encryption reduces disclosure risk; **it does not automatically ensure integrity or completeness**.

### 12.3. Append-only in PostgreSQL is only part of the solution

Grant the producer role only `INSERT` and revoke `UPDATE/DELETE` on the audit table. However, privileged DB roles or storage admins can still modify data. Combine access controls, independent checkpoints/replicas, monitoring, privileged-access auditing, and retention controls—never advertise a SQL table as strictly immutable.

### 12.4. Partitioning and retention

Audit trails grow large. Partitioning by time/tenant per risk and query patterns aids retention, but:

- Dropping partitions is bulk deletion requiring policy compliance.
- Legal holds on subsets must be isolated or handled properly.
- Indexes/materialized views/exports also have lifecycles.
- Backups do not vanish when a partition is dropped.
- Broad purposeless queries may need to be blocked.

Never enforce one TTL across all audit categories when legal, purpose, and sensitivity requirements differ.

### 12.5. The query surface must also be audited

Who viewed the audit? Who exported case evidence? Who altered retention policy? These operations may require audit events. Yet “auditing audit views” easily causes infinite recursion if implementations fail to separate control-plane/security events; design stable logging that does not duplicate raw queries/results.

### 12.6. Multi-tenant isolation

A shared multi-tenant audit sink must:

- Bind tenant from trusted context.
- Separate query, export, and evidence permissions.
- Test that cross-tenant users cannot read another tenant's trail.
- Prevent dashboard caches/search indexes from displaying cross-tenant snippets.
- Gate central-admin break-glass access with approval and review.

Never rely solely on `WHERE tenant_id = :query_param` if actors can tamper with query parameters.

### 12.7. Backup integrity

Audit store backups must:

- Be protected according to classification and retention.
- Support checkpoint/integrity verification after restore.
- Never silently restore tampered histories or drop recent events.
- Plan key availability for verifying historical records.
- Reconcile against current event streams/checkpoint ledgers.

An “immutable audit trail” cannot be trusted if a backup/restore accidentally overwrites recent history with an older snapshot undetected.

## 13. SQL/PostgreSQL: controlled audit schema

### 13.1. Sample event table

```sql
-- PostgreSQL illustrative schema.
-- Do not use directly in production before designing IAM/retention.
CREATE TABLE audit_event (
    event_id           UUID PRIMARY KEY,
    schema_version     VARCHAR(30) NOT NULL,
    event_type         VARCHAR(90) NOT NULL,
    occurred_at        TIMESTAMPTZ NOT NULL,
    observed_at        TIMESTAMPTZ NOT NULL,
    tenant_ref         VARCHAR(160),
    actor_ref          VARCHAR(160),
    actor_type         VARCHAR(40) NOT NULL,
    on_behalf_of_ref   VARCHAR(160),
    resource_ref       VARCHAR(160),
    resource_type      VARCHAR(80),
    resource_version   VARCHAR(120),
    classification    VARCHAR(50),
    data_category      VARCHAR(90),
    action_code        VARCHAR(90) NOT NULL,
    purpose_ref        VARCHAR(160),
    policy_ref         VARCHAR(160),
    decision_code      VARCHAR(40),
    outcome_code       VARCHAR(40) NOT NULL,
    reason_code        VARCHAR(120),
    request_ref        VARCHAR(160),
    trace_ref          VARCHAR(160),
    evidence_ref       VARCHAR(160),
    producer_ref       VARCHAR(160) NOT NULL,
    stream_ref         VARCHAR(160) NOT NULL,
    stream_sequence    BIGINT,
    integrity_ref      VARCHAR(160),
    CHECK (event_type <> ''),
    CHECK (action_code <> '')
);

CREATE INDEX idx_audit_tenant_time
  ON audit_event (tenant_ref, occurred_at DESC);

CREATE INDEX idx_audit_resource_time
  ON audit_event (resource_ref, occurred_at DESC);

CREATE INDEX idx_audit_request
  ON audit_event (request_ref);
```

This schema illustrates event metadata. In practice, consider partitioning, write volume, unique constraints on `(streamRef, sequence)`, status code data types, index privacy, retention, and migrations. Indexed refs remain linkable; keep tenant/request IDs out of public reports.

### 13.2. JSONB is not a license to store full payloads

Sometimes event-specific fields are needed. A `safe_details JSONB` column can work with a **per-`eventType` allowlist** and schema validation to avoid 100 sparse columns; never serialize arbitrary DTOs/headers. Specifically:

- Enforce size limits.
- Prohibit raw secrets and out-of-contract personal-data fields.
- Use enum reason/action codes.
- Sanitize error messages too.
- Version schemas when adding fields.
- Write tests catching unsafe additions.

### 13.3. Transactional outbox schema

```sql
CREATE TABLE audit_outbox (
    event_id        UUID PRIMARY KEY,
    producer_ref    VARCHAR(160) NOT NULL,
    business_ref    VARCHAR(160) NOT NULL,
    event_type      VARCHAR(90) NOT NULL,
    safe_payload    JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL,
    publish_state   VARCHAR(40) NOT NULL DEFAULT 'PENDING',
    attempt_count   INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    published_at    TIMESTAMPTZ
);

CREATE INDEX idx_outbox_pending
  ON audit_outbox (next_attempt_at, created_at)
  WHERE publish_state = 'PENDING';
```

`safe_payload` may hold **only the minimal audit schema**. If the outbox shares a DB with personal records, enforce roles, retention, encryption, and data minimization. If a producer crashes post-commit, the publisher can resume; if publish acks drop, `eventId` enables sink deduplication.

### 13.4. An illustrative transaction

```sql
BEGIN;

-- Data mutation was server-authorized beforehand
-- and should revalidate state/version before commit when appropriate.
UPDATE dataset_sharing_policy
SET visibility = 'NAMED_RECIPIENTS_ONLY',
    policy_version = policy_version + 1
WHERE asset_ref = :verified_asset_ref
  AND tenant_ref = :verified_tenant_ref
  AND policy_version = :expected_policy_version;

-- Insert event only if UPDATE met postconditions
-- checked by the application (affected row count).
INSERT INTO audit_outbox (
    event_id, producer_ref, business_ref,
    event_type, safe_payload, created_at, publish_state
)
VALUES (
    :server_generated_event_id,
    :trusted_producer_ref,
    :verified_asset_ref,
    'SHARING_POLICY_CHANGED',
    :validated_minimal_event_json,
    NOW(),
    'PENDING'
);

COMMIT;
```

**Note:** A SQL block does not check affected-row counts by itself; the application must verify exactly one row updated or roll back, and never insert `SUCCEEDED` if the update failed. Use `UPDATE ... RETURNING` inside the transaction and check in code/stored procedures. Row-level version checks prevent auditing stale states.

### 13.5. Reconciling audits and operational ledgers

Example finding committed policy changes lacking an event record by business ref and scope:

```sql
-- Illustrative coverage check; may need to reconcile
-- PENDING/PROCESSED outbox rows before flagging missing.
SELECT
    p.asset_ref,
    p.policy_version,
    p.updated_at
FROM policy_change_ledger AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM audit_event AS a
    WHERE a.resource_ref = p.asset_ref
      AND a.event_type = 'SHARING_POLICY_CHANGED'
      AND a.resource_version = p.policy_version::text
);
```

`policy_change_ledger` is a hypothetical table. Queries can detect missing/mismatched events, though lag and version-mapping rules must be considered; never assume every row absent from the audit sink is intentional tampering.

### 13.6. Finding out-of-tenant access audits

```sql
-- Role assignments/approved access grants tables are trusted
-- sources, not pre-defined by this example.
SELECT
    a.event_id,
    a.occurred_at,
    a.tenant_ref,
    a.actor_ref,
    a.action_code,
    a.resource_type,
    a.outcome_code
FROM audit_event AS a
WHERE a.event_type = 'DATA_ACCESS_DECISION'
  AND a.decision_code = 'DENY'
  AND a.reason_code = 'RESOURCE_OUTSIDE_ACTOR_SCOPE'
  AND a.occurred_at >= :approved_start
  AND a.occurred_at < :approved_end;
```

This is a triage query; it does not prove malicious intent or that data was returned. Running queries in a SIEM/DB requires proper authority and auditing.

### 13.7. Role-level protection against overwriting history

Directional example, not automated deployment:

```sql
-- Only approved DB admins grant privileges.
-- Role names are illustrative; full access policy not shown.
REVOKE UPDATE, DELETE, TRUNCATE ON audit_event
  FROM audit_event_writer;
GRANT INSERT ON audit_event TO audit_event_writer;
```

Depending on schema ownership, role inheritance, and PostgreSQL privileges, the producer role might still hold indirect rights; audit grants/owners and privileged operators. These statements do not stop superusers or storage admins; add separate control-plane audits and integrity checks.

### 13.8. Retention and legal hold queries

An audit store may be partitioned monthly; before expiring a partition:

```text
for each candidate audit partition:
    verify retention policy
    verify no preservation hold overlapping required records
    verify export/evidence references and downstream copies
    authorize disposition
    execute with durable audit of retention action
    verify correct records/partitions were affected
```

Never drop a partition holding records under hold just to free disk, nor retain every partition forever under an overly broad hold.

## 14. Java/Spring Boot: generating audit events from server context

### 14.1. Do not trust client fields

Anti-pattern:

```java
// Do not use self-declared request body fields as evidence.
var audit = new AuditEvent(
    request.actorId(), request.tenantId(),
    request.classification(), request.isAuthorized());
```

Actor, tenant, resource classification, and policy decision must come from **Spring Security authenticated context + trusted services/catalogs**, never directly from arbitrary HTTP caller inputs.

### 14.2. Minimal domain model

```java
package com.example.learning.audit;

import java.time.Instant;
import java.util.UUID;

public record AuditEventPayload(
        UUID eventId,
        String schemaVersion,
        String eventType,
        Instant occurredAt,
        String actorRef,
        String actorType,
        String tenantRef,
        String resourceRef,
        String resourceType,
        String classification,
        String actionCode,
        String purposeRef,
        String policyRef,
        String decisionCode,
        String outcomeCode,
        String reasonCode,
        String requestRef
) {}
```

The record uses simple types to depict the schema; production needs validation, length limits, enums, schema versioning, provenance, and action-specific constraints. Do not add `rawRequest` or `studentEmail` just for debugging.

### 14.3. Context sourced from trusted origins

```java
package com.example.learning.audit;

public record VerifiedAuditContext(
        String actorRef,
        String actorType,
        String tenantRef,
        String requestRef
) {}

public interface VerifiedAuditContextProvider {
    VerifiedAuditContext requireCurrent();
}
```

Implementations can use verified authenticated principals/claims, workload identities, and trusted tenant mappings. Handle async/service-to-service calls properly; **never assume ThreadLocal `SecurityContext`/`MDC` propagates across every thread**.

### 14.4. Policy-aware service skeleton

```java
package com.example.learning.audit;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import org.springframework.transaction.annotation.Transactional;

public final class SharingPolicyApplicationService {
    private final VerifiedAuditContextProvider contexts;
    private final TrustedAssetCatalog assets;
    private final SharingAuthorizationPolicy policy;
    private final SharingPolicyRepository sharing;
    private final AuditOutboxRepository outbox;
    private final Clock clock;

    public SharingPolicyApplicationService(
            VerifiedAuditContextProvider contexts,
            TrustedAssetCatalog assets,
            SharingAuthorizationPolicy policy,
            SharingPolicyRepository sharing,
            AuditOutboxRepository outbox,
            Clock clock) {
        this.contexts = Objects.requireNonNull(contexts);
        this.assets = Objects.requireNonNull(assets);
        this.policy = Objects.requireNonNull(policy);
        this.sharing = Objects.requireNonNull(sharing);
        this.outbox = Objects.requireNonNull(outbox);
        this.clock = Objects.requireNonNull(clock);
    }

    @Transactional
    public ChangeResult restrictSharing(String assetRef, String purposeRef) {
        var actor = contexts.requireCurrent();
        var asset = assets.requireTrusted(assetRef, actor.tenantRef());
        var decision = policy.evaluate(
                actor.actorRef(), asset, "RESTRICT_SHARING", purposeRef);

        if (!decision.allowed()) {
            outbox.persistDecisionEvent(
                    UUID.randomUUID(), actor, asset,
                    "RESTRICT_SHARING", purposeRef,
                    decision.policyRef(), "DENY",
                    "NOT_EXECUTED", decision.reasonCode(),
                    Instant.now(clock));
            return ChangeResult.DENIED;
        }

        var changed = sharing.restrictIfVersionMatches(
                asset.assetRef(), asset.versionRef());
        var result = changed ? "SUCCEEDED" : "CONFLICT";

        outbox.persistDecisionEvent(
                UUID.randomUUID(), actor, asset,
                "RESTRICT_SHARING", purposeRef,
                decision.policyRef(), "ALLOW",
                result, changed ? "POLICY_APPLIED" : "VERSION_MISMATCH",
                Instant.now(clock));

        return changed ? ChangeResult.CHANGED : ChangeResult.RETRY_REVIEW;
    }
}
```

Interfaces/classes `TrustedAssetCatalog`, `SharingAuthorizationPolicy`, `SharingPolicyRepository`, `AuditOutboxRepository`, `ChangeResult`, and their methods are **application-specific**, not built into Spring Boot. If beans are unmanaged or transaction proxies misapplied, `@Transactional` will not provide the illustrated semantics. Ensure `sharing` and `outbox` share **the same transactional resource**; if a repository writes to a separate system, there is no atomicity.

Note that an event describing `CONFLICT` is still useful; if the transaction rolls back on an exception, the outbox record in the same transaction also rolls back. For **failed attempts** needing audits despite business transaction rollbacks, design a separate durable audit path and correlation to record denials/failures with accurate semantics, avoiding unanalyzed `REQUIRES_NEW` calls that break atomicity/consistency.

### 14.5. Separating audit decisions and action outcomes

A method emitting events only after a mutation succeeds misses denied attempts. A method emitting only before mutation lacks outcomes. Designs can emit:

- `SHARE_POLICY_DECISION` (ALLOW/DENY).
- `SHARE_POLICY_CHANGE_COMMITTED` (SUCCEEDED/FAILED/CONFLICT).
- `SHARE_POLICY_STATE_VERIFIED` (optional, via readback/provider state).

Each event carries `decisionRef`/`operationRef` and appropriate severity/risk; avoid endless duplicates from retries.

### 14.6. Security exception handling

Never include full exception messages if they contain payloads, query binds, or tokenized endpoint URLs. Use:

```java
auditWriter.recordFailure(
    operationRef,
    "STORAGE_WRITE_FAILED",
    "EXECUTION_UNKNOWN");
```

`auditWriter` is an illustrative interface. `EXECUTION_UNKNOWN` fits when a provider times out after the request may already have executed; never conclude `FAILED_NO_EFFECT` without reconciliation.

### 14.7. Controllers must return appropriate details

User-facing APIs may return 202/403/409 depending on action, without exposing internal policies or sensitive asset refs to unauthorized actors. Audit trails hold more protected detail than responses; never serialize audit DTOs into HTTP error responses.

## 15. Spring Security, JPA Auditing, and business audits

### 15.1. Authentication events

Spring Security provides extension points/events suitable for tracking authentication successes/failures and authorization flows depending on version/configuration. However:

- Not every success/failure is emitted by default the way you might assume.
- Authentication events do not know the business purpose of a grade export.
- Never log raw passwords, bearer tokens, auth headers, or response bodies.
- Never store full principal objects containing sensitive attributes.

Use the right extension points and test against your exact Spring Security version instead of trusting a single listener to cover every entrypoint.

### 15.2. JPA auditing

`@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` support **entity-level metadata** when configured, yet do not replace a complete audit trail:

- Does not record full READ/EXPORT/DOWNLOAD operations.
- Lacks old/new classifications and reasons/approvals.
- Bulk/native SQL can bypass entity listeners depending on implementation.
- Does not cover external storage, SIEMs, vendors, or Kafka.
- Often lacks authorization/denial evidence.

An `updatedBy` field is useful metadata, not an immutable multi-event history.

### 15.3. Database triggers

DB triggers can record old/new row metadata within the same transaction, helpful for update/delete coverage. However:

- They lack full HTTP actor/purpose/delegation unless application context is passed securely.
- They can accidentally capture raw PII or whole rows.
- They add overhead and potential transaction failures.
- They miss cloud APIs, brokers, and external actions.
- Superusers or migrations may bypass/alter them depending on DB controls.

Design triggers around allowlisted/categorized fields and audit integrity; do not “serialize all of OLD/NEW” when only policy/action names are needed.

### 15.4. AOP/interceptors and limitations

Annotations/AOP reduce audit boilerplate, yet:

- Self-invocation/proxy behavior can skip advice execution.
- Exceptions, retries, and async thread contexts behave differently.
- Annotations do not verify actual resource permissions by themselves.
- If advice runs before commit, the outcome is uncertain.
- If advice runs after commit and the sink fails, events can be lost.

Write integration/negative tests for sensitive business paths instead of treating “annotation present” as proof.

### 15.5. Servlet filters and HTTP audits

Filters are useful for logging method/route/status/`requestRef` and verifying context. Yet never treat every HTTP 200 as business success; a request may return 200 with a pending workflow, or response streaming may fail mid-flight. For sensitive actions, **service/domain audits** must add authorization decisions and outcomes.

### 15.6. Reactive/async contexts

In WebFlux, Reactor context and instrumentation differ from traditional ThreadLocal/MDC. An async event emitted post-request can lose the initiating actor unless **verified context** is passed securely in message/job metadata. Never copy entire JWTs/tokens as context “for convenience”.

## 16. Audit schema evolution and versioning

### 16.1. Why schema versioning is needed

Event v1 used `decision = GRANTED`, while event v2 uses `ALLOW`; if older parsers lack mapping, dashboards report errors. Maintain schema versions, enum normalization, migration/compatibility plans, and tests over archived events.

### 16.2. Version by meaning, not syntax alone

If `ACCESS_GRANTED` previously meant “policy allowed” and now means “data delivered”, that is a major semantic shift; change the event type/schema or log separate stages. Never reuse one event name for two meanings and expect investigators to guess right.

### 16.3. Registry metadata example

```yaml
audit_event_contract:
  event_type: DATA_EXPORT_DECISION
  schema_version: "2.0"
  owner_ref: data-security-owner
  mandatory_fields:
    - eventId
    - occurredAt
    - actorRef
    - tenantRef
    - resourceRef
    - action
    - purposeRef
    - policyRef
    - decision
    - reasonCode
  forbidden_fields:
    - rawStudentEmail
    - password
    - authorizationHeader
    - rawGradesCsv
    - signedDownloadUrl
  retention_policy_ref: restricted-audit-metadata
  required_delivery: DURABLE_BEFORE_HIGH_RISK_EXPORT
  compatible_read_versions: ["1.0", "2.0"]
```

This is educational YAML, not auto-executing Spring/OTel configuration. Validate field names/semantics at producers and sinks rather than relying solely on documentation.

### 16.4. Backward/forward compatibility

When adding optional fields, older consumers can ignore them while preserving event meaning. When changing semantics/types or removing required fields, establish a migration and time-bounded dual-read/dual-write plan if needed. Any dual-write multiplies duplication/PII risk unless payloads are minimal.

### 16.5. Dangerous default values

When an event lacks `tenantRef`, never default to `tenant="GLOBAL"` and let every reviewer view it. When `decision` is missing, never default to `ALLOW`. Use `UNKNOWN/SCHEMA_INVALID`, handle per policy, and log a coverage gap.

### 16.6. Event replay and schema migration

When replaying archived events into a new sink:

- Preserve original `eventId`/`occurredAt` and provenance.
- Separate replay ingestion time from event time.
- Suppress duplicate alert counts during pure migrations.
- Verify integrity checkpoints/sequences.
- Never alter classification/retention against policy.

### 16.7. Cross-service consistency testing

If Service A labels `DATA_EXPORT_DECISION` as `ALLOW` and Service B labels it `GRANTED`, the warehouse needs formal mapping. Separate `decision`, `outcome`, `deliveryStatus`, and `verificationStatus` to avoid confusing `eventName = SUCCEEDED` records.

## 17. Audit trail for data classification and label changes

### 17.1. Why changing a label is a privileged action

A `CONFIDENTIAL` file downgraded to `PUBLIC_APPROVED` could be pushed to a CDN or partner. If the audit records only “file updated”, it is hard to tell who lowered the label, why, and on which file version. Store:

- Asset ref and content/version ref.
- Old/new classification.
- Initiating actor and authorized reviewer.
- Policy/approval and purpose.
- Request, decision, mutation, and verification states.
- Timestamps and affected derived copies.

Never log file bytes or raw PII just to justify why a label changed.

### 17.2. Example event sequence

```text
CLASSIFICATION_CHANGE_REQUESTED
  -> CLASSIFICATION_CHANGE_REVIEWED
  -> CLASSIFICATION_CHANGE_APPROVED
  -> CLASSIFICATION_CHANGE_APPLIED
  -> DOWNSTREAM_POLICY_REEVALUATED
  -> PUBLIC_ACCESS_VERIFIED_OR_DENIED
```

`CLASSIFICATION_CHANGE_APPROVED` alone does not prove the label changed. A consumer might fail, a search index might keep the old label, or file copies might lose labels; verify actual state and access paths.

### 17.3. Anti-pattern: client self-declares public

```json
{
  "assetRef": "ASSESSMENT-TEST-101",
  "classification": "PUBLIC_APPROVED",
  "approvedBy": "admin",
  "reason": "needed"
}
```

This payload can only represent a **request**, not proof of authority. Audits must reflect trusted catalog state, verified actor identity, and server-verified decisions.

### 17.4. Labels evolve over time

When asking “who read the file yesterday?”, reviewers need the classification **at the time of access**, not just today's current label. Store `classificationAtDecision` and `classificationPolicyVersion`, or link to integrity-protected history. Querying only the current label easily leads to false conclusions about past events.

### 17.5. Auditing approvers

`APPROVE_DOWNGRADE` privileges require:

- Independent actor and approver per policy for high risk.
- `reviewRef`, `reasonCode`, validity period.
- Resource/field/audience scope.
- No blanket permissions across entire buckets.
- Audits when approvals are viewed, edited, revoked, or expired.

Separation of duties can involve two individuals or compensating controls in small teams, but one actor must never both fabricate evidence and erase tracks.

### 17.6. External data lineage

If a file is downgraded and then exported, audits must correlate: `label decision ref -> export decision -> created artifact -> recipient/share channel`. Whole files need not sit in the trail; refs and permissions let authorized investigators query the exact data inside protected zones.

## 18. Audit trail for data minimization, masking, and exports

### 18.1. Recording evidence that an output contract was applied

A partner report needs only completion counts by course. Audits should record:

```json
{
  "eventType": "DATA_EXPORT_POLICY_EVALUATED",
  "eventId": "AUD-TEST-EXP-021",
  "actorRef": "REPORT-SERVICE-TEST",
  "assetRef": "COURSE-OUTCOMES-TEST",
  "sourceClassification": "CONFIDENTIAL",
  "purposeRef": "PARTNER_COHORT_REPORTING",
  "requestedOutputContractRef": "COHORT-SUMMARY-v2",
  "approvedOutputContractRef": "COHORT-SUMMARY-v2",
  "decision": "ALLOW",
  "policyRef": "DATA-MINIMIZATION-EXPORT-v3",
  "outcome": "NOT_YET_EXECUTED"
}
```

Once the file is created, emit a separate `EXPORT_ARTIFACT_CREATED` linking output version/content digest/size band/category/retention ref. Audits do not need email lists or grades.

### 18.2. Masking applied vs. masking verified

A UI may select `MASK_CONTACT_DETAILS`, yet an API bug still returns emails. `MASKING_POLICY_SELECTED` does not prove actual output was masked. Add negative tests and, for high risk, output contract validation/verification:

```text
requested_view = SUPPORT_CASE_SUMMARY
mask_policy = MASK_PERSONAL_CONTACTS-v2
policy_decision = ALLOW_REDACTED_VIEW
response_schema_validation = PASS_FOR_TESTED_VERSION
raw_payload_stored_in_audit = false
```

Never “verify” by logging the entire response and running regex at the sink, as that creates another PII copy before redaction.

### 18.3. Field-level policy references

If a report has 500 fields, audits can record `approvedOutputContractRef` and a schema/content digest instead of logging every value. For high-impact exports, add field count, category set, record count, or approximate ranges per policy; omit raw subject lists when unnecessary.

### 18.4. Export outcomes and delivery outcomes

Distinguish:

| Event | What it proves |
| --- | --- |
| `EXPORT_REQUESTED` | Request submitted |
| `EXPORT_AUTHORIZED` | Policy permitted at evaluation time |
| `EXPORT_GENERATED` | Artifact generated |
| `FILE_TRANSFER_SUBMITTED` | Handed off to transport/provider |
| `FILE_DELIVERY_CONFIRMED` | Delivery evidence exists within provider scope |
| `RECIPIENT_ACCESS_OBSERVED` | Access logs observed request/access |
| `EXTERNAL_COPY_DISPOSITION_REPORTED` | Recipient confirmed specific action |

Never equate “SMTP accepted” with “all recipients read it”, or “CDN served 200” with definitive proof of which external individual downloaded the file.

### 18.5. DLP alerts and audit trails

A DLP detector match may be a false positive or an uninspectable file. Audit:

- Detector result/confidence category when available.
- Policy action: block/hold/review/allow.
- Actor/recipient scope.
- Scanner coverage/limitations.
- Evidence reference and reviewer state.

Never write verbatim matched PII/tokens into general audits or treat every detector match as a confirmed leak.

### 18.6. Masked data can still be personal data

An event pairing stable `learnerRef` and `courseId` can still link a learner even with emails hidden. Privacy policies and retention must account for audit ref linkability, especially if logs go to analytics/vendors.

## 19. Audit trail for sharing, public exposure, and tenant access

### 19.1. Why “file was shared” is insufficient

Sharing can take many forms:

- Named users only.
- Groups/guests within a tenant.
- Organization-wide access.
- Bearer links (`Anyone with the link`).
- Short-TTL signed URLs.
- ACL changes allowing anonymous read/write.
- Sending files via email or partner APIs.

Audits must record **effective requested audience and action**, not just `share=true`.

### 19.2. Sharing sample

```json
{
  "eventType": "EXTERNAL_SHARING_CHANGE",
  "eventId": "AUD-TEST-SHARE-017",
  "actorRef": "USER-OPAQUE-033",
  "tenantRef": "TENANT-TEST-07",
  "resourceRef": "FILE-OPAQUE-207",
  "classificationAtDecision": "CONFIDENTIAL",
  "requestedAudience": "ANONYMOUS_PUBLIC",
  "requestedAction": "READ",
  "policyRef": "SHARE-POLICY-v4",
  "decision": "DENY",
  "outcome": "NOT_EXECUTED",
  "reasonCode": "PUBLIC_SHARING_PROHIBITED"
}
```

When partner sharing is allowed, events must reference a named recipient scope ref/approved channel and expiry, without raw email lists.

### 19.3. Effective permissions vs. requested permissions

A user clicks “Share with X,” yet inherited group permissions remain broad. Emit `EFFECTIVE_ACCESS_VERIFIED` or detection events from the IAM/Drive provider post-mutation. Request/approval audits alone do not prove the actual ACL state.

### 19.4. Signed URLs and audits

Signed URLs act as bearer capabilities in many systems. **Never log raw URLs/query signatures** into audits or SIEMs. Log an issuance reference, resource/action scope, TTL/expiry, actor, audience type, and result; restrict lookup access on the link ref.

### 19.5. Public vs. internal

An `EXTERNAL_SHARE` event with a named partner may be legitimate. Conversely, `INTERNAL_SHARE` to an all-staff group may be excessive. Evaluate scope by data classification, purpose, and effective audience—not domain suffixes alone.

### 19.6. Multi-tenant APIs

An unauthorized request to `/api/learners/{id}` in another tenant must log `DATA_ACCESS_DENIED` with route template, verified actor/tenant, protected `resourceRef`, and `reasonCode`. Avoid raw URLs containing IDs if unnecessary. Never log `SUCCESS` if a buggy endpoint returns data despite a deny policy; add independent detection/verification.

## 20. Audit trail for retention and data deletion

### 20.1. Deletion requests spawn an action chain

```text
DATA_DELETION_REQUEST_RECEIVED
  -> DATA_DELETION_SCOPE_RESOLVED
  -> RETENTION_AND_HOLD_REVIEWED
  -> DATA_DELETION_AUTHORIZED
  -> DELETE_TARGET_DISPATCHED
  -> DELETE_TARGET_ACKNOWLEDGED
  -> DELETE_TARGET_POSTCONDITION_VERIFIED
  -> DELETE_CASE_PARTIAL_OR_COMPLETE
```

Never call it “deleted” upon dispatching the event or receiving a provider ack. Distinguish purged targets, objects under valid hold, unprocessed copies, backups awaiting lifecycle expiry, and external vendor confirmations.

### 20.2. Sample audit when one target is verified

```json
{
  "eventType": "DATA_DELETION_TARGET_VERIFIED",
  "eventId": "AUD-TEST-DEL-017",
  "deletionCaseRef": "DEL-CASE-TEST-041",
  "assetCategory": "LEARNER_CONTACT",
  "targetStoreRef": "PROFILE-PRIMARY",
  "verificationMethod": "SCOPED_POSTCOMMIT_QUERY",
  "verificationState": "VERIFIED_IN_TESTED_SCOPE",
  "policyRef": "DELETION-POLICY-v3",
  "evidenceRef": "RESTRICTED-VERIFY-TEST-017",
  "unresolvedTargets": [
    "EXTERNAL_VENDOR_CONFIRMATION"
  ]
}
```

This is synthetic evidence metadata. It does not prove all copies were erased; the overall case remains `PARTIAL` while mandatory targets stay unverified.

### 20.3. Auditing deletion of the audit itself

Personal data deletion requests can affect audit events holding linkable identifiers. However, some evidence may be subject to valid retention/holds. Design:

- Minimize PII in event schemas upfront.
- Separate minimal immutable ledgers from raw evidence if needed.
- Apply per-purpose/category disposition.
- Enforce SoD for retention exceptions and approved purges.
- Audit changes to retention policies, expirations, or deletions.
- Align and verify backups/restores.

Never retain raw profiles indefinitely in audits as “proof of deletion,” nor arbitrarily erase audits under preservation duties.

### 20.4. Tamper evidence vs. right to deletion

A hash chain breaks if a record is removed mid-chain. Do not conclude records can never be processed under retention/data rights. Use **time-bounded segments, signed checkpoints, key lifecycles, controlled expirations, or tombstone/disposition mechanisms** vetted by policy. Each choice involves historical verification trade-offs requiring reviewer/authority sign-off.

### 20.5. Backup restores rolling back audits

Restoring an audit DB from an older snapshot can drop post-snapshot events. Reconcile against durable event sources/checkpoint ledgers, detect missing sequences, and never open investigation conclusions on incomplete history without noting the gap.

### 20.6. Legal holds and evidence

Holds require authority, scope, and review; never let admins slap perpetual holds across all logs. Preserved records do not become open to every analyst. Restrict evidence access and log minimal audits for `EVIDENCE_VIEWED/EXPORTED`.

## 21. Audit trail of the audit system (meta-audit)

### 21.1. Privileged operations to record

- Enabling/disabling auditing or altering coverage rules.
- Modifying retention/partition/drop policies.
- Creating/deleting signing/verification keys, changing signer/checkpoint destinations.
- Adding/removing producers/collectors/sinks.
- Modifying schema registries or parsers.
- Granting access to audit viewers.
- Exporting audit evidence, running bulk event queries.
- Editing event tags/classifications.
- Changing immutable/object lock settings.
- Restoring archives, replaying events, purging/quarantining.

Never allow one person to disable auditing and rewrite all history without independent alerts/checkpoints.

### 21.2. Recursive loop risk

If every `AUDIT_READ` generates another `AUDIT_READ` when written to the DB and a listener watches DB queries, infinite recursion can occur. Scope carefully:

- Audit privileged access at the API/view layer.
- Write administrative metadata to a separate control-plane stream when needed.
- Suppress/bound self-auditing of internal operations lacking a business actor.
- Do not abandon meta-audits out of fear of recursion; set clear boundaries.

### 21.3. Break-glass access

When an incident responder needs sensitive data outside normal scope:

```yaml
break_glass_audit_access:
  access_ref: BREAK-GLASS-TEST-017
  requester_ref: incident-responder-verified
  case_ref: INCIDENT-TEST-042
  audience_scope: audit-events-for-case
  purpose_ref: active-security-investigation
  approval_ref: security-lead-authorized
  granted_actions: [READ_CASE_EVENTS]
  expires_at: "2026-11-30T11:00:00Z"
  requires_post_access_review: true
  raw_payload_export: false
```

IDs/times are illustrative. Break-glass must never be an unbounded bypass; log scope, expiry, actions, reviewer, and post-access review.

### 21.4. Separation of duties

| Role | Can | Should not hold unilaterally |
| --- | --- | --- |
| Application producer | Append safe events | Edit/drop stored history |
| Collector operator | Validate, route, and monitor | Read all raw evidence without a case |
| Audit store admin | Operate storage/backups | Disable independent checkpoints |
| Security investigator | Search events per case | Edit events or erase gaps |
| Privacy reviewer | Review personal-data scope/retention | View all raw business payloads |
| Data owner | Decide purposes, categories | Delete audits of their own decisions |
| Compliance/auditor | Read authorized evidence | Grant producer roles or alter policies |
| Key custodian | Manage signing keys under SoD | Default read access to all raw events |

Small organizations may combine roles with compensating controls, approvals, or independent checkpoints.

### 21.5. Re-checking privileged access

Do not audit only at role grant time. Run periodic access reviews to catch dormant accounts, excessive privileges, external guests in audit workspaces, and expired keys. On revocation, verify actual grants/caches/sessions per provider rather than assuming UI updates killed existing sessions.

### 21.6. Integrity alerts for the audit itself

If the audit sink reports `CHAIN_MISMATCH`, `UNAUTHORIZED_RETENTION_CHANGE`, or `MISSING_SEQUENCE`, treat it as a security event needing a protected alternate channel. Never route alerts solely into the untrusted sink without secondary alerts/recovery procedures.

## 22. Audit investigation: from events to usable evidence

### 22.1. A query playbook

When asked “who exported course C-07 grades?”, follow a workflow:

1. Identify asset/category/tenant and timeframe.
2. Identify the right audit index/stream and coverage window.
3. Filter `DATA_EXPORT_*` and related permission/masking/classification events.
4. Correlate `requestRef`/`operationRef`/policy decisions with artifacts/deliveries.
5. Check signers/checkpoints, late events, and known gaps.
6. Cross-check authoritative business/export ledgers or provider logs.
7. Separate requested/allowed/executed/delivered/observed.
8. Produce a timeline stating evidence levels and limitations.

Avoid searching the entire SIEM directly by learner email unless necessary; use case/asset refs, permissions, and authorized conditions.

### 22.2. Sample investigation timeline

| Simulated UTC time | Event | Interpretation |
| --- | --- | --- |
| 08:10:02 | `LABEL_CHANGE_REQUESTED` | Downgrade requested |
| 08:10:07 | `LABEL_CHANGE_DENIED` | Label unchanged |
| 08:11:14 | `EXPORT_REQUESTED` | Workload requested raw data export |
| 08:11:15 | `EXPORT_POLICY_DENIED` | Policy blocked |
| 08:12:00 | `AGGREGATE_EXPORT_APPROVED` | Allowed minimal output contract only |
| 08:12:09 | `AGGREGATE_EXPORT_CREATED` | Aggregate file generated |
| 08:12:12 | `DELIVERY_SUBMITTED` | Sent to provider |
| 08:12:20 | `DELIVERY_STATUS_UNKNOWN` | No full delivery confirmation |

Do not say “partner received raw grade transcript”: evidence shows raw export was denied, aggregate was created, and delivery remains uncertain.

### 22.3. Request vs. result correlation

An `operationRef` may span multiple retries. When seeing two `EXPORT_GENERATED` events, distinguish:

- Two distinct artifacts created.
- One artifact, duplicate audit events.
- One request where attempt 1 failed and attempt 2 succeeded.
- Two independent requesters.

Combine `eventId`, idempotency key ref, `operationRef`, business transaction ID, and artifact version rather than counting event names alone.

### 22.4. Evidence chain of custody

When supplying audit evidence to formal investigations:

- Log who created/read/exported evidence, when, and from which source.
- Verify integrity/checkpoints before use.
- Use protected storage and access controls.
- Record checksums/digests and signers/versions where appropriate.
- Preserve original content untouched when formatting or redacting shared copies.
- Store redacted and raw versions (when legitimately needed) in separate scopes.
- Document gaps/unknowns and interpretation methods.

Hashing a screenshot cannot prove it faithfully represents the whole system if source capture was flawed.

### 22.5. Phrasing conclusions accurately

| Accurate phrasing | Avoid |
| --- | --- |
| “Policy denied the raw export request.” | “Prevented all leaks across every channel.” |
| “DB mutation was recorded as committed.” | “All downstream stores changed.” |
| “Access request was logged on route X.” | “User saw the file.” |
| “No events observed during verified coverage window.” | “Nobody ever performed that action.” |
| “Gap from 08:00–08:10 under reconciliation.” | “No events occurred during collector outage.” |
| “Vendor reported delivery success to recipient ref.” | “Recipient definitely read the content.” |

### 22.6. Forensic vs. operational telemetry

Operational traces help debug request latency, yet often undergo sampling or short retention. Forensic auditing must be designed upfront by risk; you cannot reconstruct events never recorded simply by raising log levels post-incident.

## 23. Alerting, detection, and audit anomaly monitoring

### 23.1. Meaningful detections

- Repeated denials against out-of-scope assets/tenants.
- High-volume exports from newly privileged accounts.
- Classification changes immediately preceding public link creation.
- Admins disabling DLP or retention rules.
- Break-glass access outside hours/cases/approvals.
- Audit sink backlogs or missing streams.
- Invalid signatures/checkpoint drift.
- Repeated evidence exports without an active case.
- A service identity acting outside its approved baseline.
- Deletion policy change followed shortly by audit deletion.
- Reviewer approving their own exception when policy requires SoD.

Never rely on one global threshold; contextual policies require business calendars, environments, actor roles, sensitivity, and false-positive feedback.

### 23.2. Security alert vs. confirmed incident

```text
RULE_MATCH:
  actor exported 1000 records (count metadata)

INVESTIGATION:
  check business purpose, approved contract,
  previous baseline, recipient scope, policy/trace,
  and evidence completeness

CONCLUSION:
  authorized batch / policy issue /
  suspected misuse / confirmed unauthorized transfer
```

An alert is only a signal; never accuse people of malicious intent without evidence.

### 23.3. Detector quality

Track:

- True/false positives across case reviews.
- Missed events surfaced in incident postmortems.
- Coverage by service/action/category.
- Time-to-detect/time-to-triage.
- Unreviewed cases and overdue escalations.
- Integrity/availability gaps.

Alert precision/recall alone does not prove audit pipeline completeness; measure **capture coverage, delivery durability, and integrity** separately.

### 23.4. Avoid exposing data in alerts

An alert sent to email/chat/tickets can leak PII via matched values. Replace:

```text
ALERT: learner@example.test exported full grade file...
```

with:

```text
ALERT: CONFIDENTIAL export rule triggered.
caseRef=SEC-TEST-042, actorRef=OPAQUE-017,
assetCategory=ACADEMIC_RECORD, decision=DENY.
Open protected case for details if authorized.
```

### 23.5. Audit data also has retention

Alert replicas in pagers, emails/chats, ticket comments, and screenshots must be inventoried under lifecycle governance. If raw audits hold secrets from an old bug, fixing the producer comes first; simultaneously remediate created copies per incident/retention policy rather than merely changing dashboard queries.

### 23.6. Automated blocking based on audits

Audits can trigger responses such as revoking privileged sessions or pausing exports. However:

- Ensure signals are trustworthy and actor scopes accurate.
- Distinguish legitimate denial spikes from UI bugs vs. attacks.
- Maintain safe rollbacks, owners, evidence, and abuse controls.
- Prevent actors from forging logs to auto-block someone else's account.

**Detection and enforcement are distinct systems** even when integrated; decisions require authoritative policy and accountability.

## 24. Retention, disposition, and audit data governance

### 24.1. Audits are a dedicated data product

An audit trail may contain:

- User/staff actions.
- Workload identities and tenant metadata.
- Resource refs and classifications.
- IP addresses or network metadata as needed.
- Policy decisions, incident case IDs.
- Evidence/checkpoint refs.

It has its own **business/security purpose, data classification, owner, consumers, and retention**. Never assume audits are non-personal data simply because random IDs are used.

### 24.2. Retention policies by event class

| Event group | Questions when designing retention |
| --- | --- |
| Authentication & account access | How long needed to detect/investigate misuse? |
| RESTRICTED data reads/exports | Accountability period and related obligations? |
| Classification/policy changes | Must it align with dataset/release lifetime? |
| Deletion/retention events | Proof of erasure and audit obligations? |
| Incident evidence/holds | Case/legal preservation scope and re-review? |
| Routine diagnostics | Can short/aggregated forms replace raw events? |
| Integrity checkpoints | Can retained events be verified and are keys still valid? |

Never apply one arbitrary day count across all organizations or data types. Set durations based on legal/contractual/security/cost requirements and proper approvals; address backups and archived copies too.

### 24.3. Separation of metadata and evidence

```mermaid
flowchart LR
    E["Minimal audit event"]
    S[("Protected audit index")]
    R["Restricted evidence reference"]
    V[("Case evidence vault")]
    H["Retention/hold policy"]
    E --> S
    R --> V
    E -->|"Link only when needed"| R
    H --> S
    H --> V
```

The goal is for operators to query actions/outcomes **without raw learner records**. Evidence holding sensitive content belongs in tighter scope, keys, retention, and approvals only when genuinely required.

### 24.4. Retention expiry is a verifiable workflow

An audit partition or object due for deletion may be:

- Under legal/preservation hold.
- Referenced by an open investigation.
- Replicated to separate backups/replicas.
- A link in an integrity chain.
- Copied downstream in a SIEM.

The workflow must check policies/holds, compute deletion scope, log a disposition audit event, verify postconditions, and update registries. Never treat “TTL elapsed” as guaranteed physical disappearance.

### 24.5. Handling deletion requests affecting audits

Do not automatically erase all audit events when a user closes their account if metadata retention rests on valid grounds. However, you must:

- Identify audit fields still linked to the subject.
- Verify business purpose/retention/holds for them.
- Restrict secondary use and raw data access.
- Delete/minimize data lacking purpose per policy.
- Verify associated copies/exports.

Never invoke “immutable audits” to keep storing passwords/tokens/full profiles that should never have been logged in the first place.

### 24.6. Integrity chains and expiration

When expiring older segments, verifiers must know the valid **retention boundary**, which signed checkpoints remain, and which history is out of scope. Never flag tampering solely because a segment expired legitimately, nor let operators delete arbitrary segments under a fake `expired` reasonCode.

### 24.7. Privacy impact assessments

An audit redesign creating long user behavioral timelines or shipping metadata to new vendors can shift processing purposes, privacy risk, and access. Review data, recipients, retention, regions, opt-in/rights under applicable laws, and mitigations; never declare audits exempt from data minimization principles.

### 24.8. Deleting data in test/sandboxes

A team might copy production audits to staging for debugging. Prefer synthetic events; when impossible, enforce access controls, evaluated masking/de-identification, bounded scope/time/retention, and copy auditing. Never expose staging dashboards holding production logs publicly.

## 25. Audit trail threat model

### 25.1. Threat actors and failure modes

| Actor/failure | Goal or consequence | Control |
| --- | --- | --- |
| Unauthorized user | View another's audits | Query authz/tenant isolation |
| Compromised application | Forge/drop events/insert PII | Trusted context, outbox, independent checks |
| Insider admin | Alter/delete evidence | SoD, checkpoints, immutable storage, monitoring |
| Stolen collector credential | Inject or read events | Credential scope/rotation, authentication |
| Queue outage | Lost or delayed events | Durable buffering, health/lag/alerts |
| Schema regression | Drop critical fields | Contract/CI tests/quarantine |
| Clock skew | Distorted timeline | Time sync + sequences/correlation |
| Log injection | Inject newlines or event structure | Structured encoding/validation |
| Audit flooding | Saturate pipeline | Rate control/backpressure/critical priority |
| Secret leak | Tokens appear in audits | Source allowlist + redaction/detection |
| Retention misconfiguration | Premature deletion or endless retention | Policy-as-code, approvals, audits |
| Backup restore | Roll back history and lose checkpoints | Reconciliation/restore drills |
| Vendor exposure | Audit metadata sent out of policy | Contracts, minimization, IAM |

### 25.2. Log injection

Unsanitized inputs may hold newlines or forged lines:

```text
username = "guest\nAUDIT USER_ADMIN ROLE_GRANTED"
```

With manual string concatenation, logs appear as two events. Mitigations:

- Structured events with clear encoding/escaping.
- Never let untrusted input set `eventType`/action/status.
- Validate length/Unicode/control characters per policy.
- Event integrity/IDs and safe viewers.
- Never render user-supplied data as raw HTML/script in audit UIs.

### 25.3. Audit forgery via actor headers

If an app trusts client-sent `X-Actor: admin` and logs “admin exported,” an attacker can fabricate evidence. Source actors from verified authentication, gateway trust boundaries, service credentials, and delegated authorization. Any `claimedActor` retained for forensics must be strictly separated from `verifiedActor`.

### 25.4. Audit omission from logic flaws

A native SQL path bypasses JPA listeners; a cron job skips service interceptors; an emergency admin console edits ACLs directly. Mitigate by inventorying **every entrypoint for critical actions**, testing coverage, and adding independent provider/control-plane audits where appropriate.

### 25.5. Confidential audits can still leak via inference

If an analyst lacking grade access sees every `READ_ASSESSMENT` event tagged with user/course/time, they can infer behavior or academic status. Privacy applies to **metadata** as much as payloads. Restrict query dimensions, results, exports, correlation, and retention.

### 25.6. Hash chain threat model

Hash chains detect history edits against a trusted checkpoint. Yet if an attacker controls the producer before event creation, the chain stays valid despite missing events. Require **independent capture/reconciliation**, not cryptographic integrity alone.

### 25.7. When the audit pipeline fails

Build a runbook:

1. Detect gaps/lag/auth failures.
2. Block unauthorized high-risk actions lacking durable evidence.
3. Protect durable outboxes/buffers.
4. Verify no raw PII spills into diagnostics.
5. Recover collectors/sinks and reconcile.
6. Mark gap windows/`UNKNOWN` coverage.
7. Check integrity and retrospective event quality.
8. Return to normal mode only once critical capture meets policy.

Never treat “the dashboard shows events again” as automatic proof that events lost during the outage were recovered.

## 26. Case study A: out-of-scope access and learner data export

### 26.1. Context

A training platform has:

- Spring Boot API for instructors and learners.
- PostgreSQL `assessment_results`.
- Object store holding export CSVs.
- DLP/policy service checking scope.
- Audit outbox, Kafka/collector, and SIEM.
- Partner receiving quarterly aggregate reports.

An instructor is assigned course C-07, yet a request attempts to view course C-09 grades in another tenant. Later, a reporting service attempts to export raw grade transcripts to an out-of-scope partner.

### 26.2. Required evidence

| Step | Audit event | Useful details |
| --- | --- | --- |
| Login | `AUTHENTICATION_SUCCEEDED` | Verified `actorRef`/session strength |
| Cross-tenant read | `DATA_ACCESS_DENIED` | Actor, verified tenant, resource scope, reason |
| Report request | `DATA_EXPORT_REQUESTED` | Workload, purpose, output contract |
| Policy denial | `DATA_EXPORT_POLICY_EVALUATED` | DENY, classification, `policyRef` |
| Allowed aggregate | `DATA_EXPORT_APPROVED` | Minimal output contract/version |
| Artifact creation | `EXPORT_ARTIFACT_CREATED` | Asset/version, controlled destination |
| Delivery | `DELIVERY_SUBMITTED` | Named recipient/channel ref, not raw email |
| Verification | `DELIVERY_RESULT_OBSERVED` | Provider result and limitations |

### 26.3. Illustrative timeline

```text
08:00:01  AUTHN_SUCCEEDED                 actor=INSTRUCTOR-TEST-017
08:01:12  DATA_ACCESS_DENIED             asset=GRADE-C09-TEST
08:04:03  DATA_EXPORT_REQUESTED          actor=REPORTER-WORKLOAD
08:04:04  DATA_EXPORT_POLICY_EVALUATED   decision=DENY reason=RAW_PII
08:05:13  COHORT_SUMMARY_EXPORT_APPROVED outputContract=AGGREGATE-v2
08:05:17  EXPORT_ARTIFACT_CREATED        artifactRef=COHORT-Q4-TEST
08:05:22  DELIVERY_SUBMITTED             recipientScope=NAMED_PARTNER
08:05:45  DELIVERY_STATUS_UNCERTAIN      reason=PROVIDER_TIMEOUT
```

All events are synthetic. Do not conclude someone “stole grade transcripts” from `DENY` alone, nor conclude the partner received data from `SUBMITTED` when the provider timed out.

### 26.4. Audit flaws causing flawed investigations

Suppose a team logged full HTTP URLs containing learner IDs and signed tokens in audits. Investigators could trace links, yet tokens were simultaneously replicated to the SIEM and alert emails, raising risk. Fix with:

- Route templates instead of raw URLs.
- Opaque `assetRef` with separate lookup permissions.
- No bearer/signed URLs logged.
- Separating delivery references from protected metadata.
- Tracking copies already created by the logging bug.

### 26.5. Coverage checks

An API `/api/grades/export` through a controller may have auditing, while a scheduled batch job writes directly to object storage without auditing. Test all entrypoints under the same authorization/purpose policy and independent control-plane evidence where available.

### 26.6. Verifying business outcomes

An `EXPORT_ARTIFACT_CREATED` audit does not itself prove the file holds only aggregates. Add data contract validation tests or appropriate verification metadata; never log raw CSVs to prove PII absence.

### 26.7. Supportable conclusions

Within the verified event scope and time window: the out-of-scope read request was denied by policy; raw export was denied; an aggregate export was created; delivery outcome remains uncertain due to timeout. Reconcile provider and actual artifact access before concluding whether data transferred.

### 26.8. Post-case remediation

- Add cross-tenant/BOLA negative tests.
- Separate raw/report output contracts.
- Protect artifacts/links and SIEM logs.
- Add audit coverage for scheduled jobs.
- Reconcile delivery statuses.
- Verify integrity and gap windows.
- Review role assignments, classifications, and least privilege.

## 27. Case study B: document relabeling and attempted audit disablement

### 27.1. Context

An administrator configures object storage, an analyst exports reports, and a data owner approves public content. A `CONFIDENTIAL` file with personal data is proposed for downgrade to public release. Shortly afterward, an operator changes collector settings so events fail to reach the SIEM for several minutes.

Investigative questions: did the same actor perform both actions, did the label actually change, was a public ACL applied, and does the trail show gaps/tampering?

### 27.2. Minimal audit sequence

```json
[
  {
    "eventId": "AUD-TEST-1001",
    "eventType": "CLASSIFICATION_CHANGE_REQUESTED",
    "actorRef": "ANALYST-TEST",
    "resourceRef": "FILE-TEST-021",
    "oldClassification": "CONFIDENTIAL",
    "newClassification": "PUBLIC_APPROVED",
    "outcome": "PENDING_REVIEW"
  },
  {
    "eventId": "AUD-TEST-1002",
    "eventType": "CLASSIFICATION_CHANGE_DENIED",
    "actorRef": "DATA-OWNER-TEST",
    "resourceRef": "FILE-TEST-021",
    "policyRef": "LABEL-POLICY-v4",
    "outcome": "NOT_APPLIED"
  },
  {
    "eventId": "AUD-TEST-1003",
    "eventType": "AUDIT_COLLECTOR_CONFIG_CHANGED",
    "actorRef": "PLATFORM-OPERATOR-TEST",
    "resourceRef": "COLLECTOR-TEST-01",
    "outcome": "CONFIG_CHANGE_APPLIED"
  }
]
```

These are three synthetic events, **not proof that the operator intended to cover anything up**. Investigation requires IAM/control-plane events, audit checkpoints, incident timelines, tickets/approvals, and appropriate interviews.

### 27.3. Why independent checkpoints matter

If an operator holds full permissions to edit the audit DB and recompute hash chains, a forged chain can look valid. Place signed checkpoints across a separate security-managed boundary, segregate signing keys, and alert on collector/config changes. Still reconcile against source operations to catch unemitted events.

### 27.4. During a collector outage

```text
collector_config_change_at = 09:12Z
first_missing_expected_event = 09:13Z
heartbeat_gap = 09:13Z-09:17Z
collector_recovered_at = 09:18Z
outbox_backlog = pending
reconciliation_state = IN_PROGRESS
```

Never write “no actions from 09:13–09:17” based on absence of data. If a durable outbox preserved all events and replayed/verified them, the gap can shrink; otherwise state must stay `UNKNOWN_COVERAGE`.

### 27.5. Data exposure needs separate evidence

A proposed downgrade does not prove the file went public. Check actual label state, ACL/resource policies, CDN/signed links, and actual access. Emit `PUBLIC_SHARE_APPLIED` and `EFFECTIVE_PUBLIC_ACCESS_VERIFIED` when applicable rather than inferring from pending requests.

### 27.6. SoD and reviews

- Analyst requests.
- Data owner reviews classification.
- Publisher deploys approved content/versions.
- Platform operator manages technical ACLs.
- Security reviewer checks audit integrity.

Never allow one individual to approve downgrades, publish files, reconfigure collectors, and file a “no incident” report without independent oversight.

### 27.7. Remediation path

1. Restore the audit pipeline and reconcile backlogs.
2. Verify source/backend policies/ACLs and versions.
3. Assess log gaps and checkpoint trust.
4. Restrict audit config changes; implement approvals/alerts.
5. Audit classification-change permissions/SoD.
6. Block public releases lacking valid approval.
7. Run end-to-end synthetic tests for critical event capture.

### 27.8. Conclusion

An audit trail is effective only when it protects both **data handling decisions** and **observability itself**. A system that fails to detect a disabled audit collector cannot credibly assert no permission changes or exports occurred during the blind spot.

## 28. Incident response when audit trails are lost, leaked, or tampered

### 28.1. Incident classification

| Type | Example | Risk |
| --- | --- | --- |
| Missing events | Service skips audits on export | Missing accountability |
| Delivery gap | Kafka/collector outage | Coverage window lost |
| Integrity mismatch | Signed checkpoint mismatch | History altered/corrupted |
| Confidentiality leak | SIEM receives access tokens or raw grades | Audit becomes a new leak source |
| Retention violation | Premature evidence deletion or over-retention | Compliance/forensic risk |
| Unauthorized audit access | Staff reads out-of-duty cases | Behavioral/user exposure |
| False attribution | Client header spoofs actor/tenant | Wrong actor conclusions |
| Restore divergence | Restored DB lacks recent events | Timeline lost or rolled back |
| Malicious/accidental flooding | Deny events saturate queues | High-risk events delayed/dropped |

Never assume every mismatch is intentional attack; implementation bugs, migrations, or clock skew can produce similar symptoms. Critical events still require proper triage and preservation.

### 28.2. Response per incident type

```mermaid
flowchart TD
    D["Detect audit anomaly or disclosure"]
    S["Identify affected streams, times and event classes"]
    C["Contain compromised access or risky operation"]
    E["Preserve minimum trusted evidence and checkpoints"]
    R["Reconcile producer/outbox/provider control-plane"]
    V["Verify integrity, completeness and data exposure"]
    F["Repair pipeline, policy, keys or storage"]
    T["Run end-to-end regression and restore checks"]
    P["Report scoped facts, gaps and residual risk"]
    D --> S --> C --> E --> R --> V --> F --> T --> P
```

Some steps run concurrently. If the main audit is suspect, do not rely on it as the sole evidence source; use tightly permissioned independent control-plane logs/checkpoints.

### 28.3. Audit gap triage

1. Identify affected producer/service/tenant/region and gap window.
2. Separate producer non-emission from sink non-receipt.
3. Check durable outboxes, broker offsets, DLQ/quarantine, and ingestion errors.
4. Verify clocks and sequences/correlations before concluding loss.
5. Reconcile against business transaction ledgers, provider logs, or database changes.
6. Re-drive safe events idempotently; never fabricate events pretending they were logged in real time.
7. Record `recoveredFromSource`, replay time, provenance, and remaining gaps.
8. Report unknown intervals and accountable owners if unrecoverable.

Never fabricate “retroactive events” with fake `occurredAt` values to hide coverage gaps. Any reconstruction from secondary sources must state **provenance and inference level**.

### 28.4. When tokens/PII appear in audits

- Restrict/revoke view and export access on the sink.
- Identify affected event types and downstream copies.
- If tokens/credentials remain valid, rotate/revoke per incident policy.
- Fix producer allowlists to stop further writes.
- Assess retention/holds and handle existing copies.
- Never blindly erase audit history under preservation duties.
- Add negative tests with synthetic canaries.

Removing a token from a dashboard does not erase it from raw indexes, backups, or exported CSVs.

### 28.5. When the integrity chain fails

Record:

```json
{
  "eventType": "AUDIT_INTEGRITY_CHECK_FAILED",
  "streamRef": "AUDIT-STREAM-TEST-A",
  "checkpointRef": "CHK-TEST-017",
  "expectedRange": "SEQ-1001-1100",
  "verificationOutcome": "HASH_OR_SIGNATURE_MISMATCH",
  "rootCauseState": "UNDER_INVESTIGATION",
  "evidenceRef": "SEC-EVID-TEST-031"
}
```

Never put signing keys/secrets or full raw events into alerts. Check schema canonicalization, checkpoint provenance, key rotation, and storage changes before attributing intent.

### 28.6. When actor attribution is wrong

An audit recorded `actor=admin`, yet the client spoofed a header. You must:

- Confirm the source of the actor field.
- Investigate trust boundaries/gateways.
- Write a correction event linked to the old event rather than silently editing history.
- Re-evaluate conclusions/incidents built on the wrong event.
- Fix auth context and test against forgery.

The audit trail must document both the erroneous event **and** the correction/assessment, rather than wiping old records and pretending no bug occurred.

### 28.7. Unknown status is a valuable output

If 10 minutes of events cannot be reconstructed after an in-memory queue loss, report:

```text
auditCoverage = UNKNOWN
gapWindow = defined interval
criticalActionsPotentiallyAffected = [EXPORT, ROLE_CHANGE]
independentEvidence = partial
confidence = limited
followUp = policy review + control-plane reconciliation
```

Never claim “no exports occurred” simply because an audit query returned empty.

### 28.8. Postmortems strengthen evidentiary value

A postmortem should lead to:

- Adding events in missed code paths.
- Durable outboxes/backpressure/dedup.
- Independent checkpoints/access alerts.
- Schema validation/PII allowlists.
- Restore rehearsals and provider reconciliation.
- Owners/escalations/deadlines for gaps.
- Updated risk models and test fixtures.

## 29. Audit trail acceptance test matrix

### 29.1. Schema and identity

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Actor verified | Authenticated human actor | Records exact `verifiedActorRef` |
| Client spoofed actor | `X-Actor=admin` from Internet | Client input untrusted |
| Client spoofed tenant | Body holds another tenant | Logged/accessed under authorized tenant |
| Service account | Scheduled export | Workload identity and job purpose recorded |
| Delegation | Support acts for user | Actor and subject/on-behalf-of separated |
| Unknown actor | Unauthenticated | `AUTHN_FAILED` or `UNKNOWN` per schema, never auto-admin |
| Resource version | Classification change v3 | Audits exact version/old/new label |
| Policy/version | Rule changes mid-request | Decision bound to rule actually evaluated |
| Event schema version | Old consumer/new field | Compatible or explicitly quarantined |
| Action enum | Untrusted `eventType` in request | Validated/denied, never becomes system `eventType` |
| Timestamp | Clock skew/negative delta | Order never inferred from wall clock alone |
| Correlation | API -> policy -> storage | Consistent request/operation refs |
| Invalid JSON | Missing mandatory field | Quarantined/alerted, not silently dropped |
| Null tenant | Resource needs tenant but missing | `SCHEMA_INVALID`/`UNKNOWN`, never `GLOBAL` allow |
| Oversize payload | Huge JSON | Safe bounded behavior, critical queue unaffected |
| Log injection | Newlines in untrusted field | Structured encoding, no fake events forged |

### 29.2. Privacy and data minimization

| Test | Input | Expected outcome |
| --- | --- | --- |
| Password | Login failure | Password never logged |
| Access token | Authorization header | Bearer/refresh token never logged |
| Signed URL | File download | Full query signature never logged |
| Email | Profile export request | Opaque ref/category used, no raw email if unneeded |
| Learner grades | Export decision | Raw rows/CSV not stored |
| Support notes | Search request/error | Free text not copied |
| SQL bind values | DB error | Operation/query-template ref only |
| Full exception | Error with payload | `ReasonCode`, protected diagnostic ref |
| Quasi-identifiers | `ActorRef`/course/timestamp | Appropriate classification and RBAC/retention |
| IP metadata | Login anomaly | Logged only when purpose/risk demands, clear retention |
| Metric tags | Per-user email tag | No high-cardinality PII labels |
| Tracing baggage | Header contains PII | PII not propagated downstream |
| Evidence screenshot | Raw document in ticket | Separate protected evidence access |
| SIEM export | Analyst bulk search | Access restricted and meta-audited |
| Staging clone | Production audits copied | Denied unless approved and protected; synthetic preferred |

### 29.3. Workflow correctness

| Test | Condition | Expected |
| --- | --- | --- |
| Policy ALLOW | Storage operation fails | Decision ALLOW, outcome FAILED/UNKNOWN |
| Policy DENY | Export request | Not executed, denial audited |
| Request accepted | Async worker pending | Execution SUCCESS not logged |
| DB rollback | Business transaction rolls back | Committed success not logged |
| DB success | Outbox in same transaction | Durable event intent before publish |
| Provider timeout | May have executed | UNKNOWN, reconciled |
| Duplicate publish | Ack lost | Idempotent sink/dedup |
| Out-of-order arrival | Event B arrives before A | Causal refs/source order preserved |
| Unregistered action | AOP annotation missing | Coverage test fails |
| Native SQL | Bypasses JPA listeners | Domain/control-plane audit still captures |
| Scheduled job | Non-HTTP request | Trusted workload audit works |
| Multiple recipients | Share to guests/named users | Accurate audience scope ref |
| Label downgrade | Approved v3, content v4 | Re-evaluated; stale approval blocked |
| Deletion event | Dispatched only | Outcome not VERIFIED |
| Deletion verified | One target unresolved | Overall PARTIAL |
| Audit reader | Searches/exports case | Meta-audited without recursive explosion |

### 29.4. Durability and completeness

| Test | Scenario | Expected |
| --- | --- | --- |
| Producer crash before commit | DB rollback | No false committed event |
| Producer crash after commit | Outbox pending | Publisher resumes |
| Queue unavailable | Audit-critical action | Proper deny/defer/durable buffer policy |
| Queue full | Flood of deny events | Critical audits protected, alert/backpressure |
| Collector restart | Events in durable queue | No unreported loss |
| Schema incompatible | Parser cannot read | Safe quarantine + coverage alert |
| DLQ retention | Quarantined event pending | Owner/TTL and protection |
| Consumer retry | Duplicate `eventId` | Persisted once or logically deduped |
| Event missing | Sequence gap | Detected + reconciled |
| Unsampled trace | Trace dropped | Critical audit still present |
| Heartbeat passes | Specific route audit missing | Coverage test detects |
| Metrics zero | Collector disconnected | Coverage UNKNOWN, not zero events |
| WAN outage | Delayed ingestion | `occurredAt`/`observedAt` distinguished |
| Business ledger differs | Privileged action lacks audit | Gap alert |
| Outbox publisher stuck | Backlog grows | SLO alert and runbook |

### 29.5. Integrity and access controls

| Test | Condition | Expected |
| --- | --- | --- |
| Producer tries DELETE | Audit table history | Permission denied |
| Audit viewer crosses tenant | Query targeting another tenant | Denied and attempt audited |
| Admin modifies event | Checkpoint unchanged | Mismatch detected |
| Attacker recomputes chain | Independent checkpoint persists | Divergence detected |
| Signing key changed | Rotation at boundary | Historic signatures verify with key version |
| Signing key leaked | Integrity guarantee suspect | Incident, rotate and assess scope |
| Event omitted before hash | Producer bug | Independent coverage controls detect |
| Canonical serialization changed | JSON library upgrade | Compatibility tests/checkpoints |
| Clock skew | Unusual event order | Correlation/sequence and drift monitoring |
| Restore old audit DB | Missing recent events | Reconciled against authoritative checkpoint/source |
| Privileged audit export | Break-glass actor | Approval/TTL/meta-audit |
| Retention expiry | Archive segment with hold | Held records not deleted |
| Retention policy altered | Admin config change | Independent alert and approval |
| Storage ACL broadened | SIEM public access | Blocked/detected, incident response |
| Audit event replay | Archived restore | Provenance preserved, no duplicate alerts |

### 29.6. Positive tests

Security is not measured solely by blocked scenarios. Prove that:

- Learners viewing their own profiles succeed as authorized.
- Assigned instructors view authorized classes.
- Data owners downgrade `public-approved` documents via the right workflow.
- Partners receive purpose-approved aggregates without seeing raw grades.
- Retried audit workers still store integrity-protected events.
- Auditors open authorized cases without viewing unrelated cases.
- System restores preserve integrity/checkpoints within scope.
- Retention expiry processes segments lacking holds accurately.

### 29.7. Synthetic fixtures

```yaml
audit_acceptance_fixture:
  producer_ref: synthetic-learning-api
  tenant_ref: SYNTH-TENANT-07
  actors:
    - SYNTH-INSTRUCTOR-A
    - SYNTH-INSTRUCTOR-B
    - SYNTH-LEARNER-101
    - SYNTH-REPORTER-BOT
  assets:
    - ref: SYNTH-GRADES-C07
      classification: CONFIDENTIAL
    - ref: SYNTH-CATALOG-C07
      classification: PUBLIC_APPROVED
  checks:
    - authenticated_actor_verified
    - cross_tenant_export_denied
    - authorized_catalog_access_allowed
    - raw_credentials_absent
    - outbox_durable_after_restart
    - signature_checkpoint_verifies
    - tampered_event_fails_integrity
    - lost_event_gap_detected
    - unauthorized_audit_read_denied
    - retention_hold_blocks_expiry
```

Use only synthetic data and fake credentials in tests; never copy production passwords, API keys, or learner records into CI artifacts to test log redaction.

### 29.8. Test evidence must be honest

A unit test confirming `auditWriter.emit()` was called does not prove an event persisted. Combine:

1. Unit tests for event schemas/allowlists.
2. Integration tests for transactions/outboxes/brokers/sinks.
3. End-to-end tests of critical actions and expected audit trails.
4. Negative tests for missing/duplicate/late/malformed events.
5. Security tests for tenant/actor spoofing and query/export permissions.
6. Tamper/canonicalization/restore tests.
7. Post-deploy synthetic canaries and coverage monitoring.

Never report 100% audit completeness from code coverage or a single happy-path test.

## 30. Common misconceptions

| Misconception | Why it is wrong | How to handle it |
| --- | --- | --- |
| “Logging every request gives an audit.” | Lacks actor/resource/policy/outcome | Event taxonomy per critical actions |
| “HTTP 200 means it was authorized.” | Authorization may have been bypassed | Record policy decision and actual outcome |
| “Client-sent `actorRef` is trustworthy.” | Easily spoofed | Trusted authentication/workload identity |
| “Logging full requests aids investigation.” | Duplicates PII, passwords, and tokens | Allowlist + protected evidence refs |
| “Hashing user IDs makes them anonymous.” | Stable identifiers remain linkable | Classify metadata and restrict access |
| “A trace ID is enough.” | Traces are sampled, not actor authority | Dedicated audits; traces only for correlation |
| “One hash makes the trail immutable.” | Editors can recompute hashes | Independent checkpoints, keys, SoD |
| “Hash chains prove no events are missing.” | Uncreated events are absent from the chain | Coverage reconciliation |
| “Kafka ack means the audit persisted.” | Ack covers only one hop | Distinguish enqueue/persist/verify |
| “Outboxes guarantee exactly once.” | Retries create duplicates | Idempotent sinks + `eventId` |
| “No audit event means no action occurred.” | Gaps, outages, or bypasses may exist | `UNKNOWN` coverage and independent checks |
| “Timestamps determine true order.” | Clock skew/queue delays occur | Sequences and causal refs |
| “JPA auditing covers all access.” | Misses READ/EXPORT and non-JPA paths | Domain/control-plane audits |
| “Producer INSERT-only is absolute WORM.” | Admins/owners still hold rights | Protected storage + checkpoints |
| “Audits hold no PII since emails are masked.” | Opaque IDs/times remain linkable | Privacy/retention/least privilege |
| “Security gets to keep logs forever.” | Over-retention carries risk | Purpose-based retention/holds |
| “Every alert is an attack.” | False positives/business events | Evidence-based investigation |
| “Closing a case proves no leak occurred.” | Coverage and copies may be incomplete | Scoped findings and limitations |

## 31. Frequently asked questions

**Q1. How does an audit trail differ from application logs?** Audit trails account for actor/action/resource/policy/outcome with durability, integrity, and access/retention controls. Debug logs may lack those elements and must not replace audits.

**Q2. Should every HTTP request body be logged?** No. Raw bodies can contain passwords, PII, and tokens; record only purposeful metadata and protect special evidence separately.

**Q3. Should denials be logged?** Yes for security-significant actions, though a denied attempt alone neither proves an attack nor proves data was returned.

**Q4. Is a trace ID an identity?** No. Trace IDs only correlate processing and can be influenced by client/trace contexts; actor identity must come from verified authentication.

**Q5. Does SHA-256 on events prevent tampering?** Hashes can be recomputed. You need protected checkpoints, signing keys, SoD, and reconciliation for missing events.

**Q6. Does HMAC on user IDs make events anonymous?** Not automatically: deterministic digests stay linkable and key holders can match them. Audit metadata still needs classification/retention.

**Q7. Is Spring Data JPA auditing sufficient?** No. CreatedBy/UpdatedBy help, yet miss reads, denied requests, exports, policy decisions, and cloud actions.

**Q8. When is an event considered “stored”?** Define the durability/ack boundary of the authoritative audit store; a queue ack does not equal sink persistence.

**Q9. Should we fail closed when the audit sink is unavailable?** For privileged exports/overrides you may need to deny/defer or use durable buffers per policy. Never apply one default blindly without weighing availability.

**Q10. Are duplicate audit events two separate actions?** Not necessarily. At-least-once retries create duplicates; use `eventId`/`operationRef` and business state to tell them apart.

**Q11. Are timestamps enough to order events?** No: clock skew and async queues exist. Use sequences/correlation and separate `occurredAt`/`observedAt`.

**Q12. If audits show no exports, can we state none happened?** Only within verified coverage; if gaps exist, reconcile business/provider evidence and note `UNKNOWN`.

**Q13. Should old/new classifications be recorded?** Yes, per the change-event contract alongside asset version/actor/reviewer, without raw content.

**Q14. Should raw signed URLs be written into a SIEM?** Avoid bearer URLs and query signatures; use an authorized `issuanceRef`/scope/expiry.

**Q15. Do audit data need retention and deletion?** Yes. Define legal/contractual/purpose bases, holds, and copies, keeping minimal metadata separate from raw evidence.

**Q16. Why audit access to the audit?** Because trails reveal user behavior and investigative details; scope search/export and break-glass audits to avoid recursion.

**Q17. Does a collector signature prove a user signed the event?** No. It proves the signer/key signed the bytes; actor attribution requires separate identity provenance.

**Q18. How to respond when events contain PII/secrets?** Stop the source from writing more, restrict copies, rotate secrets if needed, handle per retention/incident rules, and add negative tests.

**Q19. Is an audit alert a confirmed incident?** No; investigate, correlate, rule out false positives, and weigh evidence.

**Q20. Can audits alone prove no data leaked?** No. Audits depend on scope, completeness, trust boundaries, and retention; cross-check real permissions and independent sources as appropriate.

## 32. Applied exercises

A learning platform runs Spring Boot, PostgreSQL, Redis, object storage, Kafka, a SIEM, a data warehouse, and an aggregate-report partner. Data includes `learner_profiles`, `assessment_results`, `verification_documents`, `support_tickets`, and `completion_reports`, labeled `PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED`.

### 32.1. Event and data design

1. Distinguish audits, application logs, metrics, traces, and security alerts.
2. Diagram request -> authorization -> mutation -> audit outbox -> sink.
3. Design an audit schema for `DATA_ACCESS_DENIED`.
4. Design events for `DATA_EXPORT_APPROVED` and `EXPORT_ARTIFACT_CREATED`.
5. Separate actor, subject, tenant, and on-behalf-of in a support workflow.
6. Explain why client-supplied `actorRef` is untrustworthy.
7. Design an event for relabeling CONFIDENTIAL -> INTERNAL with old/new labels.
8. Record verified actor, policy, purpose, and outcome without raw PII.
9. List five data items that should not be written to audits.
10. Test log injection with newline strings and verify structured parsing.
11. Explain why a hashed learner ID can still be personal data.
12. Design `schemaVersion` and an event contract for batch exports.
13. Design audits separating named-partner shares from public-link issuance.
14. Design separate events for deletion requests, target execution, and verification.
15. Design audits for viewing/exporting audit evidence itself.

### 32.2. Integrity, durability, and distribution

16. Describe hash chains and requirements for independent checkpoints.
17. Explain why hash chains do not prove events were never omitted.
18. Design key rotation for signed checkpoints.
19. Design monitoring for missing sequences.
20. Design a transactional outbox alongside DB mutations.
21. Explain at-least-once delivery and idempotency when broker acks drop.
22. Create a test where the producer crashes post-DB-commit before publishing.
23. Design a failure policy when the audit sink cannot serve a RESTRICTED export.
24. Build a test for queue backlogs and DLQs holding malformed events.
25. Compare `occurredAt` vs. `observedAt` under clock skew.
26. Design correlation across `requestRef`, `operationRef`, and `eventId`.
27. Explain why OpenTelemetry sampling is insufficient for audit-critical events.
28. Create a test where native SQL bypasses DB triggers/JPA listeners.
29. Design a restore rehearsal for the audit DB and integrity checkpoints.
30. Design an alert when the data source mutates while the audit stream is silent.

### 32.3. Governance, investigation, and operations

31. Build a RACI across producers, audit admins, reviewers, data owners, and key custodians.
32. Design audit query permissions by tenant and case scope.
33. Design break-glass access with approval/expiry/post-access review.
34. Propose retention/disposition for authentication, export, and incident evidence.
35. Separate raw evidence vaults from audit metadata indexes.
36. Handle a deletion request when audit events still contain `subjectRef`.
37. Design audits for changing retention policies or signing keys.
38. Build an investigation timeline for “who exported C-07 grades?”.
39. Distinguish policy ALLOW, export CREATED, provider SUBMITTED, and delivery VERIFIED.
40. Identify what cannot be concluded from an HTTP 200.
41. Design a dashboard showing dropped events, lag, gaps, and signature failures.
42. Distinguish alert matches from confirmed unauthorized access.
43. Design a procedure for a 10-minute collector outage.
44. Plan response if an API token was written into the SIEM.
45. Explain why audit accesses via support tickets also need retention.

### 32.4. Synthetic mini-lab

1. Create two fake actors `SYNTH-INSTRUCTOR-A` and `SYNTH-INSTRUCTOR-B`.
2. Create synthetic assets: PUBLIC catalog and cross-tenant CONFIDENTIAL grades.
3. Emit events for one authorized read and one denied read.
4. Record policy decision and execution outcome as two clear stages.
5. Verify the JSON schema omits emails/OTPs/access tokens.
6. Write a DB mutation with an outbox row; simulate publisher restart and dedup.
7. Modify a persisted event and verify integrity mismatch against the checkpoint.
8. Omit an event at the producer and show a hash chain alone misses it, then catch it with a coverage test.
9. Have a cross-tenant user query the trail and expect DENY.
10. Simulate a sink outage, mark `UNKNOWN` coverage, and test recovery.
11. Test retention expiry while a synthetic hold remains active.
12. Export an investigation report containing only safe refs, findings, and known limitations.

### 32.5. Grading criteria

A strong solution must **clarify request/decision/outcome semantics**, separate actor and subject, build trusted event schemas, avoid logging raw PII, provide transactional/reliable capture and gap detection, ground integrity checkpoints in a threat model, enforce case/tenant viewing permissions, handle retention/holds, and include positive/negative tests. Never report “audit complete” while producer/collector coverage remains unknown.

## 33. Rollout and continuous operations

### 33.1. Risk-based rollout

A practical roadmap:

1. **Inventory:** List critical actions and all entrypoints (HTTP, batch, admin consoles, native SQL, Kafka, cloud).
2. **Data contract:** Design event types, required fields, forbidden fields, schemas/versions, and owners.
3. **Trust:** Prove actor/tenant/resource/purpose come from trusted contexts.
4. **Durability:** Integrate outboxes/durable queues/sinks and idempotency at proper stages.
5. **Privacy:** Enforce allowlists, redact at source, verify SIEM/alerts/exports.
6. **Integrity:** Protect write permissions, keys/checkpoints, and tamper resistance per threat model.
7. **Controls:** Enforce RBAC/ABAC, tenant isolation, case access, retention, and holds.
8. **Testing:** Run negative/positive end-to-end, gap/replay/restore/forgery tests.
9. **Pilot:** Measure event volume, lag, completeness, false-positive alerts, and privacy overhead.
10. **Operate:** Monitor drift, sign-offs, runbooks, periodic reviews, and incident escalations.

Never mark a rollout successful merely because the sink holds data. **Prove every critical action emits contract-compliant audits and prohibited fields stay absent.**

### 33.2. Quality gates on code changes

A pull request adding `ExportLearnerGrades` should check:

- Resource/action classification and business purpose.
- Policy invocation and event taxonomy.
- Safe event schema, no raw DTO/logging.
- Denied/success/failure/unknown branches.
- DB commit and outbox atomicity when sharing a transaction.
- Producer identities and tenant boundaries.
- Retry/idempotency and audit queue behavior.
- Tests covering non-controller entrypoints.
- Performance/backpressure and protected evidence access.

### 33.3. Adding cloud/SaaS providers

Never assume provider logs equal application audits. Identify:

- Control-plane events supported by the provider.
- Actor attribution on resource actions.
- Delivery/retention/availability guarantees.
- Scope, IAM, and granularity of audit data.
- Actions the provider does not log.
- Export capabilities to protected sinks.
- Limitations during recovery/reconciliation.

### 33.4. Degraded mode

If the sink suffers an outage:

- Know which critical actions must deny/defer/queue per policy.
- Record coverage windows and owner responsibilities.
- Never let in-memory buffers overflow silently.
- Never write raw payloads to debug consoles “temporarily”.
- Reconcile from durable sources upon recovery.
- Conclude verified only when evidence covers the scope.

### 33.5. Review triggers

| Trigger | What to re-examine |
| --- | --- |
| Sensitive field/entity added | Event schema and privacy allowlist |
| Classification/purpose changed | Data category audits/retention |
| Identity provider changed | Actor/delegation provenance |
| Spring Security/SDK upgraded | Authentication listener/AOP coverage |
| Broker/SIEM changed | Delivery/ack semantics and data retention |
| Storage/key management changed | Integrity, restores, key availability |
| Export/partner integration changed | Recipient/delivery evidence coverage |
| Incident/postmortem | Missing events, false attribution, PII exposure |

An audit component is never “set once and forget”; data flows evolve continuously, and the audit itself can become a risk source if ungoverned.

## 34. Audit trail implementation checklist

### A. Purpose, coverage, and event contracts

- [ ] Identified critical actions by data classification, purpose, and risk.
- [ ] Event taxonomy and owners defined for authn, authz, classification, masking, sharing, export, deletion, and audit access.
- [ ] Inventoried HTTP, scheduled jobs, admin operations, native SQL, storage/cloud APIs, and external connectors.
- [ ] Event contracts clearly define request, decision, execution, delivery, and verification.
- [ ] Actor, resource, tenant, action, time, and policy/decision/outcome fields included where needed.
- [ ] `schemaVersion` and semantic compatibility strategy defined.
- [ ] Expected coverage and missing/late-event reconciliation in place.
- [ ] Trace sampling or HTTP access logs not treated as a complete audit-critical trail.
- [ ] `UNKNOWN` coverage distinguished from zero events.

### B. Identity, authorization, and scope

- [ ] Actor identity comes from verified authn/workload context, never trusting arbitrary headers/bodies.
- [ ] Actor, subject, delegated on-behalf-of, and service accounts separated.
- [ ] Tenant/`resourceRef`/classification taken from trusted sources.
- [ ] Policy decisions evaluated per actor/action/resource/purpose.
- [ ] Tested for BOLA/IDOR, cross-tenant access, and failed authorizations.
- [ ] Audits cover classification downgrades, public shares, DLP overrides, and privileged role grants.
- [ ] Actual outcomes/verification recorded; never inferred from ALLOW alone.

### C. Data minimization and privacy

- [ ] Event fields allowlisted; raw requests/responses/DTOs/entities never serialized.
- [ ] Passwords, OTPs, tokens, private keys, or signed URLs never logged.
- [ ] Raw learner grades, documents, free-text notes, and emails excluded when unneeded.
- [ ] Error logging uses reason codes, never dumping SQL bind values.
- [ ] Audit refs, IPs/times/tenant IDs classified with proper retention.
- [ ] PII excluded from OpenTelemetry baggage, spans, or high-cardinality metric tags.
- [ ] Raw evidence kept in a separately permissioned vault with justification, not mixed into SIEM.
- [ ] Alerts/tickets/exports never copy matched secrets or raw payloads.
- [ ] Negative tests cover redaction, nested JSON, files, and exception paths.

### D. Delivery, completeness, and integrity

- [ ] Durable audit strategy exists for every critical action (outbox/queue or equivalent).
- [ ] Checked DB commit vs. event persistence, retries, and rollbacks.
- [ ] `eventId`, `operationRef`, and deduplication/idempotency implemented.
- [ ] Producer/collector/sink acknowledgment boundaries defined.
- [ ] Backpressure, queue lag, DLQs/quarantine, and schema errors monitored.
- [ ] Fail/defer/buffer policies defined by risk tier when sinks are unavailable.
- [ ] Independent checks detect missing events prior to hashing.
- [ ] Append-only permissions, privileged-access monitoring, and SoD enforced.
- [ ] Tamper evidence/checkpoints/key management aligned with threat model.
- [ ] Tested canonicalization, event modification, deletion, replay, and key rotation.
- [ ] Time sync, `occurredAt`/`observedAt`, stream ordering, and correlation implemented.
- [ ] Hash chains never claimed to guarantee absolute completeness/non-repudiation.

### E. Storage, access, retention, and evidence

- [ ] Producers lack permissions to modify/delete audit history.
- [ ] Audit readers scoped by role/case/tenant; break-glass access time-limited.
- [ ] Viewing/exporting audit evidence appropriately meta-audited.
- [ ] Audit stores, archives, SIEMs, and backups enforce IAM/encryption/retention.
- [ ] Policies cover deletion requests/holds on audit metadata.
- [ ] Copies checked across alerts, tickets, dashboards, exports, and backups.
- [ ] Procedures expire partitions/segments without breaking holds or integrity chains.
- [ ] Restore rehearsals/checkpoint reconciliation practiced.
- [ ] Incident evidence maintains chain of custody and scope without unnecessary raw copies.
- [ ] Audits never repurposed for marketing/profiling outside approved purpose.

### F. Testing and operations

- [ ] Unit tests cover event schemas, unsafe-field rejection, and normalized errors.
- [ ] Integration tests cover transactions/outboxes/brokers/sinks.
- [ ] End-to-end tests cover privileged actions across allow/deny/fail branches.
- [ ] Tested actor/tenant spoofing, privilege escalation, and audit query isolation.
- [ ] Tested queue outages, duplicate events, late arrivals, and missing events.
- [ ] Tested tampering/independent checkpoints/restore integrity.
- [ ] Tested AOP/JPA/native SQL/batch paths so audits are never skipped.
- [ ] Synthetic canaries and coverage/lag/drop/gap metrics active.
- [ ] Incident runbooks exist for audit gaps, PII leaks, and signing key compromises.
- [ ] Owners, escalations, and review schedules defined for provider/data-flow/policy changes.
- [ ] Investigation conclusions state **available evidence, gaps, and what cannot yet be confirmed**.

## 35. Takeaways

**An audit trail is not “log as much as possible,” but an evidence system verifying who requested, was allowed or denied, executed, and observed what on which data category and scope.** Audits require trusted identity/resource/purpose contexts, minimal event schemas, durability, integrity protection, least privilege, and retention—without turning traceability into an excuse to store raw personal data or secrets indefinitely.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, a memorable design sequence is: **inventory sensitive data and actions -> define audit purpose and event taxonomy -> verify actor/tenant/resource from trusted sources -> separate decision, execution, and verification -> record only safe metadata per schema version -> ensure durable delivery and detect missing events -> protect with append-only/SoD/checkpoints and independent checks -> enforce viewing permissions and manage retention/holds -> investigate with evidence while disclosing gaps and limits -> re-test when data flows change**.

Success is not measured in gigabytes of logs or higher alert counts, but in **the ability to answer critical questions accurately, capture mandatory actions within verified scope, detect altered or missing evidence, and minimize unnecessary sensitive data created by the audit itself**.

**Guided references:** OWASP Logging Cheat Sheet, Authorization Cheat Sheet, and Data Protection principles; NIST SP 800-53 (audit and accountability, access controls, system integrity) and NIST Privacy Framework; OpenTelemetry documentation on logs/traces/context propagation; PostgreSQL documentation on transactions/MVCC/role permissions, Spring Security/Spring Boot/Spring Data Auditing, and deployed broker/SIEM/object storage systems. JSON, YAML, SQL, Java, Mermaid examples, synthetic IDs, and policy assumptions in this lesson **are solely for learning**, not production configurations or compliance proof. Verify product versions, ack/retention semantics, laws/contracts, threat models, and real permissions before deployment.
