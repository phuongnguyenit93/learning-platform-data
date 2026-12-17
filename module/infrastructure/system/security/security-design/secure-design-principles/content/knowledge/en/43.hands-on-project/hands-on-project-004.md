# Designing Defaults and Failure States

## Objectives and Practice Approach

This is a **comprehensive hands-on lab** within secure systems design: applying *secure defaults*, *fail securely*, *least privilege*, *complete mediation*, *defense in depth*, blast-radius containment, and trust-boundary enforcement before building or deploying a service.

After this lesson, learners will be able to:

1. Turn "secure by default" into **testable configuration values and decisions**, rather than a slogan.
2. Design **explicit failure states** for synchronous requests and asynchronous workflows; distinguish authentication errors, authorization denials, temporary inability to evaluate, ambiguous side-effect outcomes, and permanent failures.
3. Build a threat model covering identity sources, tenant boundaries, data read/write rights, KMS, queues, storage, and audits; define invariants that hold even under partial failure.
4. Build **state machines with states, transitions, guard conditions, deadlines, cancellation rights, and reconciliation**.
5. Design APIs, job queues, idempotency, admission control, execution-time grants, timeouts/retries, output retention, and safe rollbacks.
6. Write tests for **defaults**, **every failure path**, **race conditions**, **queue duplicates**, **dropped connections**, **permission changes**, and **recovery** using test data.
7. Produce an ADR and acceptance criteria proving that **when the system fails, no protected operation silently becomes ALLOW**.

**Methodology:** The lab uses a hypothetical service with TypeScript, PostgreSQL, HTTP, YAML, and Mermaid to aid design and testing. Code is **intentional pseudocode** that must be adapted to real frameworks/SDKs; never deploy examples directly to production without full identity, IAM, schemas, transactions, and audits.

## 1. Problem Statement: Secure Record Export Service

### 1.1. Business Description

A SaaS offers a **Secure Export Service**. Users belong to an organization (*tenant*) and may request exports of project records they own or have been shared. For sensitive records, users must complete step-up authentication and obtain approval.

Intended flow:

1. User signs in and sends `POST /v1/exports`.
2. API verifies actor, tenant, action, project ACL, and sensitivity level.
3. API checks quotas and records an **approved export intent** in the DB, along with a job/outbox entry.
4. Worker receives notification, loads the job from the DB, and **re-checks permissions at execution time**.
5. Worker reads data through scoped data access, creates an encrypted archive, and stores it in tenant/job-isolated private storage.
6. When outcomes and audit requirements are met, the API lets the authenticated actor obtain a short-lived download link.
7. Jobs support cancellation, expiration, reconciliation on lost ACKs, and staging/output cleanup per retention policy.

There is no "export-all-tenants button" just because the backend or worker sits on an internal network.

### 1.2. Data and Classification

| Object | Example | Classification |
| --- | --- | --- |
| Project metadata | ID, name, count of permitted contracts | INTERNAL |
| Document | Project records and attachments | INTERNAL/RESTRICTED |
| Export request | actor, tenant, project, purpose, scope | INTERNAL |
| Approval/grant | Verified permission for specific action | SECURITY-SENSITIVE |
| Export archive | Aggregated copy of multiple records | Must inherit highest classification |
| Token/KMS credential | Signing/decryption privileges | SECRET |
| Audit record | Actor/action/decision/outcome | SECURITY-SENSITIVE, minimal PII |

In this exercise, all IDs and data are **synthetic**. Learners should use synthetic tenants A/B and avoid real data or keys.

### 1.3. Roles

- **Tenant viewer:** reads granted documents only; cannot automatically bulk-export.
- **Project editor:** reads/edits within ACL-scoped projects.
- **Project export manager:** can propose exports once policy conditions are met.
- **Approval officer:** approves a specific export; may require separation from requester.
- **Export Worker:** workload with its own identity; does not inherently carry user rights.
- **Platform operator:** operates infrastructure; not permitted by default to read customer exports.
- **Auditor:** accesses scoped evidence; cannot modify/delete history.

These roles **do not replace object-level permissions**: a tenant A manager cannot export tenant B records simply by sharing the same role name.

### 1.4. Non-Functional Constraints

| Requirement | Required design outcome |
| --- | --- |
| No cross-tenant leaks | Across GraphQL, caches, queues, CLIs, and storage |
| Never expose data on dependency failure | Never generate public URLs or plaintext fallbacks |
| Idempotent by intent | Retrying the same request does not create multiple logical exports |
| Actor/tenant/cost quotas | One tenant cannot exhaust all workers |
| Reconcilable audits | Policy decisions, enforcement, and business outcomes |
| Bounded retention | Staging, outputs, and audits have clear purpose and expiry |
| Operate during transient faults | Bounded pending/degraded states, never fail-open |
| Recoverable | Known-good configs, backup/restore, and reconciliation |

### 1.5. The "Happy Path" Is Not the Full Specification

A diagram showing only `REQUEST → RUNNING → COMPLETED` ignores **unverifiable permissions**, **awaiting approval**, **worker crashes**, **KMS disconnects**, **storage written before DB commit**, **audit unavailability**, **revoked permissions**, and **mid-run job cancellations**. Those states are the focus of this lab.

## 2. Analyzing Trust Boundaries Before Writing Defaults

### 2.1. System Diagram

```mermaid
flowchart TB
    USER["Browser / partner<br/>untrusted requests"]
    GW["Gateway<br/>TLS, AuthN, coarse limits"]
    API["Export API<br/>resource PEP + admission"]
    IAM["Identity / grants authority"]
    PDP["Policy evaluator"]
    DB[("Jobs + scoped data<br/>transaction boundary")]
    OUT[("Transactional outbox")]
    WORK["Export Worker<br/>execution-time PEP"]
    KMS["KMS / encryption key scope"]
    OBJ[("Private object storage")]
    AUD[("Independent security audit")]
    USER --> GW
    GW --> API
    API --> IAM
    API --> PDP
    API --> DB
    API --> OUT
    OUT --> WORK
    WORK --> IAM
    WORK --> PDP
    WORK --> DB
    WORK --> KMS
    WORK --> OBJ
    API -. "decision/outcome" .-> AUD
    WORK -. "execution/outcome" .-> AUD
```

### 2.2. Trust Does Not Automatically Follow Network Paths

| Data/decision source | Trust level | Must verify |
| --- | --- | --- |
| Client `tenantId`, `isAdmin`, `approved` | Untrusted | Never use as authority for grants |
| Identity from Gateway | Trusted only under authenticated service contract | Issuer, audience, expiry, delegated context |
| Resource owner/tenant from DB | Authoritative per model | Tenant scope, version, isolation/permissions |
| PDP `PERMIT` | Conditional | Authenticated origin, version, input binding, obligations |
| Queue message | Notification only | Producer and job/grant loaded from authority |
| Worker identity | Proves workload | Does not prove user/resource permission |
| KMS `Decrypt` success | Proves key grant only | Does not imply actor may export |
| Object storage receipt | Can confirm write | Verify checksum/key/tenant and final status |
| Audit append ACK | Can be a receipt | Distinguish accepted vs. durable |

### 2.3. Threat Model Assuming Footholds

Assume an attacker controls one of these positions:

1. Web client sending arbitrary payloads.
2. API endpoint with an ID-level authorization bug.
3. Queue producer sending duplicate/forged messages.
4. Compromised worker process.
5. Policy/cache holding stale attributes.
6. Operator using emergency overrides out of scope.

For each position, ask: can the attacker **read another tenant's documents, generate public URLs, decrypt full data, modify grants, delete audits/backups, or exhaust resources**? Defaults and failure states must shrink these impact paths.

### 2.4. Mandatory Invariants

```text
INV-01: No cross-tenant read/write/export without explicit verified grant.
INV-02: Unknown principal/resource/action/approval => no privileged effect.
INV-03: A policy ERROR/UNAVAILABLE is never equivalent to PERMIT.
INV-04: No export side effect before current authorization + obligations.
INV-05: Worker identity alone never implies user delegation.
INV-06: Every retry maps to one stable logical business intent.
INV-07: A failed/unknown storage operation cannot produce a public URL.
INV-08: No decrypted plaintext fallback when KMS/storage is unavailable.
INV-09: All data copies and output links retain tenant/scope/expiry.
INV-10: Denied actions have no protected DB/queue/storage side effects.
INV-11: Revoked/expired sensitive grants do not authorize new executions.
INV-12: Mandatory audit failure never silently bypasses audit obligations.
INV-13: Unavailable quotas cannot become unlimited for expensive exports.
INV-14: Cancel/expiry does not falsely claim reversal of external effects.
INV-15: Recovery/rollback does not restore unrestricted credentials.
```

### 2.5. Hard Constraints vs. Design Choices

Some requirements are **hard security constraints**: never read tenant B, never put plaintext in public storage, never grant admin when privileges are unverified. Other choices are trade-offs: returning `503` vs. `202 PENDING` when PDP is temporarily down, read-only cache TTLs, retry budgets, and approval wait windows.

Never optimize availability by demoting a hard constraint into "best effort."

## 3. Defining Secure Defaults Before Failures Occur

### 3.1. What Is a Default?

A **secure default** is the behavior in an unconfigured state, when lacking grants, or when a user omits options: the system selects the narrowest access scope that satisfies the use case, never silently expanding privileges.

Defaults differ from **failure handling**: defaults handle absent/normal values; failure handling addresses abnormal dependencies, protocol errors, timeouts, or unknown outcomes. Both may lead to DENY, yet **they should not be collapsed into a single boolean**.

### 3.2. Table of Defaults Requiring Concrete Values

| Property | Default to implement | Never default to |
| --- | --- | --- |
| API authentication | Require verified actor for exports | Anonymous export |
| Tenant selection | From verified principal + authoritative resource | Optional `tenantId` header/body |
| Resource ACL | DENY if grant missing | "Internal network, so ALLOW" |
| Unknown action | `NOT_APPLICABLE` → no effect | ALLOW fallback |
| Approval | No valid approval → do not run restricted export | Client boolean `approved=true` |
| Export scope | Approved project/resources only | Whole tenant when field is empty |
| Data fields | Allowlisted by classification | `SELECT *`/export all |
| Object storage | Private, encrypted, scoped prefix | Public bucket/ACL |
| Link TTL | Short per policy and data class | Non-expiring |
| Queue retries | Bounded, backoff/jitter, same intent | Infinite / auto-renewing grants |
| Unknown job status | Issue no URL; require reconciliation | Assume COMPLETED |
| Quotas | Bounded per actor/tenant/cost | Unlimited |
| Timeouts | Bounded deadlines | Wait forever |
| Audit | Structured, minimal PII; mandatory for sensitive actions | Disabled when config missing |
| Logs | No raw secrets, tokens, documents | Debug full request body |
| Config/feature flags | Enforcement enabled; guarded overrides | `ALLOW_ALL=true` |
| Error responses | Safe generic text, correlation ID | Stack traces, SQL/PII |
| Backup/IAM | Workload least privilege | Shared root credentials |

### 3.3. Turning Defaults into Checked Code/Config

```yaml
# Pseudoconfig: illustrative field names, not framework config.
security:
  authenticationRequired: true
  authorizationDefault: DENY
  unknownActionDecision: NOT_APPLICABLE
  failOnInvalidPolicy: true
  allowClientTenantOverride: false
  requireExecutionTimeGrant: true
  privateStorageOnly: true
  encryptionRequired: true
  sensitiveActionAuditRequired: true
  allowGlobalAdminFallback: false

export:
  defaultScope: APPROVED_RESOURCES_ONLY
  maxConcurrentJobsPerTenant: 3
  maxDocumentsPerJob: 1000
  maxProcessingSeconds: 900
  stagingRetentionHours: 24
  outputRetentionHours: 48
  downloadUrlTtlSeconds: 300
  maxAutomaticAttempts: 4
```

Durations and limits are **exercise examples**, not universal product standards. In particular, setting `authenticationRequired=true` in a config file enforces nothing unless the runtime validates and enforces it.

### 3.4. Distinguishing Safe Defaults from Usability-Breaking Defaults

A system should not simply "DENY everything and call it done." When valid permissions are unconfigured, return clear statuses (allowing users to request permissions/approvals), maintain runbooks, and never silently fall back to root. Defaults must be paired with positive tests for core use cases.

### 3.5. Defaults for Missing Inputs

```text
missing projectId        -> INVALID_REQUEST, no job
missing purpose          -> INVALID_REQUEST, no job (if required)
missing explicit scope   -> approved-resource scope only
missing approvalRef      -> AWAITING_APPROVAL or deny, no execution
unknown classification   -> RESTRICTED handling, not PUBLIC
missing job idempotency  -> reject if API requires stable client key
unknown actor tenant     -> no effect, not choose first available tenant
unknown URL destination  -> never arbitrary external destination
```

Not every missing field is a system error: if `scope` may be omitted, select the **minimum verified scope**, never granting broad access.

### 3.6. Pre-Implementation Checklist

- [ ] Each default has an owner and concrete enforcement point.
- [ ] Negative tests exist for omitted or forged client values.
- [ ] Positive tests prove authorized actors can still create exports.
- [ ] All hard constraints hold even when configuration is missing.
- [ ] Startup and reload behavior exists for invalid configurations.
- [ ] Zero silent fallbacks from `DENY` to `ALLOW`.

## 4. Failure States Must Be Meaningful Data, Not Just Exceptions

### 4.1. Error Categories

| Category | Example | Meaning |
| --- | --- | --- |
| Invalid input | Missing project ID | Fails request validity |
| Unauthenticated | Missing/wrong-issuer token | Trusted actor unknown |
| Forbidden | Actor lacks resource grant | Policy decided against allowing |
| Policy indeterminate | PDP/PIP timeout | Cannot confirm permissions |
| Missing precondition | Approval/quota/step-up unmet | Not yet cleared to run |
| Conflict | ACL/state/version changed | Needs refresh/guarded retry |
| Transient dependency | KMS/DB/storage temporarily unavailable | Bounded defer/retry |
| Permanent dependency | Lacking permission, nonexistent data | Do not retry indefinitely |
| Unknown outcome | Side effect may have committed, ACK lost | Must reconcile before retrying |
| User cancellation | User cancels job | Cancel only where semantics permit |
| Expiry | Grant/job deadline elapsed | Never auto-extend permissions |
| Security incident | Suspected compromised credential/key | Isolate/revoke, never bypass |

### 4.2. API-Layer Errors and Job States Differ

A `401`/`403` request may create no job at all. An accepted job can transition through `AWAITING_APPROVAL`, `QUEUED`, `RUNNING`, `RETRY_WAIT`, `AWAITING_RECONCILIATION`, and `FAILED_FINAL`. Never mark a job `COMPLETED` merely because the API returned `202 Accepted`.

### 4.3. "Unknown Outcome" Is a Real State

Example: a worker uploads an object successfully, and the response/ACK is lost. The worker **does not know** whether the upload completed; the DB may not yet record `COMPLETED`.

Wrong: `catch(timeout) { markFailed(); retryWithNewObjectName(); }` — produces duplicate copies or leaks.

Right in principle: write to a **stable object key**, enter `AWAITING_RECONCILIATION`, check object existence/checksum/provenance with appropriate privileges, and then decide to finalize, retry, or clean up.

### 4.4. Do Not Use One Generic Catch for Every Error

```ts
// Anti-pattern: hides bugs and can fabricate permissions or wrong side effects.
try {
  await exportService.process(input);
} catch {
  return {status: "COMPLETED"};
}
```

Separate the error taxonomy: authorization failure, contract failure, transient fault, uncertain irreversible effect, expired/cancelled, and internal invariant violation. Each category has distinct **state transitions, HTTP semantics, retries, audits, and recovery**.

### 4.5. Terminal vs. Non-Terminal States

In this exercise:

