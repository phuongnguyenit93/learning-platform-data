# Auditing Delegation: Auditing the Lifecycle and Usage of Delegated Permissions

A department head has permission to approve expenses for **Tenant A** and temporarily delegates this ability to a staff member while on leave. When an improperly approved expense is discovered, the system must answer not only **who clicked approve**, but also **under whose authority that person acted, which permissions were transferred, within what scope, who granted and who revoked them, and what evidence proves the delegation was still valid at use time**.

**Auditing delegation** is the verifiable recording of the **delegation lifecycle** and **uses of delegated permissions**. It differs from logging only a person's current permissions or a single access log line. In the **Audit** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, we combine subject–action–resource–context, RBAC, ABAC, object-level and tenant permissions, server-side authorization enforcement, auditing, and testing vulnerabilities such as confused deputy, privilege escalation, or cross-tenant access.

## 1. What Is Delegation and Why Must It Be Audited Separately?

**Delegation** allows one subject (**delegator**, the grantor) to confer upon another subject (**delegatee**, the recipient) the ability to perform **a bounded set of actions** within defined scopes and durations.

Example:

- Mai holds `expense.approve` for expense requests under 50 million VND belonging to `project-8` in Tenant A.
- Mai is permitted by **policy** to delegate this action to another member.
- Mai grants Nam permission to approve expenses **up to 20 million VND**, within `project-8`, from December 1 to 7, without re-delegation rights.
- Nam logs in with **Nam's own account** and calls the API to approve expense `expense-314` referencing the issued `delegationId`.
- The server checks the grant, policy, and expense record and decides ALLOW or DENY. The audit event links **Nam (executing actor)** with **Mai (source of authority)**.

A record storing only `approved_by=Mai` misrepresents Nam as Mai; storing only `approved_by=Nam` fails to explain what authority allowed Nam to approve. Proper auditing needs **both identities and the delegation relationship**.

### Distinguishing Easily Confused Mechanisms

| Mechanism | Meaning | What to record in audits |
|---|---|---|
| **Direct permission** | Actor holds permission directly via role/policy | Actor, action, resource, policy/role used |
| **Delegation** | Actor exercises permissions received from delegator within granted scope | Actual actor, delegator, `grantId`, scope, authority source |
| **Impersonation** | User/system is permitted to act in another subject's context | **Real identity** of operator, permitted impersonated identity, rationale/session |
| **On-behalf-of (OBO)** | Authenticated service or user acts for a subject per a specific delegation flow | Caller/service, authorizing subject, verified chain/token context |
| **Role assignment** | Changes permanent or ongoing roles until revoked | Before/after role, granting actor, target, tenant |

In OAuth architectures, token exchange/OBO can express this relationship via claims issued by a **trusted authorization server**. Never treat an arbitrary client-sent `X-On-Behalf-Of` header or `delegatorId` as proof of delegation.

## 2. Permission Model: Granters Cannot Arbitrarily Expand Access

A delegation grant does not mean “Nam can do everything Mai can do.” You must define the **delegated scope** and **delegable permissions**.

| Component | Example | Where it must be verified |
|---|---|---|
| **Delegator** | Mai | Identity from grantor's session, membership, and actual permissions |
| **Delegatee** | Nam | Target ID verified active/existing in the tenant |
| **Tenant** | Tenant A | Requested tenant and server-verified memberships |
| **Action** | `expense.approve` | Server policy permits delegating this action |
| **Resource scope** | `project-8` | Resource and tenant relation in the database |
| **Constraint** | `amount <= 20_000_000` | Normalized policy, enforced at use-time |
| **Validity** | From `validFrom` to `expiresAt` | Server clock, maximum TTL ceiling |
| **Re-delegation** | `false` | Policy; forbidden by default unless explicitly needed |
| **Approval/step-up** | Re-authentication or two-person approval if high risk | Server-verified evidence bound to the exact grant |

Sample policy:

~~~text
canCreateDelegation =
  authenticated(delegator)
  AND activeMembership(delegator, tenant)
  AND activeMembership(delegatee, tenant)
  AND allow(delegator, "delegation.create", tenant)
  AND delegatorHasDelegablePermission(action, resource, constraints)
  AND resource.tenantId = tenant
  AND delegatedScope ⊆ permittedDelegationScope(delegator)
  AND expiresAt <= serverNow + policy.maxDelegationDuration
  AND notDelegatingToSelfUnlessPolicyAllows

