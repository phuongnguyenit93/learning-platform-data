# Resource state in authorization decisions

A user with the `document:update` permission is not necessarily allowed to edit **at all times**. They may edit a document while it is still a draft, but cannot edit it directly once approved or published. Similarly, someone with the `invoice:approve` permission can only approve an invoice awaiting approval, not re-approve an invoice that has already been paid. The difference lies in **resource state** — the current state of the resource itself at the time the system decides and enforces authorization.

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, authorization answers the question: **which subject may perform which action on which resource in which context?** Resource state is a key attribute in this model. It combines with RBAC, ABAC, object-level permissions, and tenant boundaries to enforce **the right person, the right action, the right object, at the right time**.

This lesson belongs to the **Resource (Supplement 2)** chapter, focusing on how to model states, use state to make decisions, control state transitions, and prevent vulnerabilities when state changes between the check step and the data write step.

## 1. Learning objectives

After this lesson, you can:

- Distinguish **resource state** from identity, role, action, HTTP request state, and client-asserted information.
- Explain why the same subject and action may receive an `ALLOW` or `DENY` decision when the resource is in different states.
- Build a **state machine** and a state-transition permission table tied to roles, owner, tenant, and ABAC conditions.
- Design server-side authorization checks for read, edit, approve, publish, archive, and soft-delete actions.
- Prevent **TOCTOU** (time-of-check to time-of-use) flaws using transactions, locks, conditional updates, and versioning.
- Test both authorization decisions and the final state of data, audit logs, and emitted tasks.

## 2. What is resource state?

**Resource state** is the set of values describing the **current condition of a business object** that the system uses to determine which actions remain valid or authorized. In workflow-driven applications, state is typically a finite set:

```text
Document.state ∈ {
  DRAFT,       // Draft
  IN_REVIEW,   // Pending review
  APPROVED,    // Approved
  PUBLISHED,   // Published
  ARCHIVED     // Archived
}
```

In another system, state may span multiple attributes: `status=ACTIVE`, `classification=CONFIDENTIAL`, `locked=true`, `legalHold=true`, `version=8`. Not every attribute belongs to the same state machine; model them properly according to business logic so policies remain clear.

| Attribute | Example | Role in authorization |
| --- | --- | --- |
| **Workflow state** | `DRAFT`, `IN_REVIEW`, `APPROVED` | Defines permitted actions and transitions |
| **Lifecycle state** | `ACTIVE`, `ARCHIVED`, `SOFT_DELETED` | Restricts read, edit, restore, delete |
| **Classification** | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL` | Controls who may view, export, or share data |
| **Lock / hold flag** | `locked=true`, `legalHold=true` | Blocks operations even when a role has normal permissions |
| **Owner and relationships** | `ownerId`, `projectId` | Determines permissions on the exact object |
| **Version** | `version=8`, ETag | Detects concurrent modifications for conditional updates |
| **Tenant scope** | `tenantId=tenant-A` | Security boundary for data and policies |

In an authorization context, many attributes in the table are **resource attributes** passed into ABAC evaluation. Workflow state is a special form because it also constrains **valid transition paths** and business side effects after each decision.

### How does resource state differ from other types of state?

- **Authentication state:** whether a login session is still active, or MFA has been completed. This describes the *subject/session*, not the document's state.
- **Request state:** whether an HTTP request is in flight, canceled, or timed out. This is *request* lifecycle state, not `document.state`.
- **UI state:** whether a button is disabled or a tab is open. The frontend can render based on resource state, but it is never the source of truth for decisions.
- **Authorization decision:** `PERMIT` or `DENY` is the *outcome of policy evaluation*, not a business state of the resource.
- **Resource state:** the state maintained and verified by the server from an authoritative data source, such as `DRAFT` or `APPROVED`.

State sent by the client (`"state": "DRAFT"` in the body) **does not prove the object is currently a draft**. The server must read the current state and only accept state transitions permitted by policy.

## 3. State participates in authorization decisions

A policy can be expressed generally as:

```text
Decision = Authorize(subject, action, resource, context)

ALLOW when simultaneously:
  subject is authenticated and has a valid tenant principal;
  subject is authorized for action via RBAC/grant;
  resource belongs to the allowed tenant and object scope;
  resource.state is compatible with action;
  other ABAC conditions are also valid.
