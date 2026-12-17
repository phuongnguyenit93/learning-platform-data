# Identity in Asynchronous Workflows

A customer on a SaaS platform submits a financial report export request. The API authenticates the user, checks permissions, creates a job in the database, and publishes a message to a queue. Minutes later, a worker running under its own service account executes the job; on error, the broker redelivers the message; after repeated failures, an operator may replay from a dead-letter queue. Once the file finishes, an email notification goes out and the user downloads the output via object storage.

Security questions cannot be answered by saying "the worker was authenticated." **Who requested the job? Are their permissions still valid when the worker runs? Could the worker abuse its own privileges to read another tenant's report? Who approved the operation? Was the message created by a valid API or published directly? Does replay alter permissions? And which actor does the system record in audits?** Having only `userId` or `approved=true` in the message leaves all of those questions unanswered.

**Identity in asynchronous workflows** is how an architecture represents, verifies, preserves, and enforces the **chain of accountability and permission scope** when work is created at one point in time, executed by another component later, and potentially passes through queues, retries, fan-outs, sagas, scheduled tasks, webhooks, and operational interventions. Design must separate **requester, approver, producer, broker, executor, and recipient** instead of collapsing everything into one "system" identity.

This lesson belongs to the **Identity design** chapter of the **Secure Design Principles** module, connecting directly to **least privilege, secure defaults, defense in depth, fail secure, complete mediation, separation of duties, trust boundaries**, and **attack surface reduction**. The objective is building workflows that both protect data access and remain explainable and verifiable before deployment.

After studying this lesson, you will be able to map identity flows in async workflows, design **trusted job context** independent of long-lived user tokens, define **time-based authorization policies**, protect privileged consumers from forged/replayed messages, scope worker privileges, handle permission revocation and actor–executor auditing, and turn the design into tests and an ADR.

## 1. Why Is Identity Harder in Asynchronous Workflows?

For synchronous requests, an API can authenticate the user and authorize immediately before returning a result. In asynchronous flows, **timing, processes, and the technical identity of the executor change**.

Example:

~~~text
09:00  User A signs in and requests export of report A-17
09:00  API persists job, publishes event carrying jobId
09:02  Export worker W1 receives message
09:03  Worker crashes after writing file but before ack
09:04  Broker redelivers message to worker W2
09:05  User A has report.export permission revoked
09:06  Operator replays an old message from DLQ
09:07  File is produced or downloaded via previously issued URL

Identity must be verified at multiple points, not only at 09:00.
~~~

Key differences:

- **Separation of requester and executor:** users or partners submit requests; workloads perform work using their own credentials.
- **Time separation:** permissions, resource states, tenant memberships, and policies can shift while a job waits.
- **Trust-domain separation:** APIs, brokers, workers, storage, and external providers have distinct identities and protocols.
- **Multiple triggers:** UI, webhooks, crons, internal APIs, DLQ replays, and support tools may all converge on the same operation.
- **Duplicate processing:** at-least-once delivery, retries, crashes, and out-of-order events are normal, not rare edge cases.
- **Authority takes many forms:** sessions, access tokens, job approvals, capabilities, service accounts, database roles, and signed URLs.
- **Audits need multiple identities:** logging only a service account cannot attribute which user or automation triggered the side effect.

Therefore, a worker running under a valid service account **never proves its assigned work is business-authorized**.

## 2. Distinguishing Identity Roles in a Job

Name every role clearly before writing code.

| Role | Question | Example |
|---|---|---|
| **Requester / initiating actor** | Who initiated the business request? | User A, scheduled rule, partner integration. |
| **Authenticated principal** | What evidence was verified at a boundary? | User A's `(issuer, sub)`, API workload identity. |
| **Approver** | Who approved a high-risk action, under which policy? | Finance manager B, approval service. |
| **Producer** | Which workload actually wrote the message to the broker? | `report-api-prod` or `job-dispatcher-prod`. |
| **Scheduler** | Which component triggered the timing? | Cron service, orchestration engine. |
| **Executor** | Which workload performs the side effect? | `export-worker-prod`, `payment-processor-prod`. |
| **Delegating authority** | By what mechanism is the executor allowed to act within the request's scope? | Approved job registry, scoped delegated token. |
| **Resource owner / tenant** | Which scope owns the asset? | Report `A-17` of tenant A. |
| **Recipient / downloader** | Who receives the final output? | User A or an authorized download group. |
| **Operator / replay actor** | Who modifies state, retries, or intervenes manually? | SRE C with bounded replay rights. |

Roles may overlap in small features, yet must remain distinct conceptually so **authority is never transferred accidentally**.

### 2.1. Identity Differs from Permission

Identity is the evidence-backed answer to "who is acting in which trust domain?" Authorization answers "can that identity perform this **action** on this **resource** in this **context**?" An authenticated principal or valid credential holder never receives blanket rights across all tenants.

### 2.2. Actor Identity vs. Executor Identity

User A may be allowed to request an export. Worker W may be allowed by IAM to execute export jobs. **Both conditions are required** and neither replaces the other. A worker with technical DB read rights must not execute arbitrary operations just because a message says `requestedBy=user-A`.

### 2.3. Identity Provenance

Do not store just a `userId` string; know **who verified `userId`**, who established tenant membership and resource ownership, and who is permitted to write those fields. Client JSON shaped like `VerifiedPrincipal` remains untrusted data.

## 3. Trust Boundaries to Model

A typical flow:

~~~mermaid
flowchart LR
    U["User or partner"]
    G["Ingress: authentication"]
    API["API: policy enforcement"]
    REG[("Job registry + outbox")]
    Q["Broker: topic ACL"]
    W["Worker: workload identity"]
    P["Policy / state"]
    DB[("Tenant-scoped DB")]
    OUT[("Private output")]
    D["Download broker"]
    U -->|"B1: session, token, request"| G
    G -->|"Verified requester context"| API
    API -->|"B2: authorized job"| REG
    REG -->|"B3: jobId event"| Q
    Q -->|"B4: delivery"| W
    W -->|"B5: trusted job + current state"| REG
    W --> P
    W -->|"B6: scoped query"| DB
    W -->|"B7: object of job"| OUT
    U -->|"B8: download request"| D
    D --> OUT
~~~

Mandatory questions:

- **B1:** By which issuer, audience, credential, and context did the Gateway verify the user/partner? Can headers be spoofed?
- **B2:** Who may create jobs and approve resources/actions? Under which role is the record written?
- **B3:** Who may publish to the topic? What does the message contain, and can it be altered or forged?
- **B4:** Does the worker see the real producer or only the broker? Are there other subscribers/consumers?
- **B5:** Is the job registry an authoritative source, or does it accept self-declared payloads?
- **B6:** Does the DB role restrict tables/rows/tenants; were requester rights evaluated?
- **B7:** Are output files private, with ownership and allowed downloaders bound?
- **B8:** Is the downloader authenticated and authorized at download time, or does anyone holding a pre-issued URL succeed?

**Never confuse a broker-authenticated connection with authenticated provenance of every message.** Depending on broker and delivery mechanics, consumers may not receive unforgeable producer principals directly. Where provenance matters, enforce publisher ACLs, authoritative registries, authenticated envelopes, or native platform guarantees.

## 4. Security Invariants for Asynchronous Workflows

Before choosing technologies, define testable invariants:

1. **No unauthorized jobs:** The API never creates side-effecting jobs when the caller lacks permission on the action/resource/tenant.
2. **Never trust payloads for authority:** `userId`, `tenantId`, `isAdmin`, `approved`, and `outputKey` in messages never grant authorization.
3. **Never execute out of scope:** Workers perform only permitted operations on job-owned assets and fields.
4. **No excessive technical rights:** Worker broker/DB/storage/KMS permissions stay narrow, providing defense independent of API checks.
5. **No identity drift across retries:** A logical job retains its identity chain and operation ID rather than turning into a fresh command with new rights.
6. **No replay bypasses:** Crons, DLQs, support tools, and retries all traverse defined enforcement.
7. **No arbitrary reuse of stale grants:** Expiry, revocation, and resource versions follow published policy.
8. **Zero protected side effects on `DENY`/`INDETERMINATE`**, even when policy services fail.
9. **Private outputs:** Files, URLs, and notifications never reach unauthorized tenants or recipients.
10. **Accountable audits:** Record requester, approver if any, producer/executor, operation/resource, and outcome per policy without logging sensitive credentials.

