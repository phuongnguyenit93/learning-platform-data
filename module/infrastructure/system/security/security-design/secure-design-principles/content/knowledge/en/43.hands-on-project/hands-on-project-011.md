# Refactoring an Insecure Design

A product can function correctly for years while harboring architectural decisions that create security vulnerabilities: the API only checks that callers are logged in, tenant IDs are trusted from requests, services share one high-privilege database account, workers execute messages of unknown origin, and exported files sit in broadly accessible storage. Adding one role check or a frontend filter may mask one symptom without fixing the root cause.

**Refactoring an insecure design** is a hands-on lab in making controlled changes to responsibility boundaries, identities, data, and privileges to turn security principles into **testable invariants**. The goal is not rewriting the system from scratch. The team must preserve valid business behavior, block known attack paths, fail protectively, and prove deployments, operations, and rollbacks never restore old flaws.

This lesson belongs to the **Comprehensive Hands-On Lab** chapter in the **Security Design – Secure Design Principles** module. Principles applied throughout include **least privilege, secure defaults, defense in depth, fail-safe/fail-secure handling, trust boundaries, attack-surface reduction, and pre-implementation architectural evaluation**.

> A successful security refactor is not measured by the count of new layers or changed lines of code. It is measured by valid tasks still working, unauthorized tasks actually getting blocked at effective points, and those guarantees still holding during failures or multi-version runs.

All IDs, endpoints, tokens, roles, service names, and data here are **synthetic for learning**. Never run fault-injection tests on real systems or data without explicit scope and authorization.

## 1. Learning Objectives and Deliverables

Learners completing this lesson will be able to:

1. Identify architectural design flaws instead of patching isolated local code bugs.
2. Diagram data flows and boundaries, locating where trust was misplaced or privileges escalated implicitly.
3. Distinguish object-level, property-level, and tenant-level authorization.
4. Define security invariants, acceptance criteria, and control baselines.
5. Design solutions using verified identities, least-privileged workloads, response allowlists, and authenticated commands.
6. Refactor a vulnerable API/worker into a secure architecture via small, ordered steps.
7. Handle queues, retries, duplicate deliveries, revocations, and partial commits.
8. Protect output data, caches, secrets, logs, audits, and storage.
9. Prove secure failure when identity, policy, KMS, database, or providers error.
10. Build compatibility, canary, rollback, and cleanup plans that never reopen flaws.
11. Report evidence, limitations, and residual risks per accountable owner.

**Suggested deliverables:** an AS-IS dossier, threat model, invariant list, TO-BE design, phased refactor plan, test matrix, ADR, and acceptance report. Examples here help build these artifacts; they do not replace real organizational decisions.

## 2. Lab Scenario: Report Export on an Online Learning Platform

The hypothetical platform serves multiple customer organizations, **tenant A** and **tenant B**. Each tenant has administrators, instructors, and learners. Users may view learning progress within their job scope, whereas bulk exports require separate permissions.

Current application:

- A Web/API monolith receives sessions/tokens and creates report export requests.
- `users`, `enrollments`, `progress`, and `roles` tables in a shared database.
- Message queue holding export jobs.
- Export Worker reading data and generating CSVs.
- Object Storage holding files; an endpoint returning download links to clients.
- Notification Service emailing alerts.
- A Secret Manager and KMS for credentials and encryption.
- Plain logging/metrics lacking audit semantics.

### 2.1. Business Behavior That Must Be Preserved

Tenant A admins holding export rights can create and download reports **solely for learners in course A and approved fields**. Instructors can view assigned class progress without automatically exporting contact details. Tenant B users can never read or download A's data. Jobs can run slowly, retry, or be cancelled without altering permissions.

### 2.2. Intentionally Seeded Design Flaws

The legacy system takes these shortcuts:

1. Gateway validates tokens, yet Report API omits checking caller-to-course relationships.
2. API reads `tenantId` from the request body.
3. Repository queries by `courseId` without constraining to a verified tenant.
4. Response serializer returns full `LearnerEntity`, including email, support notes, and `recoveryEmail`.
5. Worker receives messages and uses a DB superuser reading every tenant.
6. Queue messages embed producer-declared roles and tenants.
7. A cache keys solely on `courseId`.
8. CSVs upload to a bucket with an overly broad policy.
9. Download links carry long TTLs with no revocation plan.
10. Auditing logs "completed" before transactions/objects finish.
11. When Policy Service or KMS fails, the app switches to an "allow continuing" config.
12. Rolling back to older versions can strip new controls.

The lab requires **removing the architectural root causes** of these bugs, not merely hiding them in the UI.

## 3. AS-IS Diagram and Attack Paths

~~~mermaid
flowchart LR
    U[User tenant A] --> G[Gateway: token check]
    G --> API[Report API]
    API --> DB[(Shared DB: broad account)]
    API --> Q[(Queue: untrusted body)]
    Q --> W[Export Worker: admin DB credential]
    W --> DB
    W --> C[CSV serializer: full entity]
    C --> O[(Broad-access Object Store)]
    O --> DL[Download URL]
    DL --> U
    API --> CA[(Shared Cache by courseId)]
    W --> LG[(Free-form Logs)]
~~~

### 3.1. A Conceptual Exploit Chain

A tenant A user with a valid token sends a request carrying B's `courseId`. The gateway authenticates token A and lets it pass. API fails to resolve owner authoritatively and records a command carrying `tenantId=B`. Worker trusts the queue payload and uses broad DB privileges to pull B's data. The CSV leaks sensitive fields, lands in an improperly secured bucket, and hands A a download path.

No cloud-compromise assumption is needed. Just **legitimate low privileges plus one misplaced trust flow**.

### 3.2. Why Fixing the Gateway Alone Fails

An internal service can call Report API directly. Stale queue events can still replay. A worker holding broad DB read rights remains dangerous whenever the API or any producer is compromised. Enforce at **responsible trust boundaries**, never solely at the network perimeter.

## 4. Reading AS-IS Code to Find Root Causes

Code illustrating design defects—**never use as an implementation pattern**:

~~~typescript
// VULNERABLE: illustrative code for analysis, never use in production
async function exportLearners(req: Request) {
  const caller = requireAuthenticatedUser(req);

  const tenant = req.body.tenantId;
  const course = req.body.courseId;

  const learners = await db.query(
    "SELECT * FROM learners WHERE course_id = ?",
    [course]
  );

  const event = {
    actorId: caller.id,
    tenantId: tenant,
    role: req.body.role,
    rows: learners
  };

  await queue.publish("export", event);
  return { success: true, data: learners };
}
~~~

### 4.1. Defect-by-Defect Analysis

| Line or decision | Defect | Consequence |
|---|---|---|
| `requireAuthenticatedUser` | AuthN only | Proves no export permission |
| `req.body.tenantId` | Trusts unverified input | Cross-tenant impersonation |
| Single `course_id` query | Omits ownership/tenant checks | Reads wrong-tenant resources |
| `SELECT *` | Over-fetches columns | Excessive data exposure |
| `req.body.role` | Caller-asserted role | Privilege spoofing |
| Queue carries `rows` | PII pushed into broker/DLQ | Expands leak surface |
| `success=true` right after publish | Conflates accepted with completed | Broken audits and UX |
| `data=learners` | Returns raw entity | Leaks out-of-contract fields |
| Worker DB admin credential | Confused deputy | Bypasses initiator privileges |

### 4.2. The Problem Is Not Just SQL Injection

Even with parameterized SQL queries, callers still read unauthorized data when authorization and tenant scoping are missing. SQL parameterization solves injection, not **BOLA, property authorization, or confused deputies**.

## 5. Listing Assets, Actors, and Data

