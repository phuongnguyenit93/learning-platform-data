# Audit Review Conducted: Verifying Authorization Traceability Before Production

A team is preparing to release an API for granting and revoking document access permissions. The system already has HTTP logs, a dashboard counting 403 errors, and green functional test results. Yet when asked “who revoked this user's role, did the change actually commit, and is the evidence still intact?”, the team cannot provide a trustworthy answer. A screen displaying logs does not equate to having conducted an **audit review**.

In the production checklist, **“Audit review conducted”** means an authoritative person has **verified evidence** for critical authorization decisions and privilege changes, reconciled real outcomes against audit events, evaluated gaps, confirmed alerts, and reached a traceable go/no-go conclusion.

This lesson belongs to the **Production Checklist** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It builds upon the **subject–action–resource–context** model, RBAC/ABAC, object-level and tenant permissions, server-side PEP/PDP enforcement, policy management, auditing, and BOLA/IDOR testing.

**First point to remember:** an audit review is an **evidence-based control gate**, not an extra permission grant. A review never replaces tenant, ownership, membership, policy checks, or safety constraints in the repository.

## 1. Distinguishing Logging, Audit Trails, and Audit Reviews

| Concept | Question | Outcome |
|---|---|---|
| Technical logging | How long did the request take, what failed, which span was slow? | Logs/traces/metrics |
| Authorization audit trail | Who requested, what was decided, which action actually happened? | Structured events with correlation and timestamps |
| Audit review | Is the evidence complete, accurate, secure, reconcilable, and inspected? | Review record, findings, sign-off |
| Security testing | If user, role, object, tenant, or context changes, is unauthorized access possible? | ALLOW/DENY tests and state verification |
| Risk governance | What residual risk remains and who is authorized to handle it? | Remediation or risk decision within authority |

Having `authorization.decision=ALLOW` logged does not prove the database updated; having a `permission.grant.committed` audit event does not prove the grantor had authority; an API test returning 403 does not prove the database was unmodified. An audit review must **connect three sources**: the request and decision, the execution outcome, and the recorded evidence.

Specific objectives of the review:

- **Completeness:** mandatory events are present for all execution paths in scope.
- **Accuracy:** actor, target, tenant, action, resource, decision, and outcome match the true source.
- **Integrity:** events cannot be arbitrarily modified/deleted, with proper provenance, retention, and access controls.
- **Timeliness:** events reach the audit store within committed bounds; backlogs and dropped events are detected.
- **Reviewability:** an independent reviewer can sample, reconcile, explain findings, and preserve evidence.
- **Response:** when anomalous behavior or pipeline failures occur, an accountable owner and runbook exist.

Auditing does not mean recording entire request payloads. Logging excessive tokens, cookies, document contents, or personal data can create new vulnerabilities.

## 2. Defining What Counts as PASS in the Production Checklist

An “Audit review conducted” item should only be marked **PASS** when you can prove:

1. Which services, APIs, workers, tenants, actions, resource types, and policy versions were reviewed.
2. **Mandatory** events and telemetry/best-effort events are clearly classified.
3. Authenticated actor, target, action, and verified tenant are not blindly taken from body/URL.
4. ALLOW, DENY, evaluation errors, and business commits are not collapsed into a single state.
5. All mandatory role/ACL/delegation/ownership changes have a reliable audit path.
6. DENYs and PDP/PIP errors cause no unauthorized business effects, including jobs and caches.
7. Audit sinks/outboxes are queryable; latency, retries, duplicates, and lost events are controlled.
8. Audit view, export, modification, deletion, and retention rights are restricted; zero raw secrets appear.
9. A suitable reviewer performed sampling and reconciliation, recording findings or confirming none within sample scope.
10. The record ties to the commit/artifact/policy and environment **actually slated for release**.

There is no single default log retention period, event delivery latency, or sampling rate suited to every system. Base them on risk classification, legal/contractual obligations, internal policies, and sensitivity levels. **Never assume low-risk GET events must be kept forever, nor arbitrarily sample mandatory privilege-grant events.**

## 3. Defining Audit Scope by Subject–Action–Resource–Context

Example system with two tenants:

| Principal | Role | Tenant | Resource |
|---|---|---|---|
| Alice | active editor | A | Owner of `doc-A1` |
| Bob | active editor | A | Owner of `doc-A2` |
| Carol | active admin | A | Holds role-management permission within scope A |
| David | active editor | B | Owner of `doc-B1` |
| Export worker | service identity | Scoped per job | Processes report exports after permission checks |

Illustrative policy: editors may only edit drafts they own, provided membership remains active in the tenant. Role-assignment permissions differ from document-editing permissions and require a separate policy.

