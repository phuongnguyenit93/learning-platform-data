# Object State Checks in Object-Level Authorization

## 1. Why Does an Object's State Determine Access Permissions?

**Object-level authorization** determines whether a subject may perform an action on **a specific object**. A critical part of that decision is **object state**: the object's current state in its business lifecycle.

For example, the same user with role `editor`, same action `document:update-content`, and same document `D42` can receive different decisions:

```text
Document D42 is draft:
  editor is owner, same tenant => may be allowed to edit content.

Document D42 is published:
  still editor and owner => cannot edit via normal update action.

Document D42 is deleted:
  cannot read/edit via normal APIs.
```

Therefore, `can(subject, action, resource, context)` cannot be replaced by "subject has role `editor`." Role-based permissions generally describe **capability to perform an action type**, while object-level policy must inspect **the state of the exact record being accessed**.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, object state checks tie together **RBAC/ABAC, ownership or ACLs, tenant boundaries, server-side enforcement, policy management, and BOLA/IDOR testing**.

**Core principle:** an action is executed only with a valid final `PERMIT` decision computed from **the real resource, current state, and verified scope**. If no rule matches or state cannot be verified, access must not be granted.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **object state**, **permission**, **role**, **resource ownership**, and **workflow transitions**.
2. Design a testable **action × object state × subject × tenant** matrix.
3. Read object state from trusted sources rather than relying on client-asserted state.
4. Authorize **read, update, state-transition, export, and restore** operations under separate policies.
5. Prevent **time-of-check to time-of-use (TOCTOU)** with conditional updates and appropriate consistency controls.
6. Test both denial decisions and database state after denied requests.

## 2. What Is Object State? Not Every Attribute Is State

In a document management application, an object may contain:

```text
Document {
  id, tenantId, ownerId, createdBy,
  status, classification, version,
  content, createdAt, updatedAt
}
```

Where:

- `status`: **workflow state** such as `draft`, `in_review`, `published`, `archived`, `deleted`.
- `classification`: sensitivity level such as `internal` or `restricted`, which affects permissions without necessarily being a workflow step.
- `tenantId`: data ownership boundary; a scope attribute, not a lifecycle state.
- `ownerId`, `createdBy`: subject–object relationships used in ownership and separation-of-duties policies.
- `version`: record version for detecting concurrent updates; not synonymous with policy version.

**Object state** can be broader than a single enum field. An invoice can have `status=pending`, `locked=true`, `amount`, `approvalDeadline`; a ticket can have `status=open` while under `legalHold`. Real policies can combine multiple states/attributes to decide whether an operation is allowed.

| Attribute | Role in authorization | Example |
| --- | --- | --- |
| Workflow state | Action/transition condition | Only edit document in `draft` |
| Ownership/assignment | Condition on the exact object | Editor edits only their own documents |
| Tenant scope | Data partitioning guardrail | Never touch another tenant's document |
| Classification | Data security condition | `restricted` requires ACL and MFA |
| Retention/legal hold | Delete/archive blocking condition | Do not delete objects under compliance hold |
| Version | Consistency between check and write | Write only if version has not changed |

A request can lack permission even when **every state condition passes**. Conversely, having the right role when the object is in a disallowed state must be denied.

## 3. Document Lifecycle Example and Protected States

Suppose the system has five states:

| State | Business meaning | Actions typically needing dedicated rules |
| --- | --- | --- |
| `draft` | Draft being authored | Restricted read, content update, submit for review |
| `in_review` | Undergoing review | Read by reviewer, approve or return for changes |
| `published` | Released | Policy-based read, export, move to archive |
| `archived` | Out of active workflow | Read by archive-authorized roles; no normal edits |
| `deleted` | Soft-deleted or marked inaccessible | Hidden from normal APIs; restore needs dedicated policy |

Illustrative state transition diagram:

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> in_review: submit-review
    in_review --> draft: request-changes
    in_review --> published: publish
    published --> archived: archive
    archived --> published: restore-publication (dedicated policy)
    draft --> deleted: delete (dedicated policy)
    archived --> deleted: delete (dedicated policy)
