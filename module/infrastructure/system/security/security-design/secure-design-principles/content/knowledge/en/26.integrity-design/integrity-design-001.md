# Integrity objective in design

## 1. The gradebook wasn't leaked, yet it can still be wrong

A learning platform serving multiple schools has an automated grading feature. Instructors allow workers to write draft scores into the database; afterwards, an authorized person approves and publishes them. The system has enabled TLS for APIs, encrypted data at rest in storage, and hidden scores from unauthorized viewers.

However, the following incidents can still occur:

1. A partner resends the same webhook; the worker adds bonus points **twice**.
2. A user belonging to School A changes `submissionId` to modify School B's grade.
3. Two instructors edit the same record simultaneously; the later operation accidentally overwrites the earlier change.
4. A `PUBLISHED` record is updated directly via a maintenance script bypassing the workflow.
5. A report file is modified after creation, but the download path does not detect it.
6. The database fails mid-way between two steps, leaving the `APPROVED` status inconsistent with the recorded score.

There is not necessarily an information leak: this is first and foremost an **integrity failure**. A system can keep data confidential very well and still **accept invalid changes, lose valid updates, repeat operations, or distribute tampered information**.

An **integrity objective in design** defines **what must always hold true for data, state, decisions, and outputs**, who is permitted to make that change, when it can be changed, how to prove origin/freshness, and how to prevent–detect–recover when a violation occurs.

This topic belongs to the **Integrity design** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. It helps apply **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identify trust boundaries, reduce the attack surface, and evaluate architectural decisions **before deployment**.

### Learning objectives

After this lesson, you can:

1. Write **measurable, testable** integrity objectives for a specific asset and data flow.
2. Distinguish **byte integrity**, **authenticity/provenance**, **freshness**, **transactional consistency**, and **business correctness**.
3. Identify trust boundaries where a change or message can lose authority and how to place PEP/validation.
4. Choose appropriately among **hash, HMAC, digital signatures, TLS, transactions, constraints, optimistic concurrency, idempotency, and audit**.
5. Design HTTP, webhook, queue, worker, DB, object storage, and software supply-chain flows with scoped integrity controls.
6. Test unauthorized modification, replay/duplication, out-of-order delivery, TOCTOU, partial failures, stale data, and post-incident recovery.

## 2. "Integrity" is a set of multiple goals, not a single checkbox

At a conceptual level, integrity is protecting data and state from **unauthorized, rule-violating, or undetected** modifications. In a real system, it is necessary to state clearly **which property** is being protected.

| Aspect | Design question | Example with gradebook |
| --- | --- | --- |
| **Authorized modification** | Can only an authorized principal modify it? | Only the assigned instructor can edit draft scores |
| **Value correctness** | Does the value satisfy correctness constraints? | Score within the defined scale; `NaN` is rejected |
| **State consistency** | Do records and states preserve invariants? | A `PUBLISHED` grade has a valid approval |
| **Completeness** | Are any fields, rows, events, or transaction parts lost? | Report includes all students within the approved scope |
| **Authenticity/provenance** | Is the data truly from the expected source? | Webhook from a registered partner |
| **Freshness** | Is the data/authorization still valid? | Do not use a revoked `ALLOW` decision |
| **Ordering** | Is the application order correct? | Grade first, then publish; do not apply an old event over a new one |
| **Uniqueness/idempotency** | Can an action be applied multiple times? | The same webhook does not add points twice |
| **Detectability** | Can unauthorized modification be detected? | Report checksum/manifest and protected audit trail |
| **Recoverability** | Can a verified state be restored after failure? | Restore consistent records and events |

Not every system needs **absolute guarantees** for every aspect. For example, an analytics stream counting views may tolerate slight delays and minor duplicates, whereas grade publication decisions or tuition payments may require strict invariants. An integrity objective must specify **severity, scope, and evidence**.

## 3. Integrity, confidentiality, and availability are related yet distinct

The three properties are often discussed together:

- **Confidentiality:** only authorized parties know the contents.
- **Integrity:** content/state/source is accurate and has not been altered contrary to rules.
- **Availability:** the system and data can be used when needed.

For instance, a report is thoroughly encrypted in storage, yet a worker writes a score to the wrong class: confidentiality may still hold, but integrity is broken. Conversely, data is unaltered while the DB goes down: that is an availability issue.

### Cross-cutting effects must be considered

| Control | What does it help with? | What does it fail to guarantee on its own? |
| --- | --- | --- |
| Storage encryption | Protects data confidentiality at rest | Valid business values; preventing authorized users from writing wrong values |
| TLS with proper endpoint verification | Protects the channel and traffic integrity per hop | Per-record user authorization |
| Database backup | Recovers from data loss/corruption | That the backup was taken from a valid state |
| Checksum | Detects byte differences against a reference value | Trusted reference source; authorization to modify data |
| Audit logging | Provides an investigation trail | Preventing forbidden operations; preventing log tampering |
| Role-based access | Limits classes of actions | Per-object/per-tenant authorization accuracy |

**Integrity objectives must be stated independently**, then coordinated with confidentiality and availability goals; enabling HTTPS or "having a database" must not be treated as a sufficient answer.

## 4. Select assets and define "correct" state

Before choosing HMAC or an SQL transaction, ask: **what must always be true?**

| Asset | Expected state or rule | Violation |
| --- | --- | --- |
| Submission | Received content is bound to the right student, class, and attempt | Misattributed owner or untracked file replacement |
| Draft grade | Only authorized action; within grading scale and version | Cross-tenant write, lost update |
| Published grade | Has approval, follows workflow and revision | Worker directly mutates a published record |
| Export report | Generated from the defined dataset/scope/version | Missing records, wrong tenant data |
| Webhook result | Valid source, valid job, single result applied properly | Replay or job spoofing |
| Permission/policy | Permissions only change through an authorized flow | User self-elevates role |
| Audit trail | Contains all required events and cannot be silently altered | Erasing traces after tampering with a grade |
| Deployment artifact | Matches approved content, trusted build source | Deploying an image different from the approved build |
| Backup | Restores consistent data within chosen RPO/RTO | Restoring mismatched grades and approvals |

### Expressing the objective in verifiable form

A weak statement:

> "Grade data must have integrity."

A strong statement:

> "Every change to `grades.score` must originate from an authenticated actor/workload granted `grades.edit` on the exact grade/course/tenant, adhering to `DRAFT` state, 0–100 scale, and current version; on denial, no row, event, or report is modified; valid changes are audited per policy."

The strong statement identifies **asset, actor, action, scope, invariant, ordering, and evidence**. Only this serves as actionable input for design and testing.

## 5. Trust boundaries: where does data change meaning?

A grading request traverses multiple components:

```mermaid
flowchart LR
    U["Browser: submission/request only"] --> A["API: authn + validate"]
    A --> J[("Job store: authoritative job and scope")]
    A --> Q[("Queue: jobId/eventId")]
    Q --> W["Grading worker: PEP, idempotency"]
    W --> P["Partner: grading service"]
    P -->|"Webhook with origin proof"| H["Webhook API: verify + business PEP"]
    H --> DB[("Grade DB: constraints, transaction")]
    DB --> R["Report service: scoped export"]
    R --> S[("Private storage: manifest/checksum")]
```

Each arrow represents **a distinct data and authority contract**:

1. The browser proposes a submission; it does not self-prove owner or tenant.
2. The API verifies identity and loads the authoritative resource before creating a job.
3. The queue only delivers messages; it does not prove the worker is allowed to edit arbitrary grades.
4. The partner can prove the webhook's origin, but that does not prove it is authorized to modify the job.
5. The worker writing to the DB must preserve state, authorization, version, tenant, and transaction boundaries.
6. Reports must declare snapshot, scope, and output verifiability.

**Key design point:** when crossing a boundary, self-asserted values (`tenantId`, `isApproved`, `score`) must never be treated as verified fact merely because they passed through an internal service.

## 6. Threat model for integrity

Adversaries or faults are not limited to external Internet attackers. Consider all of the following:

- A legitimate user **exceeding authorization** on another class, submission, or tenant.
- A compromised workload or leaked credential using overly broad service permissions.
- An authenticated partner submitting results for an **unassigned job**.
- Duplicate, delayed, or out-of-order messages, or reprocessed messages on consumer restart.
- Races between two editors, or between approval and a background job.
- Maintenance scripts, migrations, or operators mutating the DB directly in error.
- API validation existing only in the frontend, while the backend accepts unexpected fields.
- Stale caches, reads from lagging replicas, or tampered logs or backups.
- Swapping an artifact or dependency between approval and deployment.
- Hardware faults, process crashes, partial commits, or storage corruption.

### High-level risk–control–verification overview

| Risk | Primary control | Evidence |
| --- | --- | --- |
| Wrong actor/resource edit | PEP, object-level authz, DB scope | Cross-tenant negative tests |
| Invalid score | Validation + domain + CHECK constraint | Input boundary/property tests |
| Lost update | Version/concurrency control | Two-writer race test |
| Webhook replay | Event uniqueness + job state/version | Duplicate/reorder tests |
| Signed-but-wrong-job | Provenance + business authorization | Valid signature, unauthorized job |
| Partial commit | Transaction/outbox/saga per semantics | Crash/fault injection |
| Storage file altered | Protected manifest/digest/signature | Tamper detection test |
| Audit deleted/altered | Access control + tamper evidence + retention | Privileged-adversary scenario |
| Bad/corrupt backup | Verified backup + restore drill | Recovery and reconciliation |
| Tampered build | Artifact digest/signature/provenance + gate | Deploy wrong digest test |

## 7. Four layers of control: prevent – detect – contain – recover

Do not rely on a single mechanism:

| Layer | Objective | Examples |
| --- | --- | --- |
| **Prevent** | Block rule-violating changes | Authorization PEP, schema validation, CHECK/FK, DB grants, transaction |
| **Detect** | Identify discrepancies or violations | Hash with trusted reference, reconciliation, audit, version mismatch |
| **Contain** | Limit blast radius and scope of change | Least privilege, tenant isolation, job scope, quarantine |
| **Recover** | Restore a trustworthy state | Verified restore, replay from valid events, correction workflow |