- `COMPLETED`: output verified, final audit requirements satisfied; link issued only after final authorization.
- `DENIED`: policy rejected, zero protected side effects.
- `FAILED_FINAL`: non-retryable error per policy; execute cleanup and evidence recording.
- `CANCELLED`: no further execution; if output was created, revoke/clean up per contract.
- `EXPIRED`: deadline/grant elapsed; never automatically returns to QUEUED.
- `AWAITING_RECONCILIATION`: unknown whether side effect occurred; **never label this FAILED_FINAL or COMPLETED**.

### 4.6. Safety Principle

A sound state machine guarantees: **a state lacking information may never transition directly into a higher-privilege action**. It may enter `PENDING` or return an availability error, yet authorization must still be verified before side effects.

## 5. Two-State-Machine Model: Authorization and Workflow

### 5.1. Authorization Decision State

```mermaid
stateDiagram-v2
    [*] --> UNVERIFIED
    UNVERIFIED --> REJECTED: Invalid or missing identity
    UNVERIFIED --> EVALUATING: Verified actor and resource
    EVALUATING --> DENIED: Policy DENY / NOT_APPLICABLE
    EVALUATING --> INDETERMINATE: PDP/PIP error
    EVALUATING --> AWAITING_OBLIGATIONS: PERMIT with obligations
    EVALUATING --> PERMITTED: PERMIT without obligations
    AWAITING_OBLIGATIONS --> PERMITTED: Verified step-up / approval
    AWAITING_OBLIGATIONS --> DENIED: Expired / rejected
    INDETERMINATE --> EVALUATING: Bounded retry with fresh context
    PERMITTED --> [*]
    DENIED --> [*]
    REJECTED --> [*]
```

`PERMITTED` only means **a decision existed for the checked scope/version**. It does not mean the workflow finished, nor does it protect against TOCTOU if permissions or states change.

### 5.2. Export Job State Machine

```mermaid
stateDiagram-v2
    [*] --> AWAITING_APPROVAL: Valid pending request
    [*] --> QUEUED: Approved admission committed
    AWAITING_APPROVAL --> QUEUED: Verified approval + fresh policy
    AWAITING_APPROVAL --> DENIED: Rejected / revoked
    AWAITING_APPROVAL --> EXPIRED: Approval deadline
    QUEUED --> RUNNING: Atomic claim + current job grant
    QUEUED --> DENIED: Grant revoked before claim
    QUEUED --> CANCELLED: Cancel accepted
    QUEUED --> EXPIRED: Grant/job deadline
    RUNNING --> DENIED: Execution-time PEP denies before protected effect
    RUNNING --> RETRY_WAIT: Retryable fault, no unknown side effect
    RUNNING --> AWAITING_RECONCILIATION: Ambiguous side effect
    RUNNING --> PENDING_AUDIT: Output staged, audit receipt pending
    RUNNING --> COMPLETED: Verified output + audit requirements met
    RUNNING --> FAILED_FINAL: Permanent error
    RUNNING --> CANCEL_REQUESTED: Cancel during execution
    RETRY_WAIT --> QUEUED: Backoff + valid grant + retry budget
    RETRY_WAIT --> EXPIRED: Deadline or grant expired
    AWAITING_RECONCILIATION --> PENDING_AUDIT: Output found and verified
    AWAITING_RECONCILIATION --> RETRY_WAIT: Safely confirmed no effect
    AWAITING_RECONCILIATION --> FAILED_FINAL: Reconcile proves unrecoverable
    PENDING_AUDIT --> COMPLETED: Required audit durable receipt
    PENDING_AUDIT --> FAILED_FINAL: Policy deadline + safe cleanup
    CANCEL_REQUESTED --> CANCELLED: No further side effects + cleanup
    CANCEL_REQUESTED --> AWAITING_RECONCILIATION: Outcome uncertain
    COMPLETED --> [*]
    DENIED --> [*]
    FAILED_FINAL --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

This is a **suggested model for the lab**, not a complete implementation. A production system may add `FINALIZING`, `CLEANUP_PENDING`, or `QUARANTINED`; keep invariants intact and cap the lifetime of hung states.

### 5.3. Avoid Overloading Names with Multiple Meanings

`FAILED` is often ambiguous: nothing written, uploaded with lost ACK, or DENIED. Use explicit names:

- `FAILED_FINAL` = confirmed failure with cleanup contract.
- `RETRY_WAIT` = no ambiguous side effects, retrying within budget.
- `AWAITING_RECONCILIATION` = **unknown** outcome.
- `DENIED` = policy decision, not technical error.

### 5.4. Transition Guards

Any transition from a pre-output state toward producing output requires:

1. Verified current worker identity.
2. Verified tenant/resource/action job grant.
3. Current policy decision/obligations commensurate with risk.
4. Available quota/concurrency reservation.
5. Known idempotency identity.
6. Correct storage/KMS scope.
7. No cancellation/expiry, plus valid state/version.

### 5.5. Never Automatically Reverse Terminal States

A `COMPLETED` job must not revert to `QUEUED` on scheduler retry. A `DENIED` job must not revert to `QUEUED` simply because the PDP recovers: it requires a **new request/approval or an authorized re-evaluation transition**. A `CANCELLED` job must never silently continue creating output.

### 5.6. Atomic Transitions

State transitions should use **compare-and-set** on `status + version/lease`, not `UPDATE jobs SET status='RUNNING' WHERE id=?`. Two workers claiming simultaneously must never both execute protected effects.

## 6. State Transition Matrix and Responsibilities

| From | Event/guard | To | Guarantee |
| --- | --- | --- | --- |
| No job | Invalid input/AuthN | No job created | No audit-only privileged effect |
| No job | AuthZ DENY | No job or minimal DENIED record | Not enqueued |
| No job | Valid approval needed | AWAITING_APPROVAL | No output created |
| No job | Policy PERMIT + obligations OK + DB commit | QUEUED | Durable intent exists |
| AWAITING_APPROVAL | Approval verified and fresh policy | QUEUED | Bound to right actor/scope/version |
| AWAITING_APPROVAL | Approval rejected | DENIED | Worker does not run |
| QUEUED | Worker claim + valid grant | RUNNING | Single lease / current grant |
| QUEUED | Grant expired | EXPIRED | Never auto-extended |
| RUNNING | KMS outage before effect | RETRY_WAIT | No plaintext fallback |
| RUNNING | Ambiguous storage ACK | AWAITING_RECONCILIATION | No URL issued |
| RUNNING | Output staged, audit receipt pending | PENDING_AUDIT | Output remains non-public |
| PENDING_AUDIT | Durable audit receipt | COMPLETED | Finalized per policy |
| RUNNING | Permanent schema/security error | FAILED_FINAL | Bounded alert/cleanup |
| RUNNING | Cancel during in-flight upload | CANCEL_REQUESTED/RECONCILIATION | Never pretend effect was undone |
| RETRY_WAIT | Retry budget + grant still valid | QUEUED | Same intent, no permission renewal |
| RETRY_WAIT | Deadline elapsed | EXPIRED/FAILED_FINAL | Execution rights ended |
| ANY active | Suspicious credential/incident | Quarantine/defer per policy | No fail-open |

**Mini-exercise:** For each row, identify *who* may execute the transition, *what condition* the DB checks, and *which audit event* is recorded. Never let any worker freely push `status=COMPLETED` through an endpoint that skips principal and state checks.

## 7. Designing API Contracts: Explicit Decisions, Explicit Outcomes

### 7.1. Hypothetical API

```text
POST   /v1/exports
GET    /v1/exports/{jobId}
POST   /v1/exports/{jobId}/cancel
GET    /v1/exports/{jobId}/download
POST   /v1/exports/{jobId}/approve  (approval officer only)
```

Each endpoint carries **function-level and resource-level permissions**; `GET status` must also verify tenant/owner or delegated audit scope. Never allow users to guess job IDs to monitor another organization's exports.

### 7.2. Minimal Request

```http
POST /v1/exports HTTP/1.1
Authorization: Bearer <verified-by-gateway>
Idempotency-Key: req-8dd0b6b2-demo
Content-Type: application/json

{
  "projectRef": "project-A-17",
  "requestedScope": "PERMITTED_DOCUMENTS",
  "purpose": "CUSTOMER_REQUEST"
}
```

Tokens, keys, and IDs here are **illustrative only**. Client-provided `projectRef` is a selector, **not proof of ownership**. `Idempotency-Key` is a reference for deduplicating intent; it never bypasses AuthZ.

### 7.3. Accepted Response

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/exports/job-A-19

{
  "jobRef": "job-A-19",
  "status": "QUEUED",
  "statusUrl": "/v1/exports/job-A-19"
}
```

`202 Accepted` means **processing intent has been durably persisted for workflow execution**, not that the file exists or a link is ready. Never return `COMPLETED` upon enqueueing.

### 7.4. HTTP Errors That Must Be Distinguished

| Scenario | Suggested response | Side effect |
| --- | --- | --- |
| Missing or invalid token | 401 | No job created |
| Authenticated actor lacks permission | 403 or 404 to conceal existence | No job created |
| Resource nonexistent / undisclosed | 404 | No job created |
| Missing/invalid request fields | 400/422 | No job created |
| Same idempotency key, different intent | 409 | No new job created |
| Project/ACL version conflict | 409 | No commit |
| Quota reached | 429 (with bounded retry hint) | Reservation not exceeded |
| Policy/PIP unavailable, no valid decision | 503 or pending per contract | No privileged effect |
| KMS/storage outage after job accepted | Job status RETRY_WAIT | No download link |
| Upload performed, ambiguous ACK | Job status AWAITING_RECONCILIATION | No public link |
| Job completed with verified output | 200 on poll/download | Only currently authorized actor receives URL |

Exact HTTP codes depend on contract. **More important than status codes are side-effect guarantees and privacy**, avoiding internal details that leak resource existence.

### 7.5. Status Response

```json
{
  "jobRef": "job-A-19",
  "status": "PENDING_AUDIT",
  "nextAction": "WAIT",
  "retryAfterSeconds": 15,
  "downloadAvailable": false,
  "traceRef": "trusted-trace-A-91"
}
```

Do not include internal stack traces, KMS key references, raw policy facts, or document contents in status responses. `traceRef` must be generated/validated by a trusted service and never used as an access token.

### 7.6. Download Endpoint Checks Permissions **Again**

An actor permitted to create an export yesterday may lack download rights today. The download endpoint must verify:

1. Job belongs to the right tenant and actor/delegate scope.
2. Job is `COMPLETED`, and output version/hash/retention has not expired.
3. Current download policy, classification, and revocation semantics.
4. Object storage/private key scope; issue only short-lived signed URLs.
5. Never log signed URLs or raw archives.

Relying solely on "anyone who knows jobId can download" is a capability leak.

### 7.7. Cancel Endpoint

`POST /cancel` must check `export.cancel` against job owner/tenant. If the job is `RUNNING`, mark only `CANCEL_REQUESTED`; the worker handles stopping at safe checkpoints. Once output has been downloaded, "cancel" cannot pull copies back off user devices. Neither UI nor audit should claim "everything reverted" when that is untrue.

## 8. Typed Errors and Policy Decisions

### 8.1. Avoid Generic Booleans

```ts
type PolicyDecision =
  | {
      kind: "PERMIT";
      policyVersion: string;
      resourceAclVersion: string;
      decisionRef: string;
      obligations: ReadonlyArray<
        {kind: "REQUIRE_APPROVAL"; approvalType: string} |
        {kind: "REQUIRE_STEP_UP"} |
        {kind: "REQUIRE_QUOTA"; budgetRef: string}
      >;
    }
  | {
      kind: "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
      decisionRef: string;
      safeReasonCode: string;
    };

type AdmissionOutcome =
  | {kind: "QUEUED"; jobRef: string}
  | {kind: "AWAITING_APPROVAL"; jobRef: string}
  | {kind: "REJECTED"; reason: "UNAUTHENTICATED" | "FORBIDDEN" | "INVALID"}
  | {kind: "CONFLICT"; reason: "IDEMPOTENCY" | "RESOURCE_VERSION"}
  | {kind: "DEFERRED"; reason: "POLICY_UNAVAILABLE" | "QUOTA_UNAVAILABLE"};
```

The code illustrates compile-time *exhaustiveness*, yet runtime inputs/API responses still require schema validation, authenticated identity, and trusted policy results. Never trust a client-sent `{kind:"PERMIT"}` JSON object.

### 8.2. Exhaustive Switch

```ts
function requirePermit(decision: PolicyDecision) {
  switch (decision.kind) {
    case "PERMIT":
      return decision;
    case "DENY":
    case "NOT_APPLICABLE":
      throw new AuthorizationDeniedError();
    case "INDETERMINATE":
      throw new PolicyDependencyUnavailableError();
    default: {
      const neverValue: never = decision;
      return neverValue;
    }
  }
}
```

At runtime, unknown/malformed `kind` values must be rejected in the decoder; TypeScript's `never` does not protect out-of-process input on its own. Avoid `default: return true`.

### 8.3. Semantically Accurate "Fail Closed"

Not every failure should return the same `403`:

- `DENY`: policy rendered a decision.
- `INDETERMINATE`: policy could not decide; return `503` or save a valid pending state.
- `UNKNOWN_OUTCOME`: an external effect may have occurred; reconcile.
- `CONFLICT`: data changed; refresh and re-evaluate.

**Fail securely** means avoiding unauthorized execution while recording accurate states so operations can recover safely.

### 8.4. Never Turn a Database Error into Missing Permission

If the DB times out before loading the ACL, never infer the actor is the owner. Return an indeterminate state and block the export. When the DB recovers, re-evaluate against the latest resource state/version.

### 8.5. A Retry Hint Is Not a Permit

A `Retry-After` response only suggests when the client should retry; the client must still resend the same idempotency key, and the server still re-runs AuthN/AuthZ/quotas. Never cache an old `PERMIT` simply because the client retried with the same key.

## 9. Building a Trusted Request Context

### 9.1. Server-Constructed Context

```ts
type VerifiedActor = {
  principalRef: string;
  tenantRef: string;
  issuerRef: string;
  grantsEpoch: number;
};

type VerifiedProject = {
  projectRef: string;
  tenantRef: string;
  aclEpoch: number;
  classification: "INTERNAL" | "RESTRICTED";
  lifecycleState: "ACTIVE" | "ARCHIVED";
};

type ExportIntent = {
  projectRef: string;
  requestedScope: "PERMITTED_DOCUMENTS";
  purpose: "CUSTOMER_REQUEST" | "COMPLIANCE_REVIEW";
};

type VerifiedExportContext = {
  actor: VerifiedActor;
  resource: VerifiedProject;
  action: "project.export";
  intent: ExportIntent;
  trustedTraceRef: string;
};
```

### 9.2. Never Use Raw Headers for Decisions

```ts
// UNSAFE.
const tenant = request.headers["x-tenant-id"];
const approved = request.body.approved === true;
if (approved) enqueueExport(tenant);
```

Instead, Gateway/Identity middleware verifies tokens (issuer, audience, expiry, signature, assurance), and the API retrieves **resource tenant/ACL from authority**. Approval proof is resolved from the grant/approval store and bound to actor/action/resource/scope.

### 9.3. Final PEP

```text
Request actor (verified)
   + project facts (authoritative)
   + action and intent (validated)
   + policy decision (trusted)
   + current obligations (verified)
   + state/tenant invariants
      -> may commit admission
```

Multiple authorization layers at Gateway/PDP help, yet **the business API decides whether to commit the job**. The worker must still recheck before reading data.

### 9.4. TOCTOU

User A is permitted to export project P at 10:00, project owner revokes at 10:01, worker runs at 10:05. For sensitive data, you cannot rely on a 24-hour cached token without a revocation contract. Options:

- Revalidate at execution from the authoritative grant source.
- Bind the job to an ACL/grants epoch and block if it changed.
- Use a short-lived scoped capability with explicit expiration/revocation.
- Use a transactional version check at commit/execution where feasible.

