# Share action — Controlled resource sharing

In the **Action (supplement 2)** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, `share` is an especially sensitive action: instead of merely reading or modifying a resource, the performer can **alter who is permitted to access that resource in the future**. A permission check bug in a sharing feature can turn a private document into widely accessible data, even if read and edit APIs check permissions properly.

This lesson uses the **subject – action – resource – context** model to analyze sharing permissions, distinguish authentication from authorization, build RBAC/ABAC and object-level policies, enforce tenant controls, enforce on the server, manage policies, audit, and test for access vulnerabilities.

## 1. What is a share action?

**Share action** is the operation requesting the system to grant, offer to grant, or publish a form of access to a resource for another subject. Depending on the product, the result may be a direct permission record (ACL), a `viewer`/`editor` relation, a pending invitation, or a scoped access link.

Example: Alice owns `doc_17` in tenant `org_a` and wants to give Bob **read** permission on the document. The system must evaluate two independent questions:

1. **Is Alice permitted to perform the `document:share` action on `doc_17` itself?**
2. **Is the permission intended to be granted to Bob valid under the current document, tenant, and context policies?**

Even if Alice is allowed to read the document, that **does not inherently** mean Alice is allowed to share it. Conversely, Bob having a valid account does not mean Alice is allowed to grant Bob any arbitrary permission level.

Conceptual model:

```text
authorize(
  subject = alice,
  action = "document:share",
  resource = doc_17,
  context = {
    recipient: bob,
    requestedGrant: "view",
    tenant: "org_a",
    shareMethod: "direct"
  }
)
```

`recipient` and `requestedGrant` can be modeled as action parameters, context attributes, or grant sub-resources depending on the policy engine. The key point is that they **must be checked**, not ignored when the PDP/PEP evaluates `share`.

> **Principle:** Share is a *permission management* action. The caller must be permitted to **grant the exact requested permission to the exact recipient on the exact object**, according to the active tenant scope and business rules.

## 2. Distinguishing share from related actions

| Action | Meaning | Does it grant permissions to others? |
| --- | --- | --- |
| `document:read` | View document content | No |
| `document:update` | Edit document content | No |
| `document:share` or `share:create` | Grant or create an invitation granting access to others | Possibly, per policy |
| `share:list` | View existing grants/invitations | No, though it may leak recipient lists |
| `share:revoke` | Revoke a grant, invitation, or link | Adds no permissions; requires revocation rights |
| `share:change_permission` | Escalate/downgrade an existing share recipient's access | Can escalate privileges |
| `document:transfer_owner` | Transfer resource ownership | Greater impact than normal share; should use separate policy |
| `link:create` | Create an access link via a separate mechanism | May grant access to anyone holding the token |

Define **stable action codes** instead of using a vague `edit` or `admin` permission for all changes. If an application uses a single `document:share` code, the policy still needs to inspect the **share type, recipient, and permission level** to avoid over-granting.

For example, an `editor` may edit content but not add new `editor`s; an owner may add `viewer`s but not transfer ownership; a tenant admin may revoke shares inside the tenant but not create public links when tenant policy forbids them.

## 3. Four components of a Share decision

| Component | Data to check | Example |
| --- | --- | --- |
| **Subject** | Authenticated identity, status, role/membership, owner relation, delegated rights | Alice is owner of `doc_17` and active member of `org_a` |
| **Action** | Creating, modifying, or revoking a share; `view`/`edit`/`manage` level to grant | `share:create` with `view` permission |
| **Resource** | Real document, owning tenant, classification, status, parent relation, current ACL | `doc_17` not archived, belongs to `org_a`, `internal` type |
| **Context** | Recipient, same/different tenant, share method, time bounds, step-up auth requirement, policy version | Bob is member of `org_a`; direct share |

Users can pick recipients and permission levels in the UI, but client values only express a **request**. The server must verify the recipient's account info and grant policy from authoritative sources. In particular, the client **must never self-declare** `isOwner`, `isAdmin`, or `resource.tenantId` and have those used as authorization evidence.

### Authentication differs from share authorization