A **matching hash** does not prove authorized modification; an **authorization ALLOW** does not prove the new value is valid; a **backup** does not prevent an invalid state from being written. The layers complement one another.

### Alignment with secure design principles

- **Secure defaults:** undeclared action/field/state → deny writes.
- **Complete mediation:** every sensitive write/read path checks appropriate permissions and invariants.
- **Least privilege:** workers only write assigned data types/jobs; DB accounts are not admin by default.
- **Defense in depth:** use case + domain + DB + storage/audit.
- **Fail secure:** when proof of authority/integrity is missing → deny or quarantine, never skip checks.
- **Economy of mechanism:** use standard supported primitives; avoid inventing custom signature/hash protocols.

## 8. Byte-level integrity differs from business correctness

Two messages can be completely intact byte-for-byte while their business meaning remains unauthorized.

```json
{
  "jobId": "job-of-school-b",
  "score": 100,
  "isApproved": true
}
```

A valid partner signs the message above. The server verifies the signature as valid. That indicates **the message was not altered outside the signing mechanism and came from the key holder** per the protocol. It **does not prove** the partner was assigned `job-of-school-b`, that a score of 100 is valid against the rubric, or that the `isApproved` field carries authority.

### Two distinct questions

1. **Cryptographic integrity:** within the mechanism's scope, were the bytes protected against undetected modification?
2. **Semantic/business integrity:** does the request have the right actor/action/resource/state/version/rules?

The design must verify **both when required**, in the proper order, before mutating the DB or emitting a business outcome.

## 9. Hash: detects differences, does not self-prove who created it

A cryptographic hash like SHA-256 maps content to a digest. It can help detect file modification **if the reference digest is independently protected and retrieved from a trusted source**.

```text
Original report bytes -> SHA-256 -> expectedDigest
Downloaded bytes      -> SHA-256 -> actualDigest

actualDigest == expectedDigest
  -> Bytes match the reference digest
  -> Does NOT self-prove an authorized creator
```

### Common pitfalls

- Placing the file and `.sha256` file in the same bucket with identical write permissions: an attacker can modify both.
- Hashing raw JSON when parties serialize field order/encoding differently, causing verification mismatches.
- Using a hash to "sign" data without a key or trust root.
- Treating a simple checksum (CRC, length) as protection against active tampering by an attacker.
- Using a hash to verify webhook origin: any party knowing the payload can compute that hash.

### Proper usage

Hashes are suitable for content verification, addressing artifacts by digest, detecting copy/storage errors, and forming part of a manifest that is signed or protected by an authoritative mechanism. When **origin verification** or protection against active tampering is needed, add **HMAC/digital signatures/trusted digest distribution paths** per the threat model.

## 10. HMAC: authenticating messages when two parties share a secret

HMAC uses a shared secret and a cryptographic hash function to compute/verify a message authentication code. A webhook can use HMAC so the receiver detects payload tampering and verifies the sender possesses the shared key.

### Proper contract

- **Secret** is provisioned per integration/partner, stored securely, rotatable, and revocable.
- **Signed bytes** must be precisely defined, covering critical protocol fields/bindings.
- The receiver verifies over the **raw request body** according to the published rules, rather than parsing and arbitrarily re-serializing if the protocol specifies raw bytes.
- Include **request timestamp, event ID/nonce, or anti-replay mechanism** to the appropriate level.
- Signature/MAC is compared using a timing-leak-resistant comparison provided by an appropriate library.
- After HMAC verification, the system still checks **whether the partner is authorized for the job and tenant**.

### Limitations

Because both parties share the secret, HMAC generally does not provide non-repudiation between them: the receiver can also compute a valid MAC. If one secret is shared across all partners, one compromised partner can impersonate many others.

**A valid HMAC does not mean `score=100` conforms to the rubric or that the webhook arrived at a valid business time.**

## 11. Digital signatures: protecting provenance with public/private keys

One party signs content with a private key; the receiver verifies with the corresponding public key bound to an identity via a **trust policy**. This mechanism is useful for signed artifacts, release manifests, certain webhooks, or certificates when the model fits.

### Points to verify

| Requirement | Question |
| --- | --- |
| Trust anchor | From which source is the public key/issuer obtained? |
| Identity | Which key represents which service/partner? |
| Scope | Is the key holder authorized to sign this type of artifact/event? |
| Signed bytes | Does the signature cover payload, version, resource, action, timestamp? |
| Verification | Are algorithms, encoding, key ID/rotation, and claims handled properly? |
| Freshness | Is replay or reuse of old signed payloads prevented? |
| Revocation | How are revoked keys handled? |
| Business policy | Is the signed content valid under current state/business rules? |

A container image with a valid signature from a trusted signer **does not self-prove the code is vulnerability-free**. A signed report from a grading service **does not self-prove the underlying source data was correct**.

### Separating responsibilities

- **Cryptographic verification:** technical check using allowed keys/algorithms.
- **Identity/provenance mapping:** is the key or certificate authorized to sign for this purpose?
- **Business authorization/validation:** are the state/object/action of the content valid?

## 12. TLS: protects the channel, does not save messages across other hops

Properly configured TLS protects traffic integrity between **two TLS endpoints on a single hop**. A real architecture may look like:

```text
Browser --TLS1--> Gateway --TLS2/mTLS--> Grades API
Grades API --TLS3--> Broker --TLS4--> Worker
Worker --TLS5--> Database
```

Each TLS hop must properly verify the peer per policy; an endpoint terminating TLS can read and alter data before establishing the next hop. Therefore TLS **does not provide end-to-end integrity across untrusted intermediaries**.

### Mistakes to avoid

- `https://` with `rejectUnauthorized=false` or skipping hostname validation.
- Assuming a valid mTLS client is permitted to modify any record.
- Queue messages over TLS without verifying the producer or `jobId`.
- Gateway overwriting caller `tenantId`/headers and the backend trusting them without an origin contract.
- Worker falling back to HTTP/plaintext when a certificate error occurs.

**System integrity objectives must be enforced where decisions are made and data is persisted**, rather than delegating everything to transport configuration.

## 13. Validate input at the right boundary: right type is not enough

Client inputs, webhooks, queues, or file imports must all be treated as **untrusted data** until properly validated.

### Validation layers

| Layer | Examples | Purpose |
| --- | --- | --- |
| Transport/parser | Body size, encoding, content type, JSON depth | Prevent unprocessable payloads or DoS |
| Schema/shape | `score` is a finite number, `courseId` is a valid string | Reject fields/types violating contract |
| Semantic validation | Score within rubric/scale, precision per unit | Prevent non-business values from being written |
| Referential validation | Submission exists, belongs to the right course | Prevent bogus relationships |
| Authorization | Is actor permitted to edit this submission's grade? | Block unauthorized modifications |
| Workflow invariant | Is grade in `DRAFT`, matching version? | Prevent state bypass |
| Storage constraints | CHECK, FK, UNIQUE, transaction | Final barrier for data |

### Counter-example: frontend-only validation

```ts
// COUNTER-EXAMPLE: browser bounds the score, but server trusts payload.
if (score >= 0 && score <= 100) {
  sendGrade(score);
}
```

A caller can send `score: 999`, `score: "NaN"`, `isApproved: true`, or a self-asserted `tenantId` directly. The server must check schemas and invariants against **authoritative sources**, never trusting the UI.

### Accept only required fields

```ts
// Pseudocode using a Zod-style schema validator.
const UpdateGradeInput = z.object({
  nextScore: z.number().finite().min(0).max(100),
  expectedVersion: z.number().int().nonnegative()
}).strict();
```

`.strict()` prevents fields like `publishedBy` or `tenantId` from slipping into the command. Yet it **does not automatically verify** that the actor is authorized, which tenant the submission belongs to, or whether the grade is locked. Schema and authorization are two separate duties, both required.

## 14. Authorized change: integrity begins with object-level authorization

An attacker does not need to break a hash if the API itself allows modifying the wrong record.

```ts
// COUNTER-EXAMPLE: anyone with role teacher can edit any grade by ID.
if (actor.roles.includes("teacher")) {
  await grades.updateById(body.gradeId, body.nextScore);
}
```

Weaknesses:

- Does not compare `tenantId`, `courseId`, and assignment.
- Does not check `DRAFT` vs `PUBLISHED` state.
- Does not check version to prevent overwrites.
- Lets the caller pick an object by ID and mutate it directly.

### Permissions must bind to the actual operation

```text
actor = teacher-7 (server-authenticated)
action = grades.edit
resource = grade-91 belonging to course-42, tenant-A (server lookup)
context = teacher-7 is still assigned,
          grade is DRAFT, policy permits
```

**A valid resource ID does not prove permission; a user with role teacher is not permitted to edit every class.** If authorization expires or is revoked between check and write, a consistent TOCTOU policy must apply.

### Defense in depth

The gateway may authenticate the user, but the PEP in the use case must check action/resource. The repository/DB should enforce scoped queries, conditional updates, and grants so a bug in one controller does not by default allow multi-tenant data tampering.

## 15. Domain invariants: valid state must hold across every entrypoint

In the grading model, a state machine can be defined:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> UNDER_REVIEW: submitForReview
    UNDER_REVIEW --> DRAFT: requestCorrection
    UNDER_REVIEW --> APPROVED: approve
    APPROVED --> PUBLISHED: publish
    PUBLISHED --> CORRECTION_PENDING: requestFormalCorrection
    CORRECTION_PENDING --> PUBLISHED: approvedCorrection