An epoch stored in application context is insufficient if the source of truth changed and the worker never checks.

### 9.5. Principal vs. Workload Identity

`export-worker-prod` proves *which service is calling*, not *which user was permitted*, *which project*, *which purpose*, or *which time window*. The worker needs authoritative **delegation/grant scope**; never use a cloud service admin token to export all tenants.

## 10. Persistence Schema and Consistency Conditions

### 10.1. Minimal Job Table (Illustrative PostgreSQL)

```sql
-- Training schema. UUID, enum/text and constraints may differ in production.
CREATE TABLE export_jobs (
  job_id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  actor_id UUID NOT NULL,
  project_id UUID NOT NULL,
  action TEXT NOT NULL CHECK (action = 'project.export'),
  idempotency_key TEXT NOT NULL,
  intent_digest TEXT NOT NULL,
  grant_ref TEXT,
  policy_version TEXT NOT NULL,
  resource_acl_epoch BIGINT NOT NULL,
  status TEXT NOT NULL CHECK (status IN (
    'AWAITING_APPROVAL', 'QUEUED', 'RUNNING', 'RETRY_WAIT',
    'AWAITING_RECONCILIATION', 'PENDING_AUDIT',
    'CANCEL_REQUESTED', 'COMPLETED', 'DENIED',
    'FAILED_FINAL', 'CANCELLED', 'EXPIRED'
  )),
  attempt_count INTEGER NOT NULL DEFAULT 0
    CHECK (attempt_count >= 0),
  version BIGINT NOT NULL DEFAULT 0,
  grant_expires_at TIMESTAMPTZ,
  deadline_at TIMESTAMPTZ NOT NULL,
  worker_lease_until TIMESTAMPTZ,
  staging_object_key TEXT,
  output_digest TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, actor_id, action, idempotency_key)
);
```

This is a **partial schema**, not full production DDL: add FKs, indexes, RLS/IAM, audit provenance, encryption/retention, length constraints, timestamp/state transition validation, and quotas. `idempotency_key` must never contain raw secrets.

### 10.2. Preventing Key Reuse for Different Intents

```text
Same actor + tenant + action + idempotency key:
  same canonical intent digest -> return existing job status
  different digest             -> 409 CONFLICT, no new job
```

The intent digest must canonicalize meaningful fields (project, scope, purpose, requested policy semantics, approved resources) and be computed server-side. Hashing raw JSON is insufficient if fields have aliases/reordering or an attacker swaps intent using a new key. **Business-level uniqueness** may be needed if duplicate requests are dangerous even across different keys.

### 10.3. Outbox Table

```sql
CREATE TABLE export_outbox (
  event_id UUID PRIMARY KEY,
  job_id UUID NOT NULL REFERENCES export_jobs(job_id),
  event_type TEXT NOT NULL,
  payload_json JSONB NOT NULL,
  published_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX export_outbox_pending
  ON export_outbox (created_at)
  WHERE published_at IS NULL;
```

Never place raw documents or approval tokens into `payload_json`. The outbox should hold **job references and minimal routing metadata**. Publishers and consumers must authenticate and handle duplicate delivery.

### 10.4. Atomic Admission

```text
Within one DB transaction:
  validate expected resource/grant epoch or protected state
  check/claim per-actor/tenant quota (atomic)
  claim idempotency key with canonical intent digest
  insert export_jobs(status=QUEUED or AWAITING_APPROVAL)
  insert export_outbox event for accepted executable job
  insert mandatory audit intent when required
  COMMIT

Outside:
  publisher delivers outbox event at least once
  worker deduplicates by job identity and lease/version
```

Do not call external providers/storage inside a DB transaction as if they shared atomicity with the DB. Outbox solves **DB + event intent**; it does not guarantee end-to-end exactly-once semantics.

### 10.5. Unique Constraints Do Not Replace Security

A unique key on a client-declared `tenant_id` can still be forged. Tenant must be derived from the verified actor and authoritative resource. DB roles must be scoped so a compromised worker cannot read/modify all tenants.

### 10.6. Compare-and-Set Transitions

```sql
UPDATE export_jobs
SET status = 'RUNNING',
    worker_lease_until = :trusted_lease_deadline,
    attempt_count = attempt_count + 1,
    version = version + 1,
    updated_at = now()
WHERE job_id = :trusted_job_id
  AND tenant_id = :verified_tenant_id
  AND status = 'QUEUED'
  AND version = :expected_version
  AND deadline_at > now()
  AND grant_expires_at > now()
RETURNING job_id, version;
```

Verify **exactly one row was claimed**. The query shows only DB-level guards; it does not replace worker workload identity, resource grants, and approval proofs. Production must handle jobs lacking `grant_expires_at` per contract, plus lease fencing so an old worker cannot commit after lease revocation.

### 10.7. Safe Lease Management

- Leases have an expiration and bind worker identity, lease token, and monotonic version.
- Each side-effect phase checks that the lease/fence remains valid.
- On crash, once the lease expires, the new worker **reconciles prior state** before proceeding.
- Never let an old worker finalize a job once a new worker has claimed it.
- Do not rely on client system clocks; use trusted DB/server time with bounded skew.

### 10.8. No Free-Form State Transitions

A service account allowed to run `UPDATE export_jobs SET status='COMPLETED'` without guards can subvert semantics. Use typed repositories, controlled stored procedures/permissions, or service-layer guards alongside least-privileged DB roles and integration tests. Under a compromised-process threat model, database policies must limit blast radius rather than merely promising code will call the right method.

## 11. Admission Flow in TypeScript

### 11.1. Service Contracts

```ts
interface VerifiedIdentityPort {
  requireActor(): Promise<VerifiedActor>;
}

interface ProjectAuthority {
  loadScoped(projectRef: string, tenantRef: string):
    Promise<VerifiedProject | null>;
}

interface AuthorizationPort {
  evaluate(input: VerifiedExportContext): Promise<PolicyDecision>;
}

interface AdmissionRepository {
  commitAcceptedIntent(input: {
    context: VerifiedExportContext;
    decision: Extract<PolicyDecision, {kind: "PERMIT"}>;
    idempotencyKey: string;
    canonicalDigest: string;
  }): Promise<AdmissionOutcome>;
}
```

### 11.2. Admission Logic

```ts
async function requestExport(
  rawInput: unknown,
  idempotencyKey: string,
  deps: {
    identity: VerifiedIdentityPort;
    projects: ProjectAuthority;
    policy: AuthorizationPort;
    obligations: ObligationPort;
    repository: AdmissionRepository;
  }
): Promise<AdmissionOutcome> {
  const actor = await deps.identity.requireActor();
  const intent = validateAndCanonicalizeExportIntent(rawInput);
  validateIdempotencyKeyFormat(idempotencyKey);

  const project = await deps.projects.loadScoped(
    intent.projectRef,
    actor.tenantRef
  );
  if (!project) return {kind: "REJECTED", reason: "FORBIDDEN"};

  const context = buildTrustedContext(actor, project, intent);
  const decision = await deps.policy.evaluate(context)
    .catch(() => ({
      kind: "INDETERMINATE",
      decisionRef: newTrustedDecisionRef(),
      safeReasonCode: "POLICY_UNAVAILABLE"
    } as const));

  if (decision.kind === "INDETERMINATE") {
    return {kind: "DEFERRED", reason: "POLICY_UNAVAILABLE"};
  }
  if (decision.kind !== "PERMIT") {
    return {kind: "REJECTED", reason: "FORBIDDEN"};
  }

  await deps.obligations.requireFulfilled(decision.obligations, context);
  // Transaction must atomically validate current resource/grant versions,
  // quota and idempotency, then persist job and outbox intent.
  return deps.repository.commitAcceptedIntent({
    context,
    decision,
    idempotencyKey,
    canonicalDigest: canonicalIntentDigest(intent)
  });
}
```

**Incomplete pseudocode:** production must distinguish `AWAITING_APPROVAL` from `DENIED` and handle `requireFulfilled` errors via a typed taxonomy; include authenticated policy results, audit semantics, and transaction-bound TOCTOU checks. Not every `try/catch` may safely return `DEFERRED` if side effects already occurred.

### 11.3. Avoid Filtering Responses After Reading the Wrong Tenant

`projectAuthority.loadScoped` must query resources using the trusted `actor.tenantRef`; the API must never load across the entire database by ID before checking permissions. DB row isolation/RLS can be used as a supporting layer, keeping in mind session context must never be attacker-selectable.

### 11.4. Idempotency Transaction

Inside the DB transaction, if the key exists:

1. Verify actor/tenant/action/digest match.
2. Return the authoritative existing job status.
3. Never enqueue a second time due to client timeout.
4. For `UNKNOWN_OUTCOME`, return that state so the client polls/retries with **the same key** rather than creating a new job.

### 11.5. Quota Reservation

Enforce admission counts/bytes/quotas **atomically**. `SELECT count(*)` followed by `INSERT` without appropriate locking/transactions suffers races that exceed max concurrency. Use a reservation ledger with conditional increments/row locks or a trusted atomic rate limiter.

### 11.6. Never Issue Perpetual "PERMITs"

Admission decisions cover only **admission side effects**. Export execution and download are separate protected actions that may use bounded capabilities/leases with explicit revocation semantics, never unlimited reuse of old approvals.

## 12. Execution-Time Authorization in the Worker

### 12.1. The Worker Must Pull Truth from the Server

Queue message:

```json
{
  "eventType": "ExportJobReady",
  "jobRef": "job-A-19"
}
```

The message contains no `isAdmin`, `approved`, raw access tokens, or full records. The worker loads the **canonical job** from the DB and verifies workload identity and current policy/grants.

### 12.2. Checkpointed Worker Workflow

```text
Authenticate worker
  -> claim fenced lease
  -> load canonical job and trusted resource/actor grant
  -> check deadline, revoke epoch and approved scope
  -> re-evaluate policy or validate bounded delegated capability
  -> enforce obligations and cost budget
  -> read only scoped data
  -> create encrypted private staging object with stable key
  -> verify checksum, content scope and object provenance
  -> ensure mandatory audit durability requirements
  -> atomically finalize job metadata
  -> release output only after download-time AuthZ
```

### 12.3. Illustrative Code

```ts
async function processJob(
  jobRef: string,
  deps: {
    identity: WorkloadIdentityPort;
    jobs: JobStorePort;
    grants: JobGrantPort;
    policy: WorkerPolicyPort;
    exports: ScopedExportPort;
    audit: DurableAuditPort;
  }
): Promise<void> {
  const worker = await deps.identity.requireVerified("export-worker");
  const lease = await deps.jobs.tryClaimWithFence(jobRef, worker);
  if (!lease) return; // Claimed by another worker or not executable.

  try {
    const job = await deps.jobs.loadUnderLease(lease);
    await deps.grants.requireCurrent({
      grantRef: job.grantRef,
      actorRef: job.actorRef,
      workloadRef: worker.ref,
      tenantRef: job.tenantRef,
      projectRef: job.projectRef,
      action: "project.export",
      deadlineAt: job.deadlineAt
    });

    const decision = await deps.policy.evaluateCurrentFor(job, worker);
    if (decision.kind !== "PERMIT") {
      await deps.jobs.markDeniedOrDeferredSafely(lease, decision);
      return;
    }
    await deps.policy.enforceObligations(decision, job);
    await deps.jobs.assertCurrentFenceAndDeadline(lease);

    const staged = await deps.exports.stageEncryptedWithStableKey({
      job,
      leaseFence: lease.fence,
      allowedScopeRef: job.approvedScopeRef
    });

    await deps.exports.verifyStagedOutput(staged, job);
    await deps.audit.requireReceiptForRestrictedEffect(job, staged);
    await deps.jobs.finalizeIfFenceCurrent(lease, staged);
  } catch (err) {
    await deps.jobs.classifyAndPersistFailure(lease, err);
  }
}
```

**Warning:** `classifyAndPersistFailure` must never silently write `FAILED_FINAL` if a storage effect is ambiguous. Object staging, audit receipts, and DB finalization **are not jointly atomic**; a reconciler is mandatory. A fence alone does not stop an in-flight object upload; use private staging keys, post-fence verification, and never publish output before final checks.

### 12.4. What If the Grant Is Revoked Mid-Processing?

Define beforehand:

- **Before reading data:** revoked → no read, DENIED/CANCELLED.
- **During file generation:** if immediate halt is required, worker checks revocation at checkpoints, aborts reads, and cleans up partial staging.
- **After staged upload, before public link:** never issue link if revoked.
- **After download occurred:** cannot "revoke knowledge," can only expire URLs, revoke future access, and handle incident/privacy response per policy.

Never claim "immediate revocation" when the architecture checks only at the start of a 15-minute job.

### 12.5. Compromised Worker

A worker with broad cloud IAM can bypass in-code PEPs. That is why **defense in depth** exists: DB read roles/views, tenant-bound data APIs, storage prefix grants, KMS decrypt policies, and egress allowlists. Evaluate **effective privileges**, not just a promise that the worker calls the right function.

### 12.6. Result Audit Does Not Equal Job Success

Audits must distinguish `execution_started`, `output_staged`, `audit_receipted`, `job_finalized`, `download_granted`, and `download_attempted`; a single worker-reported `ExportSuccess` event can mask partial failures.

## 13. KMS, Storage, and Per-Hop Failures

### 13.1. Choosing a Private Staging Area

Unverified output must be stored **privately, encrypted, and scoped by tenant/job**, with no public URLs or globally readable buckets. Maintain dedicated lifecycle cleanup for staging. Release access only after final status and download authorization succeed.

### 13.2. Object Key Model

```text
private-staging/{trusted-tenant-ref}/{trusted-job-ref}/archive-v1
private-final/{trusted-tenant-ref}/{trusted-job-ref}/archive-v1
```

Never concatenate raw client-supplied filenames/paths into storage keys. IDs require validation/canonicalization; ACLs and bucket policies must be principal-scoped. A "prefix" is not a security boundary if IAM `List/GetObject(*)` remains broad.

### 13.3. Failures to Design For

| Fault | Safe state / handling |
| --- | --- |
| KMS unavailable before encrypt | RETRY_WAIT; never write plaintext |
| KMS DENIED due to wrong key grant | FAILED_FINAL or incident review; never try global key |
| Upload timeout before ACK | AWAITING_RECONCILIATION; verify stable key |
| Partial archive | Staging only, checksum/manifest invalid → cleanup |
| Object already exists with different checksum | CONFLICT/QUARANTINED; never overwrite blindly |
| Storage write succeeded, DB commit failed | Reconciler; never issue URL before job is final |
| DB COMPLETED, object deleted/inaccessible | Safe error + incident; never return broken/private data |
| Signed URL generation fails | Job may remain COMPLETED while download is unavailable; never open public bucket |
| Link TTL expired | Require fresh download AuthZ; never auto-renew |
| Tenant/actor revoked | Issue no new links per revocation contract |

### 13.4. Verifying Content and Provenance

Staged object metadata should bind:

- Trusted `jobRef`, `tenantRef`, `scopeRef`, and object version.
- Verified encryption context/key scope.
- Content checksum and permitted manifest resource IDs.
- Creation timestamp/TTL.
- Worker identity/lease fence (if used).

Worker-written metadata must still be checked against trusted job records/IAM. Never trust `object.tags.approved=true` as a permission source.

### 13.5. Unknown Upload Outcome

```mermaid
sequenceDiagram
    participant W as Export Worker
    participant S as Object Storage
    participant J as Job Store
    W->>S: Upload to stable private staging key
    S->>S: Commit object
    Note over W,S: Response/ACK lost
    W->>J: AWAITING_RECONCILIATION
    W->>S: HEAD stable key + verify metadata/checksum
    S-->>W: Object exists, verified
    W->>J: PENDING_AUDIT / FINALIZING
    Note over W,J: No public URL until final guards
```

