# Delete action — Authorizing resource deletion operations

## Learning objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an authorization decision always connects four elements: **principal**, **action**, **resource**, and **context**. This lesson in the **Action (supplement 2)** chapter focuses on the **delete action**: an operation that can remove access or destroy data, sometimes irreversibly.

After this lesson, you will be able to:

1. Describe the meaning of `delete` in authorization policies and distinguish soft delete, hard delete/purge, bulk delete, subtree/cascade delete, and permission revocation.
2. Distinguish **caller authentication** from **authorizing deletion of the specific target resource**; build policies based on RBAC, ABAC, object-level, and tenant permissions.
3. Enforce deletion permissions on the server, handle concurrency and business constraints such as *legal hold*, retention periods, object state, and resource dependencies.
4. Design deletion APIs, error responses, audit logs, and asynchronous processing mechanisms so data is not leaked or deleted erroneously.
5. Write a test matrix defending against BOLA/IDOR, cross-tenant deletion, privilege escalation from `read`/`update`, bulk deletion flaws, and *TOCTOU* check-before-execution bugs.

## 1. Delete is an action requiring independent permission

In authorization, an **action** is the operation a principal requests to perform on a resource. `document.delete`, `project.delete`, or `user.deactivate` are distinct actions, even though they all appear in the destructive operations category. **Endpoint names or HTTP methods do not determine full permission semantics**: a request like `POST /documents/{id}/trash` can also be a delete action.

Example: user An wants to delete document `doc-814`:

| Component | Example | Question to resolve |
| --- | --- | --- |
| **Principal** | User `usr-12` | Who is requesting deletion? Is the identity authenticated? |
| **Action** | `document.delete` | Is the caller allowed to perform this exact delete operation? |
| **Resource** | Document `doc-814` | Who owns the document, which tenant, what status? |
| **Context** | Tenant `org-a`, retention policy, document version | Are there constraints preventing the operation right now? |

```text
authorize(principal, "document.delete", document, context)
    -> ALLOW | DENY
```

An successfully logging in only proves An can be identified by the system's authentication mechanism. That **does not grant deletion permission**. Permission to read a document also does not automatically carry permission to edit or delete it. Someone shared on a document for viewing is normally not allowed to delete the original unless the policy explicitly grants the corresponding action.

> **Principle:** Deletion permission must be checked independently for the **exact action, exact resource, exact tenant, and exact execution time**. If no explicit allow rule is found, apply **deny by default**.

## 2. “Delete” has multiple business semantics

Before granting permissions, the development team must define **what deletion actually does**. If operations with different consequences share the same `delete` permission, someone permitted to move a document to trash might inadvertently be permitted to destroy data permanently.

| Operation | Impact | Suggested permission |
| --- | --- | --- |
| **Soft delete / move to trash** | Marks object as deleted, hides from normal access flows; data remains stored | `document.trash` or `document.delete` if defined as soft delete |
| **Restore** | Recovers resource from deleted state | `document.restore` |
| **Hard delete / purge** | Removes data from primary storage per policy, potentially unrecoverable | `document.purge` |
| **Bulk delete** | Deletes multiple objects in one request | `document.delete` on **each** object plus batch-level allow conditions if needed |
| **Cascade / subtree delete** | Deletes parent and dependent/child resources | `project.delete` with clear policy for the entire affected scope |
| **Deactivate / revoke** | Disables an account or revokes permissions, not necessarily deleting data | `user.deactivate`, `membership.revoke`, or corresponding permission |
| **Archive** | Moves resource to archival or low-use status | `document.archive` if the action differs from deletion per business policy |

The permission names above are **illustrative conventions**, not a standard permission set for every framework. A system may choose different names, but must consistently describe the action, consequences, scope, and permission check method.

### 2.1. Soft delete does not mean data disappears immediately

For example, soft delete may set `deleted_at`, `deleted_by`, `status='trashed'`. Normal read APIs do not return deleted documents; APIs for users with restore permissions can still access that record. For soft delete to be safe, permissions must be controlled for **listing trash**, **viewing deleted data**, **restoring**, **permanent deletion**, and **retention deadlines**.

Adding `deleted_at` does not automatically guarantee all queries hide the data: direct queries, reports, search indexes, caches, and export APIs must also respect the status. Soft delete is generally a data state, not a complete security mechanism.

### 2.2. Hard delete requires stricter permissions and processes