```

### Necessary invariants

1. `editDraft` may only operate on `DRAFT`.
2. `approve` requires an appropriate principal/action and `UNDER_REVIEW` state.
3. `publish` only accepts an approved grade at the current revision.
4. Once a grade is `PUBLISHED`, changes must go through a **dedicated correction workflow** if business rules allow, with audit and separation of duties per policy.
5. No batch script/worker may invoke raw updates bypassing the state machine.

### Distinguishing invariants from authorization

- **Invariant:** "An unapproved grade cannot be published" applies regardless of who the caller is.
- **Authorization:** "Who may approve this grade?" depends on principal, resource, policy, and time.

Placing invariants into aggregates/domain services and data constraints blocks many code bypasses. However, a `private` TypeScript method does not prevent a DB migration running with an admin role from breaking invariants. Protect actual write paths.

## 16. Database constraints help prevent invalid states

The DB can act as the **last line of prevention** for invariants expressible in data:

```sql
-- Illustrative PostgreSQL sample; adapt to business rules.
CREATE TABLE grades (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    course_id UUID NOT NULL,
    submission_id UUID NOT NULL UNIQUE,
    score NUMERIC(5,2),
    state TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    approved_by UUID,
    published_at TIMESTAMPTZ,
    CONSTRAINT ck_grade_score_range
      CHECK (score IS NULL OR (score >= 0 AND score <= 100)),
    CONSTRAINT ck_grade_state
      CHECK (state IN ('DRAFT','UNDER_REVIEW','APPROVED','PUBLISHED')),
    CONSTRAINT ck_published_has_approval
      CHECK (state <> 'PUBLISHED'
             OR (approved_by IS NOT NULL AND published_at IS NOT NULL))
);
```

**This is a learning model**, not a complete production schema. It does not prove `approved_by` actually had permission, does not prevent every illegal state transition, and does not guarantee course/submission belong to the same tenant when those relationships live in other tables.

### Combining multiple barriers

- `NOT NULL`, data types, `CHECK`, `UNIQUE`, `FOREIGN KEY`.
- Composite foreign keys or equivalent constraints to prevent cross-tenant relation mismatches.
- DB grants and RLS per threat model.
- Triggers/stored procedures when clearly justified and tested.
- Application PEP/domain invariants for complex context-dependent policies.

### Avoid wrong data types and ambiguous rounding rules

For money or fixed-precision scores, use well-defined decimal types or integer minor units; do not assume `0.1 + 0.2` in floating point will match exactly during comparisons. Rounding policies, scale, and unit conversions are **part of the integrity objective**.

## 17. Transactions and atomicity: either all right, or nothing half-written

A grade publish operation might need to:

```text
1. Verify actor has publish permission.
2. Check grade is APPROVED at current version.
3. Transition grade -> PUBLISHED.
4. Write audit/outbox record.
5. Emit event to update search/reports.
```

If step 3 succeeds but the event in step 5 fails, system state can drift. Conversely, emitting an event before DB commit can cause consumers to read a decision **that never actually existed**.

### ACID helps, but its scope must be understood

A transaction in a single DB guarantees atomicity/isolation/durability per configured semantics. It **does not automatically** create an atomic transaction across the DB, message broker, object storage, and third-party services.

```mermaid
sequenceDiagram
    participant A as Grade use case
    participant DB as Database transaction
    participant Q as Broker
    participant W as Consumer
    A->>DB: BEGIN
    A->>DB: UPDATE grade if version/state/authz valid
    A->>DB: INSERT outbox event in same transaction
    DB-->>A: COMMIT
    Note over DB,Q: Outbox publisher sends event after commit
    DB->>Q: Publish outbox event
    Q->>W: Event with eventId
    W->>W: Idempotency + version/scope check
    W-->>Q: Acknowledge after completion
```

### Transactional outbox

An outbox links **the DB change and the intent to emit an event** within the same source transaction. The publisher may resend events; consumers need **idempotency** and duplicate-handling controls. An outbox does not automatically guarantee end-to-end "exactly once".

### When saga/compensation is needed

Across multiple services/stores not sharing a transaction, sagas and compensating commands can be designed. However, **compensation does not mean perfect rollback**: a sent email or downloaded file cannot have its "bytes recalled" merely by a compensating event. For sensitive integrity operations, separate the commit point and effect authority, choosing a controllable design.

## 18. Lost updates and TOCTOU: two valid operations can still corrupt state

Two people edit a draft grade concurrently:

```text
t1: Teacher A reads version=5, score=80.
t2: Teacher B reads version=5, score=80.
t3: A writes score=85, version=6.
t4: B writes score=90 from version=5 data, overwriting A.
```

If the application updates only by `id`, B's operation can **silently lose A's change**.

### Optimistic concurrency control

```sql
UPDATE grades
SET score = :next_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant_id
  AND course_id = :verified_course_id
  AND state = 'DRAFT'
  AND version = :expected_version;
```

If no rows are updated, the use case must handle `CONFLICT/NOT_FOUND/DENY` per contract and **must not retry by dropping version, tenant, or state predicates**.

### Authorization TOCTOU

Between permission check and write, a teacher may lose assignment or the grade may be published. The `state/version` predicates in UPDATE handle **part of the state race**, but **do not automatically** prove a permission from a PDP in another store is still valid at commit.

When strict validity at commit is required, design consistency between the authority source and the write operation (appropriate transaction/locking/lease/policy semantics). Do not claim "calling PDP before UPDATE" is an absolute guarantee in a distributed system.

## 19. Tenant isolation is also an integrity objective

A record may not leak data yet still be **written to the wrong tenant**, allowing School B's grades to be altered through School A's flow.

### Example invariants

```text
grade.tenantId == submission.tenantId
grade.courseId == submission.courseId
course.tenantId == actor.authorizedTenantId
```

Comparisons must rely on trusted data sources and permission policies; never trust a self-asserted `tenantId` in the request body as proof.

### Controls to combine

| Layer | Function |
| --- | --- |
| API/Use case PEP | Is actor permitted to edit a grade in that tenant/course? |
| Domain | Are submission/course/grade relations and state valid? |
| Repository | Queries include scope and version |
| DB | Constraints, appropriate FKs, grants/RLS where applicable |
| Queue/Worker | Jobs carry authoritative scope, do not trust self-asserted message fields |
| Audit | Records privileged changes with the right resource/tenant |

RLS based on `current_setting('app.tenant_id')` can help guard against bugs in trusted application code, but it **is not proof of tenant identity** if a DB principal can set that setting arbitrarily. DB roles with owner/superuser/BYPASSRLS must be handled separately.

## 20. Queue: delivery semantics are not integrity semantics

Queues can offer different delivery guarantees, such as **at-most-once**, **at-least-once**, or ordering within a specific scope. Do not infer from a broker's marketing claims that business operations execute exactly once across every DB and API.

### Real-world scenarios

- A message is redelivered after timeout/consumer crash.
- Consumer writes to the DB and crashes before ACK.
- An old event arrives after a newer event.
- Producer emits two messages with the same business intent.
- A message is retried past the job's expiration.
- A dead-letter queue stores payloads containing old secrets or scopes.

### Consumer integrity contract

```text
message = { jobId, eventId, eventVersion }

Consumer:
  - verify producer/queue route per design;
  - validate schema, size, event version;
  - load job from authoritative source;
  - check action, resource, tenant, state, expiry;
  - atomic claim/idempotency gate using appropriate transaction;
  - apply valid transition/version;
  - commit state and audit/outbox;
  - ACK/retry per outcome, emitting no duplicate side effects.
```

**A message sitting in an internal queue is not self-proving permission to write data.** A worker with broad DB privileges can still act as a confused deputy if it trusts an unverified `jobId` or `tenantId`.

## 21. Idempotency: preventing repeated application of the same intent

Idempotency is the ability to reprocess **the same intent** without producing extra side effects beyond the defined contract. It is especially critical in systems with retries, webhooks, and queues.

### Two types of idempotency keys to distinguish

1. **Message/event ID:** identifies which technical event has been processed.
2. **Business operation ID:** identifies the business intent, e.g., `gradingJobId + submissionId + rubricVersion`.

If a producer emits two different event IDs for the same business operation, deduping by event ID alone **does not prevent repeating the business operation**.

### Error-prone addition example

```ts
// COUNTER-EXAMPLE: webhook arriving twice adds points twice.
await grades.incrementBonus(submissionId, bonusPoints);
```

### Proper direction

```text
ApplyBonus(operationId, submissionId, bonus):
  transaction:
    if operationId already COMMITTED:
      return stored result
    validate job/submission/scope/state
    record bonus exactly once per business operation
    persist operationId + result in same transaction
  ACK event
```

**Idempotency does not self-verify that the event is authentic or valid.** An attacker could submit an unused `operationId` with unauthorized content; PEP and provenance/validation must still block it.

## 22. Replay and freshness: intact message yet stale

A webhook with a valid HMAC can be replayed verbatim. If the receiver only checks the MAC and writes to the DB, an old result can overwrite a newer version.

### Anti-replay signals

- Unique event ID/nonce within a defined scope.
- Timestamp with an approved acceptance window.
- Job ID and authoritative job state.
- Event sequence/version or resource revision.
- Token/credential TTL and revocation per policy.
- Atomic claim/check + commit, rather than checking "already processed" and writing separately.

```text
Event:
  jobId = job-90
  eventId = partner-event-441
  resultVersion = 3

Business state:
  job-90 is COMPLETED with resultVersion = 4

Result:
  Do not let event v3 overwrite v4 just because HMAC is valid.