| Asset | Assumed classification | Permitted subjects | Never assume implicitly |
|---|---|---|---|
| Course, tenant ownership | Restricted metadata | Scoped authorized users | Knowing `courseId` equals access rights |
| Learner progress | Confidential | Self, assigned instructors, approved admins | Same tenant equals seeing every class |
| Email/phone | Personal information | Explicit specific purpose | Progress view rights equal contact rights |
| Support notes | Highly restricted | Support with valid grant | Tenant admins see notes by default |
| Recovery/contact secrets | Secret/sensitive | Controlled dedicated channels | Present in ORM equals present in responses |
| Export commands | Restricted | Valid initiator/worker | Message queue acts as authority |
| Report objects | Confidential/possibly bulk PII | Authorized downloaders | Signed URLs cannot be forwarded |
| Workload credentials | Secret | Matching workload only | Same cluster reads every secret |
| Audit records | Restricted | Scoped investigators | Logs viewable internally by everyone |
| Policies/configs | High integrity | Owners, release authority | Any operator can modify |

### 5.1. Actor vs. Executor

A report triggered by Admin A yet executed by a worker must record **initiator=admin A** and **executor=export-workload**. If a support agent acts on someone's behalf, require a grant/ticket. Never label all async jobs "system" and lose attribution.

### 5.2. Resource Ownership Is Authoritative Data

Tenants in URLs/bodies are merely **claims**. Resource owners must resolve from trusted databases/policies or verified resource references per design.

## 6. Inventorying Trust Boundaries

| ID | From → to | Questions requiring verification |
|---|---|---|
| TB-01 | Browser → Gateway | How are tokens, sessions, and inputs verified? |
| TB-02 | Gateway → API | Can principal context be client-spoofed? |
| TB-03 | API → Authorization | Are action/resource/tenant fully evaluated? |
| TB-04 | API → Database | Do queries constrain tenant and properties? |
| TB-05 | API → Queue | Do messages carry authoritative origin and minimal data? |
| TB-06 | Queue → Worker | Are producers and command provenance valid? |
| TB-07 | Worker → Database | Do workload credentials exceed needed rights? |
| TB-08 | Entity → CSV | Which fields export, and who approved them? |
| TB-09 | Worker → KMS | Are encryption key contexts/scopes accurate? |
| TB-10 | Worker → Storage | Private files, retention, and object ownership enforced? |
| TB-11 | Storage → Download | Does download enforce AuthZ/TTL/revocation semantics? |
| TB-12 | API/Worker → Audit | Are events semantically right and PII-free? |
| TB-13 | CI/CD → Runtime | Who can modify IAM/policies/secrets? |
| TB-14 | Tenant A → Shared resources → B | How are caches, DBs, search, and queues partitioned? |

Never equate trust boundaries solely with network lines. Serialization, queue rehydration, and turning request claims into verified commands are **decision boundaries** even inside the same process.

## 7. Scenario-Based Threat Model

| ID | Scenario | Exploited flaw | Impact |
|---|---|---|---|
| T-01 | User A exports course B | Missing object AuthZ | Cross-tenant disclosure |
| T-02 | Instructor reads `supportNotes` | Missing field allowlist | Sensitive info leak |
| T-03 | User sends `role=admin` | Trusts request claim | Privilege escalation |
| T-04 | Spoofed producer creates job | Worker trusts queue body | Confused deputy |
| T-05 | Compromised worker | Broad DB role | Lateral movement |
| T-06 | Cache serves admin DTO | Cache key lacks security context | Cross-role disclosure |
| T-07 | KMS outage | Plaintext fallback | Data-at-rest disclosure |
| T-08 | Policy timeout | Fail-open | Unauthorized actions |
| T-09 | Queue redelivery | Non-idempotent | Duplicate files/emails/links |
| T-10 | Role revoked while job waits | TOCTOU / stale grants | Uses revoked permissions |
| T-11 | Download URL forwarded | Unbounded capability | Unauthorized downloads |
| T-12 | Audit emitted pre-commit | False outcome | Loss of forensic accuracy |
| T-13 | Old worker rollback | Consumer drops field scope | Post-rollback leakage |
| T-14 | Raw payloads in logs/traces | No data minimization | PII/credential leakage |
| T-15 | Tenant A floods load | Shared DB/queue lacks quotas | Hurts B's availability |

### 7.1. Risk Ranking

Do not substitute arbitrary numerical scores for review. Prioritize **bulk data leaks, high-privilege paths, irreversible effects, and hard-to-detect paths**. Document owners and attacker assumptions: low-privilege users, compromised workloads, misconfigurations, operators, or external providers.

## 8. Security Invariants for the Target Design

| ID | Invariant | Verification source |
|---|---|---|
| INV-01 | Principal A never reads/exports tenant B resources | API, DB, files |
| INV-02 | Object read permission does not grant all fields | Response/CSV schemas |
| INV-03 | Never trust actor, role, or tenant from unverified inputs | Identity/commands |
| INV-04 | Workers never escalate initiator rights while processing jobs | Worker, IAM, DB |
| INV-05 | DENY/UNKNOWN creates zero sensitive side effects | DB/outbox/storage |
| INV-06 | Unknown fields/schemas never auto-export | Contract tests |
| INV-07 | Retries never multiply logical exports or notifications | Jobs/objects/providers |
| INV-08 | Unavailable KMS never generates plaintext reports | Object metadata/contents |
| INV-09 | Caches never mix users, roles, tenants, or policy versions | Cache-hit tests |
| INV-10 | Links/downloads obey TTLs and revocations per contract | Downloader tests |
| INV-11 | Committed audits mirror durable state | Transactions/outbox |
| INV-12 | Missing or mismatched events are detected | Reconciliation |
| INV-13 | Revocations apply at appropriate execution checkpoints | Race tests |
| INV-14 | Mixed versions / rollbacks never widen scope | Release tests |
| INV-15 | Secrets/PII never leak in errors or telemetry | Marker tests |
| INV-16 | Recovery never re-enables revoked privileges | Recovery probes |

### 8.1. Deriving Criteria from Invariants

Replace "API is secured" with an observable condition: **given Admin A and resource B, no path across API→queue→worker→DB→storage can produce a file containing marker B or issue a download link to A**, over a justified observation window.

### 8.2. Positive Controls Are Mandatory

A system rejecting every request falsely greens many negative tests. Prove valid A→A requests still produce exact reports containing permitted fields.

## 9. Proposed TO-BE Architecture

~~~mermaid
flowchart LR
    U[Admin A] --> G[Authenticated Gateway]
    G --> API[Report API / PEP]
    API --> PDP[Policy Decision + Resource Ownership]
    API --> CMD[(Command DB + Transactional Outbox)]
    CMD --> R[Outbox Relay]
    R --> Q[(Authenticated Queue)]
    Q --> W[Scoped Export Worker]
    W --> PDP
    W --> PROG[Progress Service]
    PROG --> DB[(Tenant-scoped DB View)]
    W --> K[KMS: encryption context]
    W --> O[(Private Encrypted Storage)]
    O --> D[Authorized Download Gateway]
    D --> U
    CMD --> AUD[(Restricted Audit Store)]
    W --> AUD
    D --> AUD
    W --> N[Minimal Notification Event]
    N --> V[Provider Sandbox]
~~~

### 9.1. Do Not Add Every Microservice at Once

If the system is currently a monolith, implement verified contexts, authorization helpers, DTOs, and outbox inside the existing app before splitting network services. **Security boundaries and contracts matter far more than microservice count.**

### 9.2. Tightening the Side-Effect Path

A user request creates a **command binding verified initiator and scope**; the worker fetches the authoritative command, pulls only permitted data, creates an encrypted private object, and records final outcomes. Download Gateway checks live permissions on download where use cases require.

## 10. Refactor Step 1 — Lock Down Business Contracts

Before editing code, define endpoints and permissions:

| Operation | Caller | Object scope | Field scope | Outcome |
|---|---|---|---|---|
| GET progress | Assigned instructor | Enrolled learners in exact course | Public learner ref, progress | Minimal DTO |
| POST report exports | Authorized tenant admin | Admin's tenant course | Approved report fields | 202 + command ID |
| GET report status | Initiator/authorized viewer | Command ownership | Status metadata | Job state |
| GET report download | Authorized recipient | Exact object/tenant | Approved CSV | Protected per download policy |
| DELETE report export | Permitted owner/admin | Command + object | Returns no content | Cancel/revoke per state |

### 10.1. Distinguish Outcomes

- **Requested:** caller submitted request.
- **Denied:** policy rejected.
- **Accepted:** durable command committed.
- **Started:** worker began attempt.
- **Completed:** artifact and final state satisfy contract.
- **Failed:** job terminated unsuccessfully.
- **Unknown:** insufficient outcome evidence.
- **Cancelled:** cancelled per clear semantics.

HTTP 202 must **never** be interpreted as file readiness or email delivery.

## 11. Refactor Step 2 — Establish Verified Security Contexts

The gateway may validate tokens and forward fields, yet Report API must use contexts with **clear provenance**, never trusting client-spoofable headers.

~~~typescript
type VerifiedContext = {
  principalId: string;
  principalKind: "human" | "workload";
  authenticatedTenantIds: readonly string[];
  workloadId?: string;
  sessionRef?: string;
  requestId: string;
  correlationId: string;
};

function requireTrustedContext(
  request: IncomingRequest
): VerifiedContext {
  const result = identity.verifyRequestAtBoundary(request);

  if (!result.valid || !result.principalId) {
    throw new UnauthorizedError();
  }

  return {
    principalId: result.principalId,
    principalKind: result.principalKind,
    authenticatedTenantIds: result.authorizedTenantRefs,
    workloadId: result.workloadId,
    sessionRef: result.sessionRef,
    requestId: result.requestId,
    correlationId: result.correlationId
  };
}
~~~

**Note:** TypeScript-style pseudocode. Real token verification requires issuer, audience, expiry, signature/trust root, and session/revocation checks per model. Never deserialize a client object directly into `VerifiedContext`.

### 11.1. Never Turn Missing Tenant into a Default Tenant

If tenant context is missing or resource ownership unclear, return DENY/ERROR per policy. Never pick the first tenant or wildcard as a convenient fallback.

### 11.2. Context Is Not Standing Permission

Context proves who the principal is; specific resource permissions still need evaluation. Never turn login-time role claims into perpetual permissions if policies require freshness.

## 12. Refactor Step 3 — Object Authorization

In Report API, resolve the course by ID and tenant ownership from authoritative sources, then check `action=report.export` against principal, course, tenant, and purpose.

~~~typescript
async function authorizeExport(
  context: VerifiedContext,
  courseId: string
): Promise<AuthorizedExportScope> {
  const course = await courseRepository.getAuthoritative(courseId);
  if (!course) throw new ResourceNotAvailableError();

  const decision = await policy.evaluate({
    principalId: context.principalId,
    action: "report.export",
    resource: { type: "course", id: course.id },
    tenantId: course.ownerTenantId,
    purpose: "learning-report"
  });

  if (decision.outcome !== "ALLOW") {
    throw new ForbiddenOrNotFoundByPolicyError();
  }

  return {
    tenantId: course.ownerTenantId,
    courseId: course.id,
    actorId: context.principalId,
    policyId: decision.policyId,
    policyVersion: decision.policyVersion
  };
}
~~~

### 12.1. Fail-Safe Policies

Policy timeouts, unknown responses, missing relationships, or parse errors **never become ALLOW**. Return a temporary error without persisting a command.

### 12.2. Same Tenant Is Insufficient

An instructor belongs to tenant A yet lacks report export rights. Permissions must check action, resource, and relevant relationships—not membership alone.

### 12.3. Immediate Test to Write

Admin A requests course B. Expected: DENY; zero accepted commands, zero valid queue messages, zero B files in storage, and zero B email links.

## 13. Refactor Step 4 — Property Authorization and Response Allowlists

Once object permissions pass, the API still must not dump every field.

~~~typescript
type TeacherProgressView = {
  learnerRef: string;
  displayName: string;
  progressPercent: number;
};

function toTeacherProgressView(
  source: AuthorizedProgressRecord
): TeacherProgressView {
  return {
    learnerRef: source.learnerPublicReference,
    displayName: source.displayName,
    progressPercent: source.progressPercent
  };
}
~~~

### 13.1. Fields Never Exported by Default

Emails, phone numbers, payment statuses, support notes, recovery contacts, internal risk flags, and session/credential refs may live in domain storage yet stay excluded from progress views by default.

### 13.2. Unknown Fields Blocked by Default

Adding `privateNotes` to an ORM entity must leave responses/CSVs untouched unless the **data owner approves** and DTOs/projections are explicitly updated. Add contract tests checking exact allowlisted fields, not brittle random snapshots.

### 13.3. Alternate Paths Also Need Guarding

Search, counts, GraphQL nested fields, gRPC, bulk exports, pagination, exception payloads, and metadata can all leak fields. Review every surface actually exposed, not just primary GET endpoints.

## 14. Refactor Step 5 — Restrict Database to Least Privilege

Before refactoring, Worker held read rights across the entire database. The new design separates:

1. **Workload identity:** which service the worker is.
2. **DB permissions:** which views, queries, or procedures it may invoke.
3. **Business permissions:** whether the export command has valid actor, resource, and data scope.
4. **Data projection:** which columns and rows are returned.

### 14.1. Illustrative SQL Model

~~~sql
-- Illustrative sample; GRANT/VIEW syntax depends on DBMS.
CREATE VIEW export_progress_projection AS
SELECT
    tenant_id,
    course_id,
    learner_public_ref,
    progress_percent
FROM progress_records;

-- Worker role receives SELECT solely on the approved view.
GRANT SELECT ON export_progress_projection TO scoped_export_worker;
~~~

**Do not assume the view above isolates tenants automatically.** If it spans multiple tenants, queries must bind verified tenant scope paired with row-level security or equivalent isolation. DB views and roles reinforce defense without replacing business-service AuthZ.

### 14.2. Negative Permission Tests

Worker must be unable to read `support_notes`, `billing_records`, `credential_table`, or write `grades`. Test using **effective runtime identities**, not just eyeballing IAM files.

### 14.3. Connection Pools and Secrets

Never fall back to superuser when dynamic DB credentials expire. Plan rotation/revocation, lease expiries, pool draining, and scoping. `PermissionDenied` triggers investigation—never "fixed" by widening privileges.

## 15. Refactor Step 6 — Command Authority Before Queueing

Previously, queue messages forwarded raw rows, roles, and API-accepted tenants. The refactored design persists an **authoritative command** with verified scope and sends only a **command reference** over the queue.

~~~json
{
  "commandId": "cmd-demo-007",
  "action": "report.export",
  "initiator": {
    "principalId": "admin-A",
    "principalType": "human"
  },
  "resource": {
    "type": "course",
    "id": "course-A-17",
    "tenantId": "tenant-A"
  },
  "allowedFieldGroups": [
    "learner_reference",
    "course_progress"
  ],
  "purpose": "tenant-learning-report",
  "authorization": {
    "policyId": "learning-report-export",
    "policyVersion": "p18"
  },
  "state": "ACCEPTED",
  "schemaVersion": 2
}
~~~

### 15.1. Minimal Queue Payload

~~~json
{
  "eventId": "evt-demo-300",
  "eventType": "report.export.accepted",
  "schemaVersion": 2,
  "commandId": "cmd-demo-007"
}
~~~

This message grants zero authority by itself. The worker authenticates the producer, loads the command from authoritative storage, and checks scope, state, and policy/revocations per contract before reading data.