| Dimension | Value to Verify | Common Mistake |
|---|---|---|
| Subject | User ID from authentication or verified workload identity | Trusting client-sent `X-User-Id` |
| Action | `document.update`, `permission.grant`, `report.export` | Grouping all actions under `write` scope |
| Resource | Real object, owner, tenant, state | Trusting owner/tenant from request body |
| Context | Membership, roles, ACLs, policyVersion, step-up, time | Using cached revoked roles |
| Decision | ALLOW, DENY, or evaluation error | Recording timeout as a genuine DENY |
| Enforcement outcome | Blocked, committed, rolled back, queued, failed | Recording committed prior to transaction |

**The tenant in the URL is the requested tenant, not yet the verified tenant.** If Alice requests `/tenants/A/documents/{id-of-B}`, do not log that the document belongs to tenant A. For objects absent from the verified scope, events use a neutral reason without confirming whether another tenant's resource exists.

## 4. Events Reviewers Need to Inspect

| Group | Examples | Review Purpose |
|---|---|---|
| Roles and memberships | Granted/revoked, promoted/demoted, suspended | Who did it, for whom, which tenant, before/after |
| Object/ACL permissions | Document share/revoke, owner transfer | Object and scope boundaries, revocation effectiveness |
| Policy lifecycle | Bundle published/activated/rolled back, rule changed | Policy version, approvals, artifacts |
| Privileged actions | Admin exports, tenant deletion, emergency grants | Step-up, approvals, authorized actions |
| Delegation | Delegate granted/used/revoked/expired | Grantor, grantee, action, expiry, replay |
| Access DENYs | BOLA/IDOR, tenant mismatch, missing role | Detect abuse or design flaws |
| Evaluation ERRORs | PDP/PIP unavailable, missing attributes, invalid policy | Fail closed and availability |
| Sensitive access | Sensitive data downloads, batch exports | Access trail matching data policy |
| Workers/jobs | Job enqueued/executed/failed | Link initiating actor and service principal |
| Audit control changes | Writer roles, retention, sink, reviewer access changed | Prevent weakening or deleting evidence |

**Coverage must tie to every execution path:** HTTP, GraphQL/gRPC, internal services, workers, scheduled jobs, batches, search/exports, admin consoles, and migrations. Auditing routes through the Gateway does not mean internal paths bypassing the Gateway are audited.

### Decision, Command, and Outcome Are Three Distinct Facts

~~~text
permission.grant.requested    -> Request/intent to change
authorization.decision        -> PDP ALLOW or DENY
permission.grant.committed    -> Mutation actually committed
permission.grant.failed       -> Did not commit due to validation/DB/error
~~~

Likewise, `export.enqueued` is not `export.completed`. An ALLOW decision event is not proof of business success. Reviewers must know **at which moment** the system emits events and from which source.

## 5. Path from PEP to Audit Store and Reviewer

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant E as API / PEP
    participant P as PDP
    participant DB as Repository / DB
    participant O as Durable outbox
    participant S as Audit sink
    participant R as Reviewer

    C->>E: Request with action + object ID
    E->>P: Verified subject/action/resource/context
    P-->>E: ALLOW, DENY, or ERROR
    alt DENY / ERROR
        E-->>C: Do not execute business action
        E->>S: Audit deny/error per policy
    else ALLOW
        E->>DB: Mutation with tenant/owner/version guard
        DB->>O: Write business audit event in same transaction
        DB-->>E: Commit or rollback
        O->>S: Deliver, retry, and deduplicate
        E-->>C: Response per real outcome
    end
    S->>R: Evidence for review window
    R->>R: Reconcile, investigate, sign-off
~~~

Specific designs may vary:

- A **transactional outbox** makes mutations and pending audit records atomic within the same database. It **does not** guarantee the sink receives events immediately.
- For DENYs without a business transaction, the audit path may be separate. If DENY events are mandatory, design commensurate durability.
- When a high-risk action requires durable auditing before reporting success, enforce that guarantee in the appropriate transaction/workflow rather than accepting unconfirmed “fire-and-forget”.
- When PDP/PIP fails, the service **fails closed**; there is no “audit pipeline is down so let it through” state.
- Every event must pass writer identity and schema validation, never using client-provided JSON as proof of permission.

## 6. Event Schema: Enough to Trace, Avoiding Logging Secrets

Illustrative **DENY** event example:

~~~json
{
  "eventId": "evt-3104",
  "eventType": "authorization.decision",
  "schemaVersion": 2,
  "eventTime": "2026-11-28T12:10:40.123Z",
  "requestId": "req-188",
  "decisionId": "dec-77",
  "service": "document-service",
  "environment": "production",
  "actor": {
    "type": "user",
    "id": "user-alice"
  },
  "action": "document.update",
  "resource": {
    "type": "document",
    "id": "doc-A2"
  },
  "verifiedTenantId": "tenant-A",
  "decision": "DENY",
  "reasonCode": "RESOURCE_NOT_VISIBLE_OR_NOT_FOUND",
  "policyVersion": "documents-v9",
  "enforcementOutcome": "blocked"
}
~~~