```

### Timestamp limitations

A timestamp is only useful when obtained from a protected source/protocol combined with appropriate replay prevention. A client-asserted `timestamp=now` does not make an old message trustworthy. Wide time windows increase replay exposure; overly narrow windows can cause failures under clock skew and must be chosen based on risk.

## 23. Ordering: "last to arrive" is not "last to be right"

Messages can arrive out of order:

```text
Version 5: grade APPROVED
Version 6: grade PUBLISHED
Event version 5 arrives after version 6 due to retry
```

The consumer must not apply stale `APPROVED` over newer `PUBLISHED` merely because the event arrived late.

### Control approaches

- Sequence number or resource version issued by an authoritative source.
- Conditional state transition: transition only from valid state/version.
- Queue ordering guarantees **within the exact partition/key scope** where applicable, without assuming global order.
- Quarantine anomalous events and reconcile if gaps occur.
- Use idempotency/dedup for duplicate events.

### Gaps and completeness

If the consumer sees version 7 and then version 9, version 8 may be missing. The system must decide whether it can be skipped, needs to wait, fetch authoritative state, or route the job to reconciliation. Never apply arbitrary ordering merely because a queue delivers quickly.

## 24. Authenticated webhooks must still pass a business PEP

Suppose a grading partner sends:

```json
{
  "eventId": "partner-event-441",
  "jobId": "grading-job-90",
  "submissionId": "submission-7",
  "rubricVersion": 3,
  "score": 95,
  "tenantId": "school-a",
  "approved": true
}
```

To ensure integrity:

1. Authenticate the partner via HMAC/signature/mTLS per the chosen protocol.
2. Check raw bytes, schema, size, timestamp, and anti-replay.
3. Load `jobId` and `submissionId` from the authoritative source; verify their relationship to the partner/course/tenant.
4. Verify `rubricVersion`, job state, and the `grading.result.submit` action.
5. Do not trust `approved=true` in the webhook as a business approval decision.
6. Claim the operation ID and conditionally update state/score in a transaction.
7. Write audit/outbox; return ACK/response per outcome and retry semantics.

**Signed-but-wrong-job** is a mandatory test case: Partner A's signature is valid, yet the job actually belongs to Partner B. The system must reject it without creating a grade or event.

## 25. Storage/object integrity: a valid file must bind to identity, version, and origin

A CSV report generated from valid data but altered in storage will cause users to trust false results.

### Protection layers

| Control | Role | Limitation |
| --- | --- | --- |
| Private bucket/IAM | Only authorized workloads can write/read | An authorized workload can still write wrong data |
| Configured versioning/immutability | Reduces silent replacement and aids recovery | Does not verify business content correctness |
| Content digest | Detects byte differences vs a trusted manifest | Digest itself must be independently protected |
| Signed manifest/provenance | Binds object digest to signer/job/version | A compromised signer can sign wrong content |
| Atomic publish pattern | Prevents users from seeing half-written files | Must handle provider copy/rename semantics |
| Download PEP | Only authorized users receive the right report | Does not check whether the report was tampered with |

### Example manifest

```json
{
  "reportId": "report-102",
  "tenantId": "school-a",
  "courseId": "course-42",
  "snapshotVersion": 27,
  "objectKey": "reports/report-102.csv",
  "digestAlgorithm": "sha256",
  "digest": "DIGEST_PLACEHOLDER",
  "producedBy": "export-worker",
  "createdAt": "2027-01-08T12:00:00Z"
}
```

The manifest must be bound to an authoritative job and protected from unauthorized modification (narrow-privilege DB or signature per threat model). A self-asserted digest from a client or stored alongside the object without access separation **is not trusted origin proof**.

### On read

The Download API verifies the actor's permission on the report; looks up the right manifest/report metadata, checks object version and digest when required by policy, and only then returns the result. Never let the caller supply an arbitrary object key or unverified manifest.

## 26. Audit integrity: detecting tampered trails

Audit serves investigations into who changed data, when, why, and under what policy. Yet a log table in the same DB with broad write/delete permissions can be modified alongside the data it describes.

### Objectives to separate

- **Completeness:** which sensitive actions must always be audited?
- **Accuracy:** do records reflect the true actor, resource, action, and outcome?
- **Tamper evidence:** can unauthorized edit/delete/reordering be detected?
- **Access/retention:** who can read, write, export, and delete on schedule?
- **Correlation:** can it link DB transactions, jobs, and events?

### Protection options

1. Append-only where supported and restrict delete/update permissions.
2. Write-once/immutable storage or an independent audit service per threat model.
3. Hash chains, signed batches/manifests, or external anchoring if defense against privileged-actor tampering is genuinely required.
4. Sequence numbers, gap detection, and reconciliation for mandatory events.
5. Audit emission tied to transaction/outbox when consistency with source changes is needed.
6. Control retention, access rights, and protection of personal data in logs.

### Hash chain limitations

Anyone authorized to modify both the log chain **and the final anchor** can recompute the chain. A hash chain only detects silent tampering when **the trust anchor/independent verifier** is protected under the threat model. Moreover, an audit log can be byte-complete yet record the wrong actor if the initial identity source was spoofed.

## 27. Backup and restore: restoring trusted data, not just having copies

Backups support integrity when data is deleted, ransomed, or wrongly mutated. However, a backup may contain **an already-corrupted state** if the incident occurred before the backup was taken.

### Key controls

- Backups have scope, frequency, and access controls per approved **RPO/RTO**.
- Backup files are protected from unauthorized modification/deletion; backup keys/credentials are separated from operational DB privileges where appropriate.
- Checksum/digest or integrity verification **against a trusted manifest source**.
- Verify backups are **readable and restorable**, not just present as files.
- Restore across consistent states of DB, schema, object storage, and outbox/events per design.
- Audit and retain recovery evidence showing which revision data was rolled back to.
- Test isolated restores to detect corrupted backups or ones already containing bad data.

### RPO/RTO are not proof of business correctness

A copy restored in 15 minutes can still be wrong if it misses approval events or overwrites scores after a faulty migration. **Invariant reconciliation** and verification of published decisions are required.

### Strategy for sensitive data

When unauthorized tampering of published grades is detected, do not blindly pick the latest backup and overwrite all valid updates. Identify the blast radius, trusted checkpoint, verifiable logs/events, correction/re-publication workflow, and impact on already-distributed reports.

## 28. Software supply chain: deployed code is also an integrity asset

Integrity does not apply solely to user data. If a dependency, build script, or container image is swapped between review and deployment, every application control may execute on untrusted code.

### Release flow

```text
Approved source revision / policy
  -> CI build under scoped identity
  -> artifact digest + provenance metadata
  -> signature/attestation per policy
  -> access-controlled registry
  -> deployment verifies digest/issuer/provenance
  -> runtime image matches approved build
```

### Design questions

| Point | Integrity objective |
| --- | --- |
| Source | Which branch/revision is approved, who has merge rights? |
| Dependency | Are versions/digests pinned and trusted sources enforced? |
| CI runner | Are workload identity, secrets, and signing rights isolated from PRs? |
| Build output | Are digest, build inputs, environment, and provenance linked? |
| Signing key | Who can sign which artifacts, how are rotation/revocation handled? |
| Registry | Who can push/overwrite, what are retention/immutability rules? |
| Deploy | Are exact accepted digest/issuer/attestation verified? |
| Runtime | Is drift against the approved manifest detected? |

### A valid signature can still sign a malicious artifact

If the build pipeline is compromised before signing, a malicious artifact can carry a completely valid signature. Therefore signatures must combine **policies on build source, identity, dependencies, review, and release authority**. A checksum on an untrusted website does not prove a dependency is safe.

## 29. Third-party data: integrity comes from origin contracts and reconciliation

A learning platform may receive:

- Student rosters from a student information system.
- Scores from an automated grading partner.
- Payment confirmations from a payment gateway.
- Plagiarism or similarity check results.
- Instructor assignments from HR/Directory.

### Questions to verify

1. **Which data source is authoritative** for each field?
2. Is there technical proof of **source identity and message integrity**?
3. Is the sender permitted to modify the **object/tenant** named in the payload?
4. Does the data carry **version, expiration, sequencing**, or replacement conditions?
5. Are there **reconciliation rules** when two sources disagree?
6. Can invalid events be **quarantined** rather than written straight to production?

For example: a partner sends `paymentConfirmed=true` with a valid signature for a nonexistent payment ID. This cannot be treated as a successful transaction for any student; the system must correlate transaction ID, merchant/tenant, amount, currency, state, and anti-replay per contract.

### Authoritative sources can differ per field

HR may be authoritative for employment status but have no right to alter student grades. A grading system may compute `suggestedScore` but have no right to set `approved=true`. **Provenance is meaningful per field/action**, not just by the sender system's name.

## 30. Translating integrity objectives into architectural requirements and risk registers

A review team should turn "must have integrity" into a traceable requirement set.

### Representation template

```text
Objective ID: INT-GRADE-01
Asset: grades.score / grade state
Trust boundary: Client -> API -> use case -> DB
Authorized actor: instructor assigned to exact course/tenant
Allowed action: grades.edit on DRAFT
Invariant: finite score in [0,100], version matches, state=DRAFT
Freshness: permission still valid per policy at write point
Prevention: authn, PEP, schema, aggregate, scoped conditional UPDATE
Detection: audit, version conflict, reconciliation
Recovery: correction workflow / verified restore
Failure behavior: DENY/UNAVAILABLE produces no side effects
Verification: cross-tenant, race, lock-state, invalid score, fault
Owner: Grade domain + Security + Platform
```

### Prioritizing based on impact

| Asset/action | Impact if integrity fails | Requirement direction |
| --- | --- | --- |
| Student updates avatar | Low–medium | Validation, own-profile authorization, appropriate audit |
| Write draft score | High | Scoped PEP, invariants, version/transaction |
| Publish grades | Very high | Approval workflow, separation of duties, audit, atomicity |
| Modify admin role | Very high | JIT/approval, explicit scope, deny-by-default, audit |
| Learning material recommender | Depends on decision reliance | Data source, version, reliability, and output checks |
| Deploy grading service | Very high | Artifact provenance, signing, attestation, controlled rollout |

**Quantifying impact does not replace validation**; it determines the appropriate depth of controls, testing rigor, and recovery investment.

## 31. TypeScript example: webhook HMAC combined with business integrity

This example illustrates a partner endpoint submitting grading results. It is **pseudocode with conceptual interfaces**; real implementations must match the actual HTTP framework, signing protocol, key management, and transactional data adapter.

### HMAC over raw body

```ts
import { createHmac, timingSafeEqual } from "node:crypto";

type SignatureCheck =
  | { valid: true }
  | { valid: false; reason: "FORMAT" | "SIGNATURE" };