If required conditions cannot be proven: DENY.
```

Example: Lan has the `editor` role in tenant A, is the owner of `doc-7`, and has `document:update`. When `doc-7.state = DRAFT`, policy permits content edits. If the document transitions to `IN_REVIEW`, the same edit request must be denied or require recalling back to `DRAFT` per workflow.

| Subject | Action | Resource | State | Outcome under example policy |
| --- | --- | --- | --- | --- |
| Lan, editor, owner in A | `document:update` | `doc-7` in A | `DRAFT` | `ALLOW` |
| Lan, editor, owner in A | `document:update` | `doc-7` in A | `IN_REVIEW` | `DENY` |
| Minh, approver in A | `document:approve` | `doc-7` in A | `IN_REVIEW` | `ALLOW` if not creator and conditions are met |
| Minh, approver in A | `document:approve` | `doc-7` in A | `APPROVED` | `DENY` for re-approval |
| Lan, admin in A | `document:read` | Tenant B document | Any | `DENY` due to different tenant |
| Unauthorized service | `document:publish` | `doc-7` in A | `APPROVED` | `DENY` due to missing permission, despite valid state |

**State is a necessary condition, not automatically sufficient.** A document being in `DRAFT` does not mean any user can edit it. Conversely, an `admin` role does not implicitly bypass state, tenant boundaries, audit requirements, or separation-of-duties rules.

## 4. State machines and valid state transitions

A document can move through a lifecycle:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Create
    DRAFT --> IN_REVIEW: Submit
    IN_REVIEW --> DRAFT: Request changes
    IN_REVIEW --> APPROVED: Approve
    APPROVED --> PUBLISHED: Publish
    APPROVED --> DRAFT: Reopen (if policy allows)
    PUBLISHED --> ARCHIVED: Archive
    ARCHIVED --> PUBLISHED: Restore (if permitted)
```

Each arrow is a **transition** that must be explicitly defined. Example:

| Action | Source state | Target state | Illustrative permissions and constraints |
| --- | --- | --- | --- |
| `document:create` | Does not exist | `DRAFT` | Member permitted to create in tenant; server initializes state |
| `document:update` | `DRAFT` | `DRAFT` | `editor`; owner or granted `edit` |
| `document:submit` | `DRAFT` | `IN_REVIEW` | `editor`; owner; content meets criteria |
| `document:request_changes` | `IN_REVIEW` | `DRAFT` | `reviewer`; return reason provided |
| `document:approve` | `IN_REVIEW` | `APPROVED` | `approver`; not the creator; not locked |
| `document:publish` | `APPROVED` | `PUBLISHED` | `publisher`; release requirements met |
| `document:archive` | `PUBLISHED` | `ARCHIVED` | `admin` or `archive` permission; no legal hold |
| `document:restore` | `ARCHIVED` | `PUBLISHED` | `restore` permission and recovery conditions |

This table is an **illustrative policy**, not a default specification for every application. Many organizations require two approvers or mandate that `PUBLISHED -> DRAFT` creates a **new version** rather than editing a published version. The crucial part is keeping the state machine from degrading into scattered `if/else` chains that are hard to audit.

### Valid state and operation authority are two separate questions

When receiving an approval request:

1. **Is the transition valid in business logic?** Does the model permit `IN_REVIEW -> APPROVED`?
2. **Is the actor authorized to execute this transition on the exact object?** Does the actor hold the `approver` role in the document's tenant, is not the author, and has not had permissions revoked?

If either is missing, the server does not execute the transition. It may return `403` when the actor lacks permission and `409` when object state conflicts with the request, while accounting for **state disclosure risks**: someone without permission to view the document must not receive a message saying “document is currently APPROVED”.

### Do not equate state with visibility

`PUBLISHED` usually describes a **released** workflow state; it does not automatically mean **anyone on the Internet can read it**. A published document can still have `visibility=TENANT_ONLY` or `classification=CONFIDENTIAL`. Read decisions must evaluate **both state and access policies**, never inferring that `state === "PUBLISHED"` means public.