Authentication answers “who is calling the API?”. Authorization answers “is that person allowed to grant this permission level on this object to that recipient?”. A valid JWT or login session only supplies the starting identity; it does not replace share policy evaluation.

## 4. Forms of sharing and their security implications

### 4.1. Direct grant to a user or group

An ACL record can be represented as:

```json
{
  "resourceId": "doc_17",
  "granteeType": "user",
  "granteeId": "usr_bob",
  "permission": "view",
  "grantedBy": "usr_alice",
  "tenantId": "org_a",
  "status": "active"
}
```

The server needs to know who is allowed to create the record, how the recipient was verified, whether the grant is still active, and which tenant/resource it belongs to. If a grant applies to a group, effective access also depends on managed group membership and evaluation time.

### 4.2. Share invitations (`invitation`)

Instead of activating access immediately, a system can create a `pending` invitation. When the recipient accepts, the server must verify the logged-in user **is the exact invited target**, the invitation is unexpired and unrevoked, the resource remains eligible, and the acceptance policy still holds. An email delivered to an address does not prove whoever opens the link owns that account.

Illustrative lifecycle:

```text
created → pending → accepted → active → revoked
                  └→ expired / rejected
```

Only a verified target identity may be bound to an effective grant. An expired invitation must never be revived simply because the client resubmits `accepted`.

### 4.3. Link sharing (`link sharing`)

A link with an unguessable token typically acts as a **bearer capability**: whoever holds a valid token can exercise the rights that token represents, if policy permits. Consequently, “only logged-in users have access” does not necessarily hold for public link modes.

Link design must consider:

- **Scope:** exact resource, actions (usually `read` only), tenant, and information display policy.
- **Expiration and revocation:** expiry time, disabled state, token rotation when needed.
- **Entropy and storage:** tokens generated via cryptographically secure randomness, hard to guess; store hashes or suitably protected forms rather than plaintext unnecessarily.
- **Token leakage:** URLs can appear in browser history, logs, analytics tools, screenshots, messages, or `Referer` headers. Avoid logging tokens, control referrer policies, and avoid putting sensitive data in URLs beyond the intended token.
- **Access restrictions:** consider authentication, separate passcodes, recipient domains, or extra protections matching sensitivity; rate limiting and usage monitoring.

A “view-only link” must never reach edit/delete APIs; a share token must never function as a general-purpose application access token.

### 4.4. Cross-tenant sharing

In multi-tenant SaaS, cross-tenant sharing is an **exception that must be designed intentionally**, not a natural side effect of the sender knowing a recipient's ID or email. Define policies for the sending tenant, receiving tenant, recipient identity, share scope, grantable permissions, and revocation.

For example, a policy might allow **viewing published documents** via an approved invitation flow, while forbidding `edit` grants and forbidding leakage of other document metadata in the source tenant. If the product **does not support** external sharing, the policy should deny rather than trying to guess tenants from email addresses.

## 5. Granting policy: who can share what, with whom?

Suppose a document management product applies the following **illustrative policy** (not a universal default RBAC rule for all systems):

1. The sender must be an authenticated user with an active account and active membership in the **document's tenant**.
2. The document must be `active`, not `archived` or deleted.
3. Direct sharing is allowed only to active users **in the same tenant**. External sharing uses a separate workflow and permission.
4. The document **owner** or a `tenant_admin` in the right tenant may share `view` or `edit` on `internal` documents.
5. For `restricted` documents, this example allows only owner/tenant_admin to share `view`; there is no branch granting `edit` via this endpoint.
6. A non-owner `editor` may grant only `view` on `internal` documents when `editorsMayShare` is enabled on the document. `viewer` cannot share.
7. Deny by default if any mandatory condition is unmet. Never escalate the sender's or recipient's permissions.

| Actor | Resource and recipient | Requested grant | Decision per example |
| --- | --- | --- | --- |
| Owner in tenant A | `internal` doc in A; active recipient in A | `view` | **Permit** |
| Owner in tenant A | `internal` doc in A; active recipient in A | `edit` | **Permit** |
| Non-owner `editor` in A | `internal` doc with `editorsMayShare`; recipient in A | `view` | **Permit** |
| Same `editor` | Same document | `edit` | **Deny** |
| `viewer` in A | Document in A | `view` | **Deny** |
| `tenant_admin` in B | Document belonging to A | `view` | **Deny** |
| Owner in A | Recipient belonging only to tenant B | `view` | **Deny** via internal share flow |
| Owner in A | `restricted` document | `edit` | **Deny** per illustrative policy |
| Owner in A | `archived` document | `view` | **Deny** |