canUseDelegation =
  authenticated(actualActor = delegatee)
  AND grant.status = "active"
  AND grant.tenantId = request.tenantId
  AND serverNow ∈ [grant.validFrom, grant.expiresAt)
  AND requestedAction/resource/context satisfy grant.scope
  AND activeMembership(delegatee, tenant)
  AND policyAllowsDelegatedExecution(grant, requestedAction, resource, context)
~~~

In this lesson's example, `policyAllowsDelegatedExecution` also requires **Mai still retains the source permission and active membership when Nam uses it**. This is an intentional choice: once Mai loses authority, delegations derived from it cease to work. A product might adopt a different rule (e.g., an independently approved grant remains valid until expiry), which must be explicitly documented and tested—never inferred from a role name.

**Principle of attenuation:** the granted permission set must be a constrained subset of delegable permissions. Checking only that Mai is `admin` while ignoring project, amount, or tenant ceilings creates an escalation vector. Permission to **perform an action** also does not automatically imply permission to **delegate that action**; those are typically two separate permissions.

## 3. Which Lifecycle Events Must Be Audited?

Delegation auditing should track at least these events:

| Event | When recorded | Key data |
|---|---|---|
| `delegation.requested` | Delegation creation proposed per workflow | Requester, intended delegatee, scope, `requestId` |
| `delegation.granted` | Grant **committed** and effective per policy | `grantId`, delegator, delegatee, tenant, scope, validity, approval |
| `delegation.denied` | Creation/use/revocation rejected by policy | Actor, action, verified `reasonCode`, `decisionId` |
| `delegation.used` | Action executed via grant with confirmed outcome | `grantId`, actual actor, resource, action, business outcome |
| `delegation.revoked` | Grant revocation **committed** | Revoker, timestamp, `grantId`, before/after status |
| `delegation.expired` | Grant transitioned to expired by processing workflow | `grantId`, timestamp, cause |
| `delegation.updated` | If product allows controlled scope/TTL updates | Before/after, version, actor, approval |

**Distinguish expiration from the expiration event:** a grant past `expiresAt` must be denied **even if no background job has flipped its status to expired yet**. Never wait for `delegation.expired` to block usage; emit that event only when an actual process marks or handles expiration, never fabricating that a job ran.

When changing scope or TTL, it is usually safer and more traceable to **revoke the old grant and create a new one**. If grant UPDATEs are allowed, store before/after and version, clarify impact on in-flight uses, and never silently widen scope.

A `delegation.granted` event does not prove Nam used the permission. `delegation.used` traces actual execution, and must separate **permitted**, **attempted**, and **business-committed**. For high-risk actions, recording exact outcomes is essential.

## 4. Which Fields Must Audit Events Carry?

Event records should have a stable schema, unique IDs, and trusted context. Grant example:

~~~json
{
  "schemaVersion": "1",
  "eventId": "evt_g_901",
  "eventType": "delegation.granted",
  "occurredAt": "2026-11-28T12:40:00Z",
  "operationId": "op_8d2",
  "requestId": "req_010",
  "traceId": "trace_c12",
  "actor": { "type": "user", "id": "user-Mai" },
  "delegator": { "type": "user", "id": "user-Mai" },
  "delegatee": { "type": "user", "id": "user-Nam" },
  "tenantId": "tenant-A",
  "grantId": "grant-514",
  "scope": {
    "action": "expense.approve",
    "resourceType": "project",
    "resourceId": "project-8",
    "maxAmountVnd": 20000000,
    "canRedelegate": false
  },
  "validFrom": "2026-12-01T00:00:00Z",
  "expiresAt": "2026-12-08T00:00:00Z",
  "grantVersion": 1,
  "policyId": "delegation-policy",
  "policyVersion": "3",
  "authorizationDecisionId": "dec_981",
  "approvalId": "approval-184",
  "outcome": "committed"
}
~~~

Timestamps in the example are in **UTC**; systems must normalize time zones when users view schedules in Vietnam rather than mixing local times with UTC in stored data. Illustrative data does not require adopting those exact ID formats.

A **grant usage** event must preserve real identity and authority origin:

~~~json
{
  "schemaVersion": "1",
  "eventId": "evt_u_222",
  "eventType": "delegation.used",
  "occurredAt": "2026-12-02T04:15:00Z",
  "requestId": "req_522",
  "operationId": "approve-op-31",
  "actor": { "type": "user", "id": "user-Nam" },
  "onBehalfOf": { "type": "user", "id": "user-Mai" },
  "tenantId": "tenant-A",
  "grantId": "grant-514",
  "grantVersion": 1,
  "action": "expense.approve",
  "resource": { "type": "expense", "id": "expense-314" },
  "resourceScope": { "projectId": "project-8" },
  "policyId": "delegated-expense-approval",
  "policyVersion": "4",
  "authorizationDecisionId": "dec_555",
  "outcome": "committed"
}
~~~