## 5. Evaluating resource state across RBAC, ABAC, and object-level controls

Within a single request, each control layer answers a different question:

| Layer | Question | Example |
| --- | --- | --- |
| Authentication | Who is acting? | Verified identity in session/token |
| Tenant authorization | Does the actor have active standing in that tenant? | `membership.tenantId === document.tenantId` |
| RBAC | Does the role in the tenant permit the action? | `approver` may invoke `document:approve` |
| Object-level | Is this specific object within permitted scope? | Only allowed to view documents of assigned projects |
| ABAC / resource state | Do the object's current attributes satisfy policy? | `state=IN_REVIEW`, `locked=false` |
| Transition validation | Is moving from source state to target state allowed? | Only `IN_REVIEW -> APPROVED` |
| Enforcement | Does the actual operation preserve these conditions? | `UPDATE` checks `tenantId`, `state`, `version` |

For sensitive documents, **separation of duties (SoD)** can be added: the document creator **cannot self-approve**, even if they hold the `approver` role. This depends on a resource attribute such as `createdByPrincipalId`. Corresponding policy:

```text
ALLOW document:approve when:
  subject.tenantId == document.tenantId
  subject.membershipStatus == active
  subject.roles contains approver
  document.state == IN_REVIEW
  document.createdByPrincipalId != subject.principalId
  document.locked == false
  document.legalHold == false (if required by policy)
Otherwise: DENY
```

In models requiring multi-step approvals, `approvals` can be a separate relation. The `APPROVED` state is reached only when enough valid, distinct-actor approvals exist and organizational rules are met. Never let clients send `approved=true` in place of server verification.

## 6. Separating state fields from content update APIs

Suppose an API allows an editor to update a title:

```http
PATCH /api/tenants/tenant-A/documents/doc-7
Content-Type: application/json

{
  "title": "Access Control Procedure",
  "state": "APPROVED",
  "tenantId": "tenant-B"
}
```

If code accepts the entire body and writes it directly to the entity (mass assignment), an editor can self-promote the state to `APPROVED` or move the object to another tenant. Safe design:

- **Content updates** accept only an allowlist of editable fields such as `title`, `body`; verify current state and permissions before writing.
- **Business transitions** use dedicated actions such as `POST /documents/:id/submit` or `POST /documents/:id/approve`; the server determines the target state per policy.
- **Tenant and owner** are separately governed attributes; disallow changing them through a general update API without dedicated actions and policies.
- **Target state** must never be taken unconditionally from the client; every transition value must be checked against the source state and authenticated action.

Splitting endpoints is not a strict requirement of REST, but **separating permissions by action and field allowlists** is a core design requirement. If an API uses `PATCH` for state transitions too, the system must still identify the transition, authorize it, and protect against concurrent updates equivalently.

## 7. Server-side implementation example: approving a document

Consider the API:

```http
POST /api/tenants/tenant-A/documents/doc-7/approve
Authorization: Bearer <valid-token>
If-Match: "8"
```

Goal: only a principal with the `approver` role **active in the exact tenant**, and who is not the document creator, may transition `IN_REVIEW -> APPROVED`. The request must operate on the document version expected by the client. The TypeScript code below illustrates transactions and policy enforcement points; exact transaction, repository, and exception APIs depend on the framework.