An actor may be able to view a document and still not be permitted to grant access to others. When designing **resharing rights**, clearly specify whether a recipient who has been shared with can become a grantor, and what maximum permission level they can grant. Unless explicitly allowed, **never** infer `share` from `edit`.

## 6. Server-side execution flow

```mermaid
flowchart TD
    A[Client requests share] --> B[PEP authenticates actor]
    B -->|Invalid| X[401]
    B --> C[Validate input data]
    C -->|Invalid| Y[400]
    C --> D[Load resource and recipient on server]
    D --> E[Fetch active memberships, relations, and policy]
    E --> F{PDP evaluates share permission}
    F -->|Deny| G[403 or resource-hiding response]
    F -->|Permit| H[Persist grant and audit consistently]
    H --> I[Return minimal result]
    G --> J[Audit denial if applicable]
```

Here, **PEP (Policy Enforcement Point)** is the enforcement point at the API/service, **PDP (Policy Decision Point)** evaluates the policy, **PIP (Policy Information Point)** supplies trusted attributes/relationships, and **PAP (Policy Administration Point)** manages policy versions. Components may live in the same service or across multiple services.

The critical check point is **before writing the grant**. Hiding the “Share” button in the UI only helps UX; users can still craft HTTP requests directly. APIs to create, list, update, and revoke shares must all be checked.

## 7. TypeScript example: evaluating `document:share`

The snippet below illustrates only a **pure decision function** for the policy in section 5. Actor, recipient, and document objects are already loaded by the server from trusted data sources; never pass raw client payloads as actor or resource.

```ts
type TenantRole = "viewer" | "editor" | "tenant_admin";
type GrantPermission = "view" | "edit";

type TenantMembership = {
  tenantId: string;
  role: TenantRole;
  active: boolean;
};

type User = {
  id: string;
  status: "active" | "disabled";
  memberships: readonly TenantMembership[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: "active" | "archived";
  classification: "internal" | "restricted";
  editorsMayShare: boolean;
};

type ShareDecision =
  | { allow: true; reason: "OWNER" | "TENANT_ADMIN" | "EDITOR_CAN_SHARE_VIEW" }
  | {
      allow: false;
      reason:
        | "ACTOR_DISABLED"
        | "RECIPIENT_DISABLED"
        | "SELF_SHARE"
        | "RESOURCE_INACTIVE"
        | "ACTOR_OUTSIDE_TENANT"
        | "RECIPIENT_OUTSIDE_TENANT"
        | "RESTRICTED_GRANT"
        | "INSUFFICIENT_SHARE_RIGHT";
    };

function canShareDocument(
  actor: User,
  recipient: User,
  document: Document,
  requestedGrant: GrantPermission
): ShareDecision {
  if (actor.status !== "active") {
    return { allow: false, reason: "ACTOR_DISABLED" };
  }
  if (recipient.status !== "active") {
    return { allow: false, reason: "RECIPIENT_DISABLED" };
  }
  if (actor.id === recipient.id) {
    return { allow: false, reason: "SELF_SHARE" };
  }
  if (document.state !== "active") {
    return { allow: false, reason: "RESOURCE_INACTIVE" };
  }

  const actorMembership = actor.memberships.find(
    (m) => m.active && m.tenantId === document.tenantId
  );
  if (!actorMembership) {
    return { allow: false, reason: "ACTOR_OUTSIDE_TENANT" };
  }

  const recipientIsMember = recipient.memberships.some(
    (m) => m.active && m.tenantId === document.tenantId
  );
  if (!recipientIsMember) {
    return { allow: false, reason: "RECIPIENT_OUTSIDE_TENANT" };
  }

  // Example policy: do not grant edit on restricted documents via this API.
  if (document.classification === "restricted" && requestedGrant === "edit") {
    return { allow: false, reason: "RESTRICTED_GRANT" };
  }

  if (document.ownerId === actor.id) {
    return { allow: true, reason: "OWNER" };
  }
  if (actorMembership.role === "tenant_admin") {
    return { allow: true, reason: "TENANT_ADMIN" };
  }
  if (
    actorMembership.role === "editor" &&
    document.classification === "internal" &&
    document.editorsMayShare &&
    requestedGrant === "view"
  ) {
    return { allow: true, reason: "EDITOR_CAN_SHARE_VIEW" };
  }

  return { allow: false, reason: "INSUFFICIENT_SHARE_RIGHT" };
}
```