```

Edges represent **business transition possibilities**, not automatic permissions. Each transition requires an action, actor, state constraints, scope, data conditions, and auditing. This lesson's illustrative evaluator **does not grant** `document:delete` or `document:restore-publication`; those edges require separate policies if supported by the product.

### Two Questions That Must Never Be Merged

1. **Is the transition valid?** For instance, is `draft → published` forbidden because it must go through review?
2. **Is this subject allowed to perform that valid transition?** For instance, a `reviewer` can publish, yet cannot self-approve a document they created.

A pure business state machine might report "transition valid" while the PDP must still return `DENY` due to wrong subject/tenant. Conversely, a role holding `publish` permission must still not execute if the state machine disallows `archived → published` directly.

## 4. From Business Requirements to an Action × State Matrix

Suppose the product has tenant-scoped roles: `viewer`, `editor`, `reviewer`, `tenant_admin`, `auditor`. Illustrative rules:

1. Every action requires **active** membership in the current server-verified tenant.
2. The real object must belong to that tenant; never apply `tenant_admin@T1` to a `T2` object.
3. `draft` documents may only be read by their `editor` owner or a `tenant_admin` with appropriate business authority. Here, admins **cannot edit draft content on the owner's behalf**.
4. An `editor` owning a document may perform `update-content` or `submit-review` when state is `draft`.
5. A `reviewer` may read `in_review` documents in the same tenant; may `publish` with valid MFA and **when not the document's creator**.
6. `published` documents classified `internal` may be read by members with valid roles. For `restricted`, only users with a read ACL and MFA are permitted.
7. `tenant_admin` may `archive` `published` documents; cannot automatically delete or restore documents.
8. `auditor` may read `archived` documents in the same tenant, subject to sensitive data conditions if applicable.
9. State `deleted` never returns content via normal APIs.
10. Unlisted actions are **denied by default**.

### State and Action Matrix

| Action | `draft` | `in_review` | `published` | `archived` | `deleted` |
| --- | --- | --- | --- | --- | --- |
| `document:read` | Owner editor or admin | Reviewer or admin | Authorized member by classification/ACL/MFA | Auditor or admin; check classification | No |
| `document:update-content` | Owner editor | No | No | No | No |
| `document:submit-review` | Owner editor | No | No | No | No |
| `document:publish` | No | Non-creator reviewer, MFA | No | No | No |
| `document:archive` | No | No | Tenant admin | No | No |
| `document:delete` | **Not granted** | **Not granted** | **Not granted** | **Not granted** | **Not granted** |

Each "permitted" cell still depends on **same tenant, active membership, and valid data**. The state matrix does not replace checks for **ownership, relationships, classification, permissions, and context**.

### Separating Read, Update, and State Transition

`document:update-content` should not implicitly allow changing `status` to `published`. Publishing can trigger audits, notifications, PDF generation, and public exposure; it is a **separate sensitive action** with its own preconditions.

Likewise, `document:read` does not automatically grant `document:export` or attachment access; those data paths need corresponding policies and object state checks.

## 5. Specifying Policy by Subject – Action – Resource – Context

An object-level authorization request takes the form:

```text
can(subject, action, document, context)
```

| Component | Facts to verify | Trusted source |
| --- | --- | --- |
| Subject | ID, membership role and active status in tenant | Authenticated session + membership/IAM store |
| Action | `document:publish`, `document:update-content`, ... | Server-side route and service method |
| Resource | Document ID, `tenantId`, `status`, `ownerId`, `createdBy`, `classification`, `version` | Authoritative database/resource service |
| Context | Active tenant, MFA, session, timestamp if policy requires | Trusted server/session/IdP |
| Policy | Active rules, combining semantics, version | Governed and published policy release |

A **conceptual YAML policy** (not a ready-made syntax for a specific engine):

```yaml
policyId: document-object-state
version: 1
defaultEffect: DENY
scope: tenant

globalConstraints:
  - membership.active == true
  - membership.tenantId == verifiedActiveTenantId
  - document.tenantId == verifiedActiveTenantId
  - document.status in [draft, in_review, published, archived, deleted]

rules:
  - id: allow-owner-edit-draft
    effect: PERMIT
    action: document:update-content
    when:
      - membership.role == editor
      - document.status == draft
      - document.ownerId == subject.id
      - proposedChange.fields == [content]

  - id: allow-owner-submit-review
    effect: PERMIT
    action: document:submit-review
    when:
      - membership.role == editor
      - document.status == draft
      - document.ownerId == subject.id

  - id: allow-independent-publish
    effect: PERMIT
    action: document:publish
    when:
      - membership.role == reviewer
      - document.status == in_review
      - document.createdBy != subject.id
      - context.mfaVerified == true

  - id: allow-admin-archive
    effect: PERMIT
    action: document:archive
    when:
      - membership.role == tenant_admin
      - document.status == published

  # read rules by state/classification are defined separately.
```

**Semantics warning:** `globalConstraints` in this example must be enforced by the engine as mandatory guardrails for every rule, not rules that can be bypassed whenever another rule returns `PERMIT`. If `tenantId`, `status`, or membership is missing due to a PIP error, never default the condition to true.

## 6. Where to Read State From? Preventing Object State Spoofing

Clients can alter `documentId`, `status`, `ownerId`, `tenantId`, and `role` in URLs or JSON. Those are **never proof** of the resource's real state.

### Counterexample: Trusting Client-Sent State

```ts
// INSECURE: client self-asserts that the document is a draft.
async function unsafeUpdate(req: Request) {
  const body = await req.json();
  if (body.status === "draft") {
    return db.document.update({
      where: { id: body.documentId },
      data: { content: body.content },
    });
  }
}
```

A caller can send `status="draft"` even when the record is already `published`, or change the ID to edit someone else's document.

### Requirements for Fact Sources

| Attribute | Source to use | If impossible to verify |
| --- | --- | --- |
| `subject.id` | Signature- and validity-verified token/session | No trusted subject; stop |
| `membership.role`, `active`, `tenantId` | Scoped membership store | Do not grant; distinguish absence from timeout |
| `document.status` | Authoritative database/resource store | Evaluation error; never substitute body state |
| `document.ownerId`, `createdBy` | Trusted record/relationship | Do not guess ownership |
| `document.tenantId` | Real record matched against verified tenant | Never return cross-tenant data |
| `document.classification` | Server-managed metadata | Never default to `internal` |
| `document.version` | DB/concurrency-control version | Do not write when state changed |
| `context.mfaVerified` | Verified session/IdP state | Never trust client-asserted MFA flags |

Specifically, **a successful lookup returning no document** differs from **a DB timeout**. The first can return `404`; the second is an operational/evaluation failure, still refusing execution while logging accurately.

Illustrative object-read query:

```sql
SELECT id, tenant_id, owner_id, created_by,
       status, classification, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