**Never conflate `actor` with `onBehalfOf`**: Nam executed the action; Mai is the subject from whom delegated authority originated. If a service runs on Nam's behalf, the event must also record the actual caller/service principal and verified representation chain, avoiding replacing technical actors with an unverified user ID.

| Field | Audit significance | Security note |
|---|---|---|
| `eventId`, `schemaVersion`, `eventType` | Identification, deduplication, schema upgrades | Avoid deriving event IDs from secret data |
| `occurredAt`, `operationId`, `requestId`, `traceId` | Ordering and operation correlation | Take timestamps from server; define exact capture point |
| `actor`, `delegator`, `delegatee`, `onBehalfOf` | Determines who acted and where authority came from | Store only verified IDs; ignore arbitrary client headers |
| `tenantId` | Organizational boundary | Based on server-checked tenant boundaries |
| `grantId`, `grantVersion`, `parentGrantId` | Trace grant history and chains | Grant IDs must never act as privilege-bypassing credentials |
| `scope`, `validFrom`, `expiresAt` | Defines conferred permissions | Allowlist required attributes; avoid PII |
| `action`, `resource` | Actual action performed | Resource IDs may be sensitive; control read access |
| `policyId`, `policyVersion`, `authorizationDecisionId` | Explains authorization result | Record actual version evaluated |
| `approvalId`, `stepUpReference` | Evidence of high-risk access controls | Store references only, never OTPs or secrets |
| `outcome`, `reasonCode` | Distinguishes commit, deny, rollback, expiration | Never emit committed events before commit succeeds |

To prove policy state at use-time, retain policy version references and corresponding **policy definitions** in an appropriately protected store. Knowing someone holds the `manager` role today will not accurately explain a past decision if the role definition changed later.

## 5. Granting, Using, and Revoking Flow

~~~mermaid
sequenceDiagram
    participant M as Mai (delegator)
    participant N as Nam (delegatee)
    participant API as API / PEP
    participant DB as Database
    participant A as Audit pipeline

    M->>API: Create grant for Nam
    API->>DB: Check actor, tenant, scope, delegation rights
    API->>DB: BEGIN; INSERT grant + audit + outbox; COMMIT
    DB-->>API: grantId committed
    API-->>M: Grant confirmation
    DB->>A: Consumer delivers delegation.granted
    N->>API: Approve expense using grantId
    API->>DB: Verify Nam session, grant, tenant, scope, TTL
    API->>DB: Verify policy and expense state
    API->>DB: BEGIN; execute + audit/outbox; COMMIT
    API-->>N: Result
    DB->>A: Consumer delivers delegation.used
    M->>API: Revoke grant
    API->>DB: BEGIN; lock grant; revoke + audit/outbox; COMMIT
    DB->>A: Consumer delivers delegation.revoked
    API-->>M: Revocation confirmation
~~~

In real implementations, **grant checks and execution must coordinate within a transaction or equivalent constraint**. The simplified diagram splits steps for readability; never verify a grant against a stale snapshot and mutate data after the grant was revoked.

To clarify timelines, always distinguish:

- **Grant created:** record created; may not yet have reached `validFrom`.
- **Grant active:** status and time window are valid, policy conditions satisfied.
- **Grant used:** a request actually exercised the delegated permission.
- **Grant revoked:** a committed status change; must not be used further.
- **Grant expired:** past expiration regardless of whether cleanup jobs have run.

If business rules allow **single-use** grants, the grant must track `usesRemaining` or a consumed flag updated **atomically** with the operation. For multi-use grants, each execution carries its own `operationId` with replay protection where needed.

## 6. Data and API Example for Delegation

Below is an illustrative PostgreSQL design. Table and API names may vary by stack, but authorization boundaries must remain intact.