**Assumptions to state explicitly:** The example considers only direct sharing between **two users in the same tenant**, at most one active role/membership per user per tenant, and does not cover public links, external recipients, or groups. If a system allows multiple roles, a permission aggregation rule must be defined. Someone considered the owner must still hold an active membership in the tenant. The `restricted` scope and `editor` rights here are **rules of an assumed product**, not a universal standard.

### Integrating the policy into the API

A `POST /documents/:documentId/shares` endpoint should:

1. Authenticate session/token, build actor from verified sources; return `401` if not validly authenticated.
2. Validate payload against schema: `recipientId` is a valid identifier, `permission` accepts only supported values; ignore/reject `isOwner`/`isAdmin`/`tenantId` as authorization basis.
3. Load **document by real ID**, recipient resolved to internal identity, actor with active membership/ACL, and applicable policy.
4. Run `canShareDocument` before creating the grant. Deny if policy forbids; do not leak document or recipient details in error messages.
5. Persist the grant with appropriate unique constraints, `grantedBy`, tenant scope, granted permission, and timestamp; record audit.
6. Return a minimal response, never sending full principals, ACL lists, or sensitive metadata to the client.

Pseudocode illustrating transaction scope:

```ts
// Pseudo-code: tx.*, getActor, parseShareInput, and reply are integration points.
const actorIdentity = await getActorFromVerifiedSession(request);
if (!actorIdentity) return reply.status(401).send({ error: "UNAUTHENTICATED" });

const input = parseShareInput(request.body); // validates enum and ID
if (!input.ok) return reply.status(400).send({ error: "INVALID_SHARE_INPUT" });

return database.transaction(async (tx) => {
  const actor = await tx.loadCurrentUserAndMemberships(actorIdentity.id);
  const document = await tx.loadDocumentForShare(request.params.documentId);
  const recipient = await tx.loadCurrentUserAndMemberships(input.recipientId);
  if (!actor || !document || !recipient) {
    return reply.status(404).send({ error: "NOT_FOUND" });
  }

  const decision = canShareDocument(actor, recipient, document, input.permission);
  if (!decision.allow) {
    await tx.auditDeniedShare(actor.id, document.id, decision.reason);
    return reply.status(403).send({ error: "ACCESS_DENIED" });
  }

  await tx.upsertDirectShare({
    tenantId: document.tenantId,
    resourceId: document.id,
    granteeId: recipient.id,
    permission: input.permission,
    grantedBy: actor.id,
  });
  await tx.auditGrantedShare(actor.id, document.id, recipient.id, input.permission);
  return reply.status(201).send({ status: "SHARED" });
});
```

This is **architectural pseudocode**, not a standalone runnable endpoint. In real implementations, the transaction callback must handle commit/rollback and responses per framework semantics; the transaction or locking/conditional update mechanism must ensure **the decision and grant write rely on consistent state**. Changes to membership, document classification, or ACL between read and write can lead to **time-of-check to time-of-use (TOCTOU)** bugs.

Never use `read: true` on the client to substitute for `document:share` on the server. When using a centralized PDP, the PEP must pass both the proposed grant level and the verified recipient, then enforce the decision before writing to the ACL.

## 8. Inherited permissions, ReBAC, and reshare limits

In **Relationship-Based Access Control (ReBAC)**, sharing can create a new edge in the authorization graph, such as:

```text
document:doc_17#viewer@user:bob
```