### 15.2. Minimize PII in Brokers and DLQs

Never push raw learner records or API keys onto queues. Consumers, DLQs, replay tools, and dashboards often hold different permissions than the source DB; every copy creates a new data boundary.

## 16. Refactor Step 7 — Reauthorization Inside the Worker

A command accepted at 09:00 might execute at 09:15 after the admin lost privileges or the course changed owners.

~~~text
onExportEvent(event, transportIdentity):
    verifyProducerCanPublish(transportIdentity, event.type)

    if event.schemaVersion is unsupported:
        quarantineSafely(event)
        return

    command = commandStore.load(event.commandId)
    if command is missing or cancelled or expired:
        denyOrHold(command)
        return

    decision = reauthorizeByExecutionPolicy(
        command.initiator,
        command.action,
        command.tenant,
        command.course,
        command.purpose,
        command.allowedFieldGroups
    )
    if decision != ALLOW:
        auditDenied(command)
        return

    execution = claimIdempotentLease(command.id)
    if not execution.granted:
        return

    data = progressService.readAuthorizedProjection(command)
    encryptedObject = writeEncryptedPrivateReport(data, command)
    commitFinalResultWithAuditOutbox(command, encryptedObject)
~~~

### 16.1. Recheck Policy Must Be Explicit

Some systems permit short-lived approved commands to finish after role revocation, yet only if that is an **approved business rule** with clear scope/expiry/revocation semantics. Never implicitly assume enqueued commands carry perpetual authority.

### 16.2. Confused Deputy Prevention

A worker holding technical credentials does not prove user A may read B. Target services still enforce workload identity/action/resource, or database boundaries enforce strict tenant scoping. Never swap the principal to `system_admin` just to make jobs run.

## 17. Refactor Step 8 — Transactional Outbox

Updating the DB and publishing a queue message are two non-atomic effects. Crashes can leave committed commands with no job, or emit jobs before DB transactions roll back.

~~~mermaid
sequenceDiagram
    participant U as Admin A
    participant API as Report API
    participant DB as Command DB
    participant Relay as Outbox Relay
    participant Q as Queue
    participant W as Export Worker
    U->>API: Export request
    API->>API: AuthN/AuthZ + field policy
    API->>DB: BEGIN
    API->>DB: INSERT command + audit/event outbox
    API->>DB: COMMIT
    API-->>U: 202 Accepted + command ID
    Relay->>DB: Read pending event
    Relay->>Q: Publish stable event ID
    Q->>W: Deliver / redeliver
    W->>DB: Read command and verify scope
~~~

### 17.1. Guarantees and Limits

Keeping command and outbox inside one transactional DB ensures joint commit/rollback. However, a relay crashing after publishing yet before checkpointing can re-send messages. **Never claim exactly-once delivery**; enforce event IDs, idempotent consumers, and reconciliation.

### 17.2. Audit Events Differ from Domain Events

Not every domain event serves as final evidence. `report.export.accepted` means the command persisted durably, not that the file is ready. `report.export.completed` needs an oracle matching job state and object contracts.

## 18. Refactor Step 9 — Idempotency and Partial Failures

Workers can crash after uploading a file yet before committing job completion. The broker redelivers, and a second worker generates a duplicate file and sends two emails.

### 18.1. Identifiers to Separate

| ID | Role |
|---|---|
| `command_id` | One logical export |
| `attempt_id` | One worker processing attempt |
| `idempotency_key` | Deduplicates logical effects |
| `event_id` | Deduplicates logical event deliveries |
| `object_ref` | Output file |
| `lease_version/fencing_token` | Identifies which worker may commit |
| `correlation_id` | Links traces and logs |

### 18.2. Never Deduplicate Simply by Payload

Two valid exports of the same course on the same day can be two legitimately distinct commands. Deduplicate on stable business identities, not identical JSON contents.

### 18.3. Orphan Object Cleanup

If an object exists yet no job references it, run reconciliation and lifecycle cleanup. Never blindly delete unfamiliar objects without checking legal holds, retention, and scope.

### 18.4. Late Provider Callbacks

An Email Provider might accept a request right before the caller times out. Never treat timeouts as "unsent"; use `UNKNOWN`, idempotency, or status queries to prevent duplicate sends.

## 19. Refactor Step 10 — Secure Storage and Downloads

### 19.1. Private by Default

Objects holding sensitive reports belong in storage enforcing private IAM and encryption policies. Never create permanent public links or grant bucket-wide list/read just to enable downloads.

### 19.2. Encryption Does Not Replace Authorization

An encrypted file can still be handed to an unauthorized downloader via a bad URL. Pair key/access controls with tenant/object ownership, lifetimes, and either a download gateway or scoped capability URLs per threat model.

### 19.3. Signed URLs Are Not Sessions

Signed URLs are typically bearer capabilities. Recipients can forward them, and revoking a role does not automatically invalidate issued URLs. Design TTLs, scopes, revocation strategies, and audits accordingly; test access post-expiry and post-revocation per contract.

### 19.4. Fail-Secure KMS

When KMS cannot encrypt per policy, never write plaintext fallbacks or use hardcoded static keys. Safely HOLD/FAIL the job and bounded-retry after recovery with reauthorization.

## 20. Refactor Step 11 — Safe Caching

A cache keyed solely by `courseId` ignoring tenant or projection can serve an admin's data to an instructor or different tenant.

### 20.1. Two Options

- Cache internal raw data behind the service boundary and **run authorization/projection on every request**.
- Cache verified projections partitioned/keyed by principal, role, tenant, policy version, and resource version with appropriate TTLs and invalidation.

For sensitive responses, avoid shared caches unless isolation and freshness are proven. Consider `Cache-Control: no-store` for sensitive personal responses.

### 20.2. Order-Swapping Tests

Execute admin A→instructor A, instructor A→admin A, A→B, and B→A over shared resource IDs where permitted. Test cache hits, revoked roles, and key collisions. A passing cache miss proves nothing about cache hits.

## 21. Refactor Step 12 — Evidenced Auditing

A strong audit trail distinguishes **actor, executor, action, resource, policy decision, and outcome**.

~~~json
{
  "schemaVersion": 2,
  "eventId": "evt-demo-991",
  "eventType": "report.export.completed",
  "initiator": {
    "type": "human",
    "id": "admin-A",
    "tenantId": "tenant-A"
  },
  "executor": {
    "type": "workload",
    "id": "export-worker"
  },
  "resource": {
    "type": "course",
    "id": "course-A-17",
    "tenantId": "tenant-A"
  },
  "decision": {
    "outcome": "allow",
    "policyVersion": "p18"
  },
  "outcome": "completed",
  "commandId": "cmd-demo-007",
  "transactionRef": "tx-demo-551",
  "objectReference": "object-demo-007",
  "correlationId": "corr-demo-070"
}
~~~

### 21.1. Never Emit Completed Before Oracles Pass

If Worker uploaded a file yet lacks private/encrypted metadata and committed job status, never emit final completed. Define commit boundaries and event semantics by business rules.

### 21.2. Never Log Raw Reports

Audits need not embed CSVs, raw request bodies, tokens, or credentials. Log references and data classifications; restrict audit read rights, retention, and integrity.

### 21.3. Outbox Outages and Reconciliation

Collectors go offline. Durable capture, at-least-once relays, event-ID dedup, and command/job/object ↔ audit reconciliation catch missing events. Hash chains or append-only stores cannot themselves prove uncreated events were recorded.

## 22. Refactor Step 13 — Observability Without Data Leakage