`:verified_tenant_id` is the server-verified tenant for the subject, never a parameter the client gets to choose arbitrarily. Even if IDs are globally unique, **tenant scope reconciliation** is still required; hard-to-guess IDs do not replace authorization.

## 7. Where State Checks Fit in PEP–PIP–PDP

The **PEP (Policy Enforcement Point)** enforces decisions at the API/service. The **PIP (Policy Information Point)** supplies current state and attributes. The **PDP (Policy Decision Point)** combines RBAC/ABAC/ACL rules to compute a decision. The **PAP (Policy Administration Point)** manages policy versions and change approvals.

```mermaid
flowchart TD
    A["Client requests action on document ID"] --> B["PEP authenticates user and tenant"]
    B --> C["PIP loads membership and real document in tenant"]
    C --> D{"Are state and attributes trustworthy?"}
    D -->|No / error| E["Do not execute; evaluation error / appropriate 404"]
    D -->|Yes| F["PDP evaluates role, action, tenant, owner, state, context"]
    F --> G{"Valid final decision PERMIT?"}
    G -->|No| H["PEP blocks action and audits"]
    G -->|Yes| I["Verify preconditions at execution time"]
    I --> J{"Still valid?"}
    J -->|No| K["Do not write; appropriate conflict/denial"]
    J -->|Yes| L["Execute action within exact scope"]
    E --> M["Log evaluation error appropriately"]
    K --> M
    L --> N["Audit outcome"]
```

The flow may be condensed or distributed across services. Some PDPs query PIP attributes themselves. Regardless, **object state provides security only when the PEP genuinely blocks all execution paths lacking a valid `PERMIT`**.

### Denial and Evaluation Error Rules

| Situation | Meaning | PEP behavior |
| --- | --- | --- |
| `editor` tries to edit `published` | Known disallowed state | `DENY`, do not write |
| `reviewer` tries to publish own document | Fails SoD condition | `DENY`, do not write |
| `tenant_admin@T1` edits T2 document | Cross-tenant violation | `DENY` or non-disclosing response; do not write |
| Document lookup returns not found | No object in lookup scope | Reveal no data; typically `404` |
| PIP timeout, cannot read status | Cannot evaluate state reliably | Evaluation error, do not execute |
| Unknown status from bad data/schema drift | Policy does not recognize state | Do not grant; report data error |
| Policy returns `NOT_APPLICABLE` | Rule does not apply | Check other rules; without final `PERMIT`, block |
| Engine returns `INDETERMINATE` | Unable to conclude due to error | Block execution and record evaluation error |

**Default deny** does not mean every failure must return `403`. The API may choose `401`, `403`, `404`, `409`, or `500`/`503` depending on cause and contract, as long as no branch executes the action without a valid final `PERMIT`.

## 8. TypeScript Example: Defining Objects, Actions, and Decisions

The example below focuses on **state rules and access permissions**; it is framework-independent illustrative code.

```ts
type Role = "viewer" | "editor" | "reviewer" | "tenant_admin" | "auditor";
type DocumentStatus =
  | "draft"
  | "in_review"
  | "published"
  | "archived"
  | "deleted";
type Classification = "internal" | "restricted";

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  status: DocumentStatus;
  classification: Classification;
  version: number;
  readerAclIds: readonly string[];
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type DocumentAction =
  | "document:read"
  | "document:update-content"
  | "document:submit-review"
  | "document:publish"
  | "document:archive";

type AuthorizationInput = {
  subjectId: string;
  activeTenantId: string;
  membership: Membership | null;
  document: Document | null;
  action: string;
  mfaVerified: boolean;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

const allowedRoles: readonly Role[] = [
  "viewer", "editor", "reviewer", "tenant_admin", "auditor",
];
const allowedStatuses: readonly DocumentStatus[] = [
  "draft", "in_review", "published", "archived", "deleted",
];
```

Separating **defined action types** from the runtime request string is intentional: a client can send any arbitrary string, so the evaluator must **reject unknown actions**. TypeScript types do not validate JSON/DB payloads at runtime; an adapter must validate schema, ID fields, and types of `version` and `readerAclIds` before invoking the evaluator.

## 9. TypeScript: Evaluating State Together with RBAC, Tenant, and Ownership