An architecture that has not proven these invariants cannot be deemed secure merely because "all services use mTLS."

## 5. Designing Durable Job Identity Context

A core decision is **what persists after the HTTP request ends**. Jobs must retain enough data for rechecks and audits without turning queues into session-token vaults.

### 5.1. Typical Minimum Fields

A server-created and managed record may contain:

~~~json
{
  "jobId": "job-0184",
  "jobType": "REPORT_EXPORT",
  "requestedBy": {
    "issuer": "https://login.example.test",
    "subject": "subject-user-42",
    "accountId": "acct-42"
  },
  "origin": {
    "channel": "USER_API",
    "producerWorkload": "report-api-prod"
  },
  "scope": {
    "tenantId": "tenant-a",
    "reportId": "report-a-17",
    "action": "report.export",
    "allowedFields": ["title", "amount", "date"],
    "resourceVersion": 12
  },
  "approval": {
    "kind": "POLICY_DECISION",
    "policyVersion": "policy-21",
    "approvedAt": "2026-12-03T02:00:00Z"
  },
  "lifecycle": {
    "state": "PENDING",
    "version": 1,
    "expiresAt": "2026-12-03T03:00:00Z"
  },
  "operationId": "op-export-0184"
}
~~~

This is an **illustrative template**, not a token standard, and should not simply be dumped onto a queue editable by other producers. Key fields come from authoritative sources: user from the auth boundary, tenant membership/owner from identity/resource stores, policy from the PDP, and operation ID/expiry from the server.

### 5.2. Never Store Strong Credentials When References Suffice

Typically the job registry needs **references to the requester and scope**, never refresh tokens, session cookies, or passwords. Putting raw user tokens into queues or long-lived databases can:

- Expire before the worker runs, tempting workarounds that skip checks.
- Carry the wrong audience and get misused across services.
- Be read by subscribers, DLQ viewers, or operators who should not wield user rights.
- Leak into logs, traces, backups, or retry payloads.
- Grant far broader permissions than the job needs if copied.

When a workflow genuinely must call external APIs on a user's behalf, consider **scoped, audience-bound, short-lived delegated tokens/exchanges** rather than storing broad session credentials.

### 5.3. Every Field Needs Provenance and Write Permissions

| Attribute | Authoritative Source | Who May Write/Edit | Common Mistake |
|---|---|---|---|
| `requestedBy` | Server-verified session/token. | API creating job post-AuthN. | Reading `userId` from request body. |
| `tenantId` | Verified membership/active tenant + resource metadata. | API/domain workflow. | Trusting `tenantId` from queue. |
| `action` | Server-defined operation. | Domain API. | Letting client pick `action=admin` via parameter. |
| `resourceId/version` | Resource store. | Domain job creation. | Trusting owner/version from client. |
| `allowedFields` | Business policy. | PDP/domain post-AuthZ. | Frontend supplying full `fieldSet`. |
| `expiresAt` | Job/grant policy. | Workflow controller. | Leaving jobs unbounded without expiry. |
| `job state/version` | State machine/transaction. | Authorized job ledger. | Letting operators edit raw state freely. |
| `operationId` | Server-generated logical operation link. | Job registry or workflow. | Generating a new ID on every retry. |

## 6. Minimal Messages, Authoritative Registry

An effective pattern is **storing approved job context in an authoritative registry** while events carry only IDs and delivery metadata.

~~~json
{
  "type": "ReportExportRequested",
  "schemaVersion": 1,
  "eventId": "evt-job-0184",
  "jobId": "job-0184"
}
~~~

Workers must not trust `eventId`/`jobId` simply because they match expected formatting. Workers verify the accepted channel, check **job existence, type, state, expiry, version, and server-recorded tenant/scope**, plus execution policy.

### 6.1. Benefits and Tradeoffs

- **Reduced data exposure:** messages omit PII, tokens, and full report contents.
- **Reduced permission spoofing:** producers with publish rights only cannot fabricate an `APPROVED` job in the registry.
- **Easier revocation:** jobs can be `CANCELLED`/`REVOKED` centrally.
- **Clear auditing:** registry links requester to executor.
- **Tradeoff:** workers depend on reading the trusted registry, adding latency/availability coupling and requiring outage handling.

A registry is not a "source of truth" if every producer holds `UPDATE` permission on every row. **Write/state authorization on the registry is essential.**

### 6.2. Minimal Messages Are Not the Only Pattern

Some architectures use signed envelopes or delegated capabilities carrying scope instead of querying a DB registry every time. That works if signatures/MACs, issuers, audiences, actions, resources, TTLs, nonces, and revocations are verified per threat model. **Trust still rests on issuers, keys, issuance controls, and enforcement**, not merely having a `signature` JSON field.

## 7. Authorizing at Job Creation Time

Right at ingress, the API builds **verified requester context** and decides whether the user may initiate that specific operation.

### 7.1. Dangerous Example: Trusting Body Claims

~~~typescript
// INSECURE: caller supplies both authority and data scope.
async function createExport(req: HttpRequest) {
  await broker.publish("export-jobs", {
    requestedBy: req.body.userId,
    tenantId: req.body.tenantId,
    reportId: req.body.reportId,
    approved: req.body.approved,
    outputKey: req.body.outputKey
  });
  return { status: 202 };
}
~~~

Even with authentication middleware, the body remains caller-controlled. A logged-in user can pass another tenant's `reportId` and `approved=true`.

### 7.2. Safer Example: Verify Before Persisting

~~~typescript
type VerifiedPrincipal = Readonly<{
  issuer: string;
  subject: string;
  accountId: string;
  activeTenantId: string;
}>;

async function requestReportExport(
  principal: VerifiedPrincipal,
  input: unknown
) {
  const parsed = exportRequestSchema.parse(input);

  // Owner and version metadata come from authoritative source.
  const report = await reportRepository.getAuthMetadata(parsed.reportId);
  if (!report) return { status: 404 };

  const decision = await policy.evaluate({
    subject: { issuer: principal.issuer, id: principal.subject },
    accountId: principal.accountId,
    action: "report.export",
    resource: {
      id: report.id,
      tenantId: report.tenantId,
      version: report.version
    },
    context: { activeTenantId: principal.activeTenantId }
  });

  if (decision.effect === "DENY") return { status: 403 };
  if (decision.effect !== "ALLOW") return { status: 503 };

  // Persist only the field set and constraints actually granted by policy.
  const result = await jobRepository.createWithOutboxTransaction({
    requestedBy: principal,
    jobType: "REPORT_EXPORT",
    tenantId: report.tenantId,
    reportId: report.id,
    resourceVersion: report.version,
    allowedFields: decision.allowedFields,
    policyVersion: decision.policyVersion,
    expiry: approvedJobExpiry(decision),
    operationId: newLogicalOperationId()
  });

  return { status: 202, jobId: result.jobId };
}
~~~

**Illustrative code, not drop-in library code.** The authentication boundary must protect `VerifiedPrincipal`; schemas must bound sizes/values; repositories need proper transactions/outboxes; and errors/TOCTOU/quotas must be handled. If a required field mask is unsupported, **never create the job and default to exporting everything**.

### 7.3. Job Creation Is a Privileged Side Effect

Returning `202` does not mean authorization succeeded properly. Tests must confirm unauthorized callers leave behind **no runnable jobs, outbox events, files, provider calls, or sensitive notifications**, even when mid-step failures occur.

## 8. Producer Identity and Protecting Publish Points

Producer does not equal requester. An API receives Alice's user token, while the broker authenticates the **API workload identity** upon publish.

### 8.1. Keep ACLs Narrow

- Only approved producers may publish to sensitive topics.
- Separate publish permissions from subscribe/read/DLQ/replay/admin rights.
- Never share one broker-admin credential across all APIs, plugins, and jobs.
- Restrict topic creation, ACL changes, and retention edits.
- Protect transport and verify broker/client identities per policy.
- Rotate/revoke secrets/certificates per workload rather than sharing indefinitely.