Required fields depend on actions and data policies:

| Field | Used For | What to Watch |
|---|---|---|
| `eventId` | Identification, dedup | Unique within verifiable scope |
| `eventTime` | Occurrence time | UTC, clock skew, distinguish ingest time |
| `requestId/operationId/decisionId` | Linking layers | Client-sent IDs are not identity proof |
| `actor` | Who acted, human or service | From trusted authentication |
| `targetSubject` | Who received/lost permissions | Do not confuse actor with target |
| `action/resource` | Specific operation and object | Avoid names embedding sensitive content |
| `verifiedTenantId` | Verified tenant boundary | Do not copy blindly from URL/body |
| `decision` | ALLOW or DENY | Do not fake DENY on PDP timeout |
| `policyVersion` | Exact version making the decision | Never log generic “latest” |
| `enforcementOutcome` | Blocked, committed, rolled back, queued | Never log success before commit |
| `source/schemaVersion` | Provenance, versioned event parsing | Verify sender, schema, integrity |

**Do not log raw JWTs, refresh tokens, cookies, OTPs, API keys, entire documents, or unnecessary sensitive ABAC attributes.** For permission mutations, before/after state should be limited to roles, scopes, grant state, and facts required for investigation, without replicating entire personal profiles.

### Access Control of the Audit Store

Events may contain document or user IDs that should not be exposed to unauthorized staff. Therefore:

- Writer services only hold permissions needed to **append**, not implicitly modify/delete history.
- Reviewers have read access scoped by role, tenant, purpose, and time needed.
- Permissions to alter retention, storage policies, or disable sinks require separate privileged controls.
- Integrity/immutability and backup/restore meet requirements; merely storing a hash in the same place an admin can rewrite **is not enough** to be called tamper-proof.
- Audit events for changes to audit configuration and reviewer permissions must also be inspected.

## 7. Detailed Review of Role, ACL, and Delegation Changes

For `permission.grant`, `permission.revoke`, `role.assign`, `ownership.transfer`, or delegation grants, reviewers must answer:

1. What is the actor's authenticated identity? Do they hold permission on that **tenant and target**?
2. Is the target a user, group, service principal, or document?
3. What actions/resources/contexts do permissions cover before and after?
4. Which policy version was used? Were self-grants and grants exceeding the grantor's authority checked?
5. Were step-up, approval, or separation of duties required?
6. Did the mutation commit or roll back? Did the affected row count make sense?
7. Does the event carry an `operationId` and marker linking it to the transaction?
8. After revocation, did caches, tokens, ACLs, and workers stop using the permission within policy deadlines?
9. Did any events arrive via APIs, jobs, admin consoles, or migrations outside normal paths?
10. Were anomalies detected such as consecutive admin grants, cross-tenant grants, break-glass usage, or grant-then-immediate-revoke?

**An event's presence does not prove the permission was granted legitimately.** For example, Carol is admin A yet `role.assign` logs a target in tenant B: recheck policies and state rather than simply ticking “audit present”.

## 8. PostgreSQL Example: Atomic Mutation and Audit Outbox

The sample below illustrates only **revoking a role assignment**; the API already authenticated the principal and the PEP verified `role.revoke` permission. Tables/columns are illustrative, not a standard schema.

~~~sql
-- $1 = verified tenant ID
-- $2 = role assignment ID
-- $3 = verified actor ID
-- $4 = unique event ID
-- $5 = server-generated operation ID
WITH revoked AS (
    UPDATE tenant_role_assignments AS ra
    SET revoked_at = NOW(),
        revoked_by = $3
    WHERE ra.tenant_id = $1
      AND ra.id = $2
      AND ra.revoked_at IS NULL
    RETURNING ra.id, ra.tenant_id, ra.user_id, ra.role,
              ra.revoked_at
),
audit_event AS (
    INSERT INTO audit_outbox (
        event_id, operation_id, event_type, tenant_id,
        actor_id, object_type, object_id, payload, created_at
    )
    SELECT $4, $5, 'authorization.role_revoked', r.tenant_id,
           $3, 'role_assignment', r.id,
           jsonb_build_object(
             'targetUserId', r.user_id,
             'role', r.role,
             'beforeStatus', 'active',
             'afterStatus', 'revoked',
             'revokedAt', r.revoked_at
           ),
           NOW()
    FROM revoked AS r
    RETURNING event_id
)
SELECT r.id AS assignment_id, a.event_id
FROM revoked AS r
JOIN audit_event AS a ON TRUE;
~~~