```ts
function authorizeDocument(input: AuthorizationInput): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });
  const permit = (reasonCode: string): Decision =>
    ({ effect: "PERMIT", reasonCode });

  const { subjectId, activeTenantId, membership: m, document: d } = input;

  if (!m || m.active !== true) return deny("no-active-membership");
  if (!d) return deny("document-not-found");

  // Never trust malformed schema data or states unknown to the policy.
  if (!allowedRoles.includes(m.role) ||
      !allowedStatuses.includes(d.status) ||
      (d.classification !== "internal" &&
       d.classification !== "restricted") ||
      !Number.isSafeInteger(d.version) || d.version < 0 ||
      !Array.isArray(d.readerAclIds)) {
    throw new Error("invalid-authorization-attributes");
  }
  if (m.userId !== subjectId ||
      m.tenantId !== activeTenantId ||
      d.tenantId !== activeTenantId) {
    return deny("tenant-or-subject-mismatch");
  }
  if (d.status === "deleted") return deny("deleted-resource");

  const isRestricted = d.classification === "restricted";
  const canReadRestricted =
    d.readerAclIds.includes(subjectId) && input.mfaVerified === true;

  switch (input.action) {
    case "document:read":
      // Classification guardrail applies to every read path.
      if (isRestricted && !canReadRestricted) {
        return deny("restricted-read-requires-acl-and-mfa");
      }
      if (d.status === "draft" &&
          ((m.role === "editor" && d.ownerId === subjectId) ||
            m.role === "tenant_admin")) {
        return permit("draft-read");
      }
      if (d.status === "in_review" &&
          (m.role === "reviewer" || m.role === "tenant_admin")) {
        return permit("review-read");
      }
      if (d.status === "published") {
        return permit("published-read");
      }
      if (d.status === "archived" &&
          (m.role === "auditor" || m.role === "tenant_admin")) {
        return permit("archive-read");
      }
      break;

    case "document:update-content":
    case "document:submit-review":
      if (d.status === "draft" &&
          m.role === "editor" && d.ownerId === subjectId) {
        return permit("owner-draft-action");
      }
      break;

    case "document:publish":
      if (d.status === "in_review" &&
          m.role === "reviewer" &&
          d.createdBy !== subjectId &&
          input.mfaVerified === true) {
        return permit("independent-reviewer-publish");
      }
      break;

    case "document:archive":
      if (d.status === "published" && m.role === "tenant_admin") {
        return permit("tenant-admin-archive");
      }
      break;
  }

  return deny("no-applicable-permit-rule");
}
```

### Analysis of Key Branches

- `document:read` must be **state-aware**: draft, in_review, published, and archived content have different authorized audiences.
- The `restricted` guardrail requires a read ACL and MFA across **all read branches** in this example, not just published documents.
- An editor may edit drafts they own, but the `editor` role does not grant edit rights over all documents in the tenant.
- A reviewer **cannot self-publish documents they created** (*dynamic separation of duties*).
- `tenant_admin` does not automatically gain `publish` or `update-content`; privileges must be explicitly specified rather than inferred from role names.
- `document:delete`, `document:restore-publication`, and unknown actions lack any `PERMIT` branch, so they are blocked by default.

**Intentional limitations of this example:** the function only evaluates verified inputs; it does not query the DB, authenticate sessions, enforce field-level payload validation, manage transactions, or handle complex deny rules from external engines. For malformed required attributes, the example **throws an evaluation error** so the PEP blocks execution and records the fault rather than falling back to permissive defaults.

## 10. Server Enforcement: Do Not Rely on State in Request Body

A `PATCH /documents/{id}/content` endpoint should perform:

1. Authenticate session to get `subjectId`; verify active tenant on the server.
2. Parse and validate the payload, **allowing only the `content` field**, enforcing length/type limits.
3. Load membership and the real document within the verified tenant; distinguish missing record from connection failure.
4. Call the evaluator with the **endpoint-defined** action: `document:update-content`.
5. Without a valid final `PERMIT`, do not execute.
6. Persist changes with tenant, owner, state, version, and membership still satisfied **at write time**.
7. Record audit outcome and respond without leaking unauthorized data.

TypeScript handler pattern (repository/service functions assumed):

```ts
async function updateDocumentContent(request: Request, documentId: string) {
  const session = await requireValidSession(request);
  const tenantId = await resolveVerifiedTenant(session, request);
  const { content } = parseContentOnlyPayload(await request.json());

  let doc: Document | null;
  let membership: Membership | null;
  let decision: Decision;
  try {
    // Adapter must validate DB schema and never backfill missing fields.
    [doc, membership] = await Promise.all([
      findDocumentInTenant(documentId, tenantId),
      loadMembership(session.userId, tenantId),
    ]);
    decision = authorizeDocument({
      subjectId: session.userId,
      activeTenantId: tenantId,
      membership,
      document: doc,
      action: "document:update-content",
      mfaVerified: await getVerifiedMfaState(session),
    });
  } catch (error) {
    await auditAuthorizationFailureBestEffort({
      subjectId: session.userId,
      action: "document:update-content",
      documentId,
      reason: "authorization-data-unavailable",
    });
    throw new ServiceUnavailableError();
  }

  if (decision.effect !== "PERMIT" || !doc) {
    // May choose 404 to avoid disclosing out-of-scope objects.
    throw new ForbiddenError();
  }

  const updated = await updateContentWithPreconditions({
    documentId: doc.id,
    verifiedTenantId: tenantId,
    subjectId: session.userId,
    expectedVersion: doc.version,
    content,
  });
  if (!updated) throw new ConflictOrAccessChangedError();

  await recordAuthorizedUpdateAudit({
    actorId: session.userId,
    documentId: doc.id,
    tenantId,
    action: "document:update-content",
    oldVersion: doc.version,
    newVersion: updated.version,
  });
  return toAuthorizedDocumentView(updated);
}
```