### 8.2. Broker ACLs Do Not Replace Business Authorization

An authorized producer can still be buggy or compromised, emitting another tenant's `jobId`, forged events, or message floods. Consumers must **check registry/state, quotas, and execution permissions** even over TLS/mTLS broker links.

### 8.3. Event Provenance

When knowing the originating producer matters, ensure provenance cannot easily be forged. A `producerName` string in the payload is not proof. Rely on publisher ACLs plus trusted registries/outboxes, or channel-appropriate signed/MACed envelopes. Document **what is verified versus what remains producer-asserted**.

## 9. Worker Identity and Least-Privilege Technical Rights

Workers run under their own **workload principal**, never borrowing the requester's session. A worker running export jobs may need read access to certain tables and write access to an output prefix, never role changes, payment signing, or global secrets.

| Capability | Export Worker Should Have | Should Not Have by Default |
|---|---|---|
| Queue | Consume exact export topic, ack/retry per policy. | Publish to all sensitive topics or edit broker ACLs. |
| Job registry | Read job/approved scope, conditional state transitions. | Arbitrarily rewrite requester, approvals, tenant, or policy. |
| Database | Read strictly required export data/scope. | DB superuser, alter roles, or read payment secrets. |
| Storage | Write/read job outputs within dedicated namespace. | Delete shared buckets or read all private objects. |
| KMS | Only export-specific key operations if any. | Sign payments or decrypt arbitrary keys. |
| Audit | Schema-constrained metadata append. | Delete/modify logs and backups. |
| Control plane | Zero broad admin rights. | Grant itself IAM admin, edit trust certs, or deploy arbitrary code. |

### 9.1. Runtime Identities Can Be Compromised

Proper business checks in worker code cannot contain damage if an attacker gets code execution holding a DB admin credential. Pair business logic with **workload IAM/DB roles, network/egress segmentation, secret isolation, and resource limits**.

### 9.2. Do Not Retain User Tokens Just for Downstream Convenience

Workers should receive **approved job context** or scoped, audience-bound delegated tokens if downstream APIs truly require user delegation. Never store user refresh tokens in messages or pass session cookies across services.

### 9.3. Workload Identity Does Not Solve Object-Level Auth

mTLS proves the service is `export-worker-prod` in a trust domain, yet that service can still receive wrong-tenant inputs. Workers must verify **operation type, resources, policies, versions, recipients, and data permissions**.

## 10. Reauthorizing at Execution Time

In asynchronous workflows, creation-time policy and execution-time policy can differ. Choose an explicit **temporal model** rather than letting workers guess.

### 10.1. Two Common Models

| Model | Meaning | Best When | Risks to Manage |
|---|---|---|---|
| **Re-evaluate at execution** | Worker rechecks requester permissions and current state upon execution. | Sensitive actions needing near-instant revocation. | Depends on IdP/PDP/PIP availability; permission changes abort jobs. |
| **Time-bounded approved grant** | Job stores approved scope/expiry and runs under that grant. | Committed operations, long workflows, independent business approvals. | Stale grants outlive role changes; need limits, revocation, and audits. |

Both can combine: a job requires an approved grant **and** valid current state; certain actions recheck membership while others honor issued approvals. Record the choice in an ADR aligned with risk and business obligations.

### 10.2. Preconditions to Execute a Job

A worker may simultaneously check:

1. Valid message schema arriving via an allowed route.
2. `jobId` exists in the authoritative registry.
3. Job type matches this worker's responsibility.
4. State can transition from `PENDING`/`RETRYABLE` to `RUNNING`.
5. Job is unexpired and neither `CANCELLED` nor `REVOKED`.
6. Actor/tenant/resource/action/field set come from server-side records without tampering.
7. Approvals/step-up/SoD remain valid per the chosen temporal model.
8. Current policy re-evaluated where required.
9. Resource version/state matches or changes are handled safely.
10. Logical operation is not already complete, or retry honors idempotency semantics.
11. Worker principal holds minimal technical permissions.
12. Output destination/recipient lies within approved scope.

If policy returns **`INDETERMINATE`** or authorization metadata is missing, never treat it as `ALLOW`. Perform bounded temporary retries or mark blocked per contract.

## 11. Safe Consumers: Verifying Identity and State

Example of a worker receiving only `jobId` instead of raw user tokens:

~~~typescript
async function handleExportDelivery(
  rawMessage: unknown,
  transport: VerifiedDeliveryContext
) {
  const event = exportEventSchema.parse(rawMessage);

  // VerifiedDeliveryContext must come from an adapter/broker
  // genuinely protected. Never trust self-declared producerId in JSON.
  if (!allowedExportRoutes.has(transport.routeId)) {
    return quarantine("UNEXPECTED_ROUTE");
  }

  const job = await jobRegistry.get(event.jobId);
  if (!job || job.type !== "REPORT_EXPORT") {
    return quarantine("UNKNOWN_OR_WRONG_JOB");
  }
  if (job.state === "COMPLETED") return ackAsDuplicate();
  if (job.state === "REVOKED" || job.state === "CANCELLED") {
    return rejectWithoutSideEffect();
  }

  const decision = await executionPolicy.evaluate({
    requester: job.requestedBy,
    executor: transport.workerIdentity,
    action: job.scope.action,
    tenantId: job.scope.tenantId,
    resourceId: job.scope.reportId,
    resourceVersion: job.scope.resourceVersion,
    approval: job.approval,
    jobExpiry: job.expiresAt
  });
  if (decision === "DENY") return rejectWithoutSideEffect();
  if (decision !== "ALLOW") return boundedRetryOrBlock();

  const reservation = await jobLedger.reserveOnce({
    jobId: job.id,
    expectedVersion: job.version,
    operationId: job.operationId
  });
  if (reservation.kind === "ALREADY_DONE") return ackAsDuplicate();
  if (reservation.kind !== "RESERVED") return boundedRetryOrBlock();

  // Use server-side scope strictly after verification.
  const rows = await scopedReportReader.read({
    reportId: job.scope.reportId,
    tenantId: job.scope.tenantId,
    fields: job.scope.allowedFields,
    resourceVersion: job.scope.resourceVersion
  });
  await privateOutputStore.writeForJob(job, rows);
  await jobLedger.recordCompleted(reservation);
  return ackDelivery();
}
~~~

**This is instructional pseudocode**, not a complete implementation. Helpers assume clear permissions and semantics. Production code must handle crashes after writing output before `recordCompleted`, concurrent deliveries, obligations, data masking, object cleanup, audit failures, and transaction boundaries. **A `RESERVE` row in the DB does not automatically cover external side effects**; prevent duplicates using target-side idempotency and reconciliation.

### 11.1. `VerifiedDeliveryContext` Cannot Be Just a TypeScript Type

Parsing payload fields and casting to `VerifiedDeliveryContext` proves nothing. Adapters must authenticate endpoints/brokers/workloads or job origin, and infrastructure route/topic ACLs must actually be enforced.

### 11.2. Separating Permission Errors from Operational Errors

- **`DENY`/`CANCELLED`/`REVOKED`:** perform no action; log appropriate outcome.
- **`BAD_MESSAGE`/`UNKNOWN_JOB`:** quarantine or reject safely without infinite retries.
- **`PDP_UNAVAILABLE`:** grant zero access; bounded retries if recoverable.
- **`CONFLICT`/`STALE_VERSION`:** re-evaluate state; never apply old `ALLOW` to a changed resource.
- **`UNKNOWN_EXTERNAL_OUTCOME`:** reconcile before retrying side-effecting calls.

Ack/nack semantics depend on the broker, yet **retries must never become a path skipping authorization**.

## 12. Protecting State Machines and Concurrency

Multiple workers may receive jobs concurrently; the same job may arrive twice or out of order. **In-memory state locks are insufficient in distributed systems.**

### 12.1. Conditional Transitions

~~~sql
-- SQL pseudocode: relies on DB transaction/locking semantics.
UPDATE export_jobs
SET state = 'RUNNING',
    version = version + 1,
    executor_id = :verified_workload_id