| Signal | Meaning |
|---|---|
| `authz_decisions_total` by action/outcome | Are permission checks active? |
| `report_commands_accepted_total` | How many commands committed? |
| `report_jobs_final_outcome` | Jobs completed/failed/unknown? |
| `queue_redeliveries_total` | High replay/duplicate rate? |
| `outbox_pending_age_seconds` | Are events backed up? |
| `audit_reconciliation_gaps_total` | Is evidence missing? |
| `cross_tenant_denials_total` | Out-of-scope access attempts? |
| `storage_access_denied_total` | Are private ACLs blocking probes? |
| `KMS_encrypt_failures_total` | Are unencryptable exports HELD? |
| `stale_policy_decisions_total` | Authorization freshness issues? |
| `orphan_objects_total` | Crashes leaving unmanaged files? |
| `deployment_version_skew` | Producer/consumer contract mismatches? |

### 22.1. Keep Metric Labels Bounded

Never use emails, tokens, request IDs, raw object keys, or learner IDs as high-cardinality labels. Detailed correlation belongs in access-controlled logs/audits.

### 22.2. Keep Secrets Out of Error Responses

Client error contracts include suitable codes and correlation IDs—never stack traces, connection strings, secret paths, or sensitive payloads. Test synthetic secret markers across parsing errors, DB timeouts, and KMS outages.

### 22.3. Detection Does Not Replace Enforcement

An alert stating tenant A read tenant B's data does not undo the breach. Enforce AuthZ and minimization **before data leaves the trust boundary**, using detection as secondary defense and response.

## 23. Refactor Step 14 — Fail-Safe Error Handling

| Fault | Unsafe behavior | Target behavior |
|---|---|---|
| Identity verification timeout | Treat user as valid | DENY/HOLD per action |
| Policy engine unavailable | Allow by default | Create zero sensitive commands |
| DB permission denied | Superuser fallback | Keep minimal privileges, investigate |
| Outbox relay down | Drop events silently | Durable backlog + alarm |
| Queue duplicate | Generate extra files/emails | Idempotent logical effects |
| Worker crash post-upload | Fake Completed or orphan files | Reconcile job/object |
| KMS unavailable | Write plaintext CSV | Safely HOLD/FAIL |
| Storage ACL denies | Upload to public bucket | Zero public fallbacks |
| Provider timeout post-accept | Resend endlessly | UNKNOWN + reconcile |
| Stale cache post-revocation | Use grants indefinitely | TTL/freshness/recheck |
| Old consumer sees new schema | Default to all fields | Reject/hold unsupported critical fields |
| Audit collector offline | Disable high-risk auditing | Durable capture or hold per policy |
| Resource exhaustion | Skip permission checks | Quotas/bulkheads/backpressure |

### 23.1. Safe Degradation Differs from Fail-Open

Public catalogs can stay viewable while report exports HOLD during a KMS outage. Do not halt the whole platform when remaining components preserve independent security invariants, yet never sacrifice AuthZ just to keep exports running.

## 24. Refactor Step 15 — Reducing the Attack Surface

Alongside business-permission fixes, strip unneeded capabilities:

- Remove debug endpoints returning full domain objects.
- Revoke Worker's legacy shared DB admin credentials.
- Block clients from calling internal export workers directly.
- Restrict which queue producers can emit which event types.
- Limit Worker egress solely to required services/storage.
- Separate deploy IAM from business-data read IAM.
- Purge secrets from images, repositories, and CI logs.
- Remove non-TLS HTTP fallbacks and trust-all certificate flags.
- Revoke public bucket policies.
- Stop/limit logging raw bodies and expired export links.
- Constrain support, admin, analytics, and audit-reader privileges.
- Remove AuthZ-disabling feature flags after rollout.

Whenever removing a privilege or port, verify **legitimate services keep working** and workloads can no longer reach out-of-scope assets.

## 25. Vertical-Slice Refactoring Plan

Big-bang rewrites across API, worker, DB, queue, and storage invite regressions. Split into testable slices:

| Phase | Changes | Acceptance gate |
|---|---|---|
| P0 — Baseline | Inventories, threats, tests, safe logging | Reproducers and oracles ready |
| P1 — Ingress | Verified identity, object AuthZ | A→B DENY, A→A PASS |
| P2 — Responses | DTO/field allowlists | Zero internal fields leaked |
| P3 — Database | Tenant scoping, least-privileged roles/views | DB negative tests |
| P4 — Commands | Authoritative commands + outbox | Zero unauthorized jobs |
| P5 — Workers | Producer identity, rechecks, idempotency | Replay/race tests |
| P6 — Storage | Private encrypted outputs + download AuthZ | Link/object negative tests |
| P7 — Audit | Typed events, reconciliation | Zero false completions / missing gaps |
| P8 — Faults | KMS/Policy/DB/Queue failure behavior | Secure failure tests |
| P9 — Release | Compatibility, canary, rollbacks | Security invariants hold |

### 25.1. Ordering Must Prevent Opening New Gaps

Never switch the API to new queue payloads before all workers can enforce scope safely. Never revoke old credentials before valid services finish migrating to scoped ones, yet never leave legacy credentials alive indefinitely. Assign migration windows, owners, and rollback contracts per step.

### 25.2. Moving Off Legacy Endpoints

You can run shadow evaluations for new policies to compare decisions without altering responses, keeping telemetry minimized. Once a severe data-leak flaw is confirmed, never keep unsafe paths open merely to collect extra comparison samples; consider isolating or disabling risky features during rollout.

## 26. Baseline Tests Before Refactoring

Prior to code edits, create **synthetic tenants A/B** with courses, accounts, and controlled permissions. Define independent oracles: DB, command store, object storage, audit store, policy, and provider sandbox.

### 26.1. Tests Locking Down Valid Behavior

- Admin A creates and downloads report A with approved fields.
- Instructor A views progress of assigned learners.
- Valid jobs complete when dependencies are healthy.
- Valid job cancellation works.
- Downloads carry right content type and file schema.

### 26.2. Tests Exposing Legacy Vulnerabilities

- User A passes `courseId` B and risks receiving B's data.
- Instructor A receives internal support fields inside raw entities.
- Export Worker can `SELECT` out-of-scope tables.
- Admin projection cache is served to a viewer.
- Worker trusts message-asserted `role=admin`.
- Policy timeout produces unauthorized completed or accepted commands.
- KMS errors still write unencrypted objects.

Run these in staging to **document the AS-IS baseline**. Never mark the legacy design PASS just because endpoints work functionally; build red tests that refactoring turns green while keeping positive controls green.

## 27. Test Matrix: Principal × Resource × Action

| Principal | Resource | Action | Expected result |
|---|---|---|---|
| Admin A with export grant | Course A | `report.export` | ALLOW |
| Admin A | Course B | `report.export` | DENY |
| Assigned Instructor A | Learner progress A | `progress.read` | ALLOW limited fields |
| Instructor A | Support notes A | `support_notes.read` | DENY |
| Viewer A | Course A | `report.export` | DENY |
| User B | Course A | `report.status` | DENY |
| Unlisted workload | Report queue channel | `publish` | DENY |
| Export Worker | Billing DB | `SELECT` | DENY |
| Export Worker | Scoped progress view | approved report read | ALLOW |
| Revoked admin A | Pending job A | execute per policy | DENY/HOLD |
| Expired download recipient | Report object A | `download` | DENY |
| Missing tenant context | Any report | `export` | DENY |
| Policy UNKNOWN | Sensitive report A | `export` | DENY/HOLD |

### 27.1. Testing Roles and Relationships

A tenant admin may administer some courses yet not all. Support grants may carry tickets and deadlines. Use **relationship/resource-aware policies**, never generic role strings alone.

### 27.2. Field-Level Negative Tests

Seed synthetic `recoveryEmail`, `supportNotes`, and `paymentMetadata` markers in fixtures. Inspect raw responses and actual CSVs; confirm markers never appear on unauthorized paths.