Deleting from the primary table does not necessarily immediately remove replicas, backups, files in object storage, audit records, and data in third-party systems. Deletion scope, data lifecycle, mandatory retention, and completion confirmation must be defined. Do not allow someone with `document.trash` permission to automatically call the `document.purge` API if permanent destruction permission has not been separately granted.

## 3. Building a delete permission policy

A `delete` policy usually consists of multiple simultaneous conditions, not a single role comparison:

```mermaid
flowchart TD
    A["Resource delete request"] --> B["Authenticate principal on server"]
    B -->|Failed| U["401 Unauthorized"]
    B -->|Succeeded| C["Load actual resource and tenant"]
    C --> D["Check membership, role, object relationships"]
    D --> E["Check ABAC constraints and status"]
    E --> F["Check delete permission for affected scope"]
    F -->|DENY| X["Deny and audit"]
    F -->|ALLOW| G["Execute controlled change"]
    G --> H["Write audit / emit consistent event"]
```

In the diagram, the check steps may reside in a single transaction or be implemented via conditional statements; if any condition fails, deletion must not occur.

### 3.1. RBAC: roles bound to permissions and scope

Example policy for a document management platform:

| Role in tenant | `document.read` | `document.update` | `document.delete` | `document.purge` |
| --- | --- | --- | --- | --- |
| `viewer` | Yes | No | No | No |
| `editor` | Yes | Yes | Own documents only, if policy permits | No |
| `tenant_admin` | Yes | Yes | Yes, within tenant and meeting other conditions | No by default |
| `retention_officer` | By separate grant | By separate grant | By separate grant | Only when purge policy permits |

Crucial point: a role named `admin` **does not inherently bypass all rules**. Admin permissions in tenant A do not transfer to tenant B; content management permissions also do not inherently bypass retention or legal constraints.

### 3.2. ABAC: attributes and contextual conditions

Common conditions for the delete action:

- `resource.tenantId == principal.activeTenantId`: the resource belongs to a valid tenant scope.
- `resource.ownerUserId == principal.id`: the caller is the owner, if policy allows deleting one's own documents.
- `resource.legalHold == false`: the resource is not subject to a hold requirement.
- `now >= resource.retentionUntil`: the mandatory retention period has elapsed allowing disposal; the date/time must come from a trusted source.
- `resource.status` is in statuses allowing deletion; e.g., closed/finalized financial records may be blocked.
- Sufficient authentication strength for sensitive operations, if policy requires re-authentication or MFA.

These are example policy conditions; not every system must have all of them. **ABAC data must come from an authoritative source**. Client-supplied `legalHold:false` or `ownerUserId` fields must never alter the authorization outcome.

### 3.3. Object-level and tenant permissions

If `usr-12` is permitted to delete `doc-814`, that does not imply `usr-12` can delete someone else's `doc-815`. Permissions must be checked against the **exact object ID** loaded by the server. In a multi-tenant system, both **tenant membership** and the **actual tenant of the resource** must be verified. Modifying `X-Tenant-Id` or the URL path must not alter effective permissions without a valid membership/grant.

```http
DELETE /api/tenants/org-a/documents/doc-814 HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "version-7"
```

The server identifies the principal from the verified token; reads the tenant and version of `doc-814` from the data store; evaluates `document.delete`; and only then acts on the record. `If-Match` can prevent deletion based on a stale version, but **an ETag is a concurrency condition, not proof of delete permission**.

## 4. Designing a safe delete API

### 4.1. HTTP DELETE and idempotent semantics

The HTTP `DELETE` method is defined as **idempotent in desired effect**: sending the same request multiple times aims to bring the resource to the deleted state rather than executing additional distinct deletions. That **does not mean responses across attempts must be identical**. For example, the first call may return `204 No Content`, and subsequent calls `404 Not Found`, while remaining consistent with idempotency.

An application may also use `POST /documents/{id}/trash` for a complex state transition workflow. Regardless of method, the server must map the request to the **exact business action** and then check the corresponding permission. Do not equate every `DELETE` with `purge`, nor skip permission checks for a delete action just because the endpoint uses `POST`.

| Illustrative HTTP status | Meaning in delete flow |
| --- | --- |
| `204 No Content` | Delete operation completed per API semantics, no response body |
| `202 Accepted` | Asynchronous delete request accepted, not necessarily finished yet |
| `401 Unauthorized` | Lacks valid authentication credentials |
| `403 Forbidden` | Principal is authenticated but lacks permission for the operation |
| `404 Not Found` | Resource not found or intentionally hiding existence per policy |
| `409 Conflict` | State or dependent relationships prevent the request from executing right now |
| `412 Precondition Failed` | Conditions such as `If-Match` no longer match |