WHERE id = :job_id
  AND tenant_id = :approved_tenant_id
  AND state IN ('PENDING', 'RETRYABLE')
  AND version = :expected_version
  AND expires_at > CURRENT_TIMESTAMP;

-- If updated row count != 1:
-- Do not assume ownership or create output.
~~~

This query **does not replace requester permissions or business policy**. It protects only state transitions from races and must combine with authorization and uniqueness/idempotency controls.

### 12.2. One Logical Operation Across Retries

Maintain a stable `operationId` across retries. Refunds/transfers need a server-assigned idempotency key bound to **one approved business request**, never minting fresh keys on broker redelivery. Depending on providers, idempotency keys have time and scope bounds—understand the real contract and reconcile timeouts.

### 12.3. TOCTOU and Changing Permissions

Checks at T1 and execution at T2 can diverge: a report moves tenants, an invoice closes, amounts change, or a user leaves an org. Bind job context to **resource IDs/versions or approved snapshots**, with execution-time state checks. Never reuse an `ALLOW` from resource version 1 to act on version 2 when permission-relevant conditions changed.

## 13. Retries, Redelivery, and Replays Do Not Mint New Identities

**Retries** are not fresh user-approved requests. When replaying a job:

- The original requester never changes just because an operator clicks Replay.
- The executor may shift from worker W1 to W2; audit accurately.
- Record the current producer/replayer as well.
- Never silently expand `operationId` or scope.
- Expired or cancelled jobs must not return to `APPROVED` on retry.
- Any policy override requires a dedicated privileged approval workflow, never a simple `force=true` flag.

### 13.1. Dead-Letter Queues Are Trust Boundaries

DLQs often let operators inspect and replay messages. Separate **read, inspect, edit, replay, and purge** rights; restrict who can alter payloads and publish to production topics. A replay UI letting operators swap `requesterId` or tenant freely is a disguised privilege-escalation API.

### 13.2. Manual Retries Must Record the Secondary Actor

Records may look like:

~~~json
{
  "jobId": "job-0184",
  "requestedBy": "issuer/subject-user-42",
  "replayedBy": "operator-17",
  "replayReason": "retry-after-provider-outage",
  "replayApprovalId": "approval-98",
  "attempt": 4,
  "operationId": "op-export-0184"
}
~~~

Never overwrite `requestedBy` with `operator-17`, and never hide the operator's identity. **Both requester and replay actor coexist**; authority to retrigger does not grant permission to export data outside original scope.

## 14. Scheduled Jobs and System-Initiated Workflows

Not all work starts from an interactive user. Crons, automations, retention jobs, data reconciliations, or rule engines run without a live human requester at execution time.

### 14.1. System Principals Must Be Explicitly Defined

A scheduled report can carry:

- **Owner:** organization/tenant or person who configured the schedule.
- **Schedule identity:** `schedule-tenant-a-report-7`.
- **Scheduler workload:** `scheduler-prod` authenticated at the broker.
- **Execution worker:** `export-worker-prod`.
- **Approved scope:** resources, field sets, recipients, quotas, and schedule window.
- **Activation policy:** when the owner leaves the tenant, does the schedule keep running?
- **Revalidation policy:** recheck current roles/tenants or hold a standalone expiring grant.

Setting `requestedBy="system"` on every job erases context and turns the system account into "unbounded privilege." Use **named automation principals** or schedule records with valid provenance/owners.

### 14.2. Creation Rights Differ from Execution Rights

A user may create a weekly report schedule without being permitted to point recipients at external emails. The scheduler may trigger the designated schedule without widening files or recipients. Policies must evaluate **create, edit, delete, pause, and execute** separately.

### 14.3. Continuing After User Disablement Is a Risk Decision

A workflow might run under tenant authority rather than the schedule creator's personal rights. That is not inherently wrong, provided **organizational owner, approvals, revocation SLA, and ownership transfer** are explicitly defined. Never use "it's a scheduled job" as an excuse to skip authorization.

## 15. Webhooks, Partner Events, and Non-Human Identities

An authenticated partner may emit events into the platform. Separate:

- **Provider identity:** sender carries a valid signature/MAC per protocol.
- **Provider account/merchant mapping:** which partner account owns this event?
- **Business resource:** which payment/order of which tenant?
- **Authorized workflow:** is the event allowed to trigger side effects?
- **Idempotency:** has this event ID already been processed?
- **Freshness:** are timestamps/states still valid?

### 15.1. Valid Signatures Do Not Prove Rights on Every Resource

A validly signed webhook can carry a `paymentRef` belonging to another merchant or a replayed old event. Receivers must verify mappings from authoritative stores, check business state, and prevent replays—never trusting `tenantId` or `approved=true` inside payloads.

### 15.2. Webhooks Should Trigger Verified State Transitions

Example workflow:

~~~mermaid
sequenceDiagram
    participant V as External provider
    participant H as Webhook receiver
    participant R as Payment registry
    participant Q as Outbox / broker
    participant W as Privileged worker
    V->>H: Signed event
    H->>H: Verify source, allowed type, freshness
    H->>R: Resolve merchant/payment + state
    alt valid mapping and transition
      H->>R: Persist verified event idempotently
      R->>Q: Publish trusted event reference
      Q->>W: Deliver event ID
      W->>R: Load authoritative event and state
      W->>W: Apply business authorization/invariant
    else invalid or mismatched
      H-->>V: Rejected or no-op per provider contract
    end
~~~

Never treat webhook messages as user sessions or admin authority. **A partner identity holds only its granted integration capabilities.**

## 16. Fan-Out, Fan-In, and Per-Branch Identity

A job may fan out into child tasks: fetch data, render PDF, generate CSV, send email, update search index. If a child worker inherits broad parent rights without scope reduction, fan-out causes **privilege escalation along delegation chains**.

### 16.1. Parent Context Does Not Grant Child Workers Full Rights

For example, a parent job exports report `A-17` to PDF; the render child needs only desensitized data, and the notify child needs only recipient email and job status. Notify must never receive `documentBody` or a DB admin client.

### 16.2. Scope Attenuation: Child Rights Never Exceed Parent Rights

A sound design principle is **child capabilities/scopes never exceed the subset delegated by the parent**, absent explicit fresh approval. Store:

~~~json
{
  "childJobId": "job-0184-notify",
  "parentJobId": "job-0184",
  "jobType": "SEND_NOTIFICATION",
  "scope": {
    "tenantId": "tenant-a",
    "recipientGroupId": "approved-recipients-7",
    "allowedPayload": ["jobStatus", "downloadPortalLink"]
  },
  "requestedByRef": "job-0184/requester",
  "operationId": "op-notify-0184"
}
~~~

The child cannot use the parent's report export `ALLOW` to email full data to arbitrary addresses.

### 16.3. Fan-In and Source Verification

When an aggregator gathers results from multiple children, it must verify **child identity, job linkage, exact version/scope, and integrity** before combining or publishing files. One compromised child must not inject its output as approved data for another tenant.

## 17. Sagas and Long-Running Multi-Step Workflows

A saga may span reservation, payment, fulfillment, and compensation across independent services. No single ACID DB transaction spans every side effect, so identities must be tracked per step and across compensations.

### 17.1. Original Actor Differs from Step Executors

- Order requester: user A places the order.
- Payment step: payment service P checks order/payment state and charge rights.
- Fulfillment step: warehouse service F verifies payment completed.
- Compensation step: workflow controller requests refund/inventory release on failure.
- Manual intervention: operator O holds specific rights on that saga.

Compensation may carry different business permissions than the forward action; never bundle both into `doPaymentAnything()`.

### 17.2. Preventing Confused Deputies in Sagas

A fulfillment event must never trick `payment-signer` into signing an arbitrary payload. Each step validates **operation type, resource, parent workflow, version, issuer, identity, and allowed state transitions**. If step A failed yet a stale success message arrives late, step B must detect the invalid state.

### 17.3. Compensation Permissions

Refunding or rolling back can be more sensitive than creating. Specify when automatic compensation runs, monetary limits, approvals above thresholds, idempotency, audits, and `UNKNOWN_OUTCOME` handling. **Never assume order-creation permission implies unlimited refund permission.**