Properties to test:

- `UPDATE` affects 0 rows ⇒ do not emit a fake “role revoked committed” event. Attempts/denies if needed are separate events.
- Outbox insert fails ⇒ statement/transaction fails; role must not update without an outbox record.
- Worker shipping outbox to audit sink uses retries/dedup via a stable event ID. DB commit does not mean the audit sink has ingested it yet.
- Example assumes `revoked_at IS NULL` means active; if the real schema has suspended/expired states, adjust conditions and before/after accordingly.
- Permission checks at the PEP must match the DB tenant/role guards; never pass a client-supplied actor ID into `$3`.

Do not assume every read event must share a transaction with documents. This is an example for **high-risk permission changes**.

## 9. Reconciliation: From Real Changes to Received Events

An audit review should not rely solely on spotting a few random log lines. One approach is comparing a **ledger of committed mutations** with **ingested audit events** by operation ID and action type.

Suppose test audit data includes `permission_change_ledger` and `audit_events`; illustrative query:

~~~sql
SELECT
    c.operation_id,
    c.tenant_id,
    c.actor_id,
    c.change_type,
    c.changed_at
FROM permission_change_ledger AS c
LEFT JOIN audit_events AS a
  ON a.operation_id = c.operation_id
 AND a.event_type = c.expected_audit_event_type
 AND a.enforcement_outcome = 'committed'
WHERE c.changed_at >= $1
  AND c.changed_at < $2
  AND a.event_id IS NULL
ORDER BY c.changed_at;
~~~

A missing row could be **delivery still pending**, schema mismatch, wrong operationId, dropped event, or filtered audit pipeline. Reviewers must check **delivery watermarks/cutoffs**, receipt times, and allowed lag before concluding an event was lost.

Do not rely on “mutation count equals event count” as sole proof: retries, duplicates, one business operation emitting multiple events, or backfills can legitimately cause differing counts. Correlation, cardinality, and specified sources of truth are required.

Illustrative duplicate ingestion check:

~~~sql
SELECT event_id, COUNT(*) AS copies
FROM audit_events
WHERE event_time >= $1
  AND event_time < $2
GROUP BY event_id
HAVING COUNT(*) > 1;
~~~

An event delivered twice **does not automatically** mean a role was modified twice. The goal is protecting audit-view accuracy and dedup mechanisms, not just making pretty charts.

## 10. Distinguishing Policy Errors, PDP Errors, and Business Outcomes

| Situation | Actual Result | Correct Auditing |
|---|---|---|
| No valid token | Authentication failure | Authn failure per contract, do not fabricate PDP DENY |
| Valid token yet lacks object permission | Policy DENY | Decision DENY; PEP blocked |
| ID hidden or non-existent | Possibly 404 | Neutral reason, do not confirm private object |
| PDP/PIP timeout | Evaluation ERROR | Record error/timeout; PEP fails closed |
| PDP ALLOW, DB owner/version changed | Did not commit | Distinguish decision from write failure |
| PDP ALLOW, transaction committed | Committed | Durable committed event matching transaction |
| Export worker enqueued | Queued | Do not log export completed |
| Export worker execution failed | Failed | Do not log successful download |

If the PEP logs DENY yet the database actually modified the document, **the audit review FAILS**, even if all logs are valid JSON. The subject–action–resource–context boundary must hold at the execution layer, not just on dashboards.

**Closing the technical check:** prove events have trusted provenance, accurate semantics, leak no data, and reconcile against real states or outcomes. Audit review is an accountable human responsibility, not merely an automated pipeline.

## 11. API Testing: Accurate Audits and Zero Side Effects on DENY

Illustrative example with TypeScript, Vitest, and Supertest; `createIsolatedAuthorizationFixture`, `fx.audit`, and repositories are **hypothetical test harnesses**, not built-in functions in every project.

~~~typescript
import request from "supertest";
import { describe, expect, it } from "vitest";