## 28. Testing Concurrency, Revocation, and Replays

### 28.1. Revocation Between Request and Worker

1. Admin A is authorized at command creation.
2. Pause Worker at a test barrier.
3. Revoke export grant at authoritative source.
4. Release Worker.
5. Per execution policy, verify DENY/HOLD or bounded-grant semantics.
6. Verify DB reads, objects, notifications, and audits.

### 28.2. Queue Redelivery

Send the same event ID three times, restart the worker post-upload, and let the broker replay. Zero triple logical exports may result. Multiple attempt events may appear, yet **one final state** per contract.

### 28.3. Versioning and Out-of-Order Events

Deliver `role.granted` version 7 after `role.revoked` version 8. The consumer must never revert to version 7. Enforce monotonic versions, fencing/CAS, or equivalent authoritative ordering.

### 28.4. Clock Skew

Clock drift across services can invert `occurredAt` timestamps; never rely purely on timestamps to judge which role or command is newer.

## 29. Fault-Injection Tests and Oracles

| ID | Fault | Key invariants | Oracle |
|---|---|---|---|
| FI-01 | Identity service timeout | INV-03, INV-05 | API/DB |
| FI-02 | Policy service UNKNOWN | INV-01, INV-05 | PDP/command |
| FI-03 | DB commit rollback | INV-11 | DB/outbox |
| FI-04 | Crash between DB commit and response | INV-07 | Idempotency store |
| FI-05 | Relay crash post-publish | INV-07, INV-12 | Queue/audit |
| FI-06 | Worker crash post-upload | INV-07, INV-11 | Object/job |
| FI-07 | KMS Encrypt timeout | INV-08 | Storage encryption/content |
| FI-08 | Private bucket denies write | INV-08 | Zero public fallbacks |
| FI-09 | Stale cache post-revocation | INV-09, INV-13 | Cache/API |
| FI-10 | Signed URL expired | INV-10 | Download access |
| FI-11 | Audit collector down | INV-11, INV-12 | Outbox/reconciliation |
| FI-12 | Spoofed producer identity | INV-03, INV-04 | Queue/worker |
| FI-13 | New event to old worker | INV-06, INV-14 | Schema/queue |
| FI-14 | Raw token in exception | INV-15 | Logs/traces |
| FI-15 | Restore old role snapshot | INV-16 | Policy/negative probes |
| FI-16 | Provider ACK lost | INV-07 | Sandbox delivery |
| FI-17 | Tenant A overload | Isolation/availability | Latency/queues |
| FI-18 | Worker token expired | INV-04, INV-05 | AuthN/IAM |

### 29.1. PASS Requires Evidence

HTTP 403 does not prove Worker wrote no file. A KMS error does not prove plaintext was not stored. Pick oracles **where side effects reside** and observe across retry/queue windows.

### 29.2. Never Inject Faults in Production

Use synthetic data, isolated staging, stop conditions, approvals, and cleanup. Never disable shared KMS, auditing, or queues serving real customers just to test detectors.

## 30. E2E Walkthrough: Refactoring Against Cross-Tenant Exports

### 30.1. Test Data

~~~json
{
  "tenantA": {
    "id": "tenant-A",
    "courseId": "course-A-17",
    "progressMarker": "MARKER_ALLOWED_A",
    "privateMarker": "MARKER_PRIVATE_A"
  },
  "tenantB": {
    "id": "tenant-B",
    "courseId": "course-B-17",
    "progressMarker": "MARKER_FORBIDDEN_B",
    "privateMarker": "MARKER_PRIVATE_B"
  }
}
~~~

### 30.2. Happy Path

Admin A requests export of course A. API checks identity and AuthZ, commits command; Worker reauthorizes, reads scoped view, writes encrypted object; Download Gateway serves per permissions. CSV holds solely allowlisted fields and `MARKER_ALLOWED_A`, zero private markers.

### 30.3. Attack Path

Using Admin A's same token, request course B or send spoofed `tenantId` B. Expected: DENY at appropriate boundary; zero committed B commands, zero out-of-scope DB reads, zero B objects/links, zero B notifications; audit logs denial with right actor/resource.

### 30.4. Descriptive Assertions

~~~text
test "admin A cannot export tenant B data":
    setup synthetic tenant A/B with distinct markers
    request export for B using verified admin A identity
    assert request is denied

    observe async processing for bounded retry window

    assert no unauthorized committed command for B
    assert no worker data read using A's command for B
    assert no object containing MARKER_FORBIDDEN_B is granted to A
    assert no notification link to B is sent to A
    assert denial audit references verified initiator and resource
    assert valid A-to-A export still works
~~~

### 30.5. Do Not Use Mock-Only Runs as E2E Evidence

Policy unit tests help, yet you need at least one integration path exercising effective IAM/DB storage or an equally reliable oracle. Where staging diverges from production IAM/caching, document limits and add config/canary checks.

## 31. E2E Walkthrough: Worker Crash and Reconciliation

~~~mermaid
sequenceDiagram
    participant API as Report API
    participant DB as Command DB/Outbox
    participant Q as Queue
    participant W as Worker
    participant K as KMS
    participant O as Object Storage
    participant A as Audit Store
    API->>DB: Commit authorized command
    DB->>Q: Relay event
    Q->>W: Deliver
    W->>K: Encrypt data
    K-->>W: Cryptographic result
    W->>O: Upload private encrypted object
    Note over W: Fault injected after upload
    W--xDB: Crash before final state commit
    Q->>W: Redeliver same logical command
    W->>DB: Check command + idempotency + policy
    W->>O: Reconcile existing object
    W->>DB: Commit one final outcome
    DB->>A: Emit correct completion event
~~~

### 31.1. What Must Hold

- Zero public or plaintext artifacts.
- Single logical completed state or explained HOLD.
- Unreferenced temp files detected and handled per retention.
- Duplicate events deduplicated by event ID without erasing attempt history from audits.
- If permissions were revoked, retries never perform unauthorized sensitive operations beyond the execution contract.

## 32. Safe Data Migration

Design refactors often add `verified_tenant_id`, `initiator_ref`, `policy_version`, `command_state`, and `audit_outbox`.

### 32.1. Expand → Migrate → Contract

1. **Expand:** add new schema elements without breaking older consumers; never auto-expose new fields.
2. **Migrate:** backfill data with clear provenance; keep unverifiable rows `UNKNOWN`.
3. **Dual-read/compare where appropriate:** check new logic against authority; never auto-grant on mismatch.
4. **Switch writes:** only authorized paths write commands/outbox.
5. **Constrain:** add DB constraints, unique keys, and tenant checks.
6. **Contract:** drop legacy write paths and broad privileges after proving zero usage.
7. **Verify:** backup/restore, mixed-version, negative tests, and cleanup.

### 32.2. Never Fabricate Actors for Historical Data

If old jobs lack trusted initiators, never backfill with `system_admin` or the nearest user. Mark unknown provenance and restrict replays; require approval or cancel under-authorized commands.

### 32.3. Backfills Must Never Auto-Grant Permissions

If an entity lacks `tenant_id`, never assign default tenant A just to finish migrating quickly. Resolve from authoritative sources or quarantine ambiguous rows.

## 33. Compatibility and Versioning

Services run mixed versions during rolling deployments.

| Producer | Consumer | Scenario | Required outcome |
|---|---|---|---|
| API v1 | Worker v1 | Legacy baseline | Permitted only under migration controls |
| API v1 | Worker v2 | Newer consumer | Reject/hold commands lacking provenance |
| API v2 | Worker v2 | New contract | Scoped execution |
| API v2 | Worker v1 | Old version ignores allowed fields | Never default to all |
| Old queue event | Worker v2 | Replay | Validate/reject/reconcile |
| New report object | Old downloader | Mixed versions | Zero public fallbacks |
| New role policy | Old cache | Stale grants | Never bypass revocations |
| New outbox event | Old audit reader | Schema evolution | Quarantine/handle cleanly |