**Never use** `body.status === "draft"` or `body.ownerId === session.userId` as authorization evidence. `parseContentOnlyPayload` must reject payloads containing `ownerId`, `status`, `tenantId`, `classification`, or any non-allowlisted fields to prevent **mass assignment**.

`recordAuthorizedUpdateAudit` runs after the write in this example. If business rules require durable auditing as a **mandatory precondition of the update**, write the audit in the same transaction or via a transactional outbox; never treat "logging failed" as proof the operation did not commit.

## 11. TOCTOU: State Can Change After the PDP Returns PERMIT

**Time-of-check to time-of-use (TOCTOU)** is the gap between checking authorization and applying the mutation. If the API reads `status=draft` and the PDP returns `PERMIT`, yet another request publishes or submits the document before the first API runs UPDATE, the prior check is no longer sufficient.

```mermaid
sequenceDiagram
    actor Editor as Editor A
    participant API as PEP / API
    participant DB as Database
    actor Other as Flow B (owner)
    Editor->>API: PATCH content D42
    API->>DB: Read D42: draft, version 7
    DB-->>API: draft, version 7
    API->>API: PDP returns PERMIT
    Other->>DB: Valid submit-review: draft -> in_review
    DB-->>Other: D42 becomes in_review, version 8
    API->>DB: UPDATE D42 WHERE draft AND version=7
    DB-->>API: 0 rows / conflict
    API-->>Editor: No write; handle conflict appropriately
```

In this example, Flow B is another valid request by the owner transitioning `draft → in_review` per workflow; there is no direct publish from draft. What must hold is that **the content-update request cannot overwrite once the preconditions are no longer true**.

### SQL Statement for Conditional Updates

With PostgreSQL, an update can check scope and state directly at the database:

```sql
-- :verified_tenant_id and :actor_id are server-verified.
-- :new_content comes only from validated payload and update-content action.
UPDATE documents AS d
SET content = :new_content,
    version = d.version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.status = 'draft'
  AND d.owner_id = :actor_id
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :actor_id
      AND m.tenant_id = :verified_tenant_id
      AND m.role = 'editor'
      AND m.active = TRUE
  )
RETURNING d.id, d.tenant_id, d.status, d.version;
```

**If `RETURNING` returns no rows**, do not return "update succeeded." You may need to distinguish stale version (`409`) from missing permission (`403` or `404`); investigating the cause must obey non-disclosure rules for out-of-scope objects.

The SQL predicates mitigate races on **the document row**. They **do not automatically guarantee absolute consistency against concurrent membership revocation** under all isolation levels. If business rules require revocation to take immediate effect at commit, design locking/transactions or an authorization-consistency mechanism spanning both the membership and resource stores rather than relying solely on an `EXISTS` subquery.

### Pessimistic vs. Optimistic Concurrency

| Approach | Idea | When to consider |
| --- | --- | --- |
| **Optimistic version check** | `WHERE version = expectedVersion` then verify affected row count | Suitable when conflicts are infrequent |
| **Transactional lock** | Read/lock record, then verify and update in the same transaction | When strict state consistency is required |
| **Atomic state transition** | `UPDATE ... WHERE status = expectedStatus` | Workflows with clear state preconditions |
| **Event/version fencing** | Block older tasks from writing after a newer transition | Background jobs or distributed processing |

Using a transaction does not automatically make every PIP, IAM store, and external system consistent. You must define **transaction boundaries**, authoritative permission sources, evaluation timing, and required consistency guarantees.

## 12. State Transitions Must Be Both Valid and Authorized

For example, `document:publish` allows only `in_review → published` and must be executed by a reviewer **other than the creator**, with MFA. An illustrative conditional SQL update:

```sql
UPDATE documents AS d
SET status = 'published',
    version = d.version + 1,
    published_by = :actor_id,
    published_at = CURRENT_TIMESTAMP
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.status = 'in_review'
  AND d.created_by <> :actor_id
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :actor_id
      AND m.tenant_id = :verified_tenant_id
      AND m.role = 'reviewer'
      AND m.active = TRUE
  )
RETURNING d.id, d.tenant_id, d.status, d.version;
```