```ts
type DocumentState =
  | "DRAFT" | "IN_REVIEW" | "APPROVED" | "PUBLISHED" | "ARCHIVED";

type Principal = {
  id: string;
  tenantId: string;
  role: "viewer" | "editor" | "approver" | "publisher" | "admin";
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  state: DocumentState;
  version: number;
  createdByPrincipalId: string;
  locked: boolean;
};

function canApprove(p: Principal, d: Document): boolean {
  return p.active &&
    p.tenantId === d.tenantId &&
    p.role === "approver" &&
    d.createdByPrincipalId !== p.id &&
    !d.locked &&
    d.state === "IN_REVIEW";
}

async function approveDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req); // 401 if unauthenticated
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const expectedVersion = parseRequiredIfMatch(req.headers["if-match"]);

  const result = await database.transaction(async tx => {
    // Read and lock membership / resource in a consistent order.
    // Role info is never taken from client-sent body or headers.
    const principal = await tx.principals.findActiveForUpdate({
      tenantId, actorId: actor.id
    });
    if (!principal || principal.role !== "approver") {
      throw new ForbiddenError();
    }

    // Query exact object and scope by tenant in the same query.
    const doc = await tx.documents.findByIdForUpdate({
      id: documentId, tenantId
    });
    if (!doc) throw new NotFoundError();

    // Avoid disclosing object details to unauthorized callers.
    if (doc.createdByPrincipalId === principal.id) {
      throw new ForbiddenError();
    }
    if (doc.version !== expectedVersion) {
      throw new PreconditionFailedError(); // 412, per If-Match contract
    }
    if (!canApprove(principal, doc)) {
      throw new ConflictError(); // 409, after access control checks
    }

    // CAS: require the DB to still observe the expected state/version/tenant.
    const updated = await tx.documents.updateIfCurrent({
      id: documentId,
      tenantId,
      expectedVersion,
      fromState: "IN_REVIEW",
      toState: "APPROVED",
      approvedByPrincipalId: principal.id
    });
    if (!updated) throw new ConflictError();

    // Write durable event/outbox in the same transaction.
    await tx.outbox.insert({
      tenantId,
      resourceId: documentId,
      actorId: actor.id,
      action: "document:approve",
      fromState: "IN_REVIEW",
      toState: "APPROVED",
      newVersion: updated.version
    });

    return { id: updated.id, state: updated.state, version: updated.version };
  });

  // Return success only after the transaction has committed.
  return res.status(200).json(result);
}
```

Key highlights of the example:

1. **Authentication** identifies `actor`; the server looks up the principal/role in the tenant itself and never trusts `role` from the client.
2. **Tenant-bound lookup** prevents using a `documentId` from another tenant.
3. **Object-level/ABAC** checks author, state, lock, and functional permissions.
4. **Pessimistic locking** or an equivalent mechanism stabilizes read data inside the transaction. Locking strategy and isolation level must suit the database, including concurrent membership revocation.
5. **CAS (compare-and-swap)** on state/version prevents writing based on stale data; a successful update must increment the version.
6. **Outbox in the same transaction** ensures events requiring processing are durably saved alongside the state change, avoiding “approved without a corresponding event”.

`findActiveForUpdate`, `findByIdForUpdate`, and `updateIfCurrent` are **illustrative contracts**, not default ORM APIs. When applying in practice, verify that they genuinely lock/condition the rows properly and that the transaction uses a single database connection.

### Conditional updates directly at the database

Example PostgreSQL statement expressing the core invariants. Production systems must use parameterized queries and may need to lock membership before updating:

```sql
UPDATE documents AS d
SET state = 'APPROVED',
    approved_by_principal_id = :actor_principal_id,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :tenant_id
  AND d.state = 'IN_REVIEW'
  AND d.version = :expected_version
  AND d.locked = FALSE
  AND d.created_by_principal_id <> :actor_principal_id
  AND EXISTS (
    SELECT 1
    FROM tenant_principals AS p
    WHERE p.id = :actor_principal_id
      AND p.tenant_id = d.tenant_id
      AND p.status = 'active'
      AND p.role = 'approver'
  )
RETURNING d.id, d.tenant_id, d.state, d.version;
```

The statement above demonstrates **defense in depth**: the database also requires matching tenant, state, version, and role/membership at the exact moment of update. When the returned row count is `0`, the server must distinguish permission errors, non-existent objects, or conflicts in a safe check order; **do not return detailed state to an actor who lacks view permission**. If permission revocation runs concurrently, transaction design must clearly specify the desired consistency, isolation level, and related locks/rows; a single `EXISTS` in SQL alone does not automatically guarantee every immediate-revocation rule.

## 8. Why is TOCTOU especially dangerous with resource state?

**Time-of-check to time-of-use (TOCTOU)** occurs when the system checks at time `t1` but executes at `t2` while data can change.

Example with two requests:

```text
At t1:
  Request A reads document.state = DRAFT.
  Policy allows the editor to update.

At t2:
  Request B transitions document.state = IN_REVIEW.

At t3:
  Request A runs UPDATE documents SET body = ... WHERE id = doc-7;
  => Content of the pending-review document is altered outside the workflow.
```