describe("authorization audit review evidence", () => {
  it("DENY on another user's document creates no update", async () => {
    const fx = await createIsolatedAuthorizationFixture();
    const before = await fx.db.documents.getRaw(fx.documents.bobDraft);
    const updatesBefore = await fx.db.businessOutbox
      .countForDocument(fx.documents.bobDraft);

    const response = await request(fx.app)
      .patch("/tenants/" + fx.tenants.A +
             "/documents/" + fx.documents.bobDraft)
      .set("Authorization", "Bearer " + fx.tokens.alice)
      .send({
        title: "Unauthorized update",
        expectedVersion: before.version
      });

    expect(response.status).toBe(404); // Illustrative contract.
    expect(await fx.db.documents.getRaw(fx.documents.bobDraft))
      .toEqual(before);
    expect(await fx.db.businessOutbox.countForDocument(
      fx.documents.bobDraft
    )).toBe(updatesBefore);

    const events = await fx.audit.findByRequestId(
      fx.lastRequestId()
    );
    expect(events).toContainEqual(expect.objectContaining({
      eventType: "authorization.decision",
      action: "document.update",
      decision: "DENY",
      enforcementOutcome: "blocked"
    }));
    expect(events).not.toContainEqual(expect.objectContaining({
      eventType: "document.updated",
      enforcementOutcome: "committed"
    }));
  });

  it("PDP timeout is recorded as ERROR and does not commit", async () => {
    const fx = await createIsolatedAuthorizationFixture({
      pdpMode: "timeout"
    });
    const before = await fx.db.documents.getRaw(
      fx.documents.aliceDraft
    );

    const response = await request(fx.app)
      .patch("/tenants/" + fx.tenants.A +
             "/documents/" + fx.documents.aliceDraft)
      .set("Authorization", "Bearer " + fx.tokens.alice)
      .send({
        title: "Should not commit",
        expectedVersion: before.version
      });

    expect(response.status).toBe(503); // Example contract.
    expect(await fx.db.documents.getRaw(fx.documents.aliceDraft))
      .toEqual(before);

    const events = await fx.audit.findByRequestId(
      fx.lastRequestId()
    );
    expect(events).toContainEqual(expect.objectContaining({
      eventType: "authorization.evaluation_error",
      reasonCode: "PDP_TIMEOUT"
    }));
    expect(events).not.toContainEqual(expect.objectContaining({
      enforcementOutcome: "committed"
    }));
  });
});
~~~

A test reading events immediately after HTTP is only valid if the fixture has a **synchronous/guaranteed-flush audit adapter**. For asynchronous pipelines, await a **specific condition** until a watermark or timeout, never arbitrary `sleep`s. Tests mocking only a logger do not prove events survive database/outbox/queue/sink paths.

### Additional Cases Needed for Role Grant/Revoke

- Carol assigns a valid role in tenant A: verify committed state and event with actor, target, role, scope, operation ID.
- Carol attempts to assign admin for tenant B: DENIED, no assignment or committed event.
- User sends `role=admin` in JSON body: self-declared role never becomes a verified role.
- Revoking an active role: revoked event appears on commit and effective permissions are revoked per policy.
- Re-revoking the same assignment: idempotent handling, no fake success logged.
- Transaction rolls back after PDP ALLOW: no committed event; only attempt/error if policy requires.
- Worker dies after commit yet before audit ACK: retry loses no event and creates no second committed business mutation.
- Cache still holds ALLOW after revocation: verify data/tenant guards and guaranteed revocation latency.
- Batch, GraphQL, worker, admin console, migration paths: must share identical audit requirements for critical privilege changes.

## 12. Privacy, Retention, and Controlling Audit Access

The audit store is also a sensitive asset; if a tenant A reviewer can query tenant B audits or logs contain tokens, the audit system itself creates risk.

| Audit Question | Expected Evidence |
|---|---|
| Are secrets logged? | Redaction/allowlist tests; zero JWTs, cookies, OTPs, API keys |
| Can reviewers view beyond scope? | Audit API/repository checks role, purpose, tenant, and object when needed |
| Can writers alter/delete old events? | Append permission separated from admin/retention permissions |
| Who can alter retention? | Restricted IAM/RBAC, change control, and logged events |
| Do events survive crashes/restores? | Outbox/backup/restore drills and integrity verification |
| How long is personal data kept? | Retention schedule per applicable obligations, event type/data class |
| Can audits be exported externally? | Separate export permission, approval, audit-of-audit-access, and security process |
| Do review findings contain sensitive data? | Permissioned evidence links, redacted excerpts, or tokenized IDs |

**Retention has no universal default value.** Consider contractual obligations, laws/regulations, data residency, investigative needs, legal holds, and privacy. A hash stored in the same database modifiable by a full-privilege admin does not by itself provide tamper-proof assurance; examine trust boundaries, key management, and operational privileges.

### Permissions for Auditors

Audit governance should separate permissions:

- `audit.event.append` for authenticated writer workloads.
- `audit.event.read` scoped by duty and appropriate tenant/data scope.
- `audit.event.export` separately, with scope and purpose controls.
- `audit.retention.manage` or `audit.sink.configure` for privileged admins with approval.
- `audit.review.approve` only for authoritative reviewers, independent from control implementers when process requires.

These are **conceptual permission names**, not built-in APIs across every cloud. A viewer permitted to read audits for investigation is not automatically allowed to view all customer data or alter production authorization systems.