If Bob already has `viewer` permission on the parent folder and the document inherits permissions from the folder, a new grant on the document can act as a **second permission path**. Revoking the direct edge does not necessarily make Bob lose read access because the inherited path remains. To “revoke all access”, **every valid path yielding effective permission** must be accounted for.

Similarly, if a document is shared with group `team_finance`, adding a new user to that group grants them access to many resources. Group membership management APIs are therefore also authorization-sensitive points requiring their own policies.

Rules must be decided explicitly:

- Does sharing a document grant access to the parent folder or child documents? By default treat it as **no**, unless policy specifies otherwise.
- Can an `edit` recipient reshare further? If so, maximum permission, delegation depth, and eligible recipients must be controlled.
- When an owner moves a document to another tenant or folder, which grants remain valid? Re-evaluation or revocation rules are needed.
- When permissions derive from multiple edges, how are `deny` and `allow` combined? Never rely on a library's defaults without verifying policy semantics.

A `shared_with` edge is managed authorization data; **it is not** an attribute a client can arbitrarily append to expand access.

## 9. Revocation and share lifecycle

A secure sharing feature must support the entire permission lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Pending: Create invitation
    Pending --> Active: Accept and re-verify
    Pending --> Revoked: Revoke
    Pending --> Expired: Expire
    Active --> Revoked: Revoke permission
    Active --> Expired: Grant expires
    Revoked --> [*]
    Expired --> [*]