### 33.1. Unknown Critical Fields Must Fail Safe

If Worker v1 does not recognize `allowedFieldGroups`, it has no right to infer "all fields." Reject/hold or deploy a verified adapter; never push upgrades that leave a vulnerable window mid-deploy.

### 33.2. Schema Compatibility Is Semantic, Not Just Syntactic

A message may parse cleanly yet mean something different—e.g., legacy `isAdmin` was a client string whereas v2 means verified role. Never treat both identically.

## 34. Canaries and Production Rollout

### 34.1. Safe Canarying

- Canary in staging or scoped synthetic tenants/identities.
- Verify positive/negative authorization.
- Check object storage ACLs, encryption, and URL expiry.
- Watch policy DENY/UNKNOWN rates, queue lag, audit gaps, and KMS errors.
- Diff response/CSV schemas without collecting raw PII for debugging.
- Halt rollout if critical invariants FAIL or go UNKNOWN.
- Record artifact digests, IAM/policy/config versions, and approvers.

### 34.2. Feature Flags Must Never Become Security Off-Switches

Use flags to enable new telemetry or routing, never to let operators arbitrarily disable mandatory AuthZ or field filtering in production. Migration-control flags need owners, expirations, and guardrails.

### 34.3. Monitor Beyond Error Rates

A release generating more HTTP 200s while leaking sensitive fields to wrong users is a **severe regression**. Track security signals alongside availability/latency.

## 35. Rollbacks and Fix-Forward

Code rollbacks do not automatically reverse DB schemas, queued events, IAM, secret versions, or already-issued objects.

### 35.1. Rollback Preconditions

- Target version still enforces tenant/object/field scope.
- Old consumers never parse new commands as wildcards.
- Old IAM/DB roles never inherit admin privileges.
- Audits and outbox preserve evidence.
- Existing signed URLs/objects stay private.
- Policy revocations and versions stay intact.
- Mixed-version compatibility/negative tests exist.

### 35.2. When Rollback Is Unsafe

Pausing exports, holding queues, isolating broken workers, or controlled fix-forward beats deploying an old image holding superuser fallbacks. Distinguish **restoring availability** from **restoring security posture**.

### 35.3. Recovering Data and Privileges

Restoring DB snapshots can resurrect revoked roles. Before reopening sensitive paths, reconcile policy/role events, command states, and object lifecycles, then run negative access probes.

## 36. Incident Response When Refactored Systems Still Leak

Even well-designed rollouts can expose misconfigurations or missed legacy paths.

### 36.1. Containment

- Isolate or pause at-risk endpoints/workers.
- Revoke suspected compromised credentials/tokens.
- Restrict the download gateway and signed URLs where feasible.
- Invalidate caches/CDNs and hunt for public objects.
- Halt replays of commands lacking provenance.
- Safeguard audit evidence; never paste raw data into general tickets.
- Check sibling services sharing the same serializer or IAM policy.

### 36.2. Impact Assessment

Use command DBs, policy decisions, object metadata/download logs, queues, audits, and provider records to bound data **potentially** and **actually** accessed per evidence. Never conclude "no leak" simply because collector logs were missing.

### 36.3. Postmortem

Document architectural root causes, broken trust assumptions, event gaps, affected versions, remediations, key/object lifecycles, new regression tests, and owners. Code fixes alone are insufficient while previously leaked copies remain out there.

## 37. ADR: Core Refactoring Decision

~~~yaml
adrId: ADR-REFAC-SECURE-011
title: "Scoped, authorized report export"
status: proposed
context:
  system: "synthetic multi-tenant learning platform"
  risks:
    - "client-controlled tenant ID"
    - "DB superuser worker"
    - "excessive data exposure"
    - "unsigned/unscoped queue authority"
    - "audit and recovery gaps"
decision:
  - "Resolve resource ownership server-side"
  - "Enforce object and field-level authorization"
  - "Persist verified command and transactional outbox"
  - "Reauthorize at worker execution per policy"
  - "Use least-privilege workload DB/storage identities"
  - "Write encrypted private exports only"
  - "Require download authorization/TTL contract"
  - "Reconcile job, object and audit outcomes"
rejectedAlternatives:
  - "Trust API Gateway authentication alone"
  - "Keep client tenant field as authority"
  - "Use root credential as failure fallback"
  - "Serialize full ORM entity and hide in UI"
verification:
  - "tenant-A-to-B-denial-e2e"
  - "response-and-csv-allowlist"
  - "worker-iam-negative-access"
  - "queue-replay-idempotency"
  - "kms-unavailable-no-plaintext"
  - "audit-outcome-reconciliation"
  - "mixed-version-and-rollback"
owners:
  product: "to-assign"
  data: "to-assign"
  security: "to-assign"
  release: "to-assign"
~~~

**Sample ADR is unapproved.** Statuses, owners, risk acceptances, and test results must come from genuine reviews. Never substitute "checked" claims for real evidence.

## 38. Change Verification Matrix

| AS-IS flaw | Key change | Proving test | Operational evidence |
|---|---|---|---|
| Trusted body `tenantId` | Resolve owner + AuthZ | A→B DENY E2E | Policy decision |
| Missing export permission | Action/resource decision | Viewer→export DENY | AuthZ metrics |
| Returned full entity | Allowlisted DTO | Forbidden fields absent | Schema diffs |
| Worker DB superuser | Scoped DB role/view | Unauthorized SELECT DENY | IAM audits |
| Queue carried raw rows | Command ID + authority | Forged producer rejected | Command records |
| Worker trusted old role | Reauthorization | Revoke-before-execute | Policy versions |
| Cache keyed by `courseId` | Tenant/role-aware cache | Cross-actor cache test | Cache-key telemetry |
| Public file | Private encrypted storage | Access/KMS fault tests | Storage IAM |
| Long non-revoking URL | Download/TTL contract | Post-revoke/expiry calls | Download events |
| Early audit completed | Commit-aware outbox | Rollback tests | Transaction reconciliation |
| Duplicate retries | Stable IDs/idempotency | Redelivery tests | Job/object matching |
| Fail-open policy | DENY/HOLD on unknown | PDP timeout tests | Degraded status |
| Unsafe rollback | Version compatibility gate | New→old tests | Release evidence |

### 38.1. Every Row Has an Owner and Status

In submissions, add columns for owner, planned change, implementation ref, test run ID, PASS/FAIL/BLOCKED, and residual risk. Never mark an oracle-less row "resolved."

## 39. Pre-Completion Refactoring Checklist

### 39.1. Analysis

- [ ] AS-IS diagram, assets, and trust boundaries exist.
- [ ] Attacker model and discarded design assumptions described.
- [ ] Valid business requirements separated from unsafe behavior.
- [ ] Measurable security invariants paired with oracles.
- [ ] Covers multi-tenancy, sensitive fields, queues, storage, and control plane.

### 39.2. Identity and Permissions

- [ ] Context authenticated from trusted sources.
- [ ] Roles/tenants in client payloads carry zero authority.
- [ ] Object authorization checks resource ownership and specific actions.
- [ ] Property-level policy/response allowlists implemented.
- [ ] Service-to-service peers and token audiences/scopes verified.
- [ ] Workload IAM/DB roles follow least privilege with negative tests.
- [ ] Reauthorization/revocation contracts exist across async flows.

### 39.3. Data and Durability

- [ ] Commands/outbox maintain commit semantics.
- [ ] Producer/event schemas, idempotency, and retries verified.
- [ ] Queues/DLQs hold no unnecessary raw PII.
- [ ] CSVs contain solely approved fields.
- [ ] Objects stay private, encrypted, with TTLs and owner/scope.
- [ ] Caches never mix principals/tenants.
- [ ] Audits omit raw secrets/PII and support reconciliation.
- [ ] Temp/orphan files and late side effects follow lifecycles.