When the UPDATE statement constrains only `id`, the authorization decision based on `state=DRAFT` has **expired**. Common protective techniques:

| Technique | How it protects | Notes |
| --- | --- | --- |
| **Conditional update** | `UPDATE ... WHERE id=? AND tenant_id=? AND state='DRAFT'` | Ensures state is still valid at write time; check affected row count |
| **Optimistic locking** | `WHERE version=?` and increment `version` | Detects concurrent updates; suits many API scenarios |
| **Transaction + row lock** | Lock resource while reading/checking then write in same transaction | Lock in consistent order; manage deadlocks and performance |
| **Database constraint / trigger** | Enforces data-level invariants when needed | Cannot replace full actor/tenant policy if DB lacks trusted context |
| **Idempotency key** | Prevents retries from producing duplicate side effects | Does not replace checking current state and permissions |

For HTTP requests with preconditions like `If-Match`, `412 Precondition Failed` can be returned when the client-supplied ETag/version no longer matches. Without preconditions, when a transition is no longer valid, `409 Conflict` is typically appropriate. However, **which status code is returned matters less than preventing wrong writes and preventing unauthorized information leakage**.

## 9. State in read, list, and export APIs

State-based authorization is not only for updates. A read policy might specify:

- **Draft:** only the owner and editorial group may view.
- **In review:** owner, reviewer, and approver may view within tenant scope.
- **Published:** members within the tenant may view according to visibility and classification.
- **Archived:** perhaps only auditor/admin may read, with no edits allowed.
- **Soft-deleted:** normal APIs must not list it; only users with appropriate restore/audit permissions may view.

Example list query for members authorized to view published documents in a tenant:

```sql
SELECT id, title, published_at
FROM documents
WHERE tenant_id = :tenant_id
  AND state = 'PUBLISHED'
  AND visibility = 'TENANT'
  AND deleted_at IS NULL
ORDER BY published_at DESC
LIMIT :page_size;
```

This is only **part of the read policy**. The server must first verify the caller has standing in the tenant; the query may need further filtering by classification, ACL, group, or project. `visibility = 'TENANT'` does not permit skipping membership checks. Across pagination, count, search, export, and caching, **tenant + state + object-permission** conditions must be consistent. If a list filters properly while a `count` API counts private/archived documents too, information can still leak.

### Hiding resource state upon denial

An actor without permissions on `doc-7` must not learn from an API message that the object is “pending approval by the director”. When someone is not allowed to know an object exists, the server may return `404` instead of `403` per policy. Where a user already has view rights but is not allowed to perform the transition, the server may return `403` or `409` with enough information for the client to fix the workflow.

Error code design must consider the **threat model and metadata-disclosure rules**, not merely an HTTP status table.

## 10. A state machine alone does not guarantee data security

Some common pitfalls:

**Document state transitions properly, but permissions are wrong.** A service might allow any user to call `POST /approve` from `IN_REVIEW` to `APPROVED`. The state machine is valid, yet missing role, owner, and tenant checks: still Broken Function Level Authorization.

**Right role, wrong resource.** A reviewer authorized in tenant A requests approval of a tenant B document. If code fetches the document by ID first and skips `tenantId`, that is Broken Object Level Authorization (BOLA/IDOR) or a cross-tenant flaw.

**Reading state from the client.** The API accepts `currentState=DRAFT` from the request body and permits editing, while the DB holds `PUBLISHED`. Clients can tamper with input fields; the source of truth must be server data.

**Authorizing based on stale cached state.** A policy cache or object cache continues treating a document as `DRAFT` after approval; editors can still modify it. Caches need a version/invalidation strategy and TTL proportional to risk. For sensitive operations, re-check state right at write time.

**Ignoring state in background processing.** A worker consumes a `publish(documentId)` message minutes later, by which time the document has been recalled or locked. The job must re-verify required conditions, or use tightly bound time-limited and state/version-bound authorization, depending on design.

**Uncontrolled admin commands altering state.** Internal endpoints, consoles, or migrations might bypass every policy. Exception operations require dedicated permissions, justifications, auditing, and corresponding controls—do not treat `admin` as a blanket right to change state arbitrarily.