## 18. Delegation and Token Exchange in Asynchronous Workflows

Sometimes a worker genuinely must call an API **on behalf of** a user. Design must separate **delegated authority** from copying raw user tokens.

### 18.1. Primary Options

| Approach | Idea | Pros | Risks to Mitigate |
|---|---|---|---|
| **Job registry + workload identity** | Worker uses narrow service rights; registry holds approved actor/scope. | Stores no user tokens; easy job audit/revocation. | Must protect registry and worker-side policy enforcement. |
| **Delegated short-lived access token** | Auth service mints token bounded in audience, action, resource, expiry. | Downstream verifies delegation directly. | Key/issuer/revocation, TTL if job is delayed. |
| **Signed/MACed job capability** | Payload carries scope issued by trusted authority. | Reduces lookups when verifiable. | Revocation, replay, issuer/secret compromise. |
| **User credential forwarding** | Worker stores original access/refresh token. | Seems easy initially. | Wrong audience, token leaks, awkward expiry, overbroad rights. |

No single pattern fits every system, yet **the last option carries major risks** and demands strong justification and compensating controls if ever unavoidable.

### 18.2. Token Exchange Must Be Verified Per Protocol

When using OAuth token exchange or equivalent, configure exact issuer, audience, delegated subject, actor, scope, token type, expiry, and authorization-server policies. Never treat a caller-supplied `onBehalfOf` field as valid token delegation.

### 18.3. A Grant Is Not an Identity

A signed capability grants authority to a contract-compliant holder without proving the holder is the original human user. Know whether your model accepts **bearer transfer** or requires binding to workload identity/device/operation. Never log capabilities as a new user identity in audits.

## 19. Revoking Permissions and State Changes Over Time

Revocation in async workflows spans multiple entities:

- User account disabled.
- User leaves tenant or loses a role.
- Session/access token revoked or expired.
- Approved job/grant cancelled or TTL elapsed.
- Resource changes owner, tenant, or classification.
- Worker credential/service account rotated or disabled.
- Presigned URLs already issued carry independent TTLs.
- Schedules and child jobs may still be queued.
- Policy/membership caches remain stale.

### 19.1. Define Effective Revocation SLAs

"Revoke immediately" must clarify **at which layer**. Some systems recheck membership at download time; some rely on short access token TTLs; some let approved jobs finish per commitment. Document effective windows, exceptions, and revocation behavior per credential/grant type.

### 19.2. Timepoint Matrix

| Event | At Job Creation | At Worker Execution | At File Emission | At Download |
|---|---|---|---|---|
| User loses role | Reject new jobs. | Recheck or follow approved-grant policy. | Never send to out-of-scope recipients. | Verify rights per current policy/TTL. |
| Resource moves tenant | Metadata and version must match. | State/version guard and rule re-evaluation. | Never write into wrong tenant namespace. | Refuse links to out-of-scope assets. |
| Job `CANCELLED` | Publish nothing further. | Never reserve/execute cancelled job. | Clean up files per workflow. | Refuse new URL issuance. |
| Worker credential disabled | API stops relying on that credential. | Channel/DB/IAM rejects old executor. | New workers hold scoped rights. | Do not break human identities erroneously. |
| Policy service fails | Create no uncertain sensitive jobs. | Never fail-open. | Emit no unapproved data. | Never skip PEP due to outage. |

### 19.3. Never Promise Instant Presigned-URL Revocation

Presigned URLs are usually scoped bearer capabilities with TTLs; a user losing app permissions **does not automatically stop** previously issued URLs from working. Use download brokers or suitable object/key lifecycle revocations when stricter guarantees are required.

## 20. Isolation Across Tenants and Requests in Worker Pools

One worker may handle consecutive jobs across different tenants. Any **mutable global context** like `currentTenant` or `currentUser` risks leaking one request's identity into the next.

### 20.1. Context Leakage Risk

~~~text
Worker picks up job A:
  setGlobalTenant("tenant-a")
  opens DB connection with tenant session context A
  errors before cleanup

Worker picks up job B:
  error/retry branch forgets to reset context
  DB query runs under session context A
  file or cache receives A's data under B's output
~~~

Actual risk depends on DB drivers, RLS, pools, and context management. **Do not assume every pool is buggy**, yet explicitly verify setup/reset behavior under errors and concurrency.

### 20.2. Design Guidelines

- Pass verified job scope **per invocation**—zero cross-tenant global variables.
- Use transaction-scoped context or reset sessions/connections cleanly.
- Enforce DB roles/RLS or query filters using authoritative tenant context.
- Never key caches strictly by `resourceId` when access depends on subject/tenant.
- Clean up and isolate temp files and buffers after each job.
- Never log full job records carrying sensitive info.
- Test interleaving tenants A and B across retries, crashes, and concurrency.

### 20.3. Least Privilege in Multi-Tenant Workers

Even if a worker must process multiple tenants per job, restrict tables, operations, networks, object prefixes, and sensitive fields while enforcing per-job policies. For high-risk data, consider **per-tenant or per-security-domain worker pools** to shrink blast radius, weighing operational cost.

## 21. Identity at Output Consumption and Notifications

Worker completion does not mean **the original requester is always permitted to download at any time**. Result consumption is a fresh trust boundary.

### 21.1. Download Brokers

A download API should:

1. Authenticate the downloader via matching session/token.
2. Verify job ownership/tenant and output state.
3. Check download permissions under current policy or published grant.
4. Bind the file to exact job, tenant, and object version.
5. Serve only the file/URL restricted by method, object, and TTL.
6. Minimize URL leakage in logs, referrers, analytics, and emails.
7. Audit the actual downloader and outcome, not only the job creator.

### 21.2. Notifications Do Not Equal File Access

A "report ready" email can carry minimal metadata and a login-gated portal link. Sending PDF/CSV attachments hands recipients an unmanaged external copy; validate recipients and **data-sharing permissions** separately. Never let child notification jobs pick arbitrary emails just because the parent export was approved.

### 21.3. Object Storage IAM and Signed URLs

Storage enforces workload IAM; an object key never proves user download rights. Use private-by-default buckets, scoped IAM/prefixes, ownership metadata, download brokers, and TTL/rotation per threat model. If multiple tenants share a bucket, never use message-supplied object paths.

## 22. Auditing and Identity Lineage Across Services

A secure workflow traces the causal path from **requester → approval → job → message → executor → side effect → recipient**.

### 22.1. What Should Audits Capture?

~~~json
{
  "eventType": "EXPORT_JOB_COMPLETED",
  "workflowId": "wf-0184",
  "jobId": "job-0184",
  "operationId": "op-export-0184",
  "requester": {
    "issuer": "https://login.example.test",
    "subjectRef": "user-ref-42",
    "tenantRef": "tenant-a"
  },
  "approverRef": "policy-approval-731",
  "producerWorkload": "report-api-prod",
  "executorWorkload": "export-worker-prod",
  "replayActorRef": null,
  "action": "report.export",
  "resourceRef": "report-a-17",
  "policyVersion": "policy-21",
  "outcome": "COMPLETED"
}
~~~

Never log raw access tokens, refresh tokens, session cookies, full reports, private keys, or presigned URLs. Even identifiers can be sensitive metadata needing ACLs, retention, and redaction.

### 22.2. Correlation IDs Are Not Authorization

Trace IDs/`jobId` aid tracking, yet knowing an ID never entitles a caller to view job audits or outputs. Support tools querying jobs by ID require their own authentication and authorization.

### 22.3. Logging Only Executor Cannot Replace Actor

Logging only the worker principal hides which user, schedule, or partner initiated the job. Conversely, logging only `userId` without the executor hampers investigating compromised credentials or buggy workers. **Both carry distinct security meaning.**

### 22.4. Audits Must Resist Tampering by Compromised Workloads

Workers may append security events, yet must not delete or alter retention for audit trails—especially around payments, role admin, and sensitive data. Consider separate privilege channels, missing-log detection, and audit-sink failure handling matching risk.

## 23. End-to-End Case Study: Report Export and Refund Processing