~~~sql
CREATE TABLE delegation_grants (
    id               UUID PRIMARY KEY,
    tenant_id        UUID NOT NULL,
    delegator_id     UUID NOT NULL,
    delegatee_id     UUID NOT NULL,
    action           TEXT NOT NULL,
    resource_type    TEXT NOT NULL,
    resource_id      UUID NOT NULL,
    max_amount_vnd   BIGINT,
    can_redelegate   BOOLEAN NOT NULL DEFAULT FALSE,
    parent_grant_id  UUID NULL REFERENCES delegation_grants(id),
    valid_from       TIMESTAMPTZ NOT NULL,
    expires_at       TIMESTAMPTZ NOT NULL,
    status           TEXT NOT NULL DEFAULT 'active',
    version          BIGINT NOT NULL DEFAULT 1,
    revoked_at       TIMESTAMPTZ NULL,
    CHECK (expires_at > valid_from),
    CHECK (status IN ('active', 'revoked', 'expired'))
);

CREATE TABLE delegation_audit (
    event_id         UUID PRIMARY KEY,
    tenant_id        UUID NOT NULL,
    grant_id         UUID NOT NULL,
    event_type       TEXT NOT NULL,
    occurred_at      TIMESTAMPTZ NOT NULL,
    operation_id     TEXT,
    actor_id         UUID NOT NULL,
    payload          JSONB NOT NULL
);
~~~

The `delegation_audit` table is a minimal storage model: real systems need **INSERT-only privilege restrictions without UPDATE/DELETE for the app role**, appropriate indexes, and an outbox if shipping events elsewhere. When using UUIDs, API examples must use valid UUIDs in production; labels like `grant-514` in explanations are for readability.

### Creating a Grant

~~~http
POST /tenants/{tenantId}/delegations
Content-Type: application/json

{
  "delegateeId": "user-Nam",
  "action": "expense.approve",
  "projectId": "project-8",
  "maxAmountVnd": 20000000,
  "validFrom": "2026-12-01T00:00:00Z",
  "expiresAt": "2026-12-08T00:00:00Z"
}
~~~

`delegatorId` is **not** read from the body: use the authenticated subject, unless a dedicated admin/proxy mechanism is authorized and explicitly audited. The server computes permitted scope, enforces TTL limits, confirms delegatee and project belong to the same tenant, and verifies `delegation.create` and active source permissions.

The API must prevent recipients from **self-escalating** by modifying IDs/grants in requests. For sensitive delegations, step-up or approval can bind to an intent holding full scope/tenant/delegatee details, prohibiting payload alterations after confirmation.

### Using a Grant

~~~http
POST /tenants/{tenantId}/expenses/{expenseId}/approve
Content-Type: application/json

{
  "delegationId": "grant-514",
  "operationId": "approve-op-31"
}
~~~

The request actor is **Nam**, authenticated via Nam's credentials. The server loads the grant from the database, verifying `delegatee_id = Nam`, tenant, action, resource scope, validity window, status, memberships, and active policy. Even if a grant ID leaks, it **never** allows someone else to become Nam or approve out-of-scope items.

One API rule to enforce: never allow clients to pass `approvedAs: "Mai"` to skip delegation checks. Showing the delegator's name in the UI only informs users whom they act for; access control must be server-verified.

## 7. TypeScript Example: Issuing Grants and Auditing Atomically

The snippet below uses hypothetical business interfaces. It demonstrates separating actor from delegatee, enforcing tenant-scoped checks, and writing both grant and audit in one transaction.

~~~typescript
type Principal = { userId: string }; // Verified from session/token

type DelegationInput = {
  tenantId: string;
  delegateeId: string;
  action: "expense.approve";
  projectId: string;
  maxAmountVnd: number;
  validFrom: Date;
  expiresAt: Date;
};