## 11. Complex state scenarios

### Soft delete, restore, and legal hold

`SOFT_DELETED` is often a state or flag indicating a resource no longer appears in normal access while the record persists. Delete and restore permissions are **two distinct actions**. If a resource has `legalHold=true` due to legal requirements, policy can deny deletion even when the actor has the `admin` role. Upon restoration, do not restore old sharing permissions by default if they were revoked.

### Versioning and immutability after publishing

For released documents, editing the same record directly can break integrity or audit trails. Designs typically create a **new version in DRAFT**, keeping the `PUBLISHED` version immutable; policies must bind permissions and states to the **exact version**. A logical document with multiple versions may have different states; never use the state of a new version to authorize editing a published version.

### Time-conditioned state transitions

For example, a campaign may only be activated after `effectiveAt`, or an approval ticket expires after `expiresAt`. This is **context/time-based ABAC combined with resource state**. Use the server clock or a trusted time source, accounting for time zones, clock skew, and delayed events. Never trust a client-sent `now`.

### Parent resource constraints

A task may have `state=READY` while its parent project is `ARCHIVED`, meaning edit operations may still be forbidden. Policies must consider related resources too:

```text
ALLOW task:update when:
  task.tenantId == project.tenantId
  task.projectId == project.id
  project.state == ACTIVE
  task.state IN {TODO, IN_PROGRESS}
  actor has permission to update task in project
```

When updating, verify the project/task relationship and state within the same consistent request. It is insufficient for a client to send a valid `projectId` if the task actually belongs to a different project.

### Multi-person approvals and separation of duties

If rules require “two independent people must approve”, counting two approve requests from the same principal does not satisfy the condition. Store approval records tied to actor, tenant, resource version, and approval status. Duplicate submissions should be blocked using an appropriate unique constraint. Transitioning `IN_REVIEW -> APPROVED` occurs only when the approval threshold is met for the exact object and version; if content changes, prior approvals may need to be invalidated.

## 12. Auditing state changes

Every significant transition should emit a trace event: who acted, under what standing in the tenant, what action, which object and version, before/after state, decision outcome, and corresponding reason.

```json
{
  "eventType": "resource_state_transition",
  "tenantId": "tenant-A",
  "actorId": "user-17",
  "tenantPrincipalId": "principal-A-17",
  "action": "document:approve",
  "resourceType": "document",
  "resourceId": "doc-7",
  "fromState": "IN_REVIEW",
  "toState": "APPROVED",
  "previousVersion": 8,
  "newVersion": 9,
  "decision": "PERMIT",
  "correlationId": "request-523"
}
```

Audits should be recorded according to compliance and practical consistency requirements: same transaction, durable outbox, or an equivalent reliable mechanism. On denial paths, log `DENY`, reason code, and failed condition at a controlled level. Never place tokens, secrets, or sensitive content in logs. **Auditing only aids traceability**; it does not replace enforcement.

### Obligations accompanying decisions

A policy may return `PERMIT` with mandatory obligations, such as “record audit before accepting approval” or “apply watermark before publishing”. If a mandatory obligation fails, the PEP must handle it under a safe contract, potentially rolling back or withholding the resource. Never merely set `state=PUBLISHED` and skip the required protective action.

## 13. State-based authorization test matrix

Prepare illustrative data:

- Tenant A has Lan (editor, owner), Minh (approver, not owner), Hoa (publisher), and Nam (viewer).
- Tenant B has document `B-1` and independent principals; Lan has no membership in tenant B.
- In tenant A, document `A-1` starts in `DRAFT`, with `version=4` and `locked=false`.