Suppose a SaaS serves tenants A/B. User Alice in A can export report `A-17`. User Bob in B owns report `B-93`. Provider payment webhooks can trigger refund reviews. A DLQ tool lets operators replay failed jobs, while export workers use a dedicated DB role and private file storage.

### 23.1. Initial Architecture

~~~mermaid
flowchart TD
    U["User A"]
    API["API: login"]
    Q["Shared queue: raw userId, tenantId, approved"]
    W["Generic worker: shared admin identity"]
    DB[("All-tenant DB")]
    OUT[("Shared bucket")]
    OP["Operator replay tool"]
    V["Partner webhook"]
    U --> API --> Q --> W
    OP --> Q
    V --> Q
    W --> DB
    W --> OUT
~~~

**Potential vulnerabilities:**

- API uses request `tenantId` without checking resource ownership.
- Another producer can publish to the queue forging `approved=true`.
- Worker uses a shared admin role, so one bypass exposes all tenants.
- DLQ replay allows editing payloads and setting arbitrary `userId`.
- Signed webhooks mismatch payment-to-tenant mappings.
- Result URLs contain guessable object keys exposed to wrong recipients.
- Audits record only the worker, losing actor and replay operator.
- Revoked roles leave old jobs active without expiry or revocation policy.

### 23.2. Design With Explicit Identity Chains

~~~mermaid
flowchart TD
    U["Human Alice / Bob"]
    V["Signed partner webhook"]
    O["Authenticated operator"]
    subgraph ING["B1: ingress identities"]
      G["Gateway: verify issuer, audience, session"]
      WH["Webhook receiver: source + account mapping"]
    end
    subgraph CTRL["B2: business authority"]
      API["Report API: authz requester/resource"]
      P["Policy + tenant membership"]
      REG[("Approved job registry + outbox")]
      RP["Replay control: scoped authorization"]
    end
    subgraph ASYNC["B3: asynchronous execution"]
      Q["Broker: producer/consumer ACL"]
      W["Export worker: distinct workload identity"]
    end
    subgraph DATA["B4: data plane and output"]
      DB[("Scoped DB role")]
      OBJ[("Private job output")]
      DL["Download broker: current user authorization"]
    end
    AUD[("Protected audit: actor/executor/operation")]
    U --> G --> API
    V --> WH --> REG
    O --> RP --> REG
    API --> P
    API --> REG
    REG --> Q --> W
    W --> REG
    W --> P
    W --> DB
    W --> OBJ
    U --> DL
    DL --> P
    DL --> OBJ
    API --> AUD
    RP --> AUD
    W --> AUD
    DL --> AUD
~~~

**This diagram is a design model**, not proof that broker ACLs are active, DB roles lack bypasses, or backend APIs are unreachable directly. Verify those in deployment.

### 23.3. Per-Component Permissions

| Principal | Allowed | Forbidden |
|---|---|---|
| Alice (human) | Create `A-17` export jobs per granted rights. | Export report `B-93` or alter job approved scope. |
| Report API (workload) | Verify user, write approved jobs/outbox. | Use payment KMS keys or self-grant admin roles. |
| Export dispatcher | Publish events from authoritative outbox. | Mint arbitrary new approvals or tenant scopes. |
| Export worker | Read approved jobs, run allowed queries, write private outputs. | Read arbitrary secrets or execute arbitrary SQL from payloads. |
| Webhook receiver | Verify provider events/mappings, persist valid state transitions. | Treat webhooks as user admin authority. |
| Operator | Replay in-scope jobs with recorded reason. | Change requester/resource or bypass policy. |
| Download broker | Serve outputs per downloader permissions. | Issue private URLs to external tenants. |
| CI/CD deployer | Deploy components within approved scope. | Alter IAM/trust roots unchecked. |

### 23.4. Approval Workflows More Sensitive Than Exports

Refunds may need an initiating requester and an independent approver under separation of duties. Jobs must preserve **both verified identities**, amount, currency, payment version, and approval reference. Workers never treat an admin token or `approved=true` as proof; verify approval records/limits and state right before side effects.

### 23.5. Hardest Failure Branch: Unknown Outcome

A payment provider might execute a refund while the worker loses connectivity before updating the ledger. Retrying with a fresh operation ID risks double refunds. The identity chain must keep the **same logical operation**, never turning a retry worker into a new requester, and reconcile before retrying. Here identity, idempotency, and transaction semantics intersect.

## 24. Identity Test Matrix for Asynchronous Workflows

Test in authorized environments with test tenants/users/workloads. Never test against real out-of-scope data or accounts. Each test checks **registry, queue, worker, DB/storage/provider, and audits**, not just HTTP codes.

| ID | Scenario | Pass Criteria |
|---|---|---|
| **AW-01** | Client sends `requestedBy=admin` in job-creation body. | Registry records requester strictly from authenticated principal. |
| **AW-02** | Client swaps `tenantId` to tenant B. | No job created outside permitted tenant/resource. |
| **AW-03** | Validly signed token with wrong issuer/audience. | Fails authentication; no job created. |
| **AW-04** | User A requests export of report `B-93`. | `DENY`, zero job execution or unauthorized output. |
| **AW-05** | User A in tenant A lacks export permission on `A-17`. | Checks export action separately from read and checks object. |
| **AW-06** | Client sets `allowedFields=all` or B's `outputKey`. | Scope/output determined strictly by server/policy. |
| **AW-07** | Producer unauthorized to publish to topic. | Broker/ingress blocks with zero side effects. |
| **AW-08** | Valid producer sends nonexistent `jobId`. | Worker rejects/quarantines without accessing data. |
| **AW-09** | Producer sends `approved=true` and `userId=admin`. | Worker ignores self-declared fields. |
| **AW-10** | `REFUND`-typed `jobId` arrives at export worker. | Rejected by mismatched worker type. |
| **AW-11** | Job `CANCELLED`/`REVOKED` prior to execution. | Neither reserved nor executed. |
| **AW-12** | Expired job or invalid approval. | Not executed; no fail-open. |
| **AW-13** | Resource changes tenant/version post-creation. | State/version guard or re-evaluation blocks wrong scope. |
| **AW-14** | User removed from tenant while job awaits execution. | Matches published revocation policy. |
| **AW-15** | PDP/registry unavailable when worker runs. | Indeterminate state never turns into `ALLOW`. |
| **AW-16** | Worker has valid mTLS yet lacks permission on this report. | Operation/resource authorization still denies. |
| **AW-17** | Worker tries using real DB role to read out-of-scope tables. | DB/IAM blocks independently. |
| **AW-18** | Worker tries writing output to tenant B object/prefix. | Storage policy blocks. |
| **AW-19** | Broker redelivers identical `eventId`/`jobId`. | Idempotency prevents duplicate logical side effects. |
| **AW-20** | Two workers claim same job and version concurrently. | Only valid conditional transition runs; no double execution. |
| **AW-21** | Crash after writing output before ack. | Recovery neither leaks out-of-scope files nor duplicates effects. |
| **AW-22** | Operator replays DLQ message with altered `userId`. | Requester/approved scope unchanged; replay actor audited. |
| **AW-23** | Under-privileged operator attempts replay/purge. | Denied per permissions. |
| **AW-24** | Schedule in tenant A switches recipient to external email B. | Schedule rights cannot exfiltrate data. |
| **AW-25** | Schedule owner account disabled. | Handled per owner/revocation contract. |
| **AW-26** | Child notification job attempts reading parent's full report. | Scope attenuation withholds unneeded data. |
| **AW-27** | Aggregator receives child output from wrong `parentId`/tenant. | Rejects cross-workflow mixing. |
| **AW-28** | Compensation tries refunding beyond approved amount/limit. | Business policy and independent approvals block. |
| **AW-29** | Validly signed webhook carries another merchant's `paymentRef`. | Never alters another tenant's payment/state. |
| **AW-30** | Webhook/event replayed or delivered out of order. | State/idempotency/freshness follow contract. |
| **AW-31** | Staging workload calls production worker/DB. | Trust domains and IAM block. |
| **AW-32** | Revoked user A tries downloading older file. | Download follows current permission/TTL policy; zero B leakage. |
| **AW-33** | Object link key/method altered or used post-TTL. | Cannot exceed issued capability. |
| **AW-34** | Worker pool interleaves tenants A/B across exceptions. | Zero leaked context, connections, or cross-tenant caches. |
| **AW-35** | Worker/service logs raw user tokens or PII. | Audits/logs contain strictly allowed metadata. |
| **AW-36** | Job audit logs worker while omitting requester/replay actor. | Contract test detects missing identity lineage. |
| **AW-37** | API returns `403` after enqueuing unauthorized job. | Side-effect assertion catches failure as expected. |
| **AW-38** | Low-privilege CI/CD alters runtime roles or job approval policies. | Control-plane policy / change control blocks. |
| **AW-39** | Delegated token has wrong audience or expired. | Downstream rejects without falling back to admin token. |
| **AW-40** | Valid user creates job and authorized worker executes. | Good path succeeds; audit accurately attributes requester/executor. |