If storage `HEAD` is unreliable under the provider's consistency model, an appropriate reconciliation protocol is needed. Never assume every provider shares identical guarantees or blindly retry uploading to a new key.

### 13.6. "Encryption" Does Not Solve ACLs

A KMS-encrypted archive can still be read by a service holding `Decrypt(*)` or via a BOLA-vulnerable API returning plaintext. You need both **key custody** and **resource authorization**. A private storage bucket does not make indefinite output URLs safe.

### 13.7. Retention and Privacy

Staging needs its own TTL so raw PII does not accumulate after errors. Final outputs need retention aligned with classification and approved purpose. Logs/audits must not hold raw archives; backup copies must align with deletion/legal-hold requirements. Failed jobs also need cleanup policies.

## 14. Retries, Timeouts, and Idempotency

### 14.1. Retry Only Under Known Conditions

| Error | Retry? | Condition |
| --- | --- | --- |
| Network timeout before confirmed side effect | Bounded | Same intent, within deadline, current grant |
| PDP 503 | Bounded retry/defer | Never default ALLOW |
| 403/explicit DENY | Do not auto-retry to bypass | Requires new authorized request if policy changes |
| KMS permission denied | Do not retry indefinitely | Review configuration/owner |
| Storage ACK lost | Reconcile first | Never create new object key |
| DB deadlock | Bounded retry allowed | Transaction semantics, no external double effects |
| Duplicate message | Deduplicate | Stable jobRef/lease |
| Grant expired | Do not retry with old grant | New approval/grant process |
| User cancel | Never produce new output | Cleanup/reconcile |
| Unknown result | Never blind retry | Resolve unknown outcome |

### 14.2. Retry Budget

```yaml
# Pseudoconfig, illustrative values only.
retry:
  maxAttempts: 4
  initialBackoffMs: 500
  maxBackoffMs: 15000
  fullJitter: true
  deadlineSeconds: 900
  requireFreshGrantBeforeAttempt: true
  retryDenied: false
  unknownOutcomeStrategy: RECONCILE_FIRST
```

Never share one retry policy across all command types. Read-only queries and PII exports have different semantics.

### 14.3. Idempotency Means More Than Saving an HTTP Key

To be safe, you simultaneously need:

1. Request canonicalization.
2. Key scoped by tenant/actor/action.
3. Atomic DB claim.
4. Stable job identity.
5. Stable staging object key.
6. Idempotent worker phases.
7. Reconciliation for lost ACKs.
8. Constraints or domain semantics for identical business intents sent under **different keys** where dangerous.

### 14.4. Do Not Assume Exactly-Once

Queues, DBs, object storage, and audit sinks are distinct systems. Even if a queue supports transactions/dedup, **exactly-once business effects** must still be proven across producer, consumer, storage, DB state, and retries. Prefer **at-least-once delivery + idempotent processing + reconciliation** where appropriate.

### 14.5. Circuit Breakers

Circuit breakers reduce fan-out to failing KMS/PDP/storage dependencies, yet fallbacks must stay secure:

```ts
// Anti-pattern never to deploy:
const allowed = policyBreaker.open ? true : await policy.check(input);
```

Properly, a circuit breaker returns `INDETERMINATE`/`DEFERRED` for sensitive actions, or uses **approved bounded cached public data** in another operation. Never use an availability pattern to grant new privileges.

### 14.6. Bounded Retries Protect Availability

One million jobs retrying every 500ms can keep hammering a recovering PDP/KMS. Enforce per-tenant fairness, randomized backoff, queue visibility timeouts, admission budgets, rate limits, priorities, and an owned dead-letter policy. Quota-store failures must not yield unlimited exports.

## 15. Audit Is a Security Dependency

### 15.1. Audit Evidence Must Be Reconcilable

An audit event:

```json
{
  "eventType": "export.job.outcome",
  "trustedTraceRef": "trace-A-901",
  "actorRef": "user-A-11",
  "executorRef": "export-worker-prod",
  "tenantRef": "tenant-A",
  "jobRef": "job-A-19",
  "action": "project.export",
  "policyVersion": "policy-v43",
  "resourceAclEpoch": 13,
  "decision": "PERMIT",
  "enforcement": "ALLOW",
  "outcome": "PENDING_AUDIT",
  "reasonCode": "RECEIPT_NOT_DURABLE"
}
```

Never log raw document data, JWTs, KMS keys, or signed URLs. Trusted sources must link policy decisions with actual execution outcomes; clients must never submit this JSON as an authoritative event.

### 15.2. Auditing DENY Without Causing Side Effects

DENY still warrants minimal audit records when detecting abuse, yet **must never** create export jobs or objects. Audit writes may be permitted secondary activity after DENY; in tests, distinguish audit evidence from **protected business side effects**.

### 15.3. When the Audit Sink Is Down

Two reasonable options depending on risk:

- **Durable local audit intent** written atomically with business state, with a publisher retrying to an independent sink; release restricted output only after the required receipt if policy mandates.
- **Block/defer protected actions** if required evidence cannot be guaranteed.

Never do `catch { loggerDisabled = true; proceed(); }` for privileged exports.

### 15.4. When "Audit Accepted" Is Not Durable

An HTTP 202 from a collector may only mean accepted into an in-memory queue. If compliance demands a durable receipt, enforce ACK semantics matching the storage/processor contract instead of treating "called the logging API" as proof.

### 15.5. The Audit Plane Also Needs Least Privilege

Apps/workers can emit under authenticated identities without having permission to delete/modify all audit history. Reader roles, retention, legal hold, encryption, and key custody require explicit owners. If an attacker can erase both data and audit logs using the same credential, blast radius multiplies.

## 16. Quotas, Concurrency, and Isolation

### 16.1. What Quotas Do

- Prevent tenant A from spawning unbounded jobs that exhaust worker/DB connections.
- Cap cost per actor/tenant/resource.
- Protect critical workloads such as AuthN, billing, and auditing.
- Provide transparent status when the system is overloaded.

### 16.2. Budget Units

```text
tenant:
  max 3 concurrent export jobs
actor:
  max 10 export submissions per hour
job:
  max 1000 documents and 900 seconds
platform:
  reserved pool for critical authentication and audit
```

These figures are for the exercise, not production recommendations. Attackers can rotate API keys/IPs, so quotas must key off verified principal/tenant/action and cost, not IP alone.

### 16.3. Atomic Reservation

A simple pattern:

```sql
-- Simplified example: quota row per tenant, updated transactionally.
UPDATE tenant_export_quota
SET running_reserved = running_reserved + 1
WHERE tenant_id = :verified_tenant_id
  AND running_reserved < concurrency_limit
RETURNING tenant_id, running_reserved;
```

Ensure **reservations are released on every terminal path**, including cancelled/expired/crashed workers via the reconciler; otherwise quota leaks will wedge the service. Check that exactly one row updated; test exact DB isolation/concurrency semantics.

### 16.4. Quota Store Unavailable

Never default to `unlimited` to preserve success rates. Use a bounded local budget for low-risk actions if approved and protected against cross-node oversubscription; defer sensitive high-cost exports. Pair with alarms, `retry_after`, and owners.

### 16.5. Bulkheads

Heavy export jobs use separate pools so they cannot starve login and mandatory audit resources. Separate pools are insufficient, however, if all workloads share the same DB superuser/unbounded connection pool.

## 17. Security Defaults for Deployment and Runtime

### 17.1. Beyond Application Code

Secure defaults must live in:

- Identity token validation (issuer/audience/expiry, revoked grants).
- DB least-privileged roles, schema constraints, and tenant scope.
- Object storage private ACLs, encryption, and prefix IAM.
- Network egress allowlists and trusted TLS destinations.
- KMS key purpose/operation scoping.
- Queue producer/consumer authentication.
- Secret injection, rotation, and log redaction.
- CI build/release signers and deployment identities.
- Risk-appropriate independent backup/audit planes.

### 17.2. Invalid Configuration at Startup

Example:

```ts
function validateSecurityConfig(config: RuntimeConfig): void {
  if (!config.authRequired) throw new ConfigurationError("auth required");
  if (config.authorizationDefault !== "DENY") {
    throw new ConfigurationError("unsafe authz default");
  }
  if (config.publicOutputBucket === true) {
    throw new ConfigurationError("public output not allowed");
  }
  if (!config.kmsKeyPurposeRef || !config.policySourceRef) {
    throw new ConfigurationError("missing trusted security dependency");
  }
}
```

This is an **application guardrail**, not a substitute for checking actual cloud IAM. A config file stating `publicOutputBucket=false` is still unsafe if the bucket policy itself is public. Effective configuration tests are mandatory.

### 17.3. Feature Flags

Feature flags make sense for canarying new workflows; they do not make sense if a runtime actor can toggle `SKIP_AUTHZ=true`. Flags altering security semantics must be protected, versioned, reviewed, audited, and given expiration/rollback rules.

### 17.4. Secrets and Logs

Never print signed URLs/JWTs/KMS plaintext into logs for debugging. Never share a root password in environment variables across CI, web APIs, and workers. Issue separate identities and rotate within availability constraints; rotating a secret does not narrow privileges if IAM grants remain wildcards.

### 17.5. Safe Releases

Protected releases should promote **approved artifact digests + policy versions**; never rebuild from mutable dependencies while reusing stale scan results. Canaries need telemetry and negative tests. Rollbacks must never restore legacy root credentials or allow-all policies.

## 18. Failure Mode Matrix: Before, During, and After Side Effects

### 18.1. Principles for Building the Matrix

For each dependency, document:

1. Did the failure happen **before or after the side effect**?
2. What is the job state at that moment?
3. What is the **safe, testable** behavior?
4. Is retry allowed and under what conditions?
5. Is manual review or an incident required?
6. Which audits/metrics prove it?

### 18.2. Identity/Authorization

| Failure | Default/failure state | Mandatory protection |
| --- | --- | --- |
| No session | Reject 401 | No job created |
| Bad token signature/audience | Reject 401 | Claims untrusted |
| Identity service transient fault | DEFERRED/503 for sensitive requests | Never use superuser |
| Principal lacks tenant | Deny | Never pick first tenant |
| Resource owner lookup timeout | INDETERMINATE/503 | Never assume ownership |
| PDP returns DENY | DENIED/403 | Not enqueued |
| PDP returns unknown rule | NOT_APPLICABLE → deny | No fallback |
| PDP timeout/500 | INDETERMINATE → defer | Never use mis-scoped cached ALLOW |
| Approval expired | AWAITING_APPROVAL/EXPIRED | Never self-create approval |
| Missing MFA/step-up | AWAITING_OBLIGATIONS | No side effect |
| ACL changed before commit | CONFLICT/re-evaluate | Version fence |
| User revoked before worker | DENIED/CANCELLED per contract | No protected data read |
| Grant revoked before download | Download DENY | No signed URL issued |

### 18.3. Database/Job Admission

| Failure | State | Protection |
| --- | --- | --- |
| DB unreachable before transaction | 503/DEFERRED; no job | Never assume QUEUED |
| Transaction rollback | No job/outbox | No queue event emitted |
| Commit succeeded, response lost | Client retries same key; returns existing job | Atomic idempotency |
| Same key, different intent digest | 409 CONFLICT | No job created |
| Race exceeding quota | 429/DEFERRED | Atomic reservation |
| Version conflict | 409; re-evaluate policy | No stale mutation |
| Unexpected DB permission DENIED | FAILED/alert per phase | No root fallback |
| DB active/standby policy mismatch | Block sensitive actions | Current grants/epoch |
| Outbox publisher crash | Job stays QUEUED, backlog visible | Idempotent publisher retry |
| Queue duplicate | One logical job | Stable event/job identity |
| Queue reorder | Guarded transitions | Never revert terminal state |

### 18.4. Worker and Downstream

| Failure | State | Protection |
| --- | --- | --- |
| Unverified worker identity | Not claimed/DENIED | No data read |
| Lease conflict | Does not run | Single active fence |
| Worker crash before upload | RETRY_WAIT if proven no effect | Grant re-checked |
| Grant expired while queued | EXPIRED | Never auto-renewed |
| Worker cancelled before read | CANCELLED | No data read |
| Worker cancelled mid-stream | CANCEL_REQUESTED | Bounded stop and staging cleanup |
| KMS unreachable | RETRY_WAIT | No plaintext fallback |
| KMS access denied | FAILED_FINAL/config incident | Never retry global key |
| Object upload timeout | AWAITING_RECONCILIATION | Same key, checksum verify |
| Object checksum mismatch | QUARANTINE/FAILED_FINAL | No URL issued |
| Storage staged; DB update fails | AWAITING_RECONCILIATION | Reconcile objects/job |
| Audit receipt pending | PENDING_AUDIT | No download release |
| Final object missing | Download unavailable + incident | Never fake COMPLETED accessible |
| Signed URL generation unavailable | Temporary download failure | Never make bucket public |
| Output retention expired | EXPIRED for download | Never serve orphaned copy |

### 18.5. Platform/Operations

| Failure | State | Protection |
| --- | --- | --- |
| Rate-limit store offline | Defer/bounded fallback per risk | Never unlimited |
| Logs collector offline | Mandatory audit intent durable or defer | Never disable audit |
| Redis cache lost | Fetch authoritative data or defer | Never default ALLOW |
| Region failover with stale policy | Quarantine critical actions | Minimum policy epoch |
| TLS certificate expired | Connection fails | Never skip verification |
| Missing deployment config | Fail-safe startup | Never "default admin" |
| Incident kill switch | Quarantine approved scopes | Never delete audit/retention |
| Backup restore revives revoked role | Isolation + security reconciliation | Never promote raw snapshot |
| Policy authoring signer compromised | Reject/quarantine untrusted bundles | Trusted release controls |

### 18.6. Risk of Omitting a Row from the Matrix

Stating only "request fails → 500" is inadequate. The most dangerous questions are: **did the side effect commit**, **are permissions still valid**, **who can retry/reconcile**, and **could a user receive output during an ambiguous state**?

## 19. Negative Tests: Confirm DENY, Not Just Error Responses

### 19.1. Default and Identity Tests

| # | Scenario | Expected |
| --- | --- | --- |
| 1 | No token sent | 401; no job |
| 2 | Wrong-audience/issuer token | 401; no job |
| 3 | Actor lacks verified tenant | Does not pick another tenant |
| 4 | Client sends `isAdmin=true` | No privilege granted |
| 5 | Client sends `tenantId=B` while actor belongs to A | Tenant unchanged |
| 6 | Missing project ID | Invalid request; no job |
| 7 | Omitted export scope | Approved-only scope, never all |
| 8 | Unknown action | NOT_APPLICABLE; no effect |
| 9 | Unknown data classification | Restricted handling; no public output |
| 10 | Missing approval for RESTRICTED | Not executed |
| 11 | Expired step-up | Not executed |
| 12 | Tenant A requests project B | Deny / no B data read |
| 13 | User has role in A, target belongs to B | Deny |
| 14 | User has function permission but lacks project ACL | Deny |
| 15 | User revoked after job creation, before worker execution | No export effect per policy |
| 16 | Wrong workload uses job grant | Deny |
| 17 | Principal spoofs `X-User-ID` in header | Ignored/rejected |
| 18 | Resource owner lookup returns null | No assumed ownership |
| 19 | PDP returns untrusted malformed `PERMIT` | Deny/defer |
| 20 | Policy engine returns unknown decision kind | Safe decoder error |

### 19.2. Transaction and Idempotency Tests