```

Direct grants may activate immediately without passing through `Pending`. Status is not just for UI display: the PEP reading a resource must evaluate **still-active grants**, tenant relationships, subject status, and current policy conditions.

**Revoke** is also an action requiring authorization. A `view` recipient normally cannot revoke others' access; someone who shared a document might only be allowed to revoke grants they created, while owners/tenant_admins may hold broader management rights per policy. Revoking read access **does not necessarily** delete data the recipient already downloaded; distinguish revoking future access from recalling data copies.

With link sharing, revocation generally requires invalidating the capability/token, not merely hiding the link in the UI. In systems caching `Permit` decisions, ACL/role/relationship changes must trigger refresh or invalidation strategies matching sensitivity.

## 10. Common vulnerabilities in the Share action

| Vulnerability | How it manifests | Mitigation |
| --- | --- | --- |
| **BOLA/IDOR** | Swapping `documentId` to share someone else's document | Fetch real resource and check `share` permission per ID |
| **Broken Function Level Authorization** | User with `read` calls share management API directly | Separate `share:create`, `share:revoke`, `link:create` actions and enforce server-side |
| **Privilege escalation** | User with `view` grants themselves `edit` or `owner` | Check maximum permission grantor can issue and requested grant level |
| **Cross-tenant sharing** | Using tenant A role to add recipient from tenant B | Verify actual resource tenant and recipient policy |
| **Mass assignment** | Payload contains forged `grantedBy`, `isAdmin`, or `tenantId` | Server determines sensitive fields, accepts only allowed fields |
| **Confused deputy** | Service shares on user's behalf using broad service rights | Verify actor, delegated subject, scope, and delegation expiry |
| **Information disclosure** | API returns names, emails, ACLs, doc metadata when share is denied | Return minimal messages; enforce permission checks on listing shares |
| **Token/link leakage** | Links containing bearer tokens logged, leaked via referrer, or mis-shared | Scoped/expiring tokens, secure storage, avoid logging, support revocation |
| **Stale permission** | Role revoked yet cached permissions/tokens remain valid | Authoritative permission source, bounded TTL, proper revocation handling |
| **TOCTOU** | Permissions verified then altered before ACL write | Check and write consistently inside a transaction or equivalent guard |

In addition, APIs for looking up recipients or sending invitations must mitigate **user enumeration**, rate limits, and notification abuse. Never reveal in detail whether an email has an account or which tenant it belongs to if the sender has no right to know.

## 11. Auditing and managing sharing policies

Sharing is a **permission-changing** event, so audits must explain who granted or revoked which permission, when, on which resource, and under which policy version. Audit records typically contain:

- `actorId`, `subjectId` (if delegated), specific action, `resourceId`, `tenantId`.
- Recipient (necessary identifier), before/after permission levels, share method, grant status, expiration.
- `Permit`/`Deny` outcome, internal reason code, policy/version, and timestamp.
- Event type for granting, modifying, accepting, expiring, or revoking access.

Never log raw share tokens, secrets, full document content, or unnecessary personal data. For denied events, keep enough detail for investigation while limiting metadata leakage of out-of-scope resources.

**PAP** should govern who can edit `share` policies, change approval workflows, deployed versions, and rollback capability. When changing sharing policy (e.g., from “editors may share” to “owners only”), define the impact on **existing grants**: are they retroactively revoked or does the change apply only to new grants? This must be decided at the policy level and explicitly tested.

## 12. Share action test matrix

A valuable test suite must cover the **grantor's** permissions, **recipient's** status, **resource**, **grant** type, and post-share mutations:

| Case | Expected outcome |
| --- | --- |
| Unauthenticated or invalid token | Share disallowed; return `401` or equivalent response |
| Active owner, `internal` doc, same-tenant recipient | Allow `view` or `edit` per example policy |
| `editor` with `editorsMayShare` enabled, granting `view` only | Allowed per example policy |
| `editor` tries to grant `edit` or `viewer` tries to share | Denied |
| Owner tries to share `archived` document | Denied |
| Owner tries to grant `edit` on `restricted` document | Denied per example policy |
| `tenant_admin` in B tries to share document in A | Denied, without leaking A's metadata |
| Recipient is disabled or not a member of the resource's tenant | Denied via internal share flow |
| Client tampers with `isAdmin`, `ownerId`, `tenantId`, or `grantedBy` | Does not alter decision or grant |
| Same recipient shared repeatedly | Apply idempotency/unique constraints per design; no unintended duplicate grants |
| Actor's permission revoked right before ACL write | No grant created from stale state |
| Direct grant revoked while recipient retains access from folder/group | Effective permission reflects remaining valid grant paths |
| Share link expired or revoked | Link can no longer access the resource |
| Invitation accepted by a different account | Permission does not activate for anyone other than the valid invitee |
| Denied share response | Response leaks no recipient list, tenant, or resource content |
| Document moved to another tenant/folder | Grants and inheritance handled per defined migration policy |

### Scenario exercises

**Scenario A.** Alice has `document:read` in tenant A but lacks `document:share`. Alice calls `POST /documents/doc_17/shares` directly with `permission: "view"`. How should the system respond?

**Answer:** Deny. Read permission does not automatically include permission to grant access to others; the API must check the `share` action.

**Scenario B.** Bob has `view` on a folder and a child document via inheritance. The owner revokes the direct `view` grant on the document, yet Bob can still view it. Is revocation definitely broken?

**Answer:** Not necessarily. Bob may still inherit permission from the folder or a group. Effective permission must be evaluated across all valid paths; if the goal is to block Bob completely, the policy must address remaining grant paths.

**Scenario C.** A service accepts `resourceId` and `recipientId` from a client and uses its own `service_admin` role to create an ACL without verifying whether the caller is allowed to share the document. What risk is this?

**Answer:** The service can become a **confused deputy**, abused to issue unauthorized grants. The actor must be authenticated, share permissions checked on the caller's behalf along with delegation scope, and service privileges restricted.

**Scenario D.** Alice creates a public `view` link expiring in 24 hours. Immediately afterward, the tenant changes policy to “forbid public links”. Should the old link continue working?

**Answer:** It depends on the designed validity rules. The policy must state whether the change revokes already-issued links or only blocks creating new ones; the decision must be enforced consistently and tested. Under strict security requirements, a mechanism to invalidate existing links is needed.

## 13. Key takeaways

**A share action is a decision allowing one subject to modify another subject's access permissions.** Therefore it must thoroughly check **grantor – action and grant level – resource – recipient – context**, rather than checking only that the grantor is logged in or can view the resource.

On the server, use subject and resource data from trusted sources, check tenant-scoped roles/memberships, cap grantable permission levels, define external sharing separately, protect link capabilities, manage the full lifecycle from creation to revocation, and retain audit trails. Thoroughly testing denials, swapped resource IDs, privilege escalation, inherited permissions, and concurrent state changes will uncover flaws even when the sharing UI appears to work properly.