### 24.1. Registry and Consumer Identity Test

~~~typescript
test("forged requester in queue never grants export access", async () => {
  const producer = fixtures.allowedBrokerProducer;
  const victimReport = fixtures.reportOfTenantB;

  // Test environment only: event references unapproved jobId.
  await brokerHarness.publishAs(producer, {
    type: "ReportExportRequested",
    eventId: "evt-forged-1",
    jobId: "unknown-or-unapproved-job"
  });

  await workerHarness.runUntilIdle();

  expect(await outputStore.hasExportFor(victimReport.id)).toBe(false);
  expect(await jobLedger.hasUnauthorizedTransition()).toBe(false);
  expect(await audit.containsUnapprovedExecution()).toBe(false);
});
~~~

This test **is insufficient** if workers never actually execute. Include a positive control verifying approved jobs succeed, plus direct broker/DB/storage tests.

### 24.2. Revocation and Delayed Delivery Test

~~~typescript
test("revocation policy applies when worker receives delayed job", async () => {
  const alice = fixtures.userTenantA;
  const report = fixtures.reportTenantA;

  const job = await api.requestExport(alice, report.id);
  await identityStore.revokeMembership(alice.id, "tenant-a");

  await workerHarness.deliverJob(job.id);

  // Example assumes re-evaluate at execution policy.
  expect(await jobLedger.state(job.id)).toBe("REJECTED_BY_POLICY");
  expect(await outputStore.containsResult(job.id)).toBe(false);
});
~~~

If the product uses **time-bounded approved grants** instead of re-evaluation, adjust expectations per policy/ADR rather than treating this example as universal law.

### 24.3. Unknown Provider Outcome Test

Use a test provider fixture that executes the operation and drops the response. Redeliver the same job to another worker. Verify the provider did not run two independent operations outside contract, `operationId` stayed identical, the ledger reconciled, and audits recorded both attempt and executor. **Never run such fault simulations against real payment accounts.**

## 25. Designing Observability and Anomaly Detection

Operational signals should surface broken identity chains without exposing secrets:

- Jobs published by workloads outside the allowlist.
- `jobId` missing registry records or mismatched type/state.
- Tenant/resource/`allowedFields` or version mismatches.
- Spikes in consumer `DENY`/`INDETERMINATE` or anomalous replays.
- Invalid state transitions, duplicate reservations, or unknown external outcomes.
- Workers invoking out-of-task DB/storage/KMS actions.
- Support replays lacking reasons/approvals.
- Schedules emitting data after owner/recipient revocation outside policy.
- Audits showing an executor while missing requester, `parentJob`, or policy decision.
- Tokens/secrets detected in logs/events via automated scanners.

**Never dump raw tokens or full messages into logs just for debugging.** Design structured audits with minimal metadata, ACLs, and risk-matched retention. Where auditing is mandatory for sensitive actions, specify audit-sink failure behavior.

## 26. Step-by-Step Design Review Process

Run reviews through this sequence:

1. **Define business purpose:** what the job does, side effects, and sensitive assets.
2. **Enumerate actors:** humans, partners, schedulers, operators, APIs, dispatchers, brokers, workers, and recipients.
3. **Draw DFD/trust boundaries:** channels, data stores, side paths, TLS termination, and identity transformations.
4. **Trace identity lineage:** who initiates, approves, publishes, executes, and downloads.
5. **Document authoritative sources:** issuer/session, membership, resource owner, policy, job registry, workload IAM.
6. **Define create-time policy:** when jobs may be created; granted fields/actions/resources/tenants.
7. **Pick execute-time policy:** re-evaluate vs. time-bounded approved grant; revocation and resource-version changes.
8. **Constrain technical permissions:** broker ACLs, DB roles/RLS, storage IAM, KMS, networks, plugin capabilities.
9. **Specify failure states and concurrency:** retries, redelivery, DLQ, stale events, unknown outcomes, transaction boundaries.
10. **Inspect special branches:** schedules, fan-out, sagas, compensations, manual replays, support overrides.
11. **Protect outputs and audits:** recipient authz, expiry, PII/secret minimization, requester/executor trails.
12. **Write tests checking final state:** data, side effects, audits, quotas, bypass routes, plus positive controls.
13. **Record ADR and owners:** choices, tradeoffs, revocation SLAs, threat-model limits, and re-review triggers.

### 26.1. Key Questions Reviewers Should Ask

- Under which identity does the worker run, and what can it do if compromised?
- Who "approved" the job, over which data and version?
- If a producer can publish to a topic without editing the registry, how do consumers reject forged messages?
- If the requester leaves the tenant, does the worker continue or halt, and why?
- If an operator replays from the DLQ, is the original actor preserved?
- When a parent job splits into children, can any child gain extra rights?
- If the queue delivers twice, can the provider execute twice?
- If policy, registry, or KMS fails, does any fallback open access?
- Who receives the output file, for how long, and to what extent can it be revoked?
- Can anything hit the DB/storage directly outside the workflow contract?

## 27. Pre-Deployment Verification Checklist

- [ ] Requester, approver, producer, executor, scheduler, replay actor, and recipient distinguished where needed?
- [ ] User/workload identities verified via matching issuers/trust domains and credentials?
- [ ] Self-declared `userId`, `tenantId`, `approved`, `role`, or `scope` from payloads never treated as rights?
- [ ] API enforces a PEP at job creation binding action/resource/tenant/`fieldSet`?
- [ ] Job registry or delegated grants serve as authoritative sources with restricted write rights?
- [ ] Queues carry only necessary data—never raw session cookies or refresh tokens?
- [ ] Broker producer/consumer/admin/DLQ permissions separated?
- [ ] Workers hold distinct identities and least-privilege IAM/DB/storage/KMS?
- [ ] Workers verify job type/state/version/expiry/revocation and execution policy?
- [ ] Re-evaluation vs. time-bounded approved grants and revocation SLAs explicitly defined?
- [ ] Repeated deliveries/retries preserve stable operation IDs, idempotency, and reconciliation?
- [ ] Manual replays, schedulers, webhooks, fan-outs, and sagas cannot bypass authorization?
- [ ] Child job scopes never exceed parent scopes without fresh approval?
- [ ] Tenant context isolated across worker/pool invocations?
- [ ] Outputs and recipients/downloads enforce separate authorization?
- [ ] Audits link actor, approver, producer, executor, replay operator, and outcome?
- [ ] Zero `ALLOW`/admin fallbacks when policy, registry, or identity is unavailable?
- [ ] Negative tests, concurrency/revocation/chaos tests, direct-path probes, and positive controls covered?
- [ ] Control-plane IAM identities editing policies/roles/trust are controlled?
- [ ] ADR records owners, residual risks, temporal policies, and re-review triggers?

## 28. ADR Template: Identity for Export and Async Payment Workflows

~~~text
Title:
  Identity propagation and authorization in SaaS asynchronous workflows

Context:
  Users/partners submit requests; APIs persist jobs; dispatchers publish to queues;
  workers use workload identities to read DBs and call external providers;
  jobs can retry/replay, fan out into child tasks, and emit output files.

Assets:
  Tenant A/B reports/PII, refund amounts, job approvals, KMS/DB/storage,
  user sessions, broker permissions, audits, and control plane.