## 13. Reviewers, Responsibilities, and Separation of Duties

| Role | Responsibility |
|---|---|
| **Service owner** | List entrypoints, actions, and code paths requiring protection |
| **Policy owner** | Confirm expected decisions and tenant/owner/ACL rules |
| **Audit pipeline owner** | Prove delivery, schema, retention, integrity |
| **Security reviewer** | Check BOLA, cross-tenant, privileged actions, misclassification |
| **Data/privacy owner** | Assess audit data, access rights, and retention duration |
| **Release owner** | Decide go/no-go based on findings and evidence |
| **Risk reviewer** | Evaluate residual risks within authority and escalation requirements |

The person implementing the code/audit **should not be the sole approver** certifying their own changes passed inspection. Independent reviewers need permissioned access to original evidence and the authority to demand retesting or block release if results fall short.

Do not equate a `reviewedBy` string typed by the author into a YAML file with a signature/approval from an authoritative source. Use Git/GRC/release-control approval histories and restrict record modification permissions.

## 14. Review Record Template: Scope, Findings, Evidence, and Decision

This is an **illustrative internal YAML template**, not a PDP configuration or command enabling audits; all IDs are hypothetical:

~~~yaml
reviewId: AUTH-AUDIT-REVIEW-017
service: document-service
environment: production
release:
  artifactDigest: "sha256:<verified-artifact-digest>"
  policyVersion: document-policy-v12
  changeReference: release-example-2026-11
scope:
  actions:
    - document.update
    - permission.grant
    - permission.revoke
    - report.export
  tenantCoverage: "fixture tenant A/B and tenant boundary"
reviewWindow:
  from: "2026-11-27T00:00:00Z"
  to: "2026-11-28T00:00:00Z"
checks:
  permissionMutationReconciliation: pass
  decisionVsOutcome: pass
  deniedRequestNoSideEffect: pass
  pdpErrorClassification: pass
  auditDeliveryAndRetry: pass
  integrityAndRetention: pass
  auditAccessIsolation: pass
  sensitiveDataRedaction: pass
  alertRunbookDrill: pass
findings: []
evidence:
  ciRun: restricted-ci-run-reference
  reconciliationReport: restricted-report-reference
  sampledCorrelation: restricted-evidence-bundle
  ingestionWatermark: restricted-watermark-reference
review:
  serviceOwner: service-owner-role
  securityReviewer: independent-security-reviewer-role
  reviewedAt: "2026-11-28T09:00:00Z"
  recommendation: ready-for-release-review
~~~

For the record to hold value, ensure:

1. **Review window** and ingest watermark distinguish pending events from lost events.
2. **Evidence** is stored securely, openable and reconcilable by authorized staff.
3. **Reviewers** are verified by the governance system, not just text strings.
4. **Artifact and policy** match the version **actually being deployed**, not an earlier PR modified after review.
5. **Findings** carry severity, owner, ticket, due date, and blocking/re-review criteria.
6. **Decision** explicitly states PASS/FAIL/needs-review or recommendation; never write a generic “green” across all states.
7. **Re-review triggers** exist when policy/tenant model/schema/retention/entrypoints change or after incidents.

Do not pick an arbitrary tiny sample and claim zero flaws remain. Document sampling methodology, coverage, and conclusion limits.

## 15. Go/No-Go: Evidence-Based Release Decisions

The following findings typically must **block or isolate the feature before release**, per internal policy:

| Blocker | Why Severe |
|---|---|
| DENY yet mutation still commits | PEP/enforcement is broken |
| Editor edits another user's/tenant's object | Broken BOLA/IDOR or tenant boundary |
| Privileged grant/revoke lacks actor/target/commit evidence | Cannot establish accountability for privilege changes |
| Mandatory events can drop undetected | Untrustworthy audit trail |
| PDP ERROR turns into ALLOW | Fail-open authorization |
| Logs contain credentials/secrets | Audit becomes a secret-leak channel |
| Writers can arbitrarily alter/delete critical events | Evidence can be tampered with |
| Unknown which policy version/artifact was actually reviewed | Review is disconnected from released bytes |
| Tenant A audit reader can view tenant B | Information disclosure via audit channel |

**Operational gaps** may be assessed separately, e.g., a dashboard showing DENY events lags behind target while the outbox still persists durably, alerts/reconciliation work, and mandatory requirements are intact. A valid risk acceptance, if granted, covers only a **specific residual risk** with owner, deadline, and triggers. It **never grants ALLOW**, never waives owner or tenant checks, and never replaces required security tests.

### Distinguishing PASS, FAIL, and Accepted Exceptions