async function grantExpenseApproval(
  db: Database,
  actor: Principal,
  input: DelegationInput,
  ctx: { requestId: string; operationId: string }
) {
  validateInputShapeAndLimits(input);

  return db.transaction(async (tx) => {
    const now = await tx.clock.now();
    const policy = await tx.policies.currentForTenant(input.tenantId);

    // Membership, policy, and resource come from server-side sources.
    const delegator = await tx.memberships.lock(
      input.tenantId,
      actor.userId
    );
    const delegatee = await tx.memberships.lock(
      input.tenantId,
      input.delegateeId
    );
    const project = await tx.projects.lock(
      input.tenantId,
      input.projectId
    );

    if (!delegator || delegator.status !== "active" ||
        !delegatee || delegatee.status !== "active" ||
        !project || project.status !== "active") {
      throw new ForbiddenError();
    }

    const allowed = await tx.policyEngine.canDelegate({
      delegator,
      delegatee,
      project,
      action: input.action,
      amountLimit: input.maxAmountVnd,
      validFrom: input.validFrom,
      expiresAt: input.expiresAt,
      at: now,
      policy
    });

    if (!allowed) throw new ForbiddenError();

    // Claim idempotency lock in the same transaction if API supports retries.
    const grant = await tx.delegations.insert({
      id: newUuid(),
      tenantId: input.tenantId,
      delegatorId: actor.userId,
      delegateeId: input.delegateeId,
      action: input.action,
      resourceType: "project",
      resourceId: input.projectId,
      maxAmountVnd: input.maxAmountVnd,
      validFrom: input.validFrom,
      expiresAt: input.expiresAt,
      canRedelegate: false,
      parentGrantId: null,
      status: "active",
      version: 1
    });

    const event = {
      eventId: newUuid(),
      eventType: "delegation.granted",
      tenantId: grant.tenantId,
      grantId: grant.id,
      actorId: actor.userId,
      delegatorId: grant.delegatorId,
      delegateeId: grant.delegateeId,
      scope: {
        action: grant.action,
        resourceId: grant.resourceId,
        maxAmountVnd: grant.maxAmountVnd
      },
      validFrom: grant.validFrom,
      expiresAt: grant.expiresAt,
      requestId: ctx.requestId,
      operationId: ctx.operationId,
      policyVersion: policy.version,
      outcome: "committed"
    };

    await tx.delegationAudit.append(event);
    await tx.outbox.appendAuditEvent(event);

    return { delegationId: grant.id, expiresAt: grant.expiresAt };
  });
}
~~~

`validateInputShapeAndLimits`, `canDelegate`, `newUuid`, and `tx.*` require real implementations; the example shows where checks belong. `canDelegate` **must** satisfy all conditions in section 2, including source authority, delegation right, monetary cap, duration, target, and tenant containment.

If audit or outbox INSERT fails, the transaction must roll back the grant INSERT too. Audits emit `delegation.granted` only for committed grants; the `outcome="committed"` field inside the transaction row must not leak externally before COMMIT succeeds. When using an external queue, outbox workers forward events only **after** commit.

## 8. Enforcing Delegated Rights and Preventing Stale Access After Revocation

The most error-prone part is **use-time authorization**. The server must never conclude “`grantId` exists” means permitted. Every use of a grant must verify:

1. Actual actor is authenticated and equals `delegatee_id`.
2. `tenant_id` of the grant, actor, and resource match the authorized tenant.
3. Grant status is active, within its validity window, and unrevoked.
4. Action, project, amount, and ABAC attributes of the request fall within the granted scope.
5. Delegator still holds source authority under this lesson's policy; both delegator and delegatee have active memberships.
6. The target resource currently satisfies business rules and did not transition to a forbidden state after preparation.
7. If step-up is needed for high-risk actions, verify proof bound to the exact action and payload.
8. Single-use/idempotency constraints and usage caps apply atomically.

Enforcement pseudocode:

~~~typescript
async function approveExpenseAsDelegate(
  db: Database,
  actualActor: Principal,
  input: {
    tenantId: string;
    delegationId: string;
    expenseId: string;
    operationId: string;
  },
  ctx: { requestId: string }
) {
  return db.transaction(async (tx) => {
    // Use the same locking strategy for revoke and use; never rely
    // on a cached grant read outside the transaction.
    const grant = await tx.delegations.lockById(input.delegationId);
    const now = await tx.clock.now();

    if (!grant || grant.delegateeId !== actualActor.userId ||
        grant.tenantId !== input.tenantId ||
        grant.status !== "active" ||
        now < grant.validFrom || now >= grant.expiresAt ||
        grant.action !== "expense.approve") {
      throw new ForbiddenError();
    }

    const expense = await tx.expenses.lockInTenant(
      grant.tenantId,
      input.expenseId
    );
    const delegator = await tx.memberships.lock(
      grant.tenantId,
      grant.delegatorId
    );
    const delegatee = await tx.memberships.lock(
      grant.tenantId,
      actualActor.userId
    );

    if (!expense || !delegator || !delegatee ||
        delegator.status !== "active" ||
        delegatee.status !== "active" ||
        expense.projectId !== grant.resourceId ||
        expense.amountVnd > grant.maxAmountVnd) {
      throw new ForbiddenError();
    }

    const decision = await tx.policyEngine.evaluateDelegatedAction({
      actor: actualActor,
      delegator,
      delegatee,
      grant,
      action: "expense.approve",
      expense,
      now
    });
    if (decision.effect !== "ALLOW") throw new ForbiddenError();

    // This must ensure the expense is not already approved, business
    // conditions still hold, and operation idempotency key is enforced.
    const changed = await tx.expenses.approveOnce({
      expenseId: expense.id,
      tenantId: grant.tenantId,
      operationId: input.operationId,
      expectedVersion: expense.version
    });
    if (!changed) throw new ConflictError();

    const event = {
      eventId: newUuid(),
      eventType: "delegation.used",
      requestId: ctx.requestId,
      operationId: input.operationId,
      tenantId: grant.tenantId,
      grantId: grant.id,
      grantVersion: grant.version,
      actorId: actualActor.userId,
      onBehalfOf: grant.delegatorId,
      action: "expense.approve",
      resourceId: expense.id,
      policyVersion: decision.policyVersion,
      outcome: "committed"
    };
    await tx.delegationAudit.append(event);
    await tx.outbox.appendAuditEvent(event);

    return { approved: true, operationId: input.operationId };
  });
}
~~~