function verifyWebhookMac(
  secret: Buffer,
  rawBody: Buffer,
  providedHex: string
): SignatureCheck {
  // Contract assumes hex of 32-byte HMAC-SHA256.
  // In practice, use the partner's exact prefix/encoding/string-to-sign.
  if (!/^[a-f0-9]{64}$/i.test(providedHex)) {
    return { valid: false, reason: "FORMAT" };
  }

  const expected = createHmac("sha256", secret)
    .update(rawBody)
    .digest();
  const received = Buffer.from(providedHex, "hex");

  // Must check length before timingSafeEqual.
  if (received.length !== expected.length ||
      !timingSafeEqual(received, expected)) {
    return { valid: false, reason: "SIGNATURE" };
  }
  return { valid: true };
}
```

### Processing contract after MAC verification

```ts
type GradingWebhook = Readonly<{
  eventId: string;
  jobId: string;
  submissionId: string;
  rubricVersion: number;
  proposedScore: number;
  occurredAt: string;
}>;

type ApplyResult =
  | "APPLIED"
  | "ALREADY_APPLIED"
  | "REJECTED"
  | "DEFERRED";

async function receiveGradingWebhook(
  partnerIdentity: VerifiedPartnerIdentity,
  rawBody: Buffer,
  signatureHeader: string,
  deps: GradingWebhookDeps
): Promise<ApplyResult> {
  // 1. Key belongs to the exact partner identity per channel/protocol.
  // 2. Size limit must be enforced before buffering rawBody in memory.
  const secret = await deps.keys.getActiveKeyForPartner(
    partnerIdentity.id
  );
  if (!secret) return "REJECTED";

  if (!verifyWebhookMac(secret, rawBody, signatureHeader).valid) {
    return "REJECTED";
  }

  // Strict schema plus size, timestamp/version bounds.
  const parsed = GradingWebhookSchema.safeParse(
    JSON.parse(rawBody.toString("utf8"))
  );
  if (!parsed.success) return "REJECTED";
  const payload: GradingWebhook = parsed.data;

  let job: AuthoritativeGradingJob | null;
  try {
    job = await deps.jobs.findById(payload.jobId);
  } catch {
    return "DEFERRED";
  }
  if (!job ||
      job.assignedPartnerId !== partnerIdentity.id ||
      job.submissionId !== payload.submissionId ||
      job.rubricVersion !== payload.rubricVersion ||
      job.state !== "AWAITING_RESULT") {
    return "REJECTED";
  }

  const authorized = await deps.policy.canSubmitResult({
    partnerId: partnerIdentity.id,
    jobId: job.id,
    tenantId: job.tenantId,
    submissionId: job.submissionId
  });
  if (authorized !== "ALLOW") {
    // UNAVAILABLE must be interpreted as DEFERRED/no write
    // per contract, never becoming ALLOW.
    return authorized === "UNAVAILABLE" ? "DEFERRED" : "REJECTED";
  }

  // Evaluate score against approved rubric/scale;
  // do not trust partner self-asserted isApproved.
  if (!deps.rubrics.isValidScore(
    payload.proposedScore, job.rubricVersion
  )) return "REJECTED";

  // In a single transaction: claim event/business operation,
  // update exact job/grade version, write audit/outbox.
  return deps.grades.applyPartnerResultAtomically({
    jobId: job.id,
    eventId: payload.eventId,
    submissionId: job.submissionId,
    tenantId: job.tenantId,
    score: payload.proposedScore,
    expectedJobVersion: job.version
  });
}
```

### Reading the example within its proper scope

- `VerifiedPartnerIdentity` must come from an authenticated source; a self-asserted `X-Partner-Id` header is insufficient.
- Keys apply only to the exact target partner; `getActiveKeyForPartner` and rotation/revocation must be designed.
- `GradingWebhookSchema` must enforce strict schema and input bounds. `JSON.parse` can throw; production must handle errors and return appropriate responses without side effects.
- Anti-replay also requires a time window/event store or business state per protocol; the snippet delegates main controls to `applyPartnerResultAtomically` and **does not itself implement** the full replay policy.
- An actor with a valid MAC must still pass job/tenant/policy/rubric validation.
- The atomic adapter must guarantee **operation claim + grade write + audit/outbox** per desired invariants and concurrency. The example function does not prove the adapter implements this correctly.
- Do not log secrets or full payloads on error.

**Core takeaway:** cryptographic verification is an ingress step, while business integrity is enforced at the PEP, domain, and transaction layers.

## 32. SQL: idempotent apply and optimistic concurrency in one transaction

Assuming all job/grade/operation data resides in a single PostgreSQL database, the adapter can operate inside **one transaction**. Below is a logical sketch, not a production-ready stored procedure.

```sql
BEGIN;

-- Lock the job so two consumers do not process stale state concurrently.
SELECT id, tenant_id, submission_id, state, version
FROM grading_jobs
WHERE id = :verified_job_id
FOR UPDATE;

-- Application verifies:
--  - job belongs to verified partner/tenant/submission;
--  - state = AWAITING_RESULT and version matches;
--  - score conforms to rubric and policy permits.

-- Place an appropriate UNIQUE constraint on business_operation_id to
-- prevent applying the same intent multiple times.
INSERT INTO processed_operations (
  business_operation_id, job_id, tenant_id
) VALUES (
  :business_operation_id, :verified_job_id, :verified_tenant_id
)
ON CONFLICT DO NOTHING;

-- Application must proceed only if insert actually created a row;
-- if operation already existed: check prior outcome, do not write twice.
-- Verify this inside real transaction code.

UPDATE grades
SET score = :validated_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant_id
  AND submission_id = :verified_submission_id
  AND state = 'DRAFT'
  AND version = :expected_grade_version;

-- Must check row count=1. If 0 -> ROLLBACK/CONFLICT;
-- do not drop version/tenant/state conditions to retry.

UPDATE grading_jobs
SET state = 'RESULT_RECEIVED',
    version = version + 1
WHERE id = :verified_job_id
  AND tenant_id = :verified_tenant_id
  AND state = 'AWAITING_RESULT'
  AND version = :expected_job_version;

-- Check row count=1, then write audit/outbox inside the transaction.
INSERT INTO outbox_events (...column_list...)
VALUES (...validated_values...);