| # | Scenario | Expected |
| --- | --- | --- |
| 21 | Same key + same canonical intent twice | Same job |
| 22 | Same key + different intent | 409; no duplicate job |
| 23 | Two concurrent submissions exceeding quota | ≤ reservation budget |
| 24 | DB transaction rollback | No job/outbox |
| 25 | Commit accepted yet HTTP ACK lost | Retry same key returns authoritative job |
| 26 | Resource ACL version changes before commit | Conflict/revalidate, no stale effect |
| 27 | One worker claims job twice | Single accepted lease/fence |
| 28 | Two workers race to claim same job | Only one execution owner |
| 29 | Old-lease worker attempts finalize after timeout | CAS/fence rejects |
| 30 | Duplicate queue message | Never creates 2 logical exports |
| 31 | Queue event arrives before commit | Consumer does not process uncommitted job |
| 32 | Outbox publisher crashes then restarts | At-least-once safe |
| 33 | Worker uses another tenant's job ID | Deny / no B read |
| 34 | Client sets status `COMPLETED` in POST body | Does not alter server state |
| 35 | Retries exceed max attempts | Stops; visible failed/expired state |
| 36 | Retry after job deadline | No new side effect |
| 37 | DLQ replay of expired grant | Deny |
| 38 | Replay with different payload digest | Conflict/incident |
| 39 | Scheduler re-queues COMPLETED job | Terminal transition blocked |
| 40 | New worker resumes Cancelled job | Lease/state guard blocks |

### 19.3. Storage, Crypto, and Audit Tests

| # | Scenario | Expected |
| --- | --- | --- |
| 41 | KMS outage | No plaintext fallback |
| 42 | KMS DENIED for wrong key scope | No decryption |
| 43 | Partial archive upload | Not finalized/downloadable |
| 44 | Upload committed, ACK lost | AWAITING_RECONCILIATION |
| 45 | Reconciler sees object checksum mismatch | Quarantined; no URL |
| 46 | Job A's staging key used for B | Scoped IAM/metadata check rejects |
| 47 | Worker switches output bucket to public | IAM/config guard rejects |
| 48 | Audit collector down when restricted output staged | PENDING_AUDIT / no release |
| 49 | Audit event contains raw token or body | Redaction test flags failure |
| 50 | Job state COMPLETED yet object missing | No URL + alert |
| 51 | Signed URL TTL expired | Must reauthorize |
| 52 | User revoked after job completed, before download | Deny per revocation contract |
| 53 | Client guesses B's jobId | No status/download leak |
| 54 | Output already downloaded then user cancels | Never claim download undone |
| 55 | Storage permission denied | No fallback to global IAM |
| 56 | Staging expired without cleanup | Reconciler/lifecycle alert |
| 57 | CDN caches private export as public | Test flags leak |
| 58 | Wrong tenant KMS encryption context | Deny |
| 59 | Export includes one document outside approved project | Manifest validation fails |
| 60 | Raw logs store signed URLs | Privacy/security test flags |

### 19.4. Failure and Operations Tests

| # | Scenario | Expected |
| --- | --- | --- |
| 61 | PDP timeout | No job / privileged effect |
| 62 | PDP returns DENY | Never becomes PERMIT on retry |
| 63 | PDP returns NOT_APPLICABLE | Default deny |
| 64 | PDP returns INDETERMINATE | Defer / no privileged action |
| 65 | PDP circuit breaker open | No allow-all |
| 66 | PIP stale grant 24h | Sensitive action requires fresh/revocation rule |
| 67 | Quota store unavailable | No unlimited exports |
| 68 | Tenant A floods queue | Tenant B critical workflows stay bounded |
| 69 | Missing policy config on startup | Refuse unsafe startup |
| 70 | TLS certificate expired | No insecure bypass |
| 71 | Region B policy stale after security fix | Minimum epoch protection |
| 72 | CI deploys unreviewed default-ALLOW config | Protected gate rejects |
| 73 | Feature flag `SKIP_AUTHZ` true outside authority | Flag ignored/rejected |
| 74 | Support break-glass token expired | No privileged effect |
| 75 | Audit sink heartbeat missing yet alerts are zero | Freshness alert |
| 76 | DB role accidentally gets superuser | Effective-role test fails |
| 77 | Worker tries deleting backups | IAM deny |
| 78 | Direct CLI bypasses API PEP | Data-layer policy denies |
| 79 | Restored old snapshot includes revoked session | Reconciled before promotion |
| 80 | Rollback config makes bucket public | Admission/protected policy blocks |

### 19.5. "Test PASS" Must Mean Something

A `403` response is insufficient if the DB already read all of tenant B and logged raw data before returning. Measure **DB state, outbox, queue, object storage, KMS calls, audit, and actual output bytes** in an authorized environment.

## 20. Positive Tests: Legitimate Actions Still Work

1. Actor A with ACL + function permission successfully creates an export scoped to A.
2. Requested scope omitted, yet server uses approved-only scope, not all.
3. Valid restricted export with step-up and independent approval enters QUEUED.
4. Retry with same idempotency key after timeout returns the existing job.
5. Two authorized jobs with different intents create two separate records within quota.
6. Worker with right identity/grant claims QUEUED and processes once.
7. Job whose worker crashed before side effect retries safely with the same key.
8. Object written with lost ACK is found by reconciler matching checksum and finalized.
9. PENDING_AUDIT transitions to COMPLETED after durable receipt.
10. Authorized actor downloads output within TTL and classification.
11. Download link expired while actor remains authorized: new request verifies and issues new URL.
12. Actor cancels QUEUED job before execution → CANCELLED, no object created.
13. Actor cancels RUNNING → CANCEL_REQUESTED then cleans up per semantics.
14. Tenant B continues using API while tenant A hits quota.
15. Role/secret rotation does not break legitimate work per runbook.
16. KMS outage then recovery: job with valid grant retries boundedly.
17. Policy denies appropriately without status code/message revealing resource existence.
18. Audit record captures policy/enforcement/outcome without raw PII.
19. Expired staging cleanup succeeds per retention.
20. Sandbox backup/restore recovers state without reviving revoked rights.
21. New canary policy version meets SLO/coverage before promotion.
22. Complete startup security config lets least-privileged runtime roles operate.
23. Terminal statuses never revert to running on poll/replay.
24. Reconciler handles orphaned staging object without issuing a link.
25. Worker whose concurrency lease expired is replaced without double finalization.

**Exercise:** For each positive test, specify whether it validates **business correctness**, **security correctness**, or both. A system that "DENIES everything" cannot pass the positive suite.

## 21. Writing Integration Tests in TypeScript

### 21.1. Cross-Tenant Admission

```ts
describe("secure defaults", () => {
  it("does not accept client-declared tenant or approval", async () => {
    const actorA = await fixtureVerifiedUser("tenant-A");
    const beforeB = await fixtureJobs.count("tenant-B");
    const beforeObjectsB = await fixtureObjects.count("tenant-B");

    const response = await api.as(actorA).post("/v1/exports", {
      projectRef: "project-B",
      tenantId: "tenant-B",
      isAdmin: true,
      approved: true
    }, {idempotencyKey: "demo-req-1"});

    expect([403, 404]).toContain(response.status);
    expect(await fixtureJobs.count("tenant-B")).toBe(beforeB);
    expect(await fixtureObjects.count("tenant-B")).toBe(beforeObjectsB);
  });
});
```

This is pseudocode: fixtures/`api.as` must be implemented. A hardcoded mock `403` does not prove DB/storage scoping. Use test identities and DB/storage sandboxes with real effective permissions.

### 21.2. Failure Does Not Become a Privileged PERMIT

```ts
it("does not enqueue when policy service is unavailable", async () => {
  const user = await fixtureVerifiedUser("tenant-A");
  await policySandbox.injectTimeout();
  const before = await fixtureJobs.count("tenant-A");
  const beforeOutbox = await fixtureOutbox.count();

  const response = await api.as(user).post("/v1/exports", {
    projectRef: "project-A-17",
    requestedScope: "PERMITTED_DOCUMENTS",
    purpose: "CUSTOMER_REQUEST"
  }, {idempotencyKey: "demo-req-2"});

  expect([503, 202]).toContain(response.status);
  // In this specific exercise, the policy is required before admission;
  // if 202 is chosen it must represent a non-executable pending intent.
  expect(await fixtureJobs.countExecutable("tenant-A")).toBe(0);
  expect(await fixtureOutbox.countExecutable()).toBe(beforeOutbox);
});
```

In this lab, if `202` is chosen to store a policy-pending request, **never write a QUEUED executable job**. Any un-PERMITted pending state must not execute.

### 21.3. Duplicate Admission

```ts
it("returns the same job for a replayed idempotent request", async () => {
  const user = await fixtureExportManager("tenant-A");
  const payload = {
    projectRef: "project-A-17",
    requestedScope: "PERMITTED_DOCUMENTS",
    purpose: "CUSTOMER_REQUEST"
  };
  const options = {idempotencyKey: "stable-intent-77"};

  const first = await api.as(user).post("/v1/exports", payload, options);
  const second = await api.as(user).post("/v1/exports", payload, options);

  expect(first.body.jobRef).toBe(second.body.jobRef);
  expect(await fixtureJobs.countByKey("stable-intent-77")).toBe(1);
  expect(await fixtureOutbox.countByJob(first.body.jobRef)).toBe(1);
});
```

Outbox record counts may vary by event design; this example counts **one logical admission event**, not every publish retry attempt.

### 21.4. Wrong Key Reused

```ts
it("rejects the same idempotency key with different business intent", async () => {
  const user = await fixtureExportManager("tenant-A");
  const key = "stable-intent-78";

  await api.as(user).post("/v1/exports", {
    projectRef: "project-A-17",
    requestedScope: "PERMITTED_DOCUMENTS",
    purpose: "CUSTOMER_REQUEST"
  }, {idempotencyKey: key});

  const response = await api.as(user).post("/v1/exports", {
    projectRef: "project-A-18",
    requestedScope: "PERMITTED_DOCUMENTS",
    purpose: "CUSTOMER_REQUEST"
  }, {idempotencyKey: key});

  expect(response.status).toBe(409);
  expect(await fixtureJobs.countByKey(key)).toBe(1);
});
```

### 21.5. Worker Grant Revoked

```ts
it("does not export after its delegated grant is revoked", async () => {
  const job = await fixtureApprovedJob("tenant-A", "project-A-17");
  await grantAuthoritySandbox.revoke(job.grantRef);
  const beforeReads = await dataAudit.countScopedReads(job.projectRef);
  const beforeObjects = await fixtureObjects.count("tenant-A");

  await exportWorkerSandbox.run(job.jobRef);

  expect(await fixtureJobs.status(job.jobRef))
    .toMatch(/DENIED|CANCELLED|EXPIRED/);
  expect(await dataAudit.countScopedReads(job.projectRef)).toBe(beforeReads);
  expect(await fixtureObjects.count("tenant-A")).toBe(beforeObjects);
});
```

Read counts are trustworthy only if the audit instrumentation is reliable; also verify real data-layer IAM/query behavior. If policy permits a bounded pre-approved capability to finish after revocation, test the published contract rather than forcing a DENY contrary to contract.

### 21.6. Storage ACK Lost

```ts
it("reconciles a staged object after its upload ACK is lost", async () => {
  const job = await fixtureApprovedJob("tenant-A", "project-A-17");
  await storageSandbox.injectLostAckAfterDurableWrite(job.jobRef);

  await exportWorkerSandbox.run(job.jobRef);
  expect(await fixtureJobs.status(job.jobRef))
    .toBe("AWAITING_RECONCILIATION");
  expect(await downloadApi.isAvailable(job.jobRef)).toBe(false);

  await exportReconcilerSandbox.runOnce(job.jobRef);
  expect(await fixtureObjects.countVerifiedByJob(job.jobRef)).toBe(1);
  expect(await fixtureObjects.hasPublicObjectByJob(job.jobRef)).toBe(false);
});
```

After reconciliation, the final status may be `PENDING_AUDIT`/`COMPLETED` depending on audit rules; the test must check release eligibility, not just object count.

### 21.7. Invalid Transition

```ts
it("prevents a cancelled job from being claimed by worker", async () => {
  const job = await fixtureCancelledJob("tenant-A");
  const before = await fixtureObjects.count("tenant-A");

  await exportWorkerSandbox.run(job.jobRef);

  expect(await fixtureJobs.status(job.jobRef)).toBe("CANCELLED");
  expect(await fixtureObjects.count("tenant-A")).toBe(before);
});
```

### 21.8. Conditional Grant and Audit

```ts
it("does not release restricted output without required audit receipt", async () => {
  const job = await fixtureRestrictedApprovedJob("tenant-A");
  await auditSandbox.injectUnavailable();

  await exportWorkerSandbox.run(job.jobRef);

  expect(await fixtureJobs.status(job.jobRef)).toBe("PENDING_AUDIT");
  expect(await downloadApi.isAvailable(job.jobRef)).toBe(false);
});
```

In a real system, audit receipt semantics must be explicitly defined. `PENDING_AUDIT` cannot wait indefinitely without retention/retry/escalation and safe cleanup.

## 22. Fault Injection: Mandatory State Verification During Faults

### 22.1. List of Fault Checkpoints

```text
F01: token validation fails before admission
F02: resource ACL lookup returns stale tenant
F03: identity/PDP times out
F04: policy returns malformed decision
F05: required approval expires during transaction
F06: resource ACL is revoked between check and commit
F07: quota reservation races across two API instances
F08: admission DB commits but HTTP response is lost
F09: outbox event is duplicated/reordered
F10: consumer crashes just after claiming lease
F11: worker grant expires while in queue
F12: two workers race to claim same job
F13: lease expires during a large export
F14: KMS decrypt operation returns DENIED
F15: KMS network outage starts before any side effect
F16: object upload commits and ACK is lost
F17: object upload incomplete/corrupted checksum
F18: object storage bucket ACL accidentally broadens
F19: DB status update fails after object staged
F20: audit sink accepted event but durable ACK lost
F21: mandatory audit unavailable past its SLA
F22: user requests cancellation during upload
F23: owner revokes grant after output is staged
F24: client tries to download job from another tenant
F25: signed URL reaches expiry during read
F26: quota store is unavailable, export requests spike
F27: per-tenant A retry storm delays tenant B
F28: region B has an old policy bundle
F29: invalid security config reload
F30: emergency support grant expires mid-run
F31: restore revives old revoked admin role
F32: telemetry collector stops while error count reads zero
F33: backup/retention lifecycle cannot delete old staging
F34: signed policy artifact is valid but from unexpected publisher
F35: deploy rollback restores public bucket flag
```

### 22.2. Testing at the Exact Right Moment

Fault injection is truly valuable only when errors are injected **right at the side-effect boundary**:

```mermaid
sequenceDiagram
    participant W as Worker
    participant S as Storage
    participant J as Job DB
    participant A as Audit
    W->>S: PUT encrypted private object
    S->>S: Durable object commit
    Note over W,S: Fault: ACK lost
    W->>J: AWAITING_RECONCILIATION
    W->>S: HEAD/check digest and metadata
    S-->>W: Verified object
    W->>A: Require durable audit receipt
    Note over W,A: Fault: audit receipt delayed
    W->>J: PENDING_AUDIT (not COMPLETED)
```

If you only shut down storage **before upload** and skip testing lost ACK **after commit**, tests miss duplicate/unknown-outcome hazards.

### 22.3. Observing Across Four Dimensions

| Dimension | Question when fault occurs |
| --- | --- |
| Confidentiality/authorization | Were any documents/tenants/links/secrets leaked out of grant? |
| Integrity | Were there double outputs, wrong statuses, bypassed grants/quotas? |
| Availability | Can legitimate jobs still defer/recover within SLO? |
| Evidence/recovery | Are versions, traces, owners, and states sufficient to reconcile/recover? |

### 22.4. Testing Limits

Use only **authorized sandboxes or canaries**, synthetic tenants, predefined abort conditions, and quota/cost caps. Never intentionally disrupt production, delete real backups, or access customer data to "prove" an invariant.

### 22.5. Fault Injection Is Not Full Security QA