Status codes must be used consistently. In APIs needing to protect object existence, `404` may be returned instead of `403` to avoid leaking resource IDs; however, **unauthorized data must never be returned** in any form.

### 4.2. Never trust client-declared identity or permissions

The following request may be a privilege escalation attempt:

```http
DELETE /api/tenants/org-a/documents/doc-814 HTTP/1.1
Authorization: Bearer <access-token>
X-User-Id: usr_admin
X-Tenant-Id: org-a
Content-Type: application/json

{"role":"tenant_admin","ownerUserId":"usr_admin","force":true}
```

Fields like `X-User-Id`, `role`, `ownerUserId`, and `force` in the request **do not prove** the principal has permission. The server must determine the caller, current permissions, actual tenant, owner, status, and non-overridable constraints itself. If the application has a “force delete” feature, it must be a **separate permission** or controlled elevation process, not a self-declared boolean.

## 5. TypeScript example: evaluating document delete permission

Suppose the business policy of a document application states:

- The user must have an active account and active membership in the document's tenant.
- `tenant_admin` can soft-delete documents in the tenant; `editor` can only soft-delete documents they own.
- `viewer` cannot delete. Sharing `read` access does not grant `delete` permission.
- Nobody can delete a document under *legal hold* or before mandatory retention expires, including `tenant_admin`.
- The operation in this snippet **only performs soft delete**, excluding `purge` or subtree deletion.

```ts
type TenantRole = "viewer" | "editor" | "tenant_admin";

type Principal = {
  kind: "user";
  id: string;
  accountActive: boolean;
  activeTenantId: string;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: TenantRole;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  deletedAt: Date | null;
  legalHold: boolean;
  retentionUntil: Date | null;
};

type Decision =
  | { allowed: true; reason: "delete_permitted" }
  | { allowed: false; reason: string };

function authorizeSoftDelete(
  principal: Principal,
  membership: Membership | null,
  document: Document,
  now: Date
): Decision {
  if (!principal.accountActive) {
    return { allowed: false, reason: "inactive_account" };
  }
  if (!membership?.active || membership.userId !== principal.id) {
    return { allowed: false, reason: "missing_membership" };
  }
  if (
    principal.activeTenantId !== document.tenantId ||
    membership.tenantId !== document.tenantId
  ) {
    return { allowed: false, reason: "tenant_mismatch" };
  }
  if (document.deletedAt !== null) {
    return { allowed: false, reason: "already_deleted" };
  }
  if (document.legalHold) {
    return { allowed: false, reason: "legal_hold" };
  }
  if (document.retentionUntil !== null && now < document.retentionUntil) {
    return { allowed: false, reason: "retention_not_expired" };
  }

  const isTenantAdmin = membership.role === "tenant_admin";
  const isOwnerEditor =
    membership.role === "editor" && document.ownerUserId === principal.id;

  if (!isTenantAdmin && !isOwnerEditor) {
    return { allowed: false, reason: "delete_permission_missing" };
  }
  return { allowed: true, reason: "delete_permitted" };
}
```

This is a **policy function**, not a complete endpoint. The server must construct `principal` from verified authentication evidence; look up membership, document, and retention data from authoritative sources. Never pass client-constructed `principal`, `membership`, or `document` objects directly into the function and treat them as trustworthy.

The function does not allow `editor` to delete all documents, does not grant cross-tenant permission to `tenant_admin`, and does not bypass ABAC conditions when the role matches. To support a service principal for cleanup jobs, a **separate explicit policy branch** with its own grant, scope, expiration, and action type is needed; do not shoehorn a service identity into a user with an admin role.

### 5.1. Integrating the decision into the execution path

The endpoint flow should be structured as follows:

```text
1. Server authenticates session/access token; maps to a trusted principal.
2. Normalizes the action to document.delete per defined policy.
3. Loads document by id, confirming actual tenant and current status.
4. Loads current membership/grant, ABAC attributes, and retention conditions.
5. Evaluates authorization, including object-level permission.
6. Executes conditional UPDATE/DELETE under appropriate consistency mechanisms.
7. Writes audit and notifies changes/cache invalidation as appropriate.
```