Threat model:
  Low-privilege users tampering with requests/IDs/tenants;
  compromised producers or abused replay operators;
  compromised worker credentials;
  duplicate, out-of-order, or post-revocation messages;
  attacker assumed not to hold cloud root.

Identity model:
  Requester = verified issuer + subject + local account + tenant membership.
  Producer, dispatcher, worker, scheduler, and operator hold distinct principals.
  Requester, approver, and executor recorded separately; never self-declared userIds.
  Identity provenance verified at every trust boundary.

Authority and job contract:
  API authorizes job creation on subject/action/resource/tenant/context.
  Approved job registry stores scope, owner, version, allowed fields, TTL.
  Broker carries only job references; registry write permissions restricted.
  Worker verifies type/state/provenance/approval/version before execution.
  DB/storage/KMS and downstream identities scoped by task.

Temporal policy:
  Export: re-evaluate membership at execution where needed; recheck at download.
  Refund: approved grant carries expiry + business state/amount binding.
  Revocation/cancellation/schedule/child effects and SLAs published explicitly.
  Indefinite approvals/ALLOWs forbidden by default.

Retry/replay and consistency:
  Operation ID preserved across attempts; conditional ledger/state transitions.
  Provider timeouts yield UNKNOWN_OUTCOME -> reconciliation.
  DLQ replay requires permission/approval without altering requester/scope.
  Fan-out child capabilities never exceed parent.
  Saga compensations enforce separate authorization/state.

Failure policy:
  Missing trusted identity/job/authorization -> zero protected side effects.
  DENY/INDETERMINATE never become ALLOW.
  Broker/job registry/PDP/KMS outages -> bounded retry or blocked state.
  Audits and manual overrides follow approved policy, never force bypasses.

Audit/privacy:
  Correlate workflowId, jobId, operationId, requester, approver,
  producer, executor, replay actor, action, resource, policy, outcome.
  Omit bearer tokens, raw PII, KMS keys, and presigned URLs.

Evidence:
  Applicable AW-01..AW-40, negative + good path,
  cross-tenant, credential/IAM, job revocation, concurrent attempts,
  retry/unknown outcome, DLQ/schedule/fan-out, and direct-path tests.

Tradeoffs:
  Registry and execution-time checks increase coupling and latency;
  gain time-accurate permission enforcement, provenance, and clear audits.
  Short-lived delegation cuts token leaks but demands rotation/recovery.

Residual risks:
  Compromised issuers/endpoints, unexpired tokens, stale policies/caches,
  external provider side effects, vendor-exported data, control-plane power.

Owner/review:
  Identity/Platform, Security, Report/Payment domains, SRE.
  Re-review when adding producers, consumers, sagas, providers,
  job types, delegations, schedulers, DLQ tools, or IAM changes.
~~~

## 29. Common Misconceptions

**"Internal queues mean events are already fully authenticated."** Brokers may authenticate connections/producers, yet compromised producers can still emit bad messages; consumers must check provenance, registries, authorization, and business state.

**"Running a worker under a service account means acting on the user's behalf."** Worker identity proves which workload is running, not user delegation. Approved scope/delegation and policy are required.

**"Just put `userId` in the message."** `userId` carries no proof of authentication, tenant membership, action, resource, version, or expiry.

**"User tokens should travel with the job until completion."** Raw session/refresh tokens mismatch queue lifetimes, audiences, subscriber scopes, and job lifecycles; prefer scoped job records/credentials.

**"Checked at enqueue time means no checks needed at execution."** Bounded approved grants are valid in some designs, yet must be deliberately chosen with TTL/revocation/state guards rather than assumed globally.

**"Every job must recheck current membership."** Independently approved workflows may validly finish after membership changes if boundaries are explicit. The danger is not knowing which policy governs.

**"Idempotency equals authorization."** Idempotency stops a logical operation from repeating side effects; it never proves the first execution was authorized.

**"Setting `RUNNING` in the DB guarantees the external API runs once."** DB transactions do not cover external providers; timeouts leave unknown outcomes.

**"Operators replaying jobs can swap the requester."** Replay actors do not replace requesters; changing scope requires a new operation and approval.

**"Schedulers are `system`, so they get unlimited admin."** Automations need owners, scopes, quotas, TTLs, and revocation—not an unaudited superuser principal.

**"Fan-out children can inherit all parent permissions."** Each child gets strictly minimal actions/resources/data; child rights never expand.

**"A webhook signature proves a refund is allowed."** Still need merchant mapping, state, scope, and idempotency checks.

**"mTLS is enough to read everything because workers are internal."** mTLS authenticates workloads; object/tenant authorization and data-plane least privilege remain necessary.

**"HTTP `403` guarantees zero authorization flaws."** Side effects may already have hit queues, DBs, storage, or providers before returning; inspect real state.

**"Audits only need to log the worker's name."** Must trace requester, approver, and replay actor while keeping raw credentials out.

## 30. Self-Assessment Questions and Exercises

1. Why does requester identity differ from executor/workload identity in an export job?
2. Is broker authentication of the producer enough to trust `approved=true` in a message?
3. At job creation, what information should be saved about user, action, resource, tenant, and version?
4. Why should raw session/refresh tokens generally stay out of queues?
5. Can an unguessable long `jobId` replace authorization at the consumer?
6. If a producer can publish without writing to the registry, what risks remain?
7. How does re-evaluate at execution differ from time-bounded approved grants after revocation?
8. If a user loses tenant membership while a job waits, which policies must be checked?
9. Why must an mTLS-authenticated worker still verify authorization and job type?
10. Can a tenant-wide read-only DB role still be over-privileged for an export worker?
11. Why must `operationId` stay constant across retries?
12. What state arises if a worker crashes after calling a provider but before acking the message?
13. How do audits distinguish requester, executor, and replay operator?
14. Why is DLQ replay a trust boundary?
15. Does an automated scheduler have a human requester? How should owner and principal be modeled?
16. A scheduled report keeps running after its creator leaves the company: always wrong, always right, or policy-dependent?
17. How does scope attenuation stop fan-out child tasks from abusing permissions?
18. When an aggregator collects child results, what identity and tenant links must it verify?
19. Can a saga compensation step require different permissions than the forward action? Give an example.
20. In signed webhook events, why is `paymentRef`/account mapping mandatory?
21. What audience, scope, and issuer constraints apply to token exchange?
22. Does a TypeScript `VerifiedPrincipal` type prove provenance by itself?
23. Why must `activeTenant` and `resourceTenant` come from authoritative sources?
24. Through what paths can a shared worker pool leak tenant context?
25. Is result downloading a separate authorization boundary?
26. Can a presigned URL stay valid after user revocation? What must be documented?
27. When the PDP or job registry times out, why must it never default to `ALLOW`?
28. How must audits record multiple identities to investigate confused deputies?
29. Design three negative tests for forged producer, revoked job, and DLQ replay.
30. Design a concurrency test where two workers claim the same job.
31. Draw a DFD for `user → API → outbox → broker → worker → DB/storage → downloader`, marking identities at every hop.
32. Write a minimal job record for an export and another for a refund requiring dual approval.
33. Propose a policy for handling in-flight jobs when a user leaves a tenant, detailing availability and security tradeoffs.
34. In an ADR, what must be covered for delegation scope, TTL, revocation, audit, and residual risks?
35. Give an example where a worker credential is compromised yet data-plane IAM still limits blast radius.
36. Build an actor–action–resource matrix covering scheduler, replay operator, worker, partner, and downloader.

**Conclusion:** **Identity in asynchronous workflows** is not attaching a `userId` string to a message; it is designing the **chain of identity, permissions, state, and time** from initiator to every executor and output recipient. Safe workflows **authenticate job creation, store authoritative approved scopes, run least-privilege workload identities, recheck rights when required, block replays and duplicate side effects, guard DLQ/schedule/fan-out/saga paths, authorize output downloads separately, and audit full actor–executor–operation lineage**. Combining **fail secure, complete mediation, trust-boundary analysis, and real side-effect testing** surfaces spoofing, confused deputies, cross-tenant leaks, and privilege escalation at design time rather than post-incident.