This SQL **does not verify MFA by itself**; the PEP/PDP must retrieve trusted MFA evidence, verify freshness, and ensure it remains valid at the required business point. It also omits guardrails like legal hold, classification, or policy version if the real product requires them.

### Why Not One Update API for Every Field?

A `PATCH /documents/D42` endpoint letting clients send `{ "status": "published" }` and "checking that editors can update" is a design flaw. `document:update-content` and `document:publish` have:

- Different authorized roles and user relationships.
- Different source and target states.
- Different MFA, SoD, and audit requirements.
- Different side effects such as creating public URLs, emitting events, and sending notifications.

Create **dedicated actions** for sensitive transitions, validate payload allowlists, and use **atomic compare-and-set** or transactions on write.

## 13. Soft Delete, Archive, Legal Hold, and Restore

`deleted`, `archived`, and `legalHold` are frequently conflated.

| Status | Record may still exist? | Suggested access rule |
| --- | --- | --- |
| `archived` | Yes | Restricted read for auditor/admin; no normal edits |
| `deleted` (soft delete) | Yes | Hidden from normal APIs, search, and stats; restore has dedicated action |
| `legalHold=true` | Yes | Readable per policy, yet blocks delete/cleanup |
| Hard delete | Record physically removed | No normal object remains; consider backups/retention |

**Soft delete does not remove access** if an endpoint looks up objects by ID and forgets to filter `deleted`. A soft-deleted document can still be accessed via file URLs, revision history, thumbnails, or internal APIs unless those paths enforce equivalent policies.

**Restore** is not simply "unsetting deleted" via a generic update. It should be a `document:restore` action with dedicated permissions, checking tenant, retention, related state, and auditing. When an object was previously shared externally, decide whether prior ACLs reactivate or remain revoked.

### Related State Across Parent and Child Objects

An attachment with `status=active` whose parent document is `deleted` should not automatically remain downloadable. Policy must specify:

```text
canReadAttachment(user, attachment) requires:
  attachment.documentId points to real document
  AND document.tenantId == verifiedTenantId
  AND attachment.tenantId == verifiedTenantId (if present)
  AND document.status permits reading attachments
  AND attachment.status permits downloading
  AND user is authorized to read attachment content per policy
```

**Parent permissions do not automatically inherit to children** without an explicit rule; likewise, a child must never act as a bypass around the parent's state guardrails.

## 14. List, Search, Bulk, and Secondary API Paths

Checking state on `GET /documents/{id}` is not enough. If `GET /documents` returns all documents in the tenant, it can expose draft/archived/deleted documents the user cannot view.

### Filtering State and Permissions Directly in List Queries

For a `viewer` role permitted to read only `published` documents classified `internal` within their tenant, an SQL example:

```sql
-- Use only after session/membership has been verified for the tenant.
SELECT id, title, status, classification
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND status = 'published'
  AND classification = 'internal'
ORDER BY id
LIMIT :page_size;
```

**Note:** this filters a simple policy; it does not check membership, ACLs, field-level projection, or pagination cursors on its own. Ensure the list query **is equivalent to the per-object policy**, not merely a tenant filter. `COUNT`, search, autocomplete, and statistics can also leak metadata of unauthorized documents.

### Bulk Operations

If a request contains `D1`, `D2`, `D3`, do not apply `D1`'s `PERMIT` decision to all three. Each object can differ in tenant, state, owner, and version.

Two common contracts:

1. **All-or-nothing:** execute only when every item is authorized and preconditions still hold at commit; if any item fails, modify no item in the transaction scope.
2. **Partial success:** modify only items that are authorized and meet preconditions; responses must distinguish succeeded/failed items without disclosing cross-tenant resources.

When multiple services participate, never assume a single DB transaction rolls back side effects in other services. Define idempotency, outboxes, or appropriate compensating mechanisms.

### Background Jobs and Exports

A job queued while a document was `published` that executes after it became `archived` or `deleted` must obey the policy on **when permissions must hold**. For sensitive exports, recheck object state and membership **at export or release time**. A `authorized=true` flag in the queue payload is insufficient proof.

## 15. Policy Management and State-Change Lifecycle

New states often alter authorization. Suppose the product introduces `locked` or `quarantined`:

| Change | Questions to decide |
| --- | --- |
| Adding `locked` state | Who can read, edit, export, archive, and unlock? |
| Adding `archived → published` transition | Who can restore? Does it require MFA or independent approval? |
| Changing read access on `in_review` docs | Do owners or reviewers unintentionally gain or lose access? |
| Allowing edits to some fields while `published` | What is the new action? Which fields are editable? |
| Adding `legalHold` | Do all delete paths, retention jobs, and backups respect it? |
| Changing policy handling of invalid states | Is there any risk unknown values fall into allow? |

At the **PAP**, changes require diffing and reviewing both `DENY → PERMIT` and `PERMIT → DENY` impacts, versioning, and controlled rollout. The **PDP** must know the active policy version; the **PEP** must never skip checks if a new policy fails to load; the **PIP** must supply state/schemas matching the policy version.