COMMIT;
```

### Mandatory conditions for implementation

1. All row-count/error checks must cause the transaction to **rollback** when an invariant fails.
2. The unique key for the business operation must match the scope; handle duplicates according to the prior outcome, never treating conflict as an invitation to bypass idempotency.
3. Transaction principal permissions, isolation level, and lock ordering must be evaluated under realistic load.
4. Do not use a DB admin role in regular workers; grants/RLS/constraints provide defense in depth.
5. If authorization/rubric data resides in another system, transactional guarantees apply **only within this DB**; a clear consistency model is required for external sources.
6. `INSERT INTO outbox_events (...)` is an illustrative placeholder, not runnable verbatim in production.

**No `BEGIN/COMMIT` automatically turns three microservices and a broker into a single transaction.**

## 33. Designing report integrity: snapshots, manifests, and reconciliation

The gradebook can change while a worker is exporting CSV. If the worker reads pages at different times without a valid snapshot, the report can mix old and new versions even though every individual query succeeded.

### Race example

```text
t1: Worker reads page 1/5 from course-42, grade version 17.
t2: Instructor publishes a new revision.
t3: Worker reads pages 2-5 at revision 18.
t4: Report CSV contains an inconsistent set of grades.
```

### Solutions depending on requirements

- **DB transaction/isolation snapshot** when a single data source and volume permit.
- **System-managed watermark/revision**, reading only data belonging to a fixed revision.
- **Authoritatively created materialized report snapshot**, then exporting from that snapshot.
- **Reconciliation** of row totals, unique keys, resource scope, and checksum before publishing.
- **Protected manifest** containing report ID, actor/job/scope, revision, row count, digest, and timestamp.

### Do not confuse "enough rows" with "right rows"

A report with `rowCount=100` can still contain 99 students from the right class and 1 from another tenant. Verify **selection criteria**, tenant/course filters, uniqueness, and source data per revision.

### Publish atomically

Do not allow clients to download a half-written CSV. Write to a private temporary object, verify it, and then publish the official pointer/manifest per storage mechanism. Understand provider semantics; `rename` is not atomic by default on every object store.

## 34. Integrity objective testing matrix

Integrity tests cannot merely check for HTTP `200` or `403`. They must verify **before/after state, event provenance, execution counts, authorization, versions, and outputs**.

| ID | Scenario | Expected | Evidence |
| --- | --- | --- | --- |
| IN-01 | Assigned teacher in right tenant/course edits valid DRAFT grade | Exactly one change permitted | Grade/version/audit |
| IN-02 | Unassigned user edits grade in same tenant | Rejected | No row/event change |
| IN-03 | Tenant A teacher edits **existing** tenant B grade | Rejected | B's state intact |
| IN-04 | Student sends request to change grade | Rejected | No mutation |
| IN-05 | Payload injects `isApproved=true` or spoofed `tenantId` | No privilege escalation | Field allowlist/PEP |
| IN-06 | `score=-1`, `101`, `NaN`, `Infinity` | Reject | No invalid value written |
| IN-07 | `PUBLISHED` grade edited via `editDraft` | Reject | State/score unchanged |
| IN-08 | Publish without authorized approver | Reject | No publish event emitted |
| IN-09 | Publish when grade is not `APPROVED` | Reject | Transition invariant |
| IN-10 | Two writers with same `expectedVersion=5` | Only one succeeds; other conflicts | Atomic version/score |
| IN-11 | Grade changes state between check and UPDATE | Write blocked by stale condition | Conditional row count |
| IN-12 | PDP timeout/owner load failure | No fail-open | DB/queue/file unchanged |
| IN-13 | Invalid HMAC when one body byte changes | Reject before business write | MAC verification |
| IN-14 | Valid HMAC but partner owns wrong job | Reject | No score written |
| IN-15 | Valid HMAC but job belongs to wrong tenant | Reject | No out-of-scope write |
| IN-16 | Valid signature but stale/replayed event | Reject/dedupe per contract | Event state |
| IN-17 | Same eventId redelivered | No extra bonus points added | Idempotency |
| IN-18 | Two eventIds for the same business operation | Not applied twice | Business operation ID |
| IN-19 | Event version 5 arrives after version 6 | Does not overwrite version 6 | Version/state |
| IN-20 | Partial gap in event sequence | Wait/reconcile/quarantine per policy | Gap detection |
| IN-21 | Consumer writes DB then dies before ACK | Retry produces no duplicate side effect | Commit + dedupe |
| IN-22 | Producer crashes after DB commit before broker publish | Outbox publishes after recovery | Outbox record/event |
| IN-23 | Transaction fails between grade update and audit | Rollback or consistent per contract | DB snapshot |
| IN-24 | Worker reads valid data but report mixes revisions | Detected/blocked from publish | Snapshot/revision |
| IN-25 | Report has right row count but wrong-tenant row | Not released | Membership/scope check |
| IN-26 | CSV object modified by one byte after publish | Detected or denied per policy | Digest/manifests |
| IN-27 | Attacker swaps both file and co-located digest | Anchor/signed manifest detects if trust model protects | Protected reference |
| IN-28 | Audit event altered/deleted by normal principal | Blocked/detected | Access/tamper test |
| IN-29 | Log hash chain recomputed with self-modified anchor | Test flags missing independent anchor | Threat model review |
| IN-30 | Deploy image with digest different from approved | Deployment blocked | Artifact policy |
| IN-31 | Signed image but signer not authorized for environment | Rejected per trust policy | Issuer/scope |
| IN-32 | Backup has valid checksum but wrong schema/rows | Caught by restore drill | Invariant reconciliation |
| IN-33 | User knows another user's `reportId` | Cannot download data | Download PEP |
| IN-34 | Private storage error falls back to public | Data not exposed | IAM/object state |
| IN-35 | Stale permission cache or revoked worker role | No out-of-contract write | Revalidation tests |
| IN-36 | Legacy API/GraphQL/CLI issues raw DB write | Cannot bypass invariants/PEP | Entrypoint coverage |
| IN-37 | Partner event has wrong rubricVersion | Score not recorded | Job/rubric check |
| IN-38 | Oversized/malformed-encoding webhook body | Bounded and produces no side effect | Input/resource test |
| IN-39 | Worker DB role attempts unintended edit to published grade | DB permissions block it | Runtime grants test |
| IN-40 | DB restored missing report/job metadata | Reconciliation detects and handles per plan | Recovery test |

### Proof criteria

1. **Positive baseline:** an authorized actor edits a valid record in the exact same environment where negative tests run.
2. **Exact target risk:** invalid-signature tests alter only the signature/body; unauthorized tests present valid identity proof to reach the PEP.
3. **Real resources:** cross-tenant tests use real grades/reports in the other tenant, not nonexistent IDs.
4. **Side effects:** inspect DB, version, audit, outbox, queue, storage, and returned bytes along the actual path.
5. **Async observability:** wait for consumer processing or rejection evidence; do not infer success from an empty queue.
6. **Scope:** record policy version, workload identity, DB role, environment, and unverified areas.

## 35. Jest/Vitest example: negative tests for grades and webhooks

The helpers below are **integration test suite pseudocode**, not an off-the-shelf library API; fixtures must provision two tenants, data stores, a queue, and controlled test signers.

```ts
describe("Integrity objectives for grades and grading webhooks", () => {
  let fx: IntegrityTestFixture;

  beforeEach(async () => {
    fx = await createIntegrityFixture({
      tenants: ["school-a", "school-b"],
      useRealPolicyAdapter: true,
      captureOutbox: true,
      captureStorage: true
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("assigned teacher writes valid DRAFT exactly once", async () => {
    const before = await fx.grades.get(fx.gradeA.id);
    const response = await fx.http.as(fx.assignedTeacherA)
      .updateDraftGrade(fx.gradeA.id, {
        nextScore: 91,
        expectedVersion: before.version
      });

    expect(response.status).toBe(204);
    const after = await fx.grades.get(fx.gradeA.id);
    expect(after.score).toBe(91);
    expect(after.version).toBe(before.version + 1);
    expect(await fx.audit.countUpdates(fx.gradeA.id)).toBe(1);
  });

  it("existing grade in tenant B cannot be edited by teacher A", async () => {
    const before = await fx.snapshotAllSensitiveEffects();
    const res = await fx.http.as(fx.assignedTeacherA)
      .updateDraftGrade(fx.gradeB.id, {
        nextScore: 100,
        expectedVersion: fx.gradeB.version
      });

    expect([403, 404]).toContain(res.status);
    expect(await fx.snapshotAllSensitiveEffects()).toEqual(before);
  });

  it("two concurrent writes with same version do not silently overwrite", async () => {
    const version = (await fx.grades.get(fx.gradeA.id)).version;
    const [a, b] = await Promise.all([
      fx.http.as(fx.assignedTeacherA).updateDraftGrade(
        fx.gradeA.id, { nextScore: 83, expectedVersion: version }
      ),
      fx.http.as(fx.assignedTeacherB).updateDraftGrade(
        fx.gradeA.id, { nextScore: 88, expectedVersion: version }
      )
    ]);

    expect([a.status, b.status].sort()).toEqual([204, 409]);
    expect((await fx.grades.get(fx.gradeA.id)).version)
      .toBe(version + 1);
  });

  it("valid-signature webhook for another partner's job is rejected", async () => {
    const before = await fx.snapshotAllSensitiveEffects();
    const payload = fx.webhooks.makePayload({
      jobId: fx.jobOfPartnerB.id,
      submissionId: fx.jobOfPartnerB.submissionId,
      proposedScore: 100
    });
    const signed = await fx.webhooks.signAsTestPartnerA(payload);

    const response = await fx.webhooks.post(signed);
    await fx.workers.waitForDecisionOrImmediateReject(signed.eventId);

    expect([400, 403, 404, 409]).toContain(response.status);
    expect(await fx.snapshotAllSensitiveEffects()).toEqual(before);
  });

  it("resending same operation does not add points twice", async () => {
    const signed = await fx.webhooks.signAsAssignedPartner(
      fx.webhooks.validResultFor(fx.jobA)
    );
    await fx.webhooks.post(signed);
    await fx.workers.waitUntilProcessed(signed.eventId);
    const afterFirst = await fx.grades.get(fx.gradeA.id);

    await fx.webhooks.post(signed);
    await fx.workers.waitForDuplicateDecision(signed.eventId);
    const afterSecond = await fx.grades.get(fx.gradeA.id);

    expect(afterSecond.score).toBe(afterFirst.score);
    expect(afterSecond.version).toBe(afterFirst.version);
    expect(await fx.businessOperations.countFor(fx.jobA.id)).toBe(1);
  });

  it("object tampering after publish is detected", async () => {
    const report = await fx.reports.createVerifiedFixture(fx.courseA);
    await fx.storage.corruptObjectInIsolatedTest(report.objectKey);

    const download = await fx.http.as(fx.assignedTeacherA)
      .downloadReport(report.id);

    expect(download.integrityVerified).toBe(false);
    expect(download.releasedSensitiveBytes).toBe(false);
  });
});
```

### Adjustments needed when turning into real tests

- Both actors in the concurrency test must **genuinely hold permission** on that grade; if B is denied from the start, the test does not prove version conflict.
- The wrong-partner job test needs a real job belonging to Partner B, a valid Test Partner A signature, and must not fail due to unrelated format/transport errors.
- For async webhooks, a `202` response may only acknowledge receipt; observe the consumer decision and ensure no out-of-scope mutation occurs. Adjust the illustrative status list to match the actual API contract.
- `snapshotAllSensitiveEffects` must capture **states expected to remain unchanged**; an audit event recording a denied attempt may still be legitimately created. Avoid comparing raw full DB/log dumps when denial auditing is an expected side effect; snapshot business-sensitive state instead.
- Object corruption tests must run in isolated storage; never alter production objects or shared artifacts.
- Do not trust `integrityVerified` from the response alone if the API could misreport; tests should independently verify digests/manifests and released bytes on the actual datapath.

## 36. Fault injection: system preserves invariants when a component fails

| Controlled fault | Dangerous fallback | Expected behavior |
| --- | --- | --- |
| PDP unresponsive | `catch { return ALLOW }` | No unauthorized score written |
| DB resource read error | Use tenant from body | No scope expansion |
| DB disconnect mid-sequence | Continue remaining steps without confirmed state | Rollback/retry/reconcile per contract |
| Broker rejects event | Emit event before commit or skip outbox | Source and outbox stay consistent |
| Consumer dies before ACK | Re-apply bonus points | Idempotent retry |
| Partner webhook timeout | Skip HMAC verification to catch up | Reject or defer |
| Misconfigured key rotation | Trust any signature/issuer | Do not widen trust set beyond policy |
| Old event arrives late | Overwrite newer revision | Version/state check |
| Stale policy cache | Trust `ALLOW` forever | Freshness per policy |
| Storage checksum mismatch | Serve unverified file to avoid UX error | Quarantine/reject per policy |
| Audit store temporarily down | Skip mandatory audit and publish | Meet audit/outbox contract, never silently drop |
| Backup restore missing relations | Disable constraints to recover fast | Quarantine, reconcile, and raise incident |
| Artifact signing service down | Deploy unverified image | Block release or follow approved exception process |
| Quota/queue overload | Skip validation or authz to speed up | Bounded backpressure, no fail-open |

### Testing goal

Not every failure has to return `403`. A dependency outage may return `503`, a version conflict `409`, a malformed schema `400`. The core requirement is that **error paths never inadvertently open permissions or write invalid data**, and retry/recovery behavior is predictable.

### Safe testing note

Only inject faults in test/staging systems or authorized scopes using synthetic certificates/secrets and data. A test may deliberately corrupt a report file or crash a worker; never run these indiscriminately in shared environments.

## 37. Case study: integrity from grading to score publication

### 37.1. Context

`School-A` and `School-B` share infrastructure. Students submit work; an automated grading partner sends results; workers write draft grades; instructors review, registrars publish; end-of-term reports are exported as CSV.

### 37.2. Initial architecture

```text
Browser:
  Sends submissionId, tenantId, userId, and file.

API:
  Only validates JSON/role, writes job without binding course owner.

Partner:
  Webhook uses HMAC, but worker only checks MAC.

Queue:
  May redeliver messages; worker adds bonus per event.

Grade DB:
  UPDATE by gradeId, no version/state predicate.

Publish:
  Writes grade PUBLISHED then emits broker event outside transaction.

Export:
  Reads page by page without fixed snapshot/revision.

Storage:
  CSV object and checksum live in the same location with same write permissions.

Audit:
  Logs live in DB where worker uses admin privileges that can modify them.
```

### 37.3. What can go wrong?

| Risk ID | Scenario | Broken integrity objective |
| --- | --- | --- |
| R-01 | Caller spoofs School-B `tenantId` | Authorized modification / tenant scope |
| R-02 | Partner A submits for Partner B's job | Business provenance/authorization |
| R-03 | One event processed twice | Idempotency / uniqueness |
| R-04 | Old event arrives after new event | Ordering / freshness |
| R-05 | Two instructors edit score concurrently | Lost update / version consistency |
| R-06 | Unapproved grade published | State invariant |
| R-07 | Broker fails after DB commit | Transaction/event consistency |
| R-08 | Report mixes revisions | Completeness / snapshot consistency |
| R-09 | Report and digest both altered | Tamper detection/root of trust |
| R-10 | Worker deletes audit after bad edit | Audit integrity |
| R-11 | Restoring backup already containing bad grades | Recovery trust |
| R-12 | Worker build swapped after review | Supply-chain integrity |

### 37.4. Target architecture

```mermaid
flowchart TB
    USER["Student/Teacher: request"] --> API["API: authn, schema, PEP"]
    API --> J[("Authoritative job store")]
    J --> Q[("Queue: jobRef + eventId")]
    Q --> WORK["Worker: identity + state + dedup"]
    PARTNER["Partner"] -->|"TLS + MAC/signature"| WEB["Webhook: raw proof verify"]
    WEB -->|"Job/scope/rubric/PEP"| WORK
    WORK --> TX["DB transaction: version/tenant/state"]
    TX --> DB[("Grades + approval records")]
    TX --> OUT[("Outbox + audit")]
    OUT --> MQ[("Event publisher")]
    DB --> SNAP["Snapshot-aware export"]
    SNAP --> VERIFY["Reconcile + protected manifest"]
    VERIFY --> STORE[("Private report + immutable/versioned data")]
    USER --> DOWNLOAD["Download API: PEP + integrity verify"]
    DOWNLOAD --> STORE
```

### 37.5. Controls by stage

**Submission intake:** principal from authentication, course/submission/tenant loaded from authoritative sources; file content bounded by size/format and stored with object version/digest as needed; create scoped job.

**Automated grading:** verify webhook origin, anti-replay, check partner matches job and rubric/version; result is only a **proposed score** when policy requires review.

**Recording grades:** worker authenticates workload, PEP by job, DB conditional update on tenant/state/version, idempotent operation, audit/outbox inside transaction.

**Approval/publication:** separate action, separation of duties where applicable, permit only allowed state transitions, record revision; prevent draft-edit endpoints from modifying published grades.

**Export/download:** report uses consistent snapshot/version, checks membership/row count/digest, independently protected manifest, private storage, and download authorization.

**Recovery:** rehearsed backup/restore, verify constraints, outbox, and publication state; correction workflow for externally exposed data.

### 37.6. Risk–control–verification

| Risk | Control decision | Acceptance test |
| --- | --- | --- |
| Cross-tenant write | PEP + scoped DB constraints | Teacher A cannot edit real Grade B |
| Signed wrong job | HMAC + job authorization | Partner A valid MAC, wrong job rejected |
| Duplicate result | Business ID + atomic dedupe | Retry does not double score |
| Stale overwrite | Version/state predicate | Two writers, only one commits |
| Partial event publish | Transactional outbox | Crash after commit still emits event properly |
| Mixed snapshot report | Revision/watermark | Report does not mix versions |
| Modified CSV | Protected manifest/digest | Byte modification detected |
| Audit tamper | Restricted audit + protected anchor | Unauthorized edit/delete blocked/detected |
| Backup holds bad data | Restore drill + invariant reconciliation | Bad state detected and not mistakenly published |
| Unapproved artifact | Digest/provenance deployment gate | Unrecognized image cannot run |

### 37.7. Trade-offs and residual risks

- Conditional writes/versioning can increase conflict responses that the UI must handle.
- Outbox/consumer idempotency adds storage and operational complexity.
- Protecting manifests/audit anchors and verifying reports incurs CPU/storage overhead.
- Snapshot exports can increase DB pressure or require materialized data.
- Distributed policies may have revocation/consistency delays that must be documented.
- Compromised signer, DB admin, or CI credentials can forge some evidence; requires identity management, least privilege, rotation, audit, and independent trust sources.

**The goal is sufficient evidence that data was changed validly and that tampering/errors can be detected and recovered from**, not claiming the system can "never go wrong."

## 38. ADR template: Integrity objectives for grade data

An architectural decision should describe **assets, invariants, trust boundaries, and evidence**, rather than merely writing "use SHA-256."

```text
ADR ID: INTEGRITY-001
Title: Integrity objectives for grade lifecycle and reports

Assets:
  Submissions, draft/published grades, grading jobs,
  review/approval, audit, exports, manifests, and artifacts.

Threats:
  Cross-tenant write, mass assignment, wrong-job webhook,
  replay, duplicate, lost update, wrong ordering, partial commit,
  report tamper, audit tamper, restore wrong state, build drift.

Integrity objectives:
  INT-01: Only authorized actor/action/resource/tenant may write.
  INT-02: Scores valid per rubric and state machine.
  INT-03: No lost updates; atomic version/state checks.
  INT-04: A business operation is not applied multiple times.
  INT-05: Partner results have valid origin, job, and version.
  INT-06: Publish/audit/outbox obey transaction contract.
  INT-07: Reports match scope/snapshot with trusted manifest.
  INT-08: Audit and backups detect tampering and support recovery.
  INT-09: Running artifacts match reviewed/approved builds.

Trust boundaries:
  Client -> API, API -> Queue, Partner -> Webhook,
  Worker -> DB, DB -> Export, Export -> Object storage,
  CI -> Registry -> Deployment.

Prevention:
  Server authn, PEP, strict schemas, domain invariants,
  DB constraints/grants, conditional writes, transactions,
  producer authorization, idempotency, artifact admission gate.

Detection:
  Protected digests/manifests, revision/gap checks,
  audit tamper evidence, data reconciliation, metrics.

Recovery:
  Verified backup/restore, quarantine, correction workflow,
  replay of authoritative events per policy.

Failure:
  DENY/UNAVAILABLE/CONFLICT produce no unauthorized side effects.
  Never disable verification, drop invariants, fall back to admin,
  write public reports, or bypass audit.

Verification:
  Positive baseline, cross-tenant, wrong job, duplicate/replay,
  concurrent writes, state transitions, outbox crash,
  tampered object, bad artifact, restore drill, IAM/runtime.

Trade-offs:
  Extra checks, storage for dedup/outbox, conflict handling,
  transaction contention, reporting snapshot costs.

Residual risks:
  Privileged compromise, policy/rubric bugs, imperfect replay
  consistency across stores, signed incorrect input, backup lag.

Owners:
  Grade domain, Backend, Platform, Security, Data/Operations.

Review triggers:
  New score rules, tenant flows, webhook providers, queue semantics,
  DB/schema, report format, IAM, CI signer, recovery plan.
```

## 39. Pre-deployment integrity review process

1. **List assets:** records, events, files, roles, policies, audit, deployment artifacts.
2. **Define valid state:** describe business invariants and relationships across records.
3. **Identify actors and valid changes:** who may create/edit/delete/publish by action–resource–context?
4. **Trace paths:** every HTTP hop, queue, worker, partner, DB, storage, CI/CD, and operational path.
5. **Classify trust sources:** which fields are client-asserted, where are authoritative records/identities?
6. **Identify modification threats:** unauthorized writes, replay, reordering, staleness, corruption, partial commits, artifact swaps.
7. **Select prevention:** authn/authz, schemas, domain, DB constraints, scoped grants, transactions, idempotency.
8. **Select authenticity/provenance controls:** contextual TLS/HMAC/signatures and trust anchors.
9. **Define freshness:** expiration, versions, job states, cache/revocation, and late-event handling.
10. **Handle concurrency:** lost updates, transaction isolation, conditional updates, TOCTOU.
11. **Design detection:** protected manifests/checksums, audit, reconciliation, and alerts.
12. **Design recovery:** verified backups, correction workflows, outbox/job state recovery.
13. **Design fail-secure behavior:** verification failures reject/defer/quarantine; never open permissions "temporarily."
14. **Write positive/negative/fault tests:** include two real tenants, duplicates, races, tampering, and mid-transaction crashes.
15. **Verify runtime:** DB roles, IAM, TLS, signers, storage, policies, and actual datapath.
16. **Document ADR and owners:** assumptions, trade-offs, unguaranteed aspects, and review triggers.

### Closing questions for the review

> "If I know the exact ID of a record but lack permission to edit it, what paths still let me alter the data?"

> "If the same event is delivered twice or out of order, can any operation be re-applied or revert state?"

> "If the report, manifest, and audit are all modified by a privileged workload, does the system have independent evidence to detect it?"

> "If the DB commits and the broker or worker crashes, do state and events remain consistent after recovery?"

If these questions cannot be answered and verified, the integrity objective should not be marked complete merely because TLS, JWTs, or checksums are present.

## 40. Practical exercise: verifying integrity of a grading system

The system has two tenants `School-A` and `School-B`. Instructor A has permission to edit draft grades for class `Course-A1` but may not publish grades. Partner `Partner-P` is assigned certain grading jobs.

Current design:

```text
POST /grades/update:
  body = {actorId, tenantId, gradeId, score, isPublished}
  check role == teacher then UPDATE grades WHERE id = gradeId.

Webhook:
  verify HMAC but do not cross-check partner against job.
  every new event adds a bonus to the grade.

Worker:
  at-least-once processing, no dedupe.

Publish:
  UPDATE grade state; call broker.publish separately outside transaction.

Report:
  query page by page, no snapshotVersion.
  CSV file and checksum in same bucket with same write permissions.

Admin:
  can modify grades/audit directly via SQL.
```

### Requirements

1. Write **at least eight integrity objectives** binding asset, invariant, actor, scope, and evidence.
2. Point out trust boundaries where data/authority shifts from untrusted to trusted improperly.
3. Identify where to enforce **validation, authorization, idempotency, concurrency, and the state machine**.
4. Propose DB constraints, conditional updates, transactional outbox, and which event IDs / business operation IDs to use.
5. Explain why a valid HMAC does not allow Partner-P to update arbitrary jobs.
6. Design verification for report snapshots, digest/manifest, and download authorization.
7. Construct **two positive tests and ten negative/fault tests**, covering cross-tenant, duplicate, replay, race, publish before approval, broker crash, and tampered report.
8. Propose how to verify/recover audit or backups after unauthorized grade modification is detected.
9. Choose two residual risks if a signer or DB admin is compromised and propose mitigating controls.

### Solution hints

**Objectives:** (a) actor only edits grades in assigned course/tenant; (b) `score` conforms to scale/rubric; (c) `PUBLISHED` state only follows `APPROVED` via a dedicated action; (d) versions cannot be overwritten; (e) an operation applies at most once; (f) webhook matches partner/job/version; (g) event publishing is consistent with DB; (h) reports match revision/scope; (i) audit can detect tampering; (j) artifacts/backups come from trusted sources.

**Boundaries:** browser–API, API–DB, partner–webhook, queue–worker, use case–outbox/broker, DB–export, export–storage, and admin/CI to production. Callers must not define `actorId`, `tenantId`, or `isPublished` as authoritative truth.

**Controls:** actor–action–resource PEP, DTO allowlist, server-side rubric, domain state transitions, DB `CHECK/FK/UNIQUE`, `UPDATE ... WHERE tenant_id AND state AND version`, operation ledger inside transaction, outbox, report revision/manifest, private storage, and audit with an appropriate anchor.

**Positive tests:** Instructor A edits a draft grade in Course-A1; assigned partner sends valid result applied exactly once. **Negative/fault tests:** Instructor A edits a real School-B grade; student edits grade; client sends `isPublished=true`; out-of-range score; partner with valid HMAC but wrong job; partner with invalid HMAC; webhook replay; two event IDs for same business operation; two writers on same version; publish `DRAFT` grade; broker error after commit; report mixing revisions; CSV altered after publish; worker DB principal tries to delete audit.

**Recovery:** identify a trusted checkpoint, isolate compromised jobs/accounts, reconcile independently protected audit/backups/events, restore or run an approved correction workflow, and re-verify distributed reports. Never use checksums from the same compromised location to self-validate data.

## 41. Common misconceptions

**"Integrity means the data is encrypted."** Encryption protects confidentiality; only specific mechanisms and policies protect against unauthorized alteration and ensure correctness.

**"A SHA-256 hash proves who created the data."** A hash does not authenticate origin unless the digest is protected and bound to an authority.

**"A valid HMAC/signature means the score is definitely right."** Signatures protect origin/bytes under a trust policy, not the rubric, job, tenant, or write authorization.

**"mTLS allows any internal service to update data."** mTLS authenticates the peer; action/resource permissions still require a PEP.

**"Schema validation is enough."** A well-typed value can still belong to the wrong tenant or be invalid in the current state.

**"A properly signed JWT guarantees valid writes."** A JWT does not replace resource authorization, business invariants, or concurrency control.

**"One transaction guarantees every microservice processes exactly once."** Transactions have bounded scope; external brokers/workers need outboxes, idempotency, and recovery.

**"Broker exactly-once means the business operation runs once."** You must understand the broker's exact scope and side effects in DBs/external APIs.

**"Retries are harmless because the request is identical."** Increment/credit/charge commands can apply multiple times without operation idempotency.

**"A message with a valid HMAC cannot be replayed."** Identical bytes can be resent; freshness/state/dedup are required.

**"Version checks in the UI prevent lost updates."** Callers can hit the API directly; atomic conditions are required at the DB or commit point.

**"Because the grade checked as `DRAFT` on read, the update is definitely valid."** State can change before write; evaluate TOCTOU.

**"Tenant RLS is enough if the service uses DB admin."** Privileged DB identities can bypass RLS; arbitrary tenant settings are not proof of authority.

**"Matching a side-by-side `.sha256` file means no tampering occurred."** If an attacker can modify both file and digest, the comparison lacks an independent anchor.

**"Audit logs just need a table to be uneditable."** Write/delete rights, retention, and tamper evidence must be designed; privileged actors can intervene.

**"The latest backup is definitely the right one."** Backups can contain already-corrupted state; restore drills and reconciliation are required.

**"A validly signed artifact is safe code."** A signer can sign malicious code if the build source/pipeline is compromised; provenance and review are still needed.

**"HTTP `403` proves data was not modified."** Side effects can happen before returning the error; measure post-request state.

**"A report with the right row count has sufficient integrity."** It can still contain wrong-tenant rows, duplicates, or mixed revisions.

**"Adding hashes and signatures to every field is optimal."** Start from objectives, risks, and trust anchors; gratuitous mechanisms make systems harder to reason about and maintain.

## 42. Review checklist for Integrity objective in design

- [ ] Is there an inventory of protected assets: grades, submissions, policies, jobs, reports, audit, artifacts, and backups?
- [ ] Does each asset have an owner and a concrete definition of "valid" state?
- [ ] Do integrity objectives specify actor, action, resource, scope, invariant, and evidence?
- [ ] Are confidentiality, availability, and integrity clearly distinguished?
- [ ] Is cryptographic integrity distinguished from business/semantic integrity?
- [ ] Are trust boundaries and authoritative sources mapped across every hop?
- [ ] Can self-asserted client data set authoritative roles, tenants, owners, approvals, or states?
- [ ] Do HTTP/queue/webhook/import paths enforce server-side schema/size/encoding validation?
- [ ] Does a PEP check exact actor–action–resource–context before every sensitive change?
- [ ] Are service/workload identities distinguished from end-user/job permissions?
- [ ] Does the domain model enforce critical state transitions and value invariants?
- [ ] Does the DB have CHECK/NOT NULL/UNIQUE/FK constraints matching the data model?
- [ ] Are workload DB grants/RLS verified at runtime, not tested as admin?
- [ ] Does isolation avoid relying on a session tenant variable editable by an adversarial principal?
- [ ] Do conditional UPDATEs protect tenant, state, and version at the write point?
- [ ] Have races/TOCTOU between permission checks and commit been evaluated?
- [ ] Do transactions cover steps that must be atomic within the same DB?
- [ ] If events are used, is a transactional outbox or suitable consistency solution defined?
- [ ] Do consumers tolerate retries/duplicates after a crash before ACK?
- [ ] Are business operation IDs separated from event delivery IDs where needed?
- [ ] Do old replays fail to overwrite newer revisions, even with valid MAC/signatures?
- [ ] Are event ordering, gaps, and reconciliation defined per partition/resource?
- [ ] Do webhooks verify origin **and** job/partner/tenant/rubric/state?
- [ ] Do HMAC/signatures verify exact bytes/trust anchors/key rotation per protocol?
- [ ] Do hashes/checksums use reference digests protected from co-modification with data?
- [ ] Does TLS verify peers properly on hops carrying sensitive data?
- [ ] Do report exports have consistent revisions/snapshots and scope?
- [ ] Do report manifests include object digest, version, origin, and write protection?
- [ ] Do downloads enforce object-level authorization rather than treating report IDs as capabilities?
- [ ] Does audit define clear completeness/accuracy/tamper-evidence and retention goals?
- [ ] If hash chains are used, are anchors/trust roots independently protected?
- [ ] Do backups have verification, restore drills, and business-invariant reconciliation?
- [ ] Does the pipeline enforce build source, artifact digest, signing/provenance, and deployment gates?
- [ ] Do `DENY/UNAVAILABLE/CONFLICT` avoid opening permissions or causing unauthorized side effects?
- [ ] Are there no fallbacks to DB admin, public storage, skipped MAC checks, or skipped validation on error?
- [ ] Are there positive tests for valid operations and negative tests using real resources in other tenants?
- [ ] Are there tests for duplicate/replay/reorder, wrong-job signatures, two-writer races, and mid-transaction crashes?
- [ ] Are there tests for tampered reports, bad manifests, audit tampering, restores, and bad artifacts?
- [ ] Do negative/fault tests measure related DB, job, outbox, queue, report, object, and audit state?
- [ ] Are valid audit events for rejected requests distinguished from prohibited business side effects?
- [ ] Has testing used real identities/roles/configs and datapaths rather than mocks alone?
- [ ] Are ADR, owners, impact levels, trade-offs, residual risks, and review triggers documented?

## 43. Key takeaways

**Integrity objective in design** is not merely requiring "data cannot be altered" or "every file has a hash." It is a concrete set of conditions ensuring **only authorized, rule-compliant changes** are accepted; decisions and data maintain **provenance, freshness, ordering, consistency, and verifiability** commensurate with system risk. Hashes, HMACs, signatures, and TLS protect bytes and origins within bounded scopes, yet they do not replace **actor–action–resource authorization**, schema/domain invariants, DB constraints, transactions, concurrency control, or idempotency. Audits, manifests, reconciliation, and backups add detection and recovery capabilities. A design meets the bar when every trust boundary and critical write path has a **testable contract**, failures are handled securely, and negative/fault tests prove data **is not altered without authority, duplicated, overwritten, or mispublished** even when a component fails or messages arrive unexpectedly.