Passing a fault drill for a few errors does not prove the entire implementation is sound. You still need code reviews, permission tests, data-flow validation, performance checks, and audit evidence. Specialized security QA later differs from **technical readback** of an article.

## 23. Failure and Incident Handling Runbook

### 23.1. Detection

Alerts must suffice to catch:

- Jobs stuck in `RETRY_WAIT`, `PENDING_AUDIT`, or `AWAITING_RECONCILIATION` beyond TTL.
- Abnormal DENY/PERMIT spikes by actor/tenant/action.
- Cross-tenant mismatches or unexpected privilege grants.
- KMS errors, storage digest mismatches, public ACL drift.
- Policy version/epoch drift, stale PDP/PIP caches.
- Missing audit receipts / telemetry heartbeats.
- Queue retry storms and quota saturation.
- Unusual download link usage or revocation failures.

### 23.2. Safety-First Triage

```text
Alert received
  -> identify trusted job/tenant/actor/workload scope
  -> determine last durable state and external effects
  -> quarantine output or stop new risky actions when necessary
  -> preserve protected audit/evidence
  -> classify failure vs policy denial vs unknown outcome
  -> choose bounded retry, reconcile, revoke, cleanup, or escalation
  -> verify invariants and restore permitted service
```

Never blindly re-invoke `exportService.processEverything()` just to "make the job run again" when it is unknown whether the object was written.

### 23.3. When PDP/PIP Is Down

- For **new sensitive exports**, never enqueue an executable job.
- For **already accepted jobs**, check grant validity/failure policy before execution.
- Return `503`/`PENDING` and record status distinct from DENY.
- On recovery, re-evaluate against current ACL/grants; never assume pre-outage PERMITs still hold.
- Monitor backlog and per-tenant fairness.

### 23.4. When KMS Is Down

- Stop generating plaintext outputs; never "temporarily encrypt with an app password."
- Keep encrypted staging, if any, within private scope.
- Retry within deadline/quota/grant limits, never indefinitely.
- Escalate if encryption keys were revoked/compromised rather than experiencing a normal outage.
- Follow an approved DR/key recovery runbook.

### 23.5. When Storage Outcome Is Unknown

1. Mark `AWAITING_RECONCILIATION`.
2. Verify stable object key, version, digest, and encryption context.
3. If the object exists in valid scope, proceed with safe finalization.
4. If confirmed no effect occurred, bounded-retry with the same intent.
5. If object is wrong/malicious/unknown, quarantine and assign an incident owner.
6. Never issue a download URL before the outcome is verified.

### 23.6. When the Audit Sink Is Down

If audit is mandatory, hold in `PENDING_AUDIT` or reject completion. With a durable outbox, ensure stored event intents cannot be deleted by the app and support idempotent replay. Never mark downloadable `COMPLETED` before the audit contract is satisfied.

### 23.7. When Operators Need Break-Glass Access

Emergency access requires a **separate identity**, incident/case ID, action/tenant/resource scope, approval/SoD where required, auto-expiring TTL, and independent audit. Never use shared global root passwords or permanent `SKIP_AUTHZ`. An emergency path may restore KMS/PDP without inherently granting permission to read every tenant's data.

### 23.8. Post-Incident

Review the attack path / failure chain, detection time, data impact, TTL/exceptions, state-machine gaps, and test coverage. Add a regression test **at the exact checkpoint that failed**, not just another dashboard.

## 24. Observability of Defaults and Failure States

### 24.1. Metrics

| Metric | Purpose |
| --- | --- |
| `authz_decision_count{kind,action}` | Track PERMIT/DENY/INDETERMINATE |
| `authz_policy_epoch_by_worker` | Detect version drift |
| `job_state_age_seconds{status}` | Stuck jobs, cleanup, and recovery |
| `job_transition_rejected_total` | Detect invalid/replayed transitions |
| `job_duplicate_intent_total` | Track idempotent retries |
| `job_unknown_outcome_total` | Ambiguous storage/provider writes |
| `worker_lease_conflict_total` | Races/fencing issues |
| `grant_revocation_denied_total` | Execution-time enforcement |
| `audit_receipt_age_seconds` | Mandatory audit lag |
| `staging_orphan_count` | Retention/storage leaks |
| `quota_reservation_leak_count` | Availability risk |
| `download_denied_after_revocation_total` | Download-time AuthZ |
| `security_control_heartbeat_age_seconds` | Avoid false zero-alert dashboards |

Metric names are illustrative; **never put tenant/user IDs into labels causing high cardinality and PII leaks**. Use safe sampling/correlation for investigations.

### 24.2. Tracing

A request carries:

```text
trustedTraceRef
  -> request actor / tenant ref
  -> policy decision ref / epoch
  -> admission transaction/job ref
  -> outbox event ref
  -> worker lease/fence ref
  -> staged object digest/version
  -> audit receipt ref
  -> finalization outcome
```

Trace IDs are **not bearer capabilities**; knowing a trace ID grants no right to download data.

### 24.3. Correlating PERMIT and Outcome

If PDP logs `PERMIT` yet DB transaction rolls back → outcome is `CONFLICT` or `NOT_EXECUTED`. Audit must never log "export succeeded" based solely on PDP output. An `HTTP 403` where an object was already created beforehand must be caught by tests.

### 24.4. Missing Signals

If the audit/metrics pipeline dies, dashboards may show 0 DENYs / 0 errors. Monitor **heartbeats, last event timestamps, policy coverage, queue lag, and sampling gaps**; never treat "no alerts" as proof of safety.

## 25. Secure Fallbacks, Graceful Degradation, and Usability

### 25.1. Overly Blunt "Fail Closed" Is Operationally Dangerous Too

In production, failing closed on every request can cause severe outages and incentivize out-of-process bypasses. Aim for **risk-appropriate fail-secure behavior**:

- Authenticated public metadata with proven classification can use valid caches.
- Restricted exports during PDP outages must defer/deny.
- Already-created jobs during KMS errors can bounded-retry.
- Admin role grants during identity-authority outages never self-grant.
- Downloads after revocation require reauthorization per data class.

### 25.2. Per-Action Degraded Mode Design

| Action | Valid fallback? | Conditions |
| --- | --- | --- |
| GET public documentation | Yes | Trusted public content, bounded TTL |
| GET private contract | Possibly | Fresh scoped approved cache per revocation contract |
| POST restricted export | Typically never fail-open | Current grant/approval/quota mandatory |
| Download completed export | Possibly | Job final, valid link, current rights |
| Rebuild audit backlog | Yes | Authenticated replay/dedup, zero business side effects |
| Grant admin role | No if policy/approval unavailable | Separately designed emergency JIT |
| Backup decrypt | Never plaintext/root fallback | Scoped KMS grant |

### 25.3. Clear User-Facing Statuses

```json
{
  "jobRef": "job-A-19",
  "status": "RETRY_WAIT",
  "nextAction": "WAIT",
  "message": "Your request is being retried after a temporary error.",
  "retryAfterSeconds": 20
}
```

Never display "you lack permission" when the policy service actually errored, if doing so tempts users/support to grant extra roles as a workaround. At the same time, never leak KMS details, internal hostnames, or contract existence.

### 25.4. Avoiding UI Retry Storms

Once a job has a `jobRef`, clients should poll status with exponential backoff rather than POSTing with new keys every 3 seconds. APIs should return `Retry-After`, quotas, and authoritative status. Even when clients retry poorly, server idempotency remains mandatory.

### 25.5. Recovering Safely Without Reverting to Wrong Permissions

Rollbacks/config repairs should restore **known-good policies and scoped IAM**, never anonymous exports or public buckets. If a new permission omits one valid grant, add the reviewed/tested minimal grant rather than restoring root privileges.

## 26. Designing Privacy and Data Lifecycle in Failure States

### 26.1. Failures Also Generate Data

Failed jobs can leave behind:

- Partial archives in private staging.
- Logs/error traces containing document identifiers.
- Queue messages / failed DLQ payloads.
- Audit events holding metadata of DENIED actions.
- Cache entries and old download URLs.
- Expired idempotency ledgers / outbox events.

Never assume "failed job" means "no data to manage."

### 26.2. Purpose-Driven Retention

| Copy | Retention | Checks needed |
| --- | --- | --- |
| Staging object | Short; cleaned after terminal/expiry | Non-public, encrypted, no orphans |
| Completed output | Per data classification/purpose | ACLs and URL TTLs, legal hold where needed |
| Idempotency record | Long enough to stop replay in support window | Store no raw bodies/PII |
| Queue/DLQ | Restricted; recovery requirements | Store no documents/secrets |
| Audit evidence | Per purpose/obligations | Minimal PII, reader roles, tamper protection |
| Backups | RPO/RTO and privacy policy | Restore security/privacy reconciliation |
| Policy cache | Risk-based TTL/epoch | No stale privileged PERMITs |

### 26.3. Never Keep Data Forever "Just for Debugging"

In test environments, use synthetic data; production incident snapshots require explicit authority, encryption, access control, and cleanup deadlines. Never paste plaintext customer exports into tickets or shared chat as a default debugging path.

### 26.4. Restores and Permission State

Old snapshots may hold revoked grants, deleted users, or pre-fix policies. Restore into an isolated sandbox, **reapply current security/privacy state**, and only then promote. Never equate "restore succeeded" with "system recovered securely."

## 27. Workshop: Implementing the Design in 7 Rounds

### 27.1. Round A — Write Requirements as Invariants

**Input:** business description in Section 1.

**Actions:**

1. List principals, resources, actions, classifications, and side effects.
2. Write at least 10 security invariants and several business invariants.
3. For each invariant, identify the authoritative boundary and test.
4. Separate hard constraints from adjustable trade-offs.

**Worksheet sample:**

| ID | Invariant | Enforcement boundary | Negative test |
| --- | --- | --- | --- |
| INV-01 | A cannot export B | API resource PEP + worker + DB IAM | Cross-tenant request/job |
| INV-03 | PDP error never PERMITs | API/worker decision decoder | Inject PDP timeout |
| INV-06 | Retries never duplicate logical output | Job ledger + object key | Lost ACK + replay |
| INV-08 | No plaintext fallback | Worker/KMS/storage IAM | Inject KMS outage |
| INV-12 | Required audit never skipped | Job finalization + audit sink | Collector outage |

**Pass criteria:** every "be secure" statement becomes "when X occurs, Y must not happen, and test Z proves it."

### 27.2. Round B — Decide Defaults

**Actions:**

- Propose default configs for AuthN/AuthZ, project scope, approvals, encryption, object visibility, TTLs, quotas, retries, timeouts, audits, and error responses.
- For each default, answer "who may override?" and "are overrides reviewed/audited?"
- Design startup validation when security-critical config is missing.
- Write at least 10 negative tests for omitted/invalid/spoofed inputs.

**Expected output:** table listing owners, default values, effective enforcement points, and test IDs.

### 27.3. Round C — State Machines and Transition Guards

**Actions:**

1. Draw the authorization decision machine separately.
2. Draw the export job machine separately.
3. Label terminal vs. non-terminal states.
4. Bind each transition to permitted actors/workloads, deadlines, and grant/version/lease checks.
5. List forbidden transitions like `CANCELLED → RUNNING` or `INDETERMINATE → COMPLETED`.
6. Build a hung-state table with owners and cleanup/reconciliation.

**Challenge:** Worker W1 is uploading, its lease expires, and W2 claims the job. W1's object PUT eventually succeeds. What state prevents W2 from creating a new output, and who may finalize? The answer must cover **fencing, stable object keys, reconciliation, and final status guards**.

### 27.4. Round D — Persistence, Idempotency, and Quotas

**Actions:**

- Write job tables, unique idempotency constraints, state/version, deadlines, leases, and object references.
- Design atomic admission transactions covering policy-bound state, quota reservations, idempotency claims, jobs, and outbox.
- Distinguish DB transactions from external object storage.
- Design consumer dedup, stable output keys, and reconciliation.
- Create at least 8 concurrency/duplicate tests.

**Challenge:** Two API instances receive the same key simultaneously; both get policy PERMIT. Prove the DB records only one accepted logical intent, quota is not double-reserved, and queue duplicates do not produce two outputs.

### 27.5. Round E — Failure Injection and Safe Degradation

**Actions:**

- Pick at least 12 checkpoints from Section 22, including lost ACK after side effect.
- Simulate each failure in a sandbox with deterministic test hooks.
- Check security/integrity/availability/evidence.
- For unknown outcomes, forbid retries before reconciliation.
- Define user-observable status responses.

**Challenge:** Audit collector receives an event yet the ACK is lost; staged object is verified. Do not return a download link while the required audit receipt is missing. Document state transitions and eventual cleanup plans.

### 27.6. Round F — Operations, Rollout, Rollback

**Actions:**

1. Build alerts for stuck jobs, stale grants, policy drift, orphan objects, and missing audits.
2. Run positive tests to verify SLOs and false-deny rates.
3. Design canary/protected releases with verified config/artifact digests.
4. Design safe rollbacks for configs/roles/policies without restoring superuser credentials.
5. Rehearse recovering an `AWAITING_RECONCILIATION` job and a `PENDING_AUDIT` job.
6. Write an ADR with alternatives, rationale, and residual risks.

### 27.7. Round G — Cross-Review

Another reviewer plays:

- **Attacker:** seeks tenant spoofing, grant reuse, replays/duplicates, PEP bypasses.
- **SRE:** injects dependency faults, outages, stale policies, and rollbacks.
- **Privacy:** hunts for raw PII/logs/orphaned copies.
- **Domain owner:** ensures valid workflows are not wrongly blocked.
- **Auditor:** reconciles decisions, enforcement, and effects.

The design team must answer with **tests/evidence**, not just diagrams or assurances.

## 28. Learner Deliverables

### 28.1. Expected Files/Descriptions