- **PASS:** sufficient evidence that applicable requirements were tested, with zero unresolved blockers.
- **FAIL:** blocker present or material evidence missing preventing confirmation of the control.
- **EXCEPTION (if allowed):** a specific control gap approved within scope/timebox, with compensating controls and tracking; core controls remain mandatory.
- **PENDING:** awaiting ingestion, evidence, remediation, or authoritative review; never confuse with PASS.

Never feed an `accepted` status from a risk register directly into the PDP to decide `ALLOW`.

## 16. Production Audit Review Test Matrix

| # | Scenario | Required Evidence |
|---|---|---|
| 1 | Alice edits her own draft in A | ALLOW, exact document committed, matching event |
| 2 | Alice edits Bob's draft in same tenant/role | DENY, no mutation, audit blocked |
| 3 | Editor A tries editing document in tenant B | No tenant B data leaked; safe DENY/404 |
| 4 | Admin A grants role in right tenant | Actor/target/role/tenant, approval, and committed outcome |
| 5 | Admin A tries granting role in B | DENY; role assignment unchanged |
| 6 | User sends `role=admin` in body | Neither persisted nor trusted as verified role |
| 7 | Revoking an active assignment | Commit and reconcilable revoke audit |
| 8 | Revoking an already-revoked assignment | No fake success mutation logged |
| 9 | Grant transaction rolls back | Zero committed events |
| 10 | Outbox worker dies before ACK | Retries, zero lost events |
| 11 | Event delivered twice | Dedup/correlation, no duplicated business action |
| 12 | Audit sink experiences lag | Watermark distinguishes pending from lost events |
| 13 | PDP times out during update | ERROR and fail closed, no commit |
| 14 | PIP fails to find required membership | Does not use client role to ALLOW |
| 15 | Cached ALLOW persists after role revocation | Revocation effectiveness tested per contract |
| 16 | Owner changes after PDP ALLOW | Conditional UPDATE prevents TOCTOU |
| 17 | Export job fakes tenant/actor | Worker checks provenance + scope |
| 18 | Delegated grant expires | DENY and appropriate usage/revocation audit |
| 19 | Break-glass is used | Approval, scope, expiry, and post-review |
| 20 | Request accidentally carries JWT in header | Event redaction strips token |
| 21 | Tenant A reviewer queries tenant B audits | Audit access layer DENYs |
| 22 | Writer tries modifying/deleting old events | Disallowed |
| 23 | Retention or sink configuration changed | Change control and infrastructure audit event |
| 24 | Policy version v13 differs from reviewed v12 | Release gate catches mismatch |
| 25 | CI security checks red, old evidence green | Sign-off is not reused |
| 26 | Event DENY yet DB updated | Review FAILS, triggers incident triage |
| 27 | Batch grant across multiple users | Correlation for each mutation/outcome |
| 28 | Out-of-order events or clock skew | Investigable via IDs and proper timestamps |
| 29 | Restoring audit store backup | Integrity and queryability verified |
| 30 | Audit editor self-signs approval | SoD workflow catches it |

Do not assert HTTP status alone: compare DB, outbox, object storage, queues, emails, or external side effects within business scope. Tests must include ALLOW cases so “everything DENYs” cannot pass security tests falsely.

## 17. Periodic Post-Release Reviews

Pre-production review is an **entry gate**, not a promise that future versions stay accurate. The following changes can break auditing:

- New GraphQL endpoints, workers, batches/exports, or internal services lacking event emission.
- New policy versions widening access or altering role/ACL/tenant models.
- Changed event schemas, storage, retention, audit permissions, or log filtering.
- Caches continuing to allow access after revocation.
- Altered CI pipelines, source checks, or modified reviewer roles.
- Failover infrastructure regions running stale permission snapshots and policies.
- Logs still written yet events lost due to queue backlogs and overly short retention.

A risk-based review program can combine:

| Occasion | Review Target |
|---|---|
| Every release changing authorization | Policy diff, security regressions, audit schema, and sign-off |
| On-call shift / daily for high-risk | Unusual permission grants, outages, and lost events |
| Periodic per organizational standard | Sampling, audit reader permissions, retention, SoD |
| After large revocations/role migrations | Events and effective permissions across API/cache/workers |
| After incidents/outages | Impact scope, missing data, remediation |
| When adding tenants or data classes | Audit scope, access boundaries, and privacy |

**Frequency cannot be defined as a fixed universal number for every product.** Accountable owners must weigh business risk, sensitivity, and applicable obligations.

### Useful Metrics

- Permission mutations lacking an audit event past the **ingestion watermark**.
- Age of oldest undelivered event, audit outbox backlog, delivery failures/retries.
- PDP/PIP evaluation error counts, separated from DENYs.
- Rate of high-risk events missing operationId or verified tenant.
- Latency from role revoke commit until event becomes queryable.
- Open findings count, overdue risk exceptions, delayed reviews.
- Changes to audit reader/writer permissions, retention, or sinks outside change control.
- Mismatches between policy decisions and real business outcomes.