This snippet uses abstract methods, not a complete program. In production, design a **consistent lock acquisition order** across grant creation, revocation, membership changes, and approvals to avoid deadlocks; check SQL updates via preconditions/affected rows; bind idempotency keys to actor, tenant, grant, target, and payload; and standardize timeout retry handling.

### Revocation vs. Concurrent In-Flight Requests

Suppose Mai revokes a grant just as Nam starts approving. Choose a consistent rule:

- If **revocation commits first**, any usage evaluated afterward must be denied.
- If a usage locked the grant and **committed before revocation**, it may stand as valid at execution time under the chosen serialization model.
- Never rely on long-TTL grant caches ignoring revoked status. If caching is used, enforce versioning/invalidation commensurate with risk.

One approach is `SELECT ... FOR UPDATE` on the grant in both use and revoke flows, paired with appropriate locks on business tables. That serializes both operations on a grant; still re-verify source authority, memberships, and current resource state.

Conditional revocation example:

~~~sql
UPDATE delegation_grants
SET status = 'revoked',
    revoked_at = NOW(),
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND status = 'active'
RETURNING id, delegator_id, delegatee_id, version, revoked_at;
~~~

This SQL **only illustrates the status update**, without checking whether the revoker is authorized; revocation policy must verify the actor (delegator, authorized admin, or authorized service) **before calling**. Record `delegation.revoked` inside the same transaction as the UPDATE; if zero rows are updated, never emit a success event.

## 9. Multi-Hop Delegation Chains and Confused Deputy Risks

Someone may ask Nam to re-delegate to Hoa. Unbounded `Mai → Nam → Hoa` chains obscure the **true origin of authority** and can exceed Mai's intent.

**Prohibit re-delegation by default**, enabling it only with clear business requirements and policy authorization. When allowed, every child grant needs:

- `parentGrantId` pointing to the parent grant with acyclic chains.
- Child scope strictly a subset of parent scope; child TTL never outliving parent expiration.
- Consistent `tenantId` across the entire chain; every link valid under policy.
- Dedicated `redelegate` permission; bounded depth, eligible recipients, and scope.
- Full trace of `rootDelegator`, `immediateDelegator`, `delegatee`, grant ID chain, and policy version.
- Parent grant revocation/expiry cascades to child grants per defined rules; under this lesson's policy requiring live source authority, using a child grant must never skip checking the parent.

**Confused deputy** arises when a privileged service is tricked into acting on behalf of an unauthorized subject. Example: an invoice-approval worker holds broad service credentials; a client sends `onBehalfOf=Mai`, and the worker approves using its own authority. Prevent this by having the worker verify the request and delegation token/grant, validate audience/purpose and action/resource/tenant, and log the **actual service caller** alongside the proven identity chain.

For OBO or delegation tokens issued by an authorization server, the server must still validate signature, issuer, audience, expiry, scopes, revocation status where applicable, and actor–delegator relation. An `act` claim or on-behalf-of field must follow a **trusted token contract**; never assume any token carrying such a field is already authorized.

## 10. Protecting Audit Trails from Tampering and Information Leaks

Delegation history reveals who holds strong authority, who is away, which projects are sensitive, and internal approval workflows. It requires **dedicated authorization** for reading, searching, counting, or exporting audit data.