**Do not roll out a new enum state before policies and secondary APIs understand it** if doing so risks hitting "default: allow" branches. Under default-deny design, unrecognized states cannot yield `PERMIT`; also establish error detection so outages do not linger unnoticed.

## 16. Auditing: Recording Both Decision and Actual State Transition

To investigate authorization incidents, distinguish:

1. **Authorization decision:** who requested what action, on which object/tenant, under which policy version, and what was decided?
2. **State transition result:** which object actually transitioned from which state to which state, at what version, and did it commit?

Internal audit example:

```json
{
  "event": "document.state_transition",
  "requestId": "req-2042",
  "actorId": "u31",
  "action": "document:publish",
  "tenantId": "T1",
  "documentId": "D42",
  "decision": "PERMIT",
  "policyId": "document-object-state",
  "policyVersion": 1,
  "previousState": "in_review",
  "newState": "published",
  "previousVersion": 7,
  "newVersion": 8,
  "result": "COMMITTED"
}
```

A `PERMIT` decision **does not prove the transaction committed**. If the update fails due to a version mismatch, the outcome audit must reflect `CONFLICT` instead of "published." Conversely, returning an HTTP error after commit does not roll back committed state changes. For actions with side effects, reconcile actual state using idempotency keys, event IDs, or appropriate confirmation mechanisms.

Logs should not record document contents, access tokens, MFA secrets, or full ACLs. Audit access itself must also be governed by role and tenant, preventing cross-tenant document disclosure through reason codes.

## 17. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| `if (role == editor) allowUpdate()` | Editors modify published documents | Check exact object, state, owner, and tenant |
| Trusting `status` in payload | Client fakes draft to bypass workflow | Load current state from DB |
| One `document:update` permission for publishing too | Mass assignment and review bypass | Split `update-content`, `submit-review`, `publish` actions |
| Checking state first, then UPDATE by ID alone | TOCTOU; writes after state changed | Guard `tenant`, `status`, `version`, ownership at write time |
| Unknown state hits `default: allow` | New resources become open | Unknown state => deny and alert |
| Filtering state only on frontend | Direct API calls still return data | Enforce on server and in data queries |
| Admin role skips tenant check | Cross-tenant BOLA/IDOR | Membership scope and resource tenant must match |
| Forgetting parent when downloading attachments | Downloading files from deleted documents | Apply parent/child rules consistently |
| Unprotected list/count/search | Leaks metadata of restricted docs | Filter permissions before pagination/stats |
| Caching `PERMIT` across state changes | Stale permissions | Key/invalidate cache by state/version and short TTL |
| Auditing `PERMIT` as operation success | False evidence, hard to investigate | Record decision and commit result separately |
| State-read exception defaults to allow | DB/PIP outage becomes a bypass | Fail closed and classify evaluation errors |

**BOLA/IDOR is not merely changing an ID in a URL.** Similar flaws appear in GraphQL resolvers, exports, search, file gateways, background jobs, or relationship IDs in payloads whenever the true object and current state are not properly evaluated.

## 18. Object-State Authorization Test Suite

Test **decisions**, **HTTP responses**, **post-request database state/fields**, and **audits**, rather than only unit-testing the evaluator.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| S01 | Owner editor edits `draft` in same tenant | `PERMIT`, only content changes, version increments |
| S02 | Editor edits someone else's `draft` | `DENY`, content unchanged |
| S03 | Editor edits `in_review` | No write, even if editable while draft |
| S04 | Editor edits `published` | `DENY`, published content intact |
| S05 | Reviewer publishes another's `in_review` doc with valid MFA | `PERMIT`, transitions to `published` |
| S06 | Reviewer attempts to self-publish own document | `DENY` due to SoD |
| S07 | Reviewer publishes `draft` | Invalid source transition blocked |
| S08 | Reviewer publishes without MFA | Cannot publish |
| S09 | Tenant admin archives `published` doc in same tenant | `PERMIT` when all conditions hold |
| S10 | Tenant admin tries to archive `draft` doc | `DENY` |
| S11 | Viewer reads `published internal` in same tenant | `PERMIT` |
| S12 | Viewer reads someone else's `draft` | `DENY` |
| S13 | User reads `restricted` without ACL | `DENY` |
| S14 | User has ACL but lacks MFA when reading restricted | `DENY` |
| S15 | Auditor reads `archived` in same tenant | `PERMIT` under matching classification rules |
| S16 | User reads/edits `deleted` via normal API | Returns no content, no write |
| S17 | T1 user swaps ID to T2 document | No cross-tenant access |
| S18 | Client sends fake `status=draft` for published doc | Uses DB state, no write |
| S19 | Client sends payload with `ownerId`, `tenantId`, `status` | Rejects ungranted fields |
| S20 | `unknown` status or broken schema | No `PERMIT`; appropriate evaluation error |
| S21 | DB/PIP timeout while loading state | No execution; dependency error audited |
| S22 | Object changes state after PDP permits | Conditional UPDATE matches nothing, no write |
| S23 | Object changes owner after check | Owner/version guard blocks stale write |
| S24 | Membership revoked before commit | Never exceeds defined consistency model |
| S25 | List/search/count includes unauthorized doc | No unauthorized content/metadata exposed |
| S26 | Attachment active while parent is deleted | Disallow download if parent policy blocks |
| S27 | Bulk includes one cross-tenant object | Unauthorized object unchanged |
| S28 | Export job runs after state moves published → archived | Re-evaluates per execution-time rules |
| S29 | Cache holds `PERMIT` after state transition | Does not reuse stale decision |
| S30 | New ungranted action `document:restore` | Default deny |