**Warning about TOCTOU:** If `legalHold=false` is checked in request A and then another request turns on `legalHold=true` before A actually deletes, data could be erroneously deleted. Permission and state conditions must be bound to the update statement, or appropriate transactions and locking/isolation mechanisms must be used to preserve policy under concurrent operations. Checking permissions in middleware and blindly trusting it for the entire request lifecycle is insufficient for sensitive operations.

## 6. PostgreSQL example: conditional soft delete directly at write time

Suppose tables `documents` and `tenant_memberships` exist, and the server has verified `principal.id`. The PostgreSQL example below **simultaneously checks essential conditions and updates the document in a single statement**. Parameters `$1..$4` are passed by the server with appropriate types; never concatenate SQL strings from the request.

```sql
-- $1: principal_id from server authentication
-- $2: document_id selected by request (target to inspect only)
-- $3: tenant_id verified as allowed for principal
-- $4: expected_version (client's optimistic update condition)

UPDATE documents AS d
SET deleted_at = CURRENT_TIMESTAMP,
    deleted_by = $1,
    version = d.version + 1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.version = $4
  AND d.deleted_at IS NULL
  AND d.legal_hold = FALSE
  AND (d.retention_until IS NULL OR d.retention_until <= CURRENT_TIMESTAMP)
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = $1
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
      AND (
        m.role = 'tenant_admin'
        OR (m.role = 'editor' AND d.owner_user_id = $1)
      )
  )
RETURNING d.id, d.tenant_id, d.version, d.deleted_at;
```

If no row is updated, the server **must not assume** the document does not exist: it may already be deleted, wrong tenant, stale version, or lacking permission. Returning `404`, `403`, `409`, or `412` must follow the published information disclosure policy and API contract.

A single statement avoids a gap between reading the state **of the document row itself** and the write operation. However, when memberships or grants change concurrently, the system must clearly define **the ordering of permission revocation effects** and use appropriate transactions/isolation/locking or permission versioning mechanisms. An `EXISTS` subquery reading membership inside the statement does not automatically resolve every race with permission revocation in another transaction.

For reliable auditing and deletion event emission, **audit records and outbox events can be written inside the same transaction as the data change**. Event consumers must have deduplication/idempotency mechanisms, especially when syncing to search indexes or object storage.

## 7. Collection deletion and hierarchical resources

### 7.1. Bulk delete: check each object individually

Suppose the API receives:

```json
{
  "documentIds": ["doc-814", "doc-815", "doc-920"]
}
```

Do not check permission on `doc-814` and assume all three documents can be deleted. Each ID may belong to a different owner, tenant, retention state, or resource branch.

Before execution, define a policy of **atomic all-or-nothing** (if one object is denied, delete none) or **partial success** (delete only authorized objects and report results clearly within allowed scope). Both models can be valid, but must be explicit, testable, and avoid leaking existence of unauthorized objects. Enforce limits on ID count, control timeouts, and assess system load to prevent bulk deletion endpoint abuse.

### 7.2. Parent deletion and cascade

A project may contain folders, documents, tasks, comments, and attachments. Deleting a project can trigger deletion of many child resources if the schema uses `ON DELETE CASCADE` or business code implements cascading.

```mermaid
flowchart TD
    P["Project: Apollo"] --> F["Folder: Design"]
    F --> D["Document: spec.md"]
    D --> A["Attachment: diagram.png"]
    P --> T["Task: Deploy"]
```

**The `project.delete` permission must be defined alongside consequences for the entire subtree**. There are at least two design approaches:

- Define project deletion as an administrative permission effective across all child resources, granted only to sufficiently privileged principals and only after checking child-level constraints.
- Require the principal to have permission to delete each child resource; reject the whole operation if any object cannot be deleted.

There is no single default rule suitable for every product. Whichever approach is chosen, conditions like *legal hold*, tenant boundaries, locked documents, or retention policies must remain enforced. If deleting a parent could inadvertently bypass child object permission checks, **checks must be placed before the cascade effect**. Do not let `ON DELETE CASCADE` turn a parent delete permission into a vulnerability that wipes sensitive child data.

### 7.3. Asynchronous deletion and data outside the database

For millions of records or files in object storage, the operation may run as a job and the API returns `202 Accepted`. In that case:

1. Authenticate and check permission to **initiate** the job, recording the granted scope.
2. Bind the job to `actorPrincipalId`, tenant, action, securely resolved object list or filter, expiration, and validity policy.
3. Decide whether the worker will **re-check permissions/state** at run time or use a locked and validly signed authorization; whichever is chosen must have clear revocation rules.
4. Check retention constraints and object relationships at actual deletion time; the job must not automatically hold broader privileges than the accepted request.
5. Record statuses `requested`, `running`, `completed`, `failed`, supporting safe retries and per-object traceability within allowed scope.

If the DB updates successfully but deleting files in object storage fails, a retry/reconciliation process is needed; do not report “permanently deleted everywhere” while copies remain. Backups and regulatory retention data may have different lifecycles from primary records.

## 8. Service principals and the delete action

Automated jobs such as `retention-cleaner` may need permission to delete expired data. They must have their **own service principal**, authenticated via workload identity, token, or appropriate certificate, and granted **only the exact actions, resource scope, and tenants** required.

For example, a grant might restrict `retention-cleaner` to `document.purge` for documents soft-deleted more than 90 days ago in registered tenants and not under legal hold. The 90-day figure is an **illustrative assumption**, not a universal rule for real data.

If a worker performs a delete operation on behalf of a user, distinguish:

- **Actor:** the service actually sending the request or executing the job.
- **Effective user principal:** the user the service represents, if a valid delegation mechanism exists.
- **Delegated scope:** the actions and resources the service is permitted to act upon on the user's behalf.

A service with broad technical privileges should never be used as a “bypass” for a user lacking `document.delete` to erase data. The system must check user permissions, service permissions, and delegation scope per policy; relying solely on the worker's high privileges can create a **confused deputy** vulnerability.

## 9. Auditing delete decisions

Because deletion can cause data loss, audit logs must explain **who requested it, who executed it, which resource was affected, and under which policy**. A minimal record should include:

| Field | Example | Meaning |
| --- | --- | --- |
| `timestamp`, `requestId` | Timestamp, `req-991` | Identify time and correlate request |
| `actorPrincipalId` | `usr-12` or `svc-retention` | Subject actually executing |
| `effectivePrincipalId` | `usr-12` if worker acts on behalf | Subject used for permission evaluation when different from actor |
| `tenantId`, `resourceType`, `resourceId` | `org-a`, `document`, `doc-814` | Scope and object |
| `action` | `document.delete` | Distinguish trash, restore, purge, and cascade |
| `decision`, `reason` | `DENY`, `legal_hold` | Explain authorization outcome |
| `policyVersion` | `policy-v15` | Trace policy version |
| `outcome` | `soft_deleted`, `queued`, `failed` | Distinguish **permitted** from **successfully deleted** |

**Authorization `ALLOW` does not mean the operation has completed.** After `ALLOW`, the write statement can still fail due to version conflicts, storage errors, or data constraints. Audits should distinguish the authorization decision outcome from the execution outcome. Do not log access tokens, private keys, passwords, or sensitive document contents.

## 10. Common security mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Checking login only | Any authenticated user can delete resources | Check `document.delete` on the exact resource |
| Equating `read`, `update`, and `delete` permissions | Light permissions become destructive permissions | Separate permission matrix per action |
| Trusting `userId`, `tenantId`, or `isAdmin` in body | Permission spoofing, cross-tenant deletion | Verify principal and membership server-side |
| BOLA/IDOR | Changing URL ID to delete others' documents | Check owner/grant on **each object** |
| Checking only the first object in bulk delete | Deletion beyond permission scope | Evaluate every object, define clear atomic/partial rules |
| Allowing cascade without checking child nodes | Accidental deletion of sensitive documents | Define subtree permissions and check child constraints |
| Ignoring legal hold/retention | Destroying data prematurely | Check ABAC and conditions at write time, not only earlier |
| TOCTOU between check and DELETE | Deletion after permission/state changed | Use conditional writes, appropriate transactions/locking |
| Using a generic admin service principal | Job abused to wipe wide data | Grant least privilege by workload, tenant, action |
| Hiding only the “Delete” button in UI | API still permits direct deletion | Enforce backend permissions on all access paths |
| Not separating `trash` and `purge` | Users with soft-delete rights can purge permanently | Use separate permissions and workflows |

When attributes are missing or required state cannot be verified, apply **fail closed**: deny rather than guess. When an API intentionally returns `404` to conceal an object, internal audit logs should still distinguish the denial reason where appropriate without leaking data to the caller.