| Test case | Condition or operation | Expected |
| --- | --- | --- |
| Valid update | Lan edits `A-1` while `DRAFT`, matching version | Update succeeds, version increments |
| Insufficient role | Nam calls `document:update` on `A-1` | `DENY`; content unchanged |
| Wrong state | Lan edits when `A-1` is already `IN_REVIEW` | Direct edit disallowed |
| Valid submit | Lan submits `DRAFT -> IN_REVIEW` | Transition succeeds, proper audit |
| Self-approval | Lan also holds approver role but is author | `DENY` if SoD policy requires |
| Valid approve | Minh approves `IN_REVIEW -> APPROVED` | Transitions exactly once, version increments |
| Duplicate approve | Calling approve again when already `APPROVED` | No duplicate transition or duplicate side effects |
| Premature publish | Hoa publishes document still in `DRAFT` | Denied due to invalid state |
| Valid publish | Hoa publishes `APPROVED` document | `PUBLISHED`, release obligations executed |
| Cross-tenant | Lan uses tenant B document ID with tenant A URL | Tenant B document neither exposed nor modified |
| Client-forged state | Body sends `state=DRAFT` when DB is `PUBLISHED` | Server uses DB state, denies edit |
| Mass assignment | PATCH sends `state=APPROVED`, `tenantId=B` | No unauthorized state/tenant modification |
| Version conflict | Two requests with same expectedVersion | Only one write succeeds; other gets conflict/precondition |
| Lock/legal hold | Approver/admin acts while `locked=true` or `legalHold=true` | Blocked per policy |
| Revoked membership | Revoke permission before write operation | Does not execute per permission-validity requirements |
| List/export/count | Viewer queries tenant A | Returns only data and counts in permitted state/scope |
| Stale cache | State changes while cache still holds DRAFT | Stale cached state must not permit writes |
| Background worker | Publish job runs after resource is archived/locked | Re-evaluates, does not publish against policy |
| Audit/outbox failure | Partial state write succeeds then outbox fails | Rollback or consistency mechanism per contract |

### Testing race conditions

A meaningful integration test:

1. Two requests read the same document in `DRAFT` with `version=4`.
2. The first request executes `submit`, transitioning to `IN_REVIEW` and incrementing version to `5`.
3. The second request attempts `update body` conditioned on `state=DRAFT`, `version=4`.
4. **Expected:** the second request fails to update and the pending-review content is not altered. Verify response, state, and version in the DB.

Also test **membership revocation** and **parent project changes** concurrently with write operations. If permissions are revoked while a transaction is in flight, the system must clearly define at which point permissions are considered effective; tests must follow that contract.

### Property-based testing rather than endpoint-only checks

For each transition, combine value groups:

```text
subject role: editor | approver | publisher | viewer
tenant: same | different | no membership
resource state: DRAFT | IN_REVIEW | APPROVED | PUBLISHED | ARCHIVED
ownership: owner | other | delegated
flags: locked | unlocked | legalHold
version: current | stale
```

It is unnecessary to run the full Cartesian product if too large; select boundary cases likely to expose vulnerabilities and use property-based tests when suitable. Always include at least one `ALLOW` case and `DENY` cases for every required condition.

## 14. Checklist when designing resource-state-based policies

- Where is resource state stored by the **server** and from what trusted source is it read? Can clients tamper with state or tenant?
- Does every action have an explicit list of **source/target states**? Does the state machine default to deny for unknown states?
- Does the policy combine **subject, action, resource, context**, tenant role, object permission, owner, and related attributes?
- Are SoD rules, legal holds, classifications, parent resources, and document versions evaluated at the right enforcement points?
- Do content update endpoints use field allowlists and separate authorization for transitions?
- Do write statements verify **tenant + resource ID + current state + version** and other necessary constraints?
- Do transactions and locks prevent race conditions, including concurrent permission and state changes?
- Do list, search, count, export, cache, and background worker paths apply state policies consistently?
- Do audit/outbox logs record actor, tenant, action, before/after state, version, and outcome as committed?
- Does the test suite verify **no side effects** on denial, stale state, cross-tenant IDs, missing roles, or concurrent writes?

## Summary

**Resource state** is an essential resource attribute that alters authorization conditions according to **timing and business lifecycle**. An actor with an appropriate role may be allowed to edit `DRAFT` yet forbidden to edit `APPROVED`; a transition with a valid state must still check role, tenant, owner, and object-level permissions. To implement safely, model the state machine explicitly, evaluate permissions on the server, use actual database state, execute conditional updates with state/version inside proper transactions, and verify outcomes along with audit logs. Thus, RBAC, ABAC, and object-level authorization rules remain respected even when resources change while multiple requests are in flight.