| Risk | Mitigation |
|---|---|
| Audited party alters/deletes events | Append-only store, separate write and read privileges, restrict UPDATE/DELETE |
| Committed events fail to reach audit sink | Transactional outbox, retries, backlog/drop metrics, reconciliation |
| Consumers receive duplicate events | Deduplicate via `eventId`/`operationId`; preserve retry visibility |
| Tenant A reads B's delegation history | Tenant scoping and server-side `audit.read` authorization |
| Storing tokens, OTPs, cookies, or approval secrets | Store only reference IDs/proof status needed; exclude secrets |
| Log injection via note/reason/`resourceId` | JSON serializer, schema validation, escaping, length bounds |
| Insider attempts to hide audit tampering | Separated privileges, integrity verification, independent store or WORM as needed |
| Log lines carry excessive PII | Minimal identifiers, retention, data classification, restricted export permissions |

**Never log raw access tokens, refresh tokens, session cookies, OTPs, signing keys, or full business request bodies.** Keep `requestId`, `grantId`, `operationId`, and controlled IDs; for highly sensitive resources, tokenize identifiers in general logs while retaining protected references in the audit store.

Persist events within a transaction alongside mutations **in the same database**. When applying permissions to external systems (cloud IAM, SaaS, vendor accounts), SQL transactions cannot prove the external system applied the change. Design a `requested → applied/failed` state workflow, response/reconciliation checks, idempotency, and audit events reflecting the actual outcome.

API-level append-only **does not guarantee absolute tamper resistance** if infrastructure admins can modify storage directly. Consider separating audit ownership, key-protected signatures/hash chains, tamper-resistant storage, and independent reconciliation commensurate with risk.

## 11. Investigating and Alerting from Delegation History

Useful audit queries include:

1. **Who delegated access?** List `delegation.granted` within a tenant by delegator, delegatee, scope, and duration.
2. **Who actually used it?** Join `delegation.used` with `grantId` to inspect actor, resource, policy version, and outcome.
3. **Was a revoked grant still used?** Compare timestamps and commit/transaction ordering of `delegation.revoked` vs. `used`; investigate post-revocation commits per policy.
4. **Expired or out-of-scope attempts?** Query `delegation.denied` with `EXPIRED`, `ACTION_OUT_OF_SCOPE`, `RESOURCE_OUT_OF_SCOPE`, `DELEGATOR_NO_LONGER_AUTHORIZED`.
5. **Unusual high-privilege delegations?** Overbroad grant scopes, TTLs near ceiling, cross-tenant attempts, or unauthorized re-delegation.
6. **Cascading changes?** When a source role/policy/membership changes, review dependent grants per policy and inspect subsequent usage events.

A `delegation.denied` event needs a neutral reason code when resource existence cannot be verified safely. A scoped query returning 0 rows **does not prove** cross-tenant access. Never bypass access controls merely to log detailed reasons. Clients can receive **403** or **404** to mask existence; the authorized audit store can record reliable reasons per policy.

Distinguish from **401** when credentials are invalid: that is an authentication failure, never converted into an evaluated delegation policy decision. Audit queries must return only data the operator is authorized to view, including counts/exports and cross-tenant records.

## 12. Audit Delegation Test Matrix

Create two tenants A/B, three users Mai/Nam/Hoa, resources in different projects, active/expired/revoked grants, and policies capable of simulating membership changes. Verify **business state, responses, audit events, and idempotency**, rather than merely mocking a `canUseDelegation` helper.