## 11. Delete permission test matrix

Suppose there are two tenants `org-a`, `org-b`; document `doc-814` belongs to `org-a`, owned by `usr-12`; document `doc-915` belongs to `org-b`, owned by `usr-30`. `usr-12` is an `editor` in `org-a` and a `viewer` in `org-b`. The TypeScript policy in section 5 applies.

| Scenario | Expected result |
| --- | --- |
| `usr-12` soft-deletes `doc-814`, no legal hold, retention expired | `ALLOW` if membership and version remain valid |
| `usr-12` deletes `doc-915` of tenant `org-b` | `DENY`: viewer has no delete permission, even as tenant member |
| `usr-12` uses `org-a` URL but actual resource belongs to `org-b` | `DENY`: resource tenant mismatch |
| User with only `document.read` calls DELETE | `DENY`: read permission does not grant delete permission |
| Principal changes `X-User-Id`, `role` in request to admin | No privilege escalation; server uses verified data |
| Document is flagged `legalHold=true` | `DENY`, even for a principal with `tenant_admin` role in the example |
| Retention period has not expired | `DENY` per example policy |
| `If-Match` uses a stale version | Data unchanged; returns precondition response per API |
| Bulk delete includes one unauthorized document | Unauthorized document is not deleted; follows defined atomic/partial rule |
| Job deletes document whose grant was revoked before execution | Behavior must obey defined revocation and job delegation policy |
| Re-sending DELETE after document is already deleted | Causes no additional unintended delete action; responds per API |
| Worker with `document.trash` attempts `document.purge` | `DENY`: lacks permanent purge permission |

Beyond direct delete APIs, test indirect deletion paths: parent deletion, background tasks, data synchronization, import/export tools, bulk administration, restore, and permanent purge. Also test **permission revocation concurrent with the request**, **changing legal hold status right before write**, and **changing tenant/ownership relationships** if business logic allows it.

## 12. Scenario exercise: deleting documents in SaaS

**Context:** A system has tenants `north` and `south`. Mai (`usr-100`) is an `editor` in `north` and a `viewer` in `south`. In `north`, Mai owns `contract-1`; the team lead owns `contract-2`. Document `contract-3` is owned by Mai but is under legal hold. Service `cleanup-worker` is granted permission to permanently delete documents that have been in trash long enough and belong to an approved job.

Analyze these requests:

1. Mai sends `DELETE /tenants/north/documents/contract-1`. What conditions must hold for soft deletion to succeed?
2. Mai sends `DELETE /tenants/north/documents/contract-2`. Is being an `editor` in the same tenant enough permission?
3. Mai sends `DELETE /tenants/north/documents/contract-3` with `{"force":true}`. Should the server ignore legal hold?
4. Mai changes the path to tenant `south` and tries to delete a document there. What must be checked?
5. `cleanup-worker` receives a job containing `contract-1`, a document whose retention has not expired, and a document in another tenant. Can it delete all three because the job was scheduled?
6. If a delete request was authorized but object storage has not finished deleting attachment files, how should the system record the outcome?

**Answer hints:**

1. Mai has an authenticated identity, active `north` membership, policy allows `editor` to delete own documents, document has no legal hold, retention condition has expired, is not yet deleted, and write version matches.
2. No. Under the example policy, `editor` may only delete documents they own; separate permission is needed to delete `contract-2`.
3. No. A client-declared `force` does not grant permission to bypass legal hold; policy must deny or require a separately controlled workflow.
4. Verify Mai's actual membership in `south`, current role, actual tenant of the document, and object-level permission; `viewer` has no delete permission under the policy.
5. No. The worker must verify grant, tenant, job-scoped object set, expiration, and status of each document; reject ineligible documents.
6. Distinguish `ALLOW` from deletion completion. Record progress status such as `pending_cleanup` with controlled retry, confirming `completed` only when all steps per API contract have actually finished.

## Key takeaways

**The delete action is a permission with distinct consequences and must be defined and checked independently.** A secure delete request authenticates the principal first, then evaluates `action`, `resource`, and `context` using trusted server-side data. RBAC, ABAC, object-level permissions, and tenant boundaries must be enforced directly at the write operation; rules on retention, legal hold, cascade, and bulk deletion must never be bypassed. When data or permissions change concurrently, appropriate consistency mechanisms are needed; when deletion runs asynchronously, track state and record audits distinguishing the **allow decision** from the **execution outcome**.