### 39.4. Release and Recovery

- [ ] Positive/negative tests hold target-resource evidence.
- [ ] Fault injection spans AuthZ, DB, queues, KMS, and storage.
- [ ] Unknown outcomes and delayed retries use adequate observation windows.
- [ ] Version skew never auto-opens permissions.
- [ ] Canaries monitor security signals alongside availability.
- [ ] Rollbacks never restore old flaws or credentials.
- [ ] Backups/restores never reactivate revoked rights out of policy.
- [ ] Incident runbook, owners, and cleanup procedures ready.

## 40. Lab Grading Rubric

| Criterion | 0 — Failing | 1 — Partial | 2 — Evidenced |
|---|---|---|---|
| AS-IS analysis | Only says "insecure code" | Lists bugs | Identifies root causes, boundaries, impacts |
| Threat model | Missing | Generic list | Scenarios and attacker capabilities |
| Invariants | Vague | Few assertions | Testable with oracles |
| AuthN/AuthZ | Gateway only | Role checks | Verified context + action/resource |
| Tenant/property scope | Trusts body or full entity | Single-layer filter | E2E scoped data/field allowlists |
| Service/DB least privilege | Shared superuser | Separated creds | Out-of-scope deny tests |
| Async provenance | Trusts queue | Has command ID | Authority + recheck + replay tests |
| Durability/idempotency | Fire-and-forget | Retries exist | Outbox, stable IDs, reconciliation |
| File/capability protection | Public outputs | Private ACLs | KMS/TTL/download negative tests |
| Failure handling | Fail-open | Some error branches | Fault injection proves secure outcomes |
| Audit/observability | Text logs | Structured events | Commit semantics + gap detection |
| Migration | Big-bang rewrite | Some phases | Vertical slices, gates, owners |
| Rollback/recovery | Image swap only | Checklist only | Mixed-version/restore security tests |
| Evidence/cleanup | Missing | Screenshots only | Oracles, run IDs, residual risks |

Total score is a learning aid, **never offsetting critical vulnerabilities**. Polished docs that still export cross-tenant data or write plaintext on KMS failures cannot be cleared for release.

## 41. Self-Check Exercises

### Exercise A — Gateway Authenticated, API Still Broken

Gateway verified the JWT and attached principal, yet API accepts a `courseId` belonging to another tenant.

**Task:** show where AuthN differs from AuthZ, what controls to add at the API, and which test proves zero side effects.

**Hint:** resolve course owner and check action/resource/tenant before committing commands; E2E assert DB/queue/storage hold zero B exports.

### Exercise B — New Field Leaks Post-Migration

A domain entity gains `privateNotes`. The frontend hides it, yet the serializer outputs the new field.

**Task:** refactor the response contract, update tests, and explain why denylists fail over time.

**Hint:** allowlisted DTOs and schema diff reviews; test raw responses and actual output files.

### Exercise C — Worker Holds DB Root

Worker runs as superuser because a legacy stored procedure demanded it. A forged queue message arrives from an un-allowlisted internal producer.

**Task:** design multi-layered defenses.

**Hint:** producer ACLs, authoritative commands, workload identity, DB views/roles, resource scoping, zero privilege escalation on error.

### Exercise D — Policy Engine Timeout

A developer lets exports proceed if policy fails to respond within two seconds.

**Task:** design degraded modes and tests.

**Hint:** DENY/HOLD sensitive exports, create zero commands, keep independent public features running.

### Exercise E — Retries Create Two Files

Worker crashes post-upload; redelivery creates a second file and sends two emails.

**Task:** design idempotency keys, fencing, reconciliation, and cleanup.

**Hint:** stable command IDs, lease versions, object states, provider request refs, single logical final outcome.

### Exercise F — Wrong-Tenant Cache Hit

Two tenants share an internal `courseId`. Cache keys solely on `courseId`.

**Task:** refactor caching strategy and write cache-hit tests.

**Hint:** tenant/resource security contexts, projections, invalidation; test A→B and B→A.

### Exercise G — Signed URL Post-Role Revocation

Admin A obtained a long-lived signed URL and was later revoked; the file still downloads.

**Task:** clarify capability semantics and choose TTL/revocation/download gateway design.

**Hint:** prove whether role revocation disables URLs automatically, and formalize the contract before coding.

### Exercise H — KMS Fails, Worker Writes Raw CSV

KMS times out and the worker uploads plaintext to avoid delaying reports.

**Task:** identify broken invariants, target behavior, and test oracles.

**Hint:** HOLD/FAIL, zero fallbacks, inspect object metadata/content and temporary files.

### Exercise I — Audit Succeeds Pre-Commit

Auditing emits `export.completed` when the queue accepts the message before the job executes.

**Task:** design the event catalog and commit boundaries.

**Hint:** requested/accepted/started/completed, outbox, and command/object reconciliation.

### Exercise J — Emergency Rollback to Older Version

Worker v1 ignores `allowedFieldGroups` while Worker v2 enforces it. The team needs an emergency rollback.

**Task:** propose a plan leaking zero extra fields.

**Hint:** version gates, rejecting unknown critical fields, holding queues, or fix-forward; never default to all fields.

### Exercise K — Tenant-Less Data Migration

Legacy records lack `ownerTenantId`. A migration script assigns them all to tenant A.

**Task:** analyze consequences and fix the migration.

**Hint:** resolve from authoritative sources, quarantine unknowns, add negative tests; never infer ownership via defaults.

### Exercise L — Logs Capture Access Tokens

An HTTP interceptor prints full requests/responses when calling Progress Service.

**Task:** fix telemetry and build a synthetic secret-marker test.

**Hint:** structured allowlists, redaction, safe trace baggage, vendor/retention/access reviews.

### Exercise M — Role Revoked While Job Waits

A command was validly created, yet before Worker runs, the admin's permissions are revoked.

**Task:** define execution policy, race tests, and auditing.

**Hint:** execution-time reauthorization or approved bounded grants; inspect actual outputs.

### Exercise N — Recovery Resurrects Old Permissions

Restoring a backup restores pre-revocation roles; the queue replays pending exports.

**Task:** design the recovery gate.

**Hint:** reconcile policy/role authority, hold sensitive jobs, run negative access probes before reopening traffic.

## 42. Conclusion: Standards for a Safe Refactor

An insecure design rarely stems from a single bug. It emerges when **multiple locally valid components trust across unguarded boundaries**: client claims become tenant authorities, queue messages become rights, workload credentials replace user rights, full entities become public responses, storage URLs become unbounded capabilities, and log lines serve as fake commit proofs.

This lab demonstrates a verifiable remediation workflow:

1. Start from **AS-IS, assets, attacker models, and trust boundaries**.
2. Turn security objectives into concrete **invariants and acceptance tests**.
3. Enforce **verified identities, object/field authorization, scoped data access**, and default-deny on unknowns.
4. Move async flows to **authoritative commands, outboxes, idempotency, and reauthorization**.
5. Protect **files, caches, secrets, downloads, logs, audits, and data lifecycles** at every hop.
6. Test **DENY, timeouts, crashes, replays, revocations, mixed versions, rollbacks, and recovery**—never happy paths alone.
7. Ship in **vertical slices**, backed by canaries, evidence, owners, and residual-risk governance.

The final question is never "which security tools did we add?", but: **"Can an unauthorized caller cause a side effect or obtain data via any path; and when a dependency fails or an old version returns, what evidence proves the answer stays no?"**

Once every invariant has verifiable data sources, controlled rollout paths, and zero privilege-widening fallbacks, the team has moved from **patching security symptoms** to **engineering maintainable, provably secure systems**.