| Scenario | Access / delegation outcome | Expected audit |
|---|---|---|
| Authorized Mai grants Nam action/project/amount in A | Valid grant created | One `delegation.granted` with accurate Mai–Nam–scope–tenant |
| Mai can approve only, lacks `delegation.create` | 403, no grant created | `delegation.denied` with insufficient-creation-privilege reason |
| Mai proposes amount > delegable ceiling | Denied | No `granted` event |
| Mai attempts to create grant in Tenant B | Denied, leaks no B resources | No B grant created; safe deny event if logged |
| Nam uses grant within action, project, amount, TTL | Valid approval | `delegation.used` with actor Nam and `onBehalfOf` Mai |
| Hoa learns Nam's `delegationId` | 403/404, no approval | Denied, never spoofs actor as Nam |
| Nam uses A's grant to approve in B | Denied | Deny/cross-tenant if safely verified; leaks no B details |
| Nam approves resource in another project | Denied | `RESOURCE_OUT_OF_SCOPE` if safely verified |
| Nam approves amount exceeding grant cap | Denied | `CONSTRAINT_NOT_SATISFIED` |
| Nam uses grant past `expiresAt` before expiry job runs | Denied immediately | Denied due to expiry, without requiring prior `expired` event |
| Mai revokes grant, then Nam tries to use it | Denied | `delegation.revoked` and use denied, no `used committed` |
| Mai loses source permission or active membership | Denied per lesson policy | Denied with policy reason if sufficient evidence |
| Nam's membership is disabled | Denied | Denied, no `used committed` |
| Nam attempts to re-delegate to Hoa | Denied per `canRedelegate=false` | No child grant, deny logged if configured |
| Two use requests and one revoke execute concurrently | Zero uses after committed revoke under linear order | Events match actual outcomes and commit order |
| Approval request retried with same `operationId`/payload | Not approved twice | No duplicate `used committed` event |
| Retry with same `operationId` but different payload | Conflict / rejected | Old event never legitimizes new action |
| Audit INSERT fails in grant creation transaction | Entire grant rolls back | No granted access lacking audit |
| Audit INSERT fails in approval transaction | Entire approval rolls back per mandatory audit policy | No fake committed outcome |
| Outbox pipeline delivers event twice | Business action executes once | Consumer deduplicates `eventId`, preserves investigation trace |
| Worker/OBO service uses spoofed Mai header | Denied when valid proof missing | Logs real caller and safe reason |
| Tenant A audit reader queries Tenant B events | 403/404 per policy | Leaks neither B events nor counts |
| Note field contains newlines/control chars | No log injection | Schema serializer escapes and bounds input |

### Additional Verifications

- **Source integrity:** actor, tenant, role, policy, scope, and delegator verified server-side; never rely on client-supplied `actAs`/roles.
- **Accurate before/after:** grant/update/revoke events record states and versions on mutations; never emit `committed` on rollbacks.
- **Accurate timing:** test boundaries at `validFrom`, `expiresAt`, time zones, clock shifts, and cross-service lag.
- **Accurate concurrency:** use real databases and transactions to verify locks, versions, revocation, and idempotency.
- **Accurate policy:** test RBAC, ABAC, object permissions, tenants, step-up checks, and policy updates post-grant.
- **Accurate audit reads:** lists, counts, searches, exports, and cross-tenant admin views all enforce scoping and read authorization.

## 13. Implementation Checklist

- [ ] Distinguish **real actor**, **delegator**, **delegatee**, **`onBehalfOf`/service caller**, and proven relationships.
- [ ] Grants include **action, resource/tenant scope, ABAC constraints, TTL**, re-delegation flag, and unique identifiers.
- [ ] Check permission to create delegations **separately** from permission to perform the action; allow delegating only within granted scope.
- [ ] On **every use**, verify actor–grant–action–resource–context, status, expiration, revocation, and source authority per policy.
- [ ] Emit `granted`, `used`, `revoked`, `denied`, and `expired` for **events that actually occurred**; separate allow decisions from business commits.
- [ ] Mutate grants/business state and write audit/outbox **atomically** in the same DB; use reconciliation workflows for external systems.
- [ ] Defend against races, retries, and replays; test concurrent revoke vs. use, TTL boundaries, and parent/child grants.
- [ ] Retain `policyVersion`, `grantVersion`, and `requestId`/`decisionId`/`operationId` for historical reconstruction.
- [ ] Protect audits against tampering/deletion and unauthorized reads; omit secrets, excess PII, and raw requests.
- [ ] Test HTTP, service, repository, background worker, and OBO paths directly across different tenants and principals.

### Self-Check

1. When Nam approves on Mai's behalf, who are `actor` and `onBehalfOf` in the audit? What is lost if only a single `userId` field is stored?
2. Why is a grant having `status=active` in the database insufficient to prove permission to use it?
3. Does Mai holding `expense.approve` automatically mean Mai is permitted to delegate `expense.approve` to anyone?
4. Why shouldn't you emit a `delegation.expired` event merely because `expiresAt` passed without an expiration-marking process having run?
5. When Mai revokes a grant at the same moment Nam approves, how should locking/transactions be structured?
6. Why must `delegation.used` with `outcome=committed` not be emitted while the business operation can still roll back?
7. If a system-privileged service acts based on an `X-On-Behalf-Of` header, where does the confused deputy risk arise?
8. To audit the delegation chain Mai → Nam → Hoa, what relationships, versions, and constraints must be stored?

**Takeaway:** Auditing delegation must prove **where authority originated, within what scope it was conferred, who actually exercised it, whether usage was valid at execution time, and what effects committed**. Storing only `grantId` or current roles is insufficient; you need server-enforced subject–action–resource–context policies, correlated event histories, and audit protection independent of delegated privileges.