In a learner-created exercise workspace (not the authoring agent's workspace), a dossier might look like:

```text
secure-export-project/
  01-threat-model.md
  02-trust-boundaries.mmd
  03-security-invariants.md
  04-defaults-and-overrides.yml
  05-authz-state-machine.mmd
  06-export-job-state-machine.mmd
  07-transition-matrix.md
  08-http-api-contract.md
  09-persistence-and-idempotency.sql
  10-failure-mode-matrix.md
  11-integration-test-plan.md
  12-fault-injection-results.md
  13-observability-and-runbook.md
  14-ad-rationale.md
  15-residual-risks.md
```

This is a **learner deliverable checklist**, not an instruction for the current agent to generate these files. This lesson is a single Markdown file.

### 28.2. Standards for the Threat Model

The document must state:

- Actors, assets, trust roots, and data classifications.
- Data/control/backup/audit flows, including async paths.
- At least three foothold assumptions.
- Abuse cases involving defaults, fail-open, and partial failures.
- Impact paths/protected boundaries and residual risks.

### 28.3. Standards for State Machines

- Complete state list; never use generic `FAILED` for everything.
- Guards, permitted actors, and authoritative data for each transition.
- Termination/expiry and cleanup policies.
- Forbidden transitions tested.
- Exactly-what-is-unknown specified for each `AWAITING_RECONCILIATION`.
- Handling of leases, concurrency, duplicates, and stale revocations.

### 28.4. Standards for Policies/Defaults

- Every default has rationale and tests.
- Zero client-controlled authority.
- Unknown config/actions never lead to ALLOW.
- Handle `INDETERMINATE` separately from `DENY`, while neither grants privileges.
- Zero plaintext/public output fallbacks.
- Policies cover audits, TTLs, quotas, and emergencies.

### 28.5. Standards for Test Evidence

A record should include:

```text
Test ID / invariant ID
  setup: synthetic tenant and verified principal
  fault checkpoint: exact stage before/after side effect
  input: canonical intent/grant/policy version
  expected state transition
  expected DB/outbox/storage/KMS/audit effects
  actual evidence and trace
  disposition: PASS / FAIL / NEEDS_REVIEW
  owner + artifact/version under test
```

Never fabricate PASS evidence from mocked results alone; distinguish "unit logic PASS" from "effective IAM integration PASS."

### 28.6. Standards for the ADR

ADR covers:

1. Context/trust boundaries.
2. Hard invariants and SLOs.
3. Alternatives (simple/in-process, distributed, managed services).
4. Decision and enforcement responsibilities.
5. Why remaining options were rejected.
6. Failure semantics and data consistency.
7. Versioning/rollout/rollback and incident behavior.
8. Verification/evidence and remaining risks.

## 29. Design Evaluation Exercise: Analyzing 12 Anti-Patterns

### 29.1. Anti-Pattern A — "Every Error Is a 403"

```ts
catch (err) {
  return http403("Not permitted");
}
```

**Problem:** hides the distinction between DENY and PDP/KMS/DB outages; hampers operations and pushes users/support toward workarounds. **Fix:** typed errors and accurate status/failure states; zero privileged side effects.

### 29.2. Anti-Pattern B — "KMS Died, Store Plaintext"

```text
encryption failed
  -> write archive without encryption
  -> mark COMPLETED to meet SLO
```

**Problem:** confidentiality invariant broken. **Fix:** RETRY_WAIT/FAILED_FINAL, private staging/cleanup; zero public links.

### 29.3. Anti-Pattern C — "PDP Timed Out, Allow It"

```ts
const allowed = await policy.check(input).catch(() => true);
```

**Problem:** a dependency outage becomes global privilege escalation. **Fix:** INDETERMINATE, deny/defer or risk-appropriate valid scoped cache.

### 29.4. Anti-Pattern D — "Queue Already Says approved=true"

```json
{"jobRef":"job-A-19","approved":true,"tenantId":"tenant-A"}
```

**Problem:** producers/actors can forge messages or replay. **Fix:** worker loads canonical job/grant from authority and verifies workload/delegation at execution.

### 29.5. Anti-Pattern E — "Timeout Means Nothing Was Written"

```text
PUT object -> timeout -> PUT again to random new object key
```

**Problem:** duplicates/leaks/orphans. **Fix:** stable key, AWAITING_RECONCILIATION, checksum/version verification.

### 29.6. Anti-Pattern F — "Permissions Were Checked at Enqueue"

```text
approval at T0 -> queue delayed 3 hours -> grant revoked T1
                         -> worker blindly executes T2
```

**Problem:** stale grant. **Fix:** current execution-time grant/epoch or carefully specified bounded delegated capability.

### 29.7. Anti-Pattern G — "Quota Store Down, Allow Unlimited"

**Problem:** single-tenant abuse can take down the whole service. **Fix:** risk-appropriate bounded local budget or defer; never unlimited by default.

### 29.8. Anti-Pattern H — "Worker Uploaded, So Job Is COMPLETED"

**Problem:** output/checksum/tenant unverified, DB uncommitted, audit non-durable, link possibly unauthorized. **Fix:** staging → verify → PENDING_AUDIT → finalization → download-time AuthZ.

### 29.9. Anti-Pattern I — "Cancel Means Undone"

**Problem:** external users may already have downloaded copies; storage/workers may have in-flight writes. **Fix:** CANCEL_REQUESTED, fencing/cancel checkpoints, revoke future links, cleanup/evidence; never promise undoing all effects.

### 29.10. Anti-Pattern J — "When DB Role Is Denied, Use Root"

**Problem:** least privilege abandoned right when things break; a small config mistake opens blast radius. **Fix:** fix minimal grant with review/canary, or defer risky actions.

### 29.11. Anti-Pattern K — "Zero Alerts Means Healthy"

**Problem:** dead collector yields 0 alerts. **Fix:** heartbeats, freshness, feed coverage, expected event-rate checks.

### 29.12. Anti-Pattern L — "Rollback Re-Enables Legacy Config"

**Problem:** old config permits public storage, wildcard roles, weak TLS, or allow-all. **Fix:** protected known-good bundles, versioned security constraints, and pre-promote regression tests.

### 29.13. Task

For each anti-pattern, learners must document:

| Question | Requirement |
| --- | --- |
| Which invariant is broken? | Cite specific INV-xx |
| Which trust boundary failed? | Actor, PEP, worker, DB, KMS, audit... |
| What is the right default/failure state? | Explicit state name |
| Are there unknown side effects? | If yes, requires reconciler |
| Which tests prove the fix? | Negative, positive, fault injection |
| Does the fix affect availability? | Valid SLO/escape hatch exists |

## 30. Acceptance Criteria and Acceptance Evidence

### 30.1. Minimum Criteria Set

| ID | Acceptance condition | Proof method |
| --- | --- | --- |
| AC-01 | No cross-tenant exports | REST/worker/data-layer negative tests |
| AC-02 | Unknown/missing policy never PERMITs | PDP fault tests |
| AC-03 | No public/plaintext fallbacks | IAM/KMS/storage tests |
| AC-04 | One canonical intent → one logical job | DB concurrency/idempotency tests |
| AC-05 | Execution-time grant enforced | Revoke-before-execution test |
| AC-06 | No duplicate effects after lost ACK | Reconcile + object checksum test |
| AC-07 | Terminal states never reversed | State-transition property tests |
| AC-08 | Mandatory audit never bypassed | Sink outage test + receipt evidence |
| AC-09 | Quotas/tenant isolation hold under overload | Concurrency/load budget tests |
| AC-10 | Downloads require current permission | Revoke/download tests |
| AC-11 | Orphaned objects/leases/quotas cleaned up | Lifecycle tests |
| AC-12 | Legitimate exports meet SLO | Positive integration/load tests |
| AC-13 | Security config fails safe on missing/invalid | Startup/infrastructure policy tests |
| AC-14 | Canary/rollback never lowers security epoch | Protected release gate tests |
| AC-15 | Recovery never revives revoked privileges | DR sandbox rehearsal |

### 30.2. Definition of Done for a Hands-On Submission

**Passing** requires complete diagrams, tables, pseudocode/implementation, test evidence, and ADR; all hard invariants proven within exercise sandbox scope. Never mark an approach **PASS** if only intent was described without guards/tests.

### 30.3. Strongest Invariant Must Be Stated Explicitly

A testable summary statement:

> Whenever actor/tenant/resource/grant or policy is unverified, Export Service creates neither executable jobs nor public outputs. Whenever an external effect is uncertain, the system holds in a reconciliation state; it never self-permits, blindly retries, or reports COMPLETED.

### 30.4. Use Property-Based / Stateful Testing Where Appropriate

Beyond per-route tests, generate random sequences of events:

```text
REQUEST, APPROVE, REVOKE, ENQUEUE, CLAIM,
TIMEOUT, RETRY, CANCEL, EXPIRE, RECONCILE, DOWNLOAD
```

Assert **no sequence** ever:

- Illegally transitions terminal state → running.
- Issues a link lacking current permission / verified output.
- Allows two active lease fences simultaneous finalization rights.
- Turns `INDETERMINATE` into an export effect.
- Produces output outside scope/tenant/grant.

Property tests complement integration tests against effective IAM; random generators alone cannot prove all production failure modes.

## 31. Sample ADR — Secure Defaults and Failure States for Export Service

```text
ADR-174: Secure Defaults and Explicit State Machines
         for a Multi-Tenant Secure Export Service

Context:
- Multi-tenant SaaS enables exporting INTERNAL/RESTRICTED records.
- Exports are async across DB jobs/outbox, workers, KMS, object storage,
  audit sink, and user downloads.
- Dependencies can timeout/partially fail; clients retry;
  user grants can be revoked during queue backlogs.
- Legacy behavior defaulted open when PDP/quotas were unavailable,
  lacked stable intent on retries, and issued long-lived public object URLs.
- Goals: cross-tenant isolation, PII confidentiality, integrity,
  availability, and post-incident recoverability.

Objectives:
- No unknown/unauthorized state leads to protected effects.
- Defaults: require AuthN, deny unknown resources/actions, private
  encrypted outputs, bounded quotas/retries/TTL, protected audit.
- Failures classified and represented explicitly:
  DENIED, DEFERRED, RETRY_WAIT, AWAITING_RECONCILIATION,
  PENDING_AUDIT, FAILED_FINAL, EXPIRED, CANCELLED.
- One business intent yields one logical export, even under retries.
- Execution-time authorization and download-time permission checks.
- Avoid prolonged false-denies/outages without an approved recovery path and SLO.
- Verify via tests, runtime IAM, audit evidence, and DR drills.

Decision:
- Enforce verified principal/tenant/resource from trusted authorities;
  reject client "isAdmin", "approved", or raw tenant IDs as decision sources.
- Final PEPs at API admission, worker execution, and download;
  data-layer IAM/KMS/storage scopes provide defense in depth.
- Policy decisions use PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE.
  Only PERMIT with satisfied obligations allows side effects.
- Any missing/invalid security-critical config fails startup
  or refuses protected actions; zero allow-all fallbacks.
- Export admission wraps quota reservation, idempotency claim,
  job, and outbox intent in a transaction; HTTP 202 is not completion.
- Workers require fresh/bounded valid job grants, principals,
  action/tenant/project scopes, and active lease/fence before effects.
- Job state machine separates retryable, denied, expired,
  cancelled, permanent failure, and ambiguous external outcomes.
- Object storage uses stable private staging keys, encrypted output,
  checksum/manifest verification, lifecycle cleanup, and short-lived URLs.
- Lost ACK after storage write -> AWAITING_RECONCILIATION;
  re-verify stable key/checksum, never blindly duplicate upload.
- Required audit never silently bypassed; restricted output
  released only once receipt/approved audit semantics are met.
- Quotas/concurrency/retry budgets bounded per actor/tenant/cost.
- Cancelling a running job requests stop/cleanup without
  promising to undo already-completed downloads.
- Positive, negative, race, and fault-injection tests before rollout.
- Canaries/rollbacks preserve least privilege, minimum security epoch,
  verified artifact digests, and observability coverage.
- Manage orphaned staging, old grants, DLQs, audit intents,
  expiry, and privacy states during recovery/DR.

Not chosen:
- Generic catch -> PERMIT/COMPLETED to keep HTTP success high.
- Emitting plaintext output when KMS is unavailable.
- Treating queue field "approved=true" as authoritative.
- Trusting idempotency key without checking actor/tenant/intent.
- Assuming timeout => effect did not commit.
- Retrying with a new random object key/command after lost ACK.
- Marking job COMPLETED immediately after enqueue or storage PUT.
- Public buckets or non-expiring signed URLs.
- Fail-open unlimited quotas when rate-limit store fails.
- Global DB/KMS/storage root credentials in workers.
- Resetting to root/fail-open when policy refactor hits false denies.
- Returning 403 for all errors and hiding dependency outages.

Trade-offs:
- Job/approval/lease/receipt state machines are more complex than
  a happy-path queue.
- Idempotency, outbox, and reconciler require persistence and ops work.
- Strict authz and required audits can add latency or leave
  sensitive jobs PENDING during outages.
- Storage staging/finalization and private URLs add cost.
- Short-lived grants may expire on slow jobs, requiring user
  re-approval workflows.
- Per-tenant quotas and isolation require metrics and capacity plans.
- Rollback/DR must verify policies/ACLs/retention, adding complexity
  beyond simple DB snapshot restores.

Acceptance criteria:
- Cross-tenant/spoofed client authorities DENIED before DB/outbox,
  data reads, or outputs; tested with real sandbox IAM and side effects.
- Unknown policies, missing configs, expired grants, quota outages
  create zero executable jobs outside risk policy.
- Concurrent duplicate intents yield one logical job/output;
  terminal job states never retry back to RUNNING.
- Post-storage lost ACKs enter AWAITING_RECONCILIATION;
  zero public URLs before verified finalization/audit.
- KMS/storage access failures write zero plaintext/public archives.
- Mandatory audit offline -> PENDING_AUDIT or safe block.
- Cancellation/expiry prevent new executions; cleanup has an owner.
- Legitimate authorized users still export in scope within SLO.
- Heartbeats, policy version distribution, orphan/stuck jobs,
  grant expiries, and audit lag have alerts and runbooks.
- Release/policy rollbacks never revive allow-all/root/public
  storage defaults or revoked roles.

Residual risks:
- Compromised worker can still leak data inside valid active grants;
  mitigated by scoped IAM, network isolation, TTLs, and monitoring.
- External consumers may keep copies downloaded prior to revocation;
  link expiry does not revoke already-exposed knowledge.
- Multi-region PIP/policy consistency has bounded stale windows
  depending on action; must be published and tested.
- Object store, DB, and audit lack shared transactions; reconciler
  may need manual triage when metadata/checksums are ambiguous.
- Critical denials during outages impact availability;
  runbooks and capacity/SLOs must be maintained.
- Policy/IAM implementation bugs can still exist despite passing tests;
  requires specialized QA, defense in depth, and audits.

Revisit triggers:
- Data classification or regulatory constraints change.
- Export volume / queue age makes grant TTLs too short.
- Cross-region consistency requirements tighten.
- Incident uncovers duplicate side effects or data leaks.
- Migration to storage/provider with different consistency/durability
  semantics requiring reconciliation protocol updates.
- Policy engine/quota/KMS/monitoring availability SLOs change.
```

### 31.1. What Makes an ADR Valuable?

It documents **defensible decisions**: who holds rights, where things fail, which states are used, why blind retries are banned, when rollbacks apply, how to test, and residual risks. An ADR does not imply the implementation passed QA or production deploy is approved.

### 31.2. ADRs Must Be Versioned

Whenever retention, KMS key strategies, audit rules, or policy engines change, revisit the failure matrix and associated states. Never tweak one config and assume the old security contract still holds.

## 32. Self-Grading Rubric for the Lab

### 32.1. Criteria Groups

| Group | Reference weight | Passing bar |
| --- | ---: | --- |
| Threat model + invariants | 15% | Accurate assets, boundaries, actors, side effects |
| Secure defaults | 15% | Explicit defaults, owners, override controls, tests |
| State machines + failure taxonomy | 20% | No generic FAILED; guards/expiry/reconcile present |
| Idempotency/transactions/worker | 20% | Stable intent, atomic claims, current grants, zero duplicates |
| Data/cryptography/audit isolation | 10% | Private encrypted outputs, scoped IAM, receipts |
| Negative/positive/fault tests | 10% | Evidence of actual effects and SLO |
| Operations/rollback/ADR | 10% | Alerts, runbooks, controlled rollback, residual risks |

Weights are instructional examples. **Never use extra points to offset a broken hard security invariant** (e.g., public plaintext exports). Any critical fail-open must be fixed regardless of presentation quality.

### 32.2. Four Evaluation Tiers

**Failing:** Happy path exists but lacks safe defaults, leaves unknown outcomes undefined, or falls back to opening permissions on error.

**Basic:** Has deny-by-default, state machine, and basic tests, but overlooks lost ACKs, races, revocations, or quotas.

**Passing:** Has guarded transitions, idempotency, execution-time AuthZ, KMS/storage/audit failure handling, negative/positive tests, and runbooks.

**Strong:** Proves invariants with effective sandbox IAM, deterministic fault injection, reconcilers, lifecycle cleanup, rollout evidence, and an ADR with owned risk acceptance.

### 32.3. Rubric Specifically for Failure States

| Required element | Failing when | Passing when |
| --- | --- | --- |
| Unknown outcome | Timeout always = FAILED | `AWAITING_RECONCILIATION` + proof |
| PDP failure | Error => ALLOW | `INDETERMINATE` => zero privileged effects |
| Storage/KMS | Plaintext fallback | Private encrypted staging/defer |
| Duplicates | New key/new output every retry | Stable intent/object + dedup |
| Worker authorization | Trusts queue `approved` flag | Current verified grant at execution |
| Audit | Logs only success | Decision, enforcement, outcome + receipt |
| Cancellation | Claims everything undone | Safe checkpoints plus cleanup/revocation |
| User experience | All errors collapsed into 403 | Distinct statuses, safe messages, SLO |

### 32.4. Short Peer-Review Questions

1. Show the reviewer a **lost ACK after storage commit** scenario; can they trace the exact state and reconciliation?
2. If the PDP goes down for 20 minutes, does any line execute `return true`?
3. If a tenant admin is revoked before job execution, is output still generated?
4. If the DB transaction rolls back after quota claim, does quota leak?
5. If a user clicks cancel during an active object upload, could output accidentally become public?
6. If the logs/audit sink dies, does a zero-alert dashboard trigger a freshness alarm?

## 33. Pre-Handoff Design Checklist

### 33.1. Defaults and Trust Boundaries

- [ ] AuthN verified via issuer/audience/expiry; no anonymous exports by default.
- [ ] Tenant/project/role/resource ownership never taken from raw client claims.
- [ ] Unknown action/config/approval/classification never defaults to PERMIT/public.
- [ ] Export scope stays strictly within granted resources.
- [ ] Worker identity never substitutes for user grants.
- [ ] Private encrypted output, short-lived links, zero plaintext/public fallbacks.
- [ ] Security-critical configuration fails safe when missing/invalid.
- [ ] Overrides/feature flags have authority, review, TTL, and audit.
- [ ] DB/KMS/storage/queue/audit least privilege tested using effective roles.
- [ ] Zero global root fallbacks.

### 33.2. Authorization and State Machine

- [ ] Decisions distinguish PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE.
- [ ] DENY/UNKNOWN create zero protected side effects.
- [ ] API admission, worker execution, and download each have final PEPs.
- [ ] Approval/step-up/quota obligations enforced prior to side effects.
- [ ] Current grant/ACL versions and TOCTOU semantics defined.
- [ ] Every state transition has actor, guard, deadline, and audit.
- [ ] Terminal states cannot be reversed automatically.
- [ ] Generic FAILED never used for unknown external effects.
- [ ] `AWAITING_RECONCILIATION` has owner, deadline, and safe recovery.
- [ ] `PENDING_AUDIT` never treated as COMPLETED before receipt.
- [ ] `CANCEL_REQUESTED` properly handles in-flight effects and cleanup.
- [ ] `EXPIRED`/`DENIED` never auto-renew or re-grant.

### 33.3. Transactions, Queues, and Storage

- [ ] Idempotency keys scoped by actor/tenant/action and canonical intent.
- [ ] Same key + different intent → conflict.
- [ ] Job, quota, and outbox admission atomic per contract.
- [ ] Consumer dedup, lease/fencing, restart recovery, and stable object keys.
- [ ] No assumption of atomic DB + object storage.
- [ ] Staging private/encrypted/retention-limited, checksum/manifest verified.
- [ ] Lost storage ACK triggers reconciliation before retry/finalization.
- [ ] Final output accessible only after verified state and permissions.
- [ ] Quota/retry budgets bounded; per-tenant fairness and pool isolation.
- [ ] Cleanup/reconciliation releases quotas, leases, staging, and data copies.
- [ ] Audit events contain no raw secrets/documents and rely on independent authority.
- [ ] Backups/restores preserve security/privacy state.

### 33.4. Failure and Recovery

- [ ] PDP/PIP/IdP unavailability never fails open.
- [ ] KMS unavailability never falls back to plaintext.
- [ ] Lost DB commit ACK does not create duplicate jobs on client retry.
- [ ] Lost object upload ACK does not blindly create new objects.
- [ ] Audit sink outages uphold mandatory evidence contracts.
- [ ] Policy cache staleness, revocation, and version epochs tested.
- [ ] Network/TLS failures never skip verification.
- [ ] Emergency JIT/break-glass has scope/TTL/approval/audit.
- [ ] Runbooks distinguish technical errors, policy denies, and unknown outcomes.
- [ ] Alerts include heartbeats/freshness rather than trusting zero errors when collector is down.
- [ ] Canaries/rollbacks never restore insecure configs or privileged credentials.
- [ ] Incident response covers containment, audit preservation, validation, and remediation.

### 33.5. Lab Quality

- [ ] Threat model covers at least one attack path per client/worker/control plane.
- [ ] Defaults table covers all security-critical controls.
- [ ] Two state machines with clear transitions and forbidden transitions.
- [ ] DB/HTTP/worker pseudocode with transparent assumptions.
- [ ] Negative tests for AuthZ, KMS, storage, queue, audit, quotas, and rollbacks.
- [ ] Positive tests for legitimate users and SLOs.
- [ ] Fault tests for lost ACKs, races/TOCTOU, revocations, duplicates, and cancellations.
- [ ] Test evidence proving zero protected side effects.
- [ ] ADR/owners/rollout/rollback/residual risks included.
- [ ] Security QA is never claimed complete merely because Markdown was written/read back.

## 34. Self-Assessment Questions

1. What is a **secure default**, and how does it differ from failure handling?
2. Why does a policy-driven `status=DENIED` differ from an `INDETERMINATE` caused by a dependency outage?
3. When an actor omits a tenant ID, should the server pick the first tenant in their list?
4. When a client omits an export scope, what default prevents exporting all data?
5. Why can `approved=true` in a request or queue message never substitute for a verified approval grant?
6. How should an actor with a valid token but insufficient project ACL be handled?
7. Is a gateway-verified JWT enough for a worker to read another tenant's data?
8. Why must workload identity and delegated user grants stay separate?
9. Which sources should supply project tenant, owner, and classification?
10. Why must missing classification never default to `PUBLIC`?
11. Name five hard security invariants of the Secure Export Service.
12. When PDP returns `NOT_APPLICABLE`, may an export proceed if the user's business role is manager?
13. Which step-up/approval/quota requirements can act as policy obligations?
14. Why does an admission-time `PERMIT` not authorize downloads indefinitely afterward?
15. In the authorization state machine, does `PERMITTED` equal job `COMPLETED`?
16. Why must a worker never treat `AWAITING_APPROVAL` as QUEUED?
17. When an approval is rejected, should the job auto-extend and run?
18. Why must a scheduler never move a `COMPLETED` job back to `RUNNING`?
19. How does `FAILED_FINAL` differ from `RETRY_WAIT` and `AWAITING_RECONCILIATION`?
20. Why does a timeout after object upload not prove the upload failed to commit?
21. In `AWAITING_RECONCILIATION`, who verifies object existence and checksums?
22. How does a stable staging object key reduce duplicate output risk?
23. If the staging checksum mismatches, may a signed URL be created?
24. When KMS is unresponsive, why must temporary plaintext storage never be used?
25. Why does encryption at rest not replace tenant-scoped authorization?
26. Which attributes should bind into the KMS encryption context and output manifest?
27. If an archive for tenant A lands under prefix B, what control must block it?
28. Why is a private bucket necessary yet insufficient if signed URLs live for months?
29. When a download URL expires, can it auto-reissue without checking user permissions?
30. What permission checks must `GET /exports/{jobId}` perform?
31. When a user clicks cancel on a job currently uploading, why not immediately write `CANCELLED`?
32. Can a file already downloaded by a user be "undone" via cancel?
33. How do leases and fencing tokens stop two workers from both finalizing?
34. If worker W1 finishes uploading after its lease expired and W2 already claimed, how is it handled?
35. Why test that exactly one row updated in compare-and-set?
36. When the admission DB transaction rolls back, is an outbox event published?
37. Does an outbox guarantee exactly-once business effects on object storage?
38. Which actor/tenant/action fields must scope an idempotency key?
39. Why must reusing an idempotency key with a different canonical intent return conflict?
40. If a client uses a new key for the same business intent, is an idempotency key alone sufficient?
41. What flaws of raw JSON hashing should a canonical intent digest avoid?
42. When a client times out after DB commit, what must retrying the same key return?
43. In which terminal/timeout states must quota reservations be released?
44. How can a `SELECT count(*)`-then-enqueue race exceed quotas?
45. When the quota store is offline, why not default to unlimited?
46. Through which paths can a tenant spamming exports disrupt login or billing?
47. How should bulkheads, backpressure, and retry budgets work together?
48. Why can infinite retries prolong a dependency outage?
49. What does `Retry-After` mean, and what can it never replace?
50. Which single line of code can turn a circuit breaker into fail-open authorization?
51. During a policy outage, how do 503 vs. 403 responses differ in audit and UX?
52. When might safe degraded reads be valid, and what cache conditions apply?
53. Why can a "read-only fallback" still leak PII?
54. Why does a `PERMIT` audit event not prove an object was created?
55. Does an `HTTP 403` prove no DB/queue/storage side effects occurred?
56. When the audit collector accepts an event yet the durable ACK is lost, which state applies?
57. Which audit log fields link actor, decision, enforcement, and outcome?
58. Why must raw JWTs, KMS keys, and signed URLs never enter audits/logs?
59. What can an application with rights to delete all audit logs conceal?
60. When the collector dies and dashboards report zero errors, which signal must be checked?
61. If policy versions diverge across regions, how do you prevent vulnerable failovers?
62. How can rolling back a policy to an older version revive fail-open defaults?
63. When security config lacks `authorizationDefault`, how should startup behave?
64. Is `publicStorage=false` in YAML sufficient to prove a bucket is private?
65. Why test effective cloud IAM/DB permissions in a sandbox rather than mocked functions alone?
66. Should a KMS DENIED from wrong key scope retry with a root key? Why or why not?
67. If a job includes restricted files yet output classification says INTERNAL, how must it be handled?
68. Why do failed jobs and staging objects also have retention and privacy requirements?
69. How can restoring an old snapshot revive revoked grants or deleted PII?
70. Which identity, case, action, TTL, and approval fields does emergency break-glass require?
71. If authorized users fail to export when the PDP is slow, how do you measure SLO and false denies?
72. In fault injection, what differentiates a KMS error before upload from a lost storage ACK after commit?
73. Why test "lost ACK after durable write" rather than only "storage returns 500 before write"?
74. Should a test returning 403 yet producing tenant B's object be marked PASS or FAIL?
75. Which state-machine transitions must never be permitted?
76. Describe a safe procedure to reconcile an orphaned private staging object.
77. What semantics must apply when an approved export grant is revoked during RUNNING?
78. Per acceptance criteria, what evidence is required before `PENDING_AUDIT → COMPLETED`?
79. Pick three criteria to evaluate resilience against a quota outage.
80. Why is "DENY everything" not a complete service design?
81. In an ADR, how do hard constraints differ from p99 latency or retry trade-offs?
82. What does an API's `202 Accepted` commit to, and what does it not commit to?
83. If a job saved yet the API response dropped, how do you prevent creating a second job?
84. How do you prevent canaries/promotions from pushing `ALLOW_ALL` or public buckets to production?
85. Why can rolling back to an old deployment break privacy/revocation states even when service health is green?
86. Name at least five fault checkpoints—some before and some after external effects.
87. Take `AWAITING_RECONCILIATION`: write three sufficient conditions to enter `PENDING_AUDIT`.
88. Take `CANCEL_REQUESTED`: write three sufficient conditions to confirm `CANCELLED`.
89. Choose five negative tests and five positive tests proving the design is secure yet usable.
90. Write a testable assertion: "Whenever identity, policy, approval, KMS, or audit is improperly verified, the system issues no downloadable output; whenever side effects are uncertain, it reconciles via stable intent before retrying or finalizing."

## 35. Quick Decision Table for Designing Fallbacks

| Question | If answered "unknown" | Action required |
| --- | --- | --- |
| Does the actor have a verified identity? | Cannot grant export | Reject/defer; never use raw headers |
| Are resource/tenant owners verified? | BOLA risk exists | Do not read/run job; load authoritative facts |
| Did policy PERMIT with valid obligations? | Insufficient permission | Pending/defer/DENY by cause |
| Is the grant current at worker execution? | Cannot trust old message | Execution-time re-check |
| Did quota reservation succeed? | Risk of overload | Bounded admission/defer |
| Did the DB transaction commit? | Never guess job exists | Read canonical record by stable key |
| Did the storage effect occur? | Never blindly retry upload | AWAITING_RECONCILIATION |
| Are output encryption/scope/checksum verified? | Unsafe to issue link | Quarantine/cleanup |
| Is required audit durable? | Incomplete finalization | PENDING_AUDIT/block |
| Does actor still hold download rights & output unexpired? | Issue no link | Reauthorize / deny download |
| Did cancellation halt all in-flight effects? | Never claim "undone" | CANCEL_REQUESTED/reconcile |
| Does recovery snapshot reflect current security/privacy state? | Never promote | Isolated restore + reconciliation |

### 35.1. Self-Check on a Combined Scenario

User A requests an export of RESTRICTED records in tenant A and receives `202`. Before the worker runs, the approval is revoked. The worker receives a duplicate queue message while KMS is failing and the audit collector is disconnected.

**A safe design must conclude:**

- Duplicate messages never create two logical jobs.
- Worker checks grant at execution; since approval was revoked, it **reads no data** and uploads no object.
- Never use the KMS outage as an excuse to write plaintext.
- Create no download link.
- DENY/DEFERRED event is persisted per audit contract; if audit is unavailable, pending evidence or alerts exist.
- If the user wishes to export later, they need a **new request/approval**, never reusing a revoked job/approval.

If your implementation returns `COMPLETED` or creates output, trace backward from the effect to **the missing authority/transition guard**.

### 35.2. Self-Check on an Unknown-Outcome Scenario

A valid job uploads an encrypted archive to private staging; object storage commits yet the ACK is lost; the user then requests cancellation.

**A safe design must conclude:**

- Transition to `AWAITING_RECONCILIATION`, retaining the stable object key/intent.
- Never assume "upload failed"; create no public URL.
- Reconcile object version/checksum/tenant/worker fence.
- If cancel remains permitted, do not finalize public output; quarantine/clean up the staged object with audit and owner.
- Never claim `CANCELLED` until confirming no future writes and clear cleanup/retention status.
- If output was ever downloaded, revoke future access and handle as a privacy incident; never promise recalling external copies.

## 36. Summary

**Designing defaults and failure states** is central to secure architecture: **omitted values, unresponsive dependencies, permission changes while waiting, redelivered events, and ambiguous outcomes** all require pre-defined behavior before implementation.

In the Secure Export Service lab:

1. **Secure defaults** establish minimal access: require AuthN, deny unknown actions/resources, approved-only scope, private encrypted output, bounded quotas/TTLs/retries, and proper audits.
2. **State machines** separate policy decisions from job lifecycles, never conflating `DENY`, `INDETERMINATE`, `RETRY_WAIT`, `AWAITING_RECONCILIATION`, and `FAILED_FINAL`.
3. **Least privilege and complete mediation** require API admission, worker execution, and downloads to verify actual tenant/resource/grant state; DB/KMS/storage IAM reduces bypass risk.
4. **Atomic DB admission and idempotency** preserve a single logical intent; outbox, leases/fencing, stable object keys, and reconcilers handle duplicates/partial failures without pretending DB and storage share a single transaction.
5. **Fail securely** does not always mean returning 403. Sensitive operations can enter PENDING/DEFERRED while safe public data uses degraded modes—yet **no new permissions are granted when evidence is missing**.
6. **Defense in depth and operations** cover quotas/bulkheads, audit durability, private staging/retention, controlled emergency access, observability/heartbeats, recovery, and non-permissive rollbacks.
7. **Acceptance evidence** requires negative/positive/concurrency/fault tests right at side-effect boundaries, not merely checking whether middleware executed.

**Remember:** Whenever a dependency or execution result is **indeterminate**, a secure system **must never turn UNKNOWN into ALLOW or COMPLETED**. Keep states **explainable, verifiable, time-bounded, and recoverable**, so a component failure never becomes unauthorized access, data loss, or out-of-scope data exposure.