Metric labels should have low cardinality; never use raw userId, documentId, or tokens as global histogram labels. Specific investigative IDs belong in the access-controlled audit store.

## 18. Runbook When Audit Review Finds a Gap

If a reviewer sees a privilege change without evidence or a wrong decision/outcome:

1. **Halt PASS conclusion**, bound affected services/actions/releases; isolate safely if necessary.
2. **Verify enforcement first:** do PEP/PDP/DB still block cross-tenant, owner bypasses, and wrong roles?
3. **Reconcile sources:** API traces, role ledger, transactions, outbox, audit sink, policy version, CI, and release.
4. **Classify the gap:** event never emitted, event pending, lost delivery, duplicate, schema mismatch, clock skew, wrong audit query permissions, or forged event.
5. **Assess incident:** if unauthorized mutations or data leaks are possible, activate incident response.
6. **Remediate:** fix policy/PEP, SQL guards, outbox, worker retries, schema, redaction, or audit permissions.
7. **Add regression tests:** prove the old bug makes tests red and the fix makes tests green.
8. **Conduct independent re-review:** inspect new evidence, close findings, or escalate by risk level.
9. **Re-issue release decision:** record exact reviewer, timestamp, artifact, and policy version.

Never fabricate a backdated event to cover a flaw. If evidence must be **reconstructed/backfilled** after an outage, explicitly mark the reconstruction source, execution time, confidence, and link to original records so history is not falsified.

## 19. Final Checklist Before Marking “Audit Review Conducted”

- [ ] Review scope covering services, APIs, jobs, actions, resources, and tenants is defined.
- [ ] **Required** vs. **best-effort** events are specified with enforcement evidence.
- [ ] Audit schema distinguishes actor, target, action, resource, tenant, policy version, and outcome.
- [ ] Authentication failures, PDP DENYs, evaluation ERRORs, and committed mutations are never conflated.
- [ ] Critical role/ACL/delegation/owner/policy changes have a reliable audit trail.
- [ ] Negative tests for BOLA/IDOR, cross-tenant, revoked roles, PDP timeouts, and no-side-effects pass.
- [ ] Correlation spans request → PDP/PEP → transaction → outbox/sink.
- [ ] Data reconciled against events, with watermarks and pending/missing calculation.
- [ ] Tested retries, dedup, crashes, recovery, and audit pipeline integrity.
- [ ] No raw secrets / excess PII logged; retention and access meet obligations.
- [ ] Audit writers, readers, exporters, and retention admins follow least privilege.
- [ ] Alerts and runbooks for lost events, backlogs, and abnormal privilege increases are tested.
- [ ] Sampling is justified; evidence has clear provenance, time windows, and limitations.
- [ ] Findings have severity, owner, remediation, deadline, and status.
- [ ] Reviewer has authority, appropriate independence, and verified sign-off.
- [ ] Sign-off binds to exact commit/artifact/policy version and release environment.
- [ ] Re-review triggers exist after policy, event schema, tenant model changes, or incidents.
- [ ] Acceptance is never used to bypass PEP/PDP or tenant/owner guards.

### Self-Check

1. Why does having a 403 dashboard not equate to having conducted an audit review?
2. How does `authorization.decision=ALLOW` differ from `permission.grant.committed`?
3. What is needed to prove a revoke event belongs to a real transaction?
4. Why must timeouts be logged as evaluation ERROR rather than DENY?
5. If the audit sink is slow, what evidence separates pending from missing?
6. Why is `COUNT(event)=COUNT(mutation)` not necessarily sufficient reconciliation?
7. Who should have append, read, or delete permissions on audit history and why must they be separated?
8. If a reviewer is only authorized to audit tenant A, what kind of flaw is seeing tenant B logs?
9. If policy v13 is deployed after reviewing v12, is the old sign-off still valid?
10. If the PEP returns 404 yet the DB modified Bob's document, what is the release verdict?
11. When backfilling events, why must provenance and a reconstructed label be preserved?
12. Which situations require re-review even if the previous release passed?
13. Why does audit review not replace server-side RBAC/ABAC enforcement testing?
14. Can risk acceptance automatically grant permission to callers when the PDP fails?

**Remember:** “Audit review conducted” is an **evidence-based production gate**: decisions and privilege changes are accurately recorded, preserved intact, reconciled against real outcomes, inspected by an authorized reviewer, and backed by gap-remediation plans. Having logs is not reviewing; having an ALLOW decision is not committing; having a review record **does not replace** subject–action–resource–context enforcement at the service and database.