### Invariants to Prove

```text
No valid final PERMIT
  => Never read or modify protected resource.

Valid role yet document.status disallows action
  => Never execute that action.

Subject holds membership only in tenant T1, document belongs to T2
  => Never authorize based on role in T1.

If state/version/ownership changes between check and write
  => Never update under stale conditions.

Payload contains fields outside granted action
  => No mass assignment or implicit state transition.
```

**Property-based testing** can generate combinations of role × action × state × tenant × owner × classification × MFA. For writes, **re-read the DB** after denied cases to confirm no fields mutated unexpectedly, and verify no events/side effects were emitted.

## 19. Applied Exercise: Multi-Tenant Invoice States

An accounting system has tenants `A` and `B`, with roles `expense_creator`, `finance_reviewer`, `finance_approver`, and `auditor`. The `Invoice` object has:

```text
Invoice {
  id, tenantId, createdBy, status, amountMinorUnits,
  classification, version, legalHold
}

status = draft | submitted | approved | paid | voided
```

Initial business rules:

1. Creator may edit `draft` invoices they created, without changing `tenantId` or `createdBy`.
2. Reviewer may read `submitted` invoices in the same tenant for verification.
3. Approver may transition `submitted → approved` while holding active membership in the exact tenant, not being the creator, within approval limit, and with MFA.
4. `paid` invoices cannot be edited through normal update actions.
5. `legalHold=true` blocks delete/void actions when compliance requires record preservation.
6. Auditor may view `paid` and `voided` records under corresponding permissions but cannot modify them.

**Practice Requirements:**

1. Draw the state machine and name distinct state-transition actions.
2. Build a role × action × state matrix and cross-tenant rules.
3. Identify attributes needed from PIP/DB: state, owner, limit, membership, MFA, legal hold, version.
4. Write a `PERMIT` rule for `invoice:approve` including SoD and ABAC.
5. Design an UPDATE statement checking `status='submitted'`, `tenant_id`, `version`, and still-valid data conditions.
6. Explain handling when two approvers approve the same invoice concurrently, or a user loses their role right before commit.
7. Design error responses for nonexistent invoice, unauthorized access, stale version, and PIP timeout.
8. Create at least ten tests covering ID tampering, tenant switching, fake `status` in body, already `paid` state, missing MFA, exceeded limit, legal hold, and delayed job execution.

**Reference hint:** `finance_approver` role alone is insufficient: you still must check **exact invoice, exact state, different creator, matching tenant, within limit, valid MFA**. An approval arriving after `status=approved` must be blocked by preconditions; never rely on a PDP result computed against a stale snapshot. `voided` invoices must not automatically appear in regular lists if read policy forbids it.

## 20. Object-State Authorization Checklist

- [ ] State catalog and transitions are clearly defined by the business.
- [ ] Each action has explicit source/target states, actor, and conditions; never reuse generic update to publish/delete.
- [ ] Subject is authenticated before evaluation; role/membership have exact tenant scope.
- [ ] Real object is loaded from an authoritative server source; never trust client-sent `status`/`ownerId`.
- [ ] Policy combines role, action, tenant, ownership/ACL, classification, state, and context.
- [ ] Unknown states, missing required facts, or PIP/PDP errors never produce `PERMIT`.
- [ ] Server-side PEP enforces on read, update, transition, and secondary APIs.
- [ ] Editable fields are allowlisted; no mass assignment or implicit state transitions.
- [ ] Write operations guard state/tenant/version/ownership at commit or via equivalent mechanisms.
- [ ] Consistency model is designed for concurrent changes to membership/ACL.
- [ ] Lists, search, counts, attachments, bulk, and background jobs also enforce state and tenant rules.
- [ ] Decision/attribute caches invalidate when state or permissions change.
- [ ] Soft delete, archive, legal hold, and restore have clear, separate rules.
- [ ] Audits distinguish authorization `PERMIT` from actual transaction commits.
- [ ] Tests cover happy paths, wrong states, cross-tenant, BOLA/IDOR, TOCTOU, fault injection, and side-effect checks.

## 21. Key Takeaways

**Object state checks verify the true state of the exact object before deciding and enforcing access.** Roles or permissions like `update`, `publish`, and `archive` are only part of the policy; the decision also depends on **tenant, owner/ACL, classification, workflow state, and context**. Enforce on the server under **default deny**, fetch facts from trusted sources, protect state transitions with dedicated actions, and re-verify conditions at write time to prevent TOCTOU. The goal is not merely returning `403` on time, but guaranteeing **no unauthorized read, update, or side effect occurs** when an object changes state.
