# Checking Nested Delegation — Safely Verifying Multi-Level Delegation Chains

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization decisions must rely on **subject, action, resource, and context**. Beyond direct permissions from RBAC, ABAC, ACLs, or ownership relations, a system may let a principal **delegate to someone else to perform certain actions on their behalf**. If that recipient is in turn permitted to delegate onward to a third party, the system introduces **nested delegation** (multi-level delegation).

Example: Alice owns document `doc_17`, grants Bob read/update permissions and **onward delegation** within bounds. Bob delegates onward to Carol **strictly read access**. When Carol calls `GET /documents/doc_17`, the server cannot merely check whether Carol appears in the final grant; it must verify **the entire chain Alice → Bob → Carol**, ensuring every link holds authority, permissions and scopes never widen, grants remain active, and no deny rules block access.

> **Core principle:** A delegatee **must never pass on more authority than they are allowed to transfer**, and authority at the end of a chain is valid only while **every required link in a chain of trusted origin remains valid**. A user-declared grant or broken relationship path is insufficient to return `Permit`.

This lesson uses a multi-tenant document system scenario. Data models, policies, and TypeScript snippets are **clearly bounded illustrative examples**, not defaults of every IAM system or any specific authorization library.

## 1. Learning Objectives

After studying this lesson, learners will be able to:

1. Distinguish **direct permissions**, **single-hop delegation**, and **nested multi-level delegation**.
2. Interpret delegation chains root → intermediary → executor; separate **grant**, **permission**, **delegability**, and **actual actor**.
3. Verify that action, resource, tenant, duration, audience, purpose, and depth are **narrowed or preserved**, never expanded against policy.
4. Verify **can-redelegate** at every link, root authority source, parent grant, continuous eligibility of grantor/grantee, and absence of cycles.
5. Design fail-safe PEP/PDP/PIP rejecting on missing relations, expiry, revocation, data source errors, or permission changes between check and commit.
6. Write positive/negative tests for **tampering, chain splicing, privilege escalation, tenant boundaries, revocation, caching, and async workers**.
7. Build audits tracing end-of-chain access back to provenance without exposing out-of-scope sensitive details.

## 2. What Is Nested Delegation?

**Delegator** is the principal authorized to grant a permission to another; **delegatee** is the recipient. One issuance is represented by a **delegation grant** carrying issuer, recipient, permissions, scope, validity window, and conditions.

```mermaid
flowchart LR
  A["Alice: owner doc_17"] -->|"G1: read + update, may redelegate"| B["Bob"]
  B -->|"G2: read only, no redelegate"| C["Carol"]
  C -->|"document:read"| R["doc_17 @ org_a"]
  G["Policy/authority root"] -. "verify G1 source" .-> A
```

**Single-hop delegation:** Alice → Bob. **Nested delegation:** Alice → Bob → Carol; more levels may exist if permitted by policy. Merely having a chain of links between principals does not prove valid authority: every edge must be a grant **of trusted provenance**, issued per policy, and currently active.

### Terms to Distinguish

| Term | Meaning in This Lesson | What Must Not Be Inferred |
| --- | --- | --- |
| `Owner` | Alice's relationship with the document | Owner can automatically re-grant explicitly denied actions |
| `Grant G1` | Alice delegates a set of actions to Bob | G1 grants onward delegation if unstated |
| `Grant G2` | Bob delegates read access onward to Carol | Carol may edit/share/delete |
| `Can redelegate` | Authority to **issue child grants** within bounds | Anyone allowed to read is allowed to share |
| `Authority root` | Proof the root issuer holds delegation rights per policy | Naming `root` in the request body counts as proof |
| `Effective actor` | Principal/human actually performing the action | Identical to the root issuer |
| `Hop/depth` | One authority transfer between two principals | Can be reset when issuing to a new principal |
| `Policy decision` | Evaluation of a specific request in current context | Token signature or grant existence equals `Permit` |

**A delegation grant is not a login session.** Delegation is a **conditional source of authority**; authentication must still verify the actor. When a workload executes for a user, record both workload identity **and** represented actor.

## 3. Differences Among Delegation, Sharing, Impersonation, and Role Assignment

| Mechanism | Description | Special Checks Required |
| --- | --- | --- |
| **Direct ACL/share** | Alice lets Carol read doc_17 | Sufficient `document:share`; grant scope/read |
| **Delegation** | Alice grants Bob authority to execute actions, possibly with onward delegation | Alice's authority and Bob's bounds |
| **Nested delegation** | Bob re-delegates part of the authority to Carol | Check *every grant along one chain* |
| **RBAC role assignment** | Tenant admin assigns role `editor@org_a` | Who may assign roles, role ceiling, and tenant |
| **Impersonation** | Operator acts like a user under a workflow | Real actor, scope, purpose, audit, anti-abuse |
| **On-behalf-of** | Service calls another service for a user | Token/workload/audience/delegation chain |
| **Capability token** | Bearer token representing bounded authority | Who issued, audience, expiry, revoke, anti-forgery |

**Do not equate sharing with redelegation.** Bob receiving `document:read` does not automatically mean Bob can issue a `document:read` grant to Carol. To permit that, G1 must include `canRedelegate` and Bob must pass child-grant issuance policy.

## 4. Bounded Example: Alice → Bob → Carol

The system has:

```text
Document:
  id       = doc_17
  tenant   = org_a
  owner    = Alice
  state    = active

G1:
  issuer   = Alice
  grantee  = Bob
  parent   = null
  tenant   = org_a
  resource = doc_17
  actions  = [document:read, document:update]
  canRedelegate = true
  remainingHops = 1
  validFrom = 2026-11-28T00:00:00Z
  expiresAt = 2026-12-05T00:00:00Z

G2:
  issuer   = Bob
  grantee  = Carol
  parent   = G1
  tenant   = org_a
  resource = doc_17
  actions  = [document:read]
  canRedelegate = false
  remainingHops = 0
  validFrom = 2026-11-28T00:00:00Z
  expiresAt = 2026-11-30T00:00:00Z
```

**Illustrative assumption:** `remainingHops` is how many times authority **may be forwarded past the current grant**. G1 lets Bob issue G2 **at most one level deep**; G2 forbids Carol from issuing G3. This number does not cap sibling grants Bob can issue to multiple recipients—if the business needs to cap fan-out or recipient count, add a dedicated quota/policy.

When Carol requests reading `doc_17`:

1. Server authenticates Carol, checks principal status and real tenant/resource.
2. From G2, PIP traces back `parentGrantId=G1`.
3. Verifies G2 was issued by **exact Bob (the grantee of G1)**.
4. G1 permits onward delegation with at least one remaining hop.
5. `read` exists in **both G2 and G1**; `update` is absent from G2.
6. Tenant/resource, audience/purpose, validity window, and all constraints are valid.
7. G1 has root provenance proof from Alice with valid issuance authority at the root.
8. No denies, revoked memberships/grants, or context changes forbid the action.
9. **Only then** may the PEP rely on `Permit` to return permitted content.

### Matrix of Sample Requests

| Request | Result per Example |
| --- | --- |
| Bob reads doc_17 via G1 | May `Permit` |
| Bob updates doc_17 via G1 | May `Permit` |
| Carol reads doc_17 via G1 → G2 | May `Permit` |
| Carol updates doc_17 via G1 → G2 | `Deny` because G2 lacks `update` |
| Carol delegates onward to Dung via G2 | `Deny` because `canRedelegate=false`, hop=0 |
| Carol reads doc_18 | `Deny` because G1/G2 cover only doc_17 |
| Carol reads after G1 expires or is revoked | `Deny` even if G2 remains in DB |

"May Permit" outcomes must still satisfy applicable object-, tenant-, field-, and ABAC policies; e.g., never implicitly apply ownership or admin roles.

## 5. Security Invariant: Child Authority Can Only Narrow

Given parent grant `P` and child grant `C`, the simplest policy requires **attenuation**: zero privilege amplification across nested delegations.

```text
Issuer(C)             = Grantee(P)
ParentGrantId(C)      = Id(P)
Actions(C)            subset-of Actions(P)
ResourceScope(C)      subset-of ResourceScope(P)
Tenant(C)             = Tenant(P)           (in same-tenant model)
Audience(C)           subset-of Audience(P)
Purposes(C)           subset-of Purposes(P)
NotBefore(C)          >= NotBefore(P)
ExpiresAt(C)          <= ExpiresAt(P)
RemainingHops(C)      <= RemainingHops(P) - 1
P.canRedelegate       = true
P.remainingHops       > 0
Active(P, now)        = true
Active(C, now)        = true
AuthorityRoot(chain)  = verified
```

Not every system uses this exact field set. A product might separate `role delegation` and `resource delegation` or carry `purpose` at the token level. Regardless of representation, **child authority must never escape what the parent could actually transfer**, and server-mandated rules cannot be waived by the client.

### Action Sets Are Constrained Hop by Hop

```text
G1 Alice -> Bob  {read, update}
G2 Bob -> Carol  {read}
G3 Carol -> Dan  {read, update}

G3 is invalid:
  Carol lacks canRedelegate
  and update is not in G2.
```

Never merge permissions from another grant path to "patch" a hop lacking permission. For instance, if Bob has G1 to **read** doc_17 and another grant to **update** doc_18, Bob cannot construct a child grant `{read,update}@doc_17` by stitching two separate authority paths.

### Narrowing Resource Scope

If G1 covers `folder:f_1 and descendants`, G2 can be narrowed to `document:doc_17` **only when** a trusted graph verifies doc_17 actually resides under f_1 and policy permits inheritance. With complex scopes:

- Verify parent/child relations and tenant at every edge.
- Never rely on a caller-supplied path string `"/f_1/doc_17"`.
- Moving a document to another folder may invalidate the grant.
- Never assume `folder:read` implies `document:update` or `document:share`.

The TypeScript example later intentionally uses **one exact document** to avoid hiding graph-scope verification complexity.

### Narrowing Time and Conditions

A child grant must never expire **after** its parent grant. Similarly, if the parent requires fresh MFA, device compliance, or business hours only, the child grant **cannot drop those requirements**. For complex conditions, effective constraints equal the **intersection of mandatory conditions** across the whole chain, not merely the leaf grant's conditions.

**Warning:** ABAC constraints cannot always be compared via simple subset operators. Whenever you cannot prove a child condition is no broader or ensure every condition is evaluated, **do not grant access**.

## 6. Permission to Receive Differs from Permission to Onward-Delegate

A sound design separates:

```text
canPerform(action, resource)
canCreateDelegation(childAction, childResource, grantee, constraints)
```

With G1, Bob may execute `document:update` yet can create G2 only if **G1.canRedelegate=true**, hops remain, and all conditions hold. Action `document:share` may sometimes represent grant creation, provided policy explicitly defines it; `update` does not implicitly include `share`.

### Pitfalls of Relying Only on a `canRedelegate` Flag

```ts
// WRONG: single Boolean; ignores actions and scope.
if (parentGrant.canRedelegate) {
  await grants.insert(request.body);
}
```

The caller could send:

```json
{
  "granteeId": "user_carol",
  "tenantId": "org_b",
  "resourceId": "doc_999",
  "actions": ["document:delete"],
  "canRedelegate": true,
  "remainingHops": 99
}
```

**A true flag is only one necessary condition.** The PEP must validate the parent grant, actual issuer, allowed fields, authority source, revision, context, and transaction, then map safe fields into the new record.

## 7. Chain Continuity: Never Mis-Splice Paths (Chain Splicing)

A valid chain must have **explicit parent–child links by grant ID**:

```text
G1: Alice -> Bob
G2: Bob   -> Carol, parent=G1
G3: Carol -> Dung, parent=G2
```

Checking "Alice knows Bob; Bob knows Carol; Dung is mentioned" is insufficient. You must prove **G2 was genuinely issued on the basis of G1**. If Bob holds multiple grants, never pull `update` from one grant and a longer duration from another to synthesize a child grant lacking a single valid parent.

### Combining Multiple Grants in One Request

A product may allow users to hold **multiple independent authority chains**. Executing an action might require **at least one complete valid chain**, unless policy requires multi-grant consensus. This **differs** from mixing fields from separate chains to fabricate one combined grant.

Example:

```text
Path A: Alice -> Bob (read doc_17, 1 hour TTL)
Path B: Alice -> Bob (update doc_18, 7 day TTL)

Must not combine into:
  read + update doc_17 with 7 day TTL.
```

If a decision evaluates multiple paths, the PDP needs explicit allow/deny combining rules and clear policy so one path's explicit deny is never skipped simply because another path yields allow.

## 8. Root Authority Source and Root Grant Validity

At the head of the chain, G1 must rest on a **verified authority source**, such as:

- Alice owns doc_17 and policy permits owners to issue `read`/`update`.
- Alice holds a `document:delegate` permission directly granted via role/object ACL.
- An approved policy administrator issued the root grant via a dedicated workflow.

**Never** treat `parentGrantId=null` as sufficient proof of a valid root grant. The root grant needs **authority attestation** or verifiable server-side proof alongside tenant, resource, action, issuer, and policy.

### What If Root Authority Changes?

Suppose Alice was permitted to issue G1 as owner on day 1, then transfers ownership to Lan on day 2. Two business models exist:

1. **Continuous authority:** when source authority is lost, G1 and all descendants become unusable.
2. **Issued-grant survives:** G1 stays effective until expiry/revocation even if Alice is no longer owner, **only if explicitly permitted by policy**.

This lesson **chooses the continuous authority model for root authority and revoked authority sources**: if root authority becomes invalid, the entire chain ceases to return `Permit`. Products choosing the other model must document distinct rules/revocation/retention policies rather than letting semantics drift between services.

**You cannot check signatures or parent IDs once at G1 creation and trust them forever** if policy demands rechecking source authority at usage time.

## 9. PEP, PDP, PIP Architecture and Where Nested Delegation Is Checked

```mermaid
sequenceDiagram
  participant C as Carol / Client
  participant E as API / PEP
  participant I as PIP / Graph/DB
  participant D as PDP
  participant B as Business service
  C->>E: GET /documents/doc_17 (Carol's credential)
  E->>E: Authenticate principal, determine action
  E->>I: Load doc_17, real tenant, membership, chain G2→G1
  I-->>E: Complete snapshot + root proof + revisions
  E->>D: Carol + document:read + doc_17 + context
  D->>D: Check every hop, scope, TTL, deny, MFA, policy
  D-->>E: Permit / Deny / NotApplicable / Indeterminate
  alt Permit and obligations satisfied
    E->>B: Read record in exact tenant/object
    B-->>E: Permitted content
    E-->>C: Appropriate DTO response
  else Not Permit
    E-->>C: Safe 403/404/503, no data
  end
```

The **PEP** sits on the server/API or executing service: never letting data or side effects pass prior to authorization. The **PDP** evaluates policy. The **PIP** supplies grant chains, relations, memberships, resources, and root authority from trusted sources. The **PAP** manages/versions policies. Component names matter only when wired to real enforcement; a metadata array alone never blocks a request.

### Outcomes to Distinguish

| Outcome | Meaning | PEP Handling |
| --- | --- | --- |
| `Permit` | Valid authority chain exists and related policies allow | Execute after obligations/guards |
| `Deny` | Lacks permission, grant expired/revoked, exceeds scope/hops, or explicit deny | Do not execute |
| `NotApplicable` | No matching rule in engine | Do not execute (deny by default) |
| `Indeterminate` | Unable to verify PIP/PDP, incomplete/inconsistent snapshot | **Do not execute**; return safe error |

**Fail closed** does not mean every error returns HTTP `403`. Unavailable PIPs may return `503`; however, never fall back to the leaf grant alone to return `Permit`.

## 10. Data Model for Nested Grants

Example database design:

```text
delegation_grants:
  grant_id             UUID primary key
  parent_grant_id      UUID nullable
  issuer_principal_id  text
  grantee_principal_id text
  tenant_id            text
  resource_type        text
  resource_id          text
  actions              set<action>
  purpose              text
  audience             text
  not_before_ms        bigint
  expires_at_ms        bigint
  can_redelegate       boolean
  remaining_hops       integer
  revoked_at           timestamp nullable
  version              bigint
  created_at           timestamp
  created_by           text

root_authority_evidence:
  root_grant_id
  resource_id / tenant_id
  issuer_principal_id
  policy_version / authority_revision
  proof_source / validity
```

**Never store a client-supplied list of principals and infer parents from it.** Every grant needs a controlled `parent_grant_id` link. Across different resource types, use `(resourceType, resourceId)` pairs or namespaced unique IDs. If IDs are unique only per tenant, include `tenant_id` in every key and query.

### Constraints Worth Considering

1. Unique grant ID; parent in the same tenant with valid resource scope.
2. Root creation and child creation must pass **two separate issuance policies**.
3. `issuer(child)=grantee(parent)`; receiving principal is authenticated and matches tenant.
4. No `parentGrantId` cycles; bound traversal depth and duration.
5. Enforce attenuation rules both when **creating** and when **using** grants.
6. Revocation/status/expiry/grant revision must participate in authorization and cache invalidation.
7. No orphaned child grant is ever treated as a root merely because its parent is missing.
8. Change events/audits capture actor, grant, parent, scope, reason, and transaction outcome.

Foreign keys, unique constraints, and triggers provide defense in depth, yet DB constraints do not automatically understand `canRedelegate` or real issuers if the application writes bad rows.

## 11. Illustrative TypeScript: Data Types and Trusted Snapshots

The following snippet intentionally handles **one exact document ID in one tenant**, **user-to-user** delegation, and `read` or `update` actions; excluding groups, wildcards/descendants, cross-tenant sharing, or multi-path combining. This keeps invariants clear without being obscured by complex graph policies.

```ts
type Action = "document:read" | "document:update";

type Actor = {
  id: string;
  active: boolean;
  tenantId: string;          // verified membership in real tenant
  membershipActive: boolean;
  audience: string;          // from server-verified credential
  purpose: string;           // from verified workflow
  mfaVerified: boolean;      // server-evaluated MFA status
};

type Resource = {
  id: string;
  tenantId: string;
  kind: "document";
  state: "active" | "archived";
  authzVersion: number;
};

type DelegationGrant = {
  id: string;
  parentGrantId: string | null;
  issuerId: string;
  granteeId: string;
  tenantId: string;
  resourceId: string;
  actions: readonly Action[];
  audience: string;
  purpose: string;
  notBeforeMs: number;
  expiresAtMs: number;
  canRedelegate: boolean;
  remainingHops: number;
  requiresMfa: boolean;
  revoked: boolean;
};

type RootProof = {
  kind: "verified";
  grantId: string;
  tenantId: string;
  resourceId: string;
  issuerId: string;
  policyVersion: string;
  authorityRevision: string;
};

type ChainSnapshot =
  | {
      kind: "complete";
      grantsLeafFirst: readonly DelegationGrant[];
      rootProof: RootProof;
      relationRevision: string;
    }
  | { kind: "unavailable" };

type Decision =
  | { effect: "Permit"; rootGrantId: string; policyVersion: string }
  | { effect: "Deny"; reason:
      "INVALID_SUBJECT_OR_SCOPE" | "OUT_OF_SCOPE" |
      "EXPIRED_OR_REVOKED" | "INVALID_CHAIN" |
      "ATTENUATION_FAILURE" | "MFA_REQUIRED" }
  | { effect: "Indeterminate"; reason: "AUTHORITY_UNAVAILABLE" };

const MAX_GRANTS_IN_CHAIN = 8; // Illustrative limit; includes root grant.
```

**Important:** `kind="complete"` and `RootProof.kind="verified"` **must never originate from an arbitrary caller body/token**. The PIP is responsible for verifying the graph and root authority proof per policy. TypeScript describes only data shapes; production implementations need runtime validators and trusted sources.

## 12. Illustrative TypeScript: Checking Every Link

```ts
function decideDelegatedDocumentAction(
  actor: Actor,
  action: Action,
  resource: Resource,
  snapshot: ChainSnapshot,
  nowMs: number
): Decision {
  if (!actor.id || !actor.active || !actor.membershipActive ||
      actor.tenantId !== resource.tenantId ||
      resource.kind !== "document" || resource.state !== "active") {
    return { effect: "Deny", reason: "INVALID_SUBJECT_OR_SCOPE" };
  }

  if (snapshot.kind !== "complete") {
    return { effect: "Indeterminate", reason: "AUTHORITY_UNAVAILABLE" };
  }
  const chain = snapshot.grantsLeafFirst; // [G2, G1] in example
  if (chain.length === 0 || chain.length > MAX_GRANTS_IN_CHAIN) {
    return { effect: "Deny", reason: "INVALID_CHAIN" };
  }

  const leaf = chain[0];
  if (leaf.granteeId !== actor.id) {
    return { effect: "Deny", reason: "INVALID_SUBJECT_OR_SCOPE" };
  }

  const seen = new Set<string>();
  for (let i = 0; i < chain.length; i++) {
    const g = chain[i];
    const parent = i + 1 < chain.length ? chain[i + 1] : null;

    if (!g.id || !g.issuerId || !g.granteeId ||
        seen.has(g.id) || !Number.isInteger(g.remainingHops) ||
        g.remainingHops < 0 ||
        (g.canRedelegate && g.remainingHops === 0)) {
      return { effect: "Deny", reason: "INVALID_CHAIN" };
    }
    seen.add(g.id);

    if (g.tenantId !== resource.tenantId ||
        g.resourceId !== resource.id ||
        g.audience !== actor.audience ||
        g.purpose !== actor.purpose) {
      return { effect: "Deny", reason: "OUT_OF_SCOPE" };
    }
    if (g.revoked || nowMs < g.notBeforeMs ||
        nowMs >= g.expiresAtMs || g.notBeforeMs >= g.expiresAtMs) {
      return { effect: "Deny", reason: "EXPIRED_OR_REVOKED" };
    }
    if (!g.actions.includes(action)) {
      return { effect: "Deny", reason: "OUT_OF_SCOPE" };
    }
    if (g.requiresMfa && !actor.mfaVerified) {
      return { effect: "Deny", reason: "MFA_REQUIRED" };
    }

    if (parent) {
      if (g.parentGrantId !== parent.id ||
          g.issuerId !== parent.granteeId ||
          !parent.canRedelegate || parent.remainingHops <= 0) {
        return { effect: "Deny", reason: "INVALID_CHAIN" };
      }
      if (!g.actions.every(a => parent.actions.includes(a)) ||
          g.notBeforeMs < parent.notBeforeMs ||
          g.expiresAtMs > parent.expiresAtMs ||
          g.remainingHops > parent.remainingHops - 1) {
        return { effect: "Deny", reason: "ATTENUATION_FAILURE" };
      }
    } else if (g.parentGrantId !== null) {
      // PIP omitted an ancestor: never promote a child to root.
      return { effect: "Deny", reason: "INVALID_CHAIN" };
    }
  }

  const root = chain[chain.length - 1];
  const proof = snapshot.rootProof; // Verified by PIP, not from client.
  if (proof.grantId !== root.id ||
      proof.issuerId !== root.issuerId ||
      proof.resourceId !== resource.id ||
      proof.tenantId !== resource.tenantId ||
      !proof.policyVersion || !proof.authorityRevision) {
    return { effect: "Deny", reason: "INVALID_CHAIN" };
  }

  // This verifies only the delegation chain.
  // PEP must combine denies, ABAC, and supplementary PDP permissions.
  return {
    effect: "Permit",
    rootGrantId: root.id,
    policyVersion: proof.policyVersion
  };
}
```

### Guarantees Provided by the Code

| Check | Consequence If Missing |
| --- | --- |
| `leaf.granteeId === actor.id` | Someone else grabs the leaf grant to impersonate Carol |
| `child.parentGrantId === parent.id` | Splices grants from different origins into a fake chain |
| `child.issuerId === parent.granteeId` | Unauthorized party creates child grants |
| `parent.canRedelegate` and `remainingHops` | Onward delegation even when recipient lacks forwarding rights |
| `child.actions ⊆ parent.actions` | Bob grants `delete` when holding only `read` |
| Same tenant/resource | A's `doc_17` permission used on `doc_18` or B |
| Same audience/purpose | Web UI grant used in another workload/admin context |
| Interval within parent and currently active | Child grant outlives parent grant |
| Revocation checked at every hop | G1 revoked yet G2 still yields `Permit` |
| Root proof | Orphan grant claims to be root grant |
| Visited set / max chain | Cycles or unbounded traversal |

### Limitations of the Illustrative Function

- Returning `Permit` applies **strictly to the delegation-chain component**. Overall policy still considers explicit denies, ABAC, clearance, tenant status, resource fields, and obligations; **never call this function and skip all other rules**.
- Only one exact document ID is allowed; `folder descendants`, group grants, audience/purpose sets, or multi-resource grants require dedicated evaluators proving attenuation in every dimension.
- Root proof here is an **attestation supplied by the PIP**. To enforce *continuous authority*, the PIP must re-verify that the root issuer holds current authority, including owner/role/ACL and root status; if unreachable, return `snapshot.kind="unavailable"`.
- The PIP must return **a complete and consistent chain** from leaf to root, runtime-validated for integrity/tenant/identifiers. If another grant imposes an explicit deny, combine denies per policy outside this function.
- **Status of issuers at intermediate hops** also needs clear policy: a system may rule that when Bob is disabled or leaves the tenant, all grants issued by Bob lose validity; in that case, the PIP must check current issuer/membership for every hop, not just Carol and the root. This example does not enforce that intermediate-hop policy on its own.
- `nowMs` must be trusted server time; expiration must never be computed from a client clock.
- The function does not prevent grant/role changes after a decision is made. Writing data or issuing new grants requires transaction/consistency guards at commit time.
- If an app supports anonymous links or external guests lacking tenant membership, policy can have a separate branch; **never drop membership checks inside this internal branch** just to accommodate external sharing.

## 13. Server PEP: Combining Delegation with Remaining Authority

An endpoint reading a document **must never** accept `grantChain` or `rootProof` from a JSON body and trust them as authority. The PEP may obtain a leaf-grant ID from a verified credential or server lookup, then let the PIP assemble the chain and policy:

```ts
// Express-like pseudocode. Dependencies implemented by application.
async function readDelegatedDocument(req: Request, res: Response) {
  const requestId = createTrustedRequestId();
  const principal = await authenticateRequest(req);
  if (!principal) {
    return res.status(401).json({ error: "UNAUTHENTICATED", requestId });
  }

  const id = parseDocumentId(req.params.id);
  if (!id) {
    return res.status(404).json({ error: "NOT_FOUND", requestId });
  }

  let doc: Resource | null;
  let actor: Actor;
  let chain: ChainSnapshot;
  let baseDecision: {
    effect: "Permit" | "Deny" | "NotApplicable" | "Indeterminate"
  };
  try {
    doc = await documents.loadVerifiedById(id);
    if (!doc) return res.status(404).json({ error: "NOT_FOUND", requestId });
    actor = await trustedActors.forTenant(principal, doc.tenantId, req);
    chain = await delegationPip.loadCompleteChainAndRootProof({
      principalId: actor.id,
      action: "document:read",
      tenantId: doc.tenantId,
      resourceId: doc.id,
      verifiedCredential: principal.delegationCredential
    });
    baseDecision = await policyDecisionPoint.evaluateNonDelegationGuards({
      actor, action: "document:read", resource: doc, requestContext: req
    });
  } catch {
    return res.status(503).json({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  const delegation = decideDelegatedDocumentAction(
    actor, "document:read", doc, chain, Date.now()
  );
  const permitted = delegation.effect === "Permit" &&
    baseDecision.effect === "Permit";

  await auditAuthorizationDecision({
    requestId, actorId: actor.id, tenantId: doc.tenantId,
    action: "document:read", resourceId: doc.id,
    chainEffect: delegation.effect,
    otherPolicyEffect: baseDecision.effect,
    combinedPermit: permitted
  });

  if (!permitted) {
    const unavailable = delegation.effect === "Indeterminate" ||
      baseDecision.effect === "Indeterminate";
    return res.status(unavailable ? 503 : 404).json({
      error: unavailable ? "AUTHORIZATION_UNAVAILABLE" : "NOT_FOUND",
      requestId
    });
  }

  res.setHeader("Cache-Control", "no-store");
  const authorizedDto = await documents.loadAuthorizedReadDto(
    doc.id, doc.tenantId
  );
  return res.status(200).json({ data: authorizedDto, requestId });
}
```

This is **architectural pseudocode**, not standalone runnable code. `documents.loadVerifiedById` assumes globally unique IDs; if IDs are unique only per tenant, key by `(tenantId, id)` with verified tenant scope. `verifiedCredential` must never be treated as an all-powerful object merely because it is "signed"; verify issuer, audience, expiry, subject binding, and grant linkage from trusted sources.

**Operational note:** auditing, DTO reading, and DBs can also fail; production code must fail safely, never reading/writing data after a decision lacking sufficient proof. If immediate revocation is required, add appropriate guards, versioned checks, or re-evaluation before streaming content. Never return `200` with out-of-scope data even when the chain returned `Permit` if ABAC or an explicit deny blocks it.

## 14. Issuing Child Grants: Checks at Creation Time

Carol using read access and Bob **creating G2** are **two distinct actions**. To issue G2, verify Bob is G1's grantee, G1 permits onward delegation, G2 strictly narrows authority, and all creation-time conditions hold.

```ts
// Pseudocode for child grant creation command: never accept DB entities from client.
type ChildGrantRequest = {
  parentGrantId: string;
  granteeId: string;
  actions: readonly Action[];
  expiresAtMs: number;
  canRedelegate: boolean;
  remainingHops: number;
};

async function createChildDelegation(
  verifiedIssuer: { id: string; tenantId: string },
  command: ChildGrantRequest
) {
  return db.transaction(async tx => {
    // Lock/guard G1; source policy and grant lineage must also remain valid.
    const parent = await tx.loadGrantForUpdate(command.parentGrantId);
    if (!parent || parent.granteeId !== verifiedIssuer.id ||
        parent.tenantId !== verifiedIssuer.tenantId) {
      throw new AccessDenied("INVALID_PARENT_OR_ISSUER");
    }

    await requireCompleteActiveParentChain(parent.id, tx);
    await requirePermit(verifiedIssuer, "delegation:create-child", parent, tx);

    if (!parent.canRedelegate || parent.remainingHops <= 0) {
      throw new AccessDenied("REDELEGATION_NOT_ALLOWED");
    }
    if (command.actions.length === 0 ||
        !command.actions.every(a => parent.actions.includes(a))) {
      throw new AccessDenied("ACTION_ESCALATION");
    }
    if (!Number.isInteger(command.remainingHops) ||
        command.remainingHops < 0 ||
        command.remainingHops > parent.remainingHops - 1 ||
        (command.canRedelegate && command.remainingHops === 0)) {
      throw new AccessDenied("DEPTH_ESCALATION");
    }

    const now = trustedClock.nowMs();
    if (now < parent.notBeforeMs || now >= parent.expiresAtMs ||
        command.expiresAtMs <= now ||
        command.expiresAtMs > parent.expiresAtMs) {
      throw new AccessDenied("INVALID_TIME_WINDOW");
    }

    const recipient = await tx.loadEligibleTenantPrincipal(
      verifiedIssuer.tenantId, command.granteeId
    );
    if (!recipient) throw new AccessDenied("INVALID_RECIPIENT");

    // All remaining fields are derived from parent/server,
    // never letting client pick tenant/resource/audience/purpose.
    const child = {
      id: newServerGrantId(),
      parentGrantId: parent.id,
      issuerId: verifiedIssuer.id,
      granteeId: recipient.id,
      tenantId: parent.tenantId,
      resourceId: parent.resourceId,
      actions: [...command.actions],
      audience: parent.audience,
      purpose: parent.purpose,
      notBeforeMs: Math.max(now, parent.notBeforeMs),
      expiresAtMs: command.expiresAtMs,
      canRedelegate: command.canRedelegate,
      remainingHops: command.remainingHops,
      requiresMfa: parent.requiresMfa,
      revoked: false
    };

    await tx.insertGrantWithParentVersionGuard(child, parent.version);
    await tx.appendDelegationOutbox({
      action: "delegation:created",
      grantId: child.id, parentGrantId: parent.id,
      tenantId: child.tenantId, issuerId: child.issuerId
    });
    return child.id;
  });
}
```

**Still pseudocode:** `ChildGrantRequest` must be parsed from `unknown` using a runtime allowlist/validator before reaching the service. Validate `actions` limits, grantee, tenant, fan-out quotas, self-delegation, idempotency, and field structure per policy. `requireCompleteActiveParentChain` is assumed to check **provenance and all ancestors**; calling a helper that fetches only the immediate parent could still issue G2 from a G1 that lost root authority.

### Write in the Same Transaction, Prevent TOCTOU

A caller may hold permission at PEP check time yet have the parent revoked before INSERTing the child. `insertGrantWithParentVersionGuard` and the transaction must protect parent version, authority revision, required memberships/ABAC, resource state, and current entitlements per consistency model.

Locking only the parent row **does not lock** other decision sources like owner/role policies residing in other tables or services. Across service boundaries, use consistency tokens, command serialization, revocable short-lived capabilities, or commit-time re-verification depending on risk. Never promise immediate consistency on eventually consistent infrastructure.

## 15. SQL: Walking Parent Grants and Verifying the Path

In PostgreSQL, start from the leaf grant and walk upward to parents with a recursive CTE:

```sql
-- Conceptual: grant_id / parent_grant_id are UUIDs.
WITH RECURSIVE chain AS (
  SELECT
    g.grant_id, g.parent_grant_id,
    g.issuer_principal_id, g.grantee_principal_id,
    g.tenant_id, g.resource_id,
    0 AS depth,
    ARRAY[g.grant_id] AS visited
  FROM delegation_grants g
  WHERE g.grant_id = :leaf_grant_id
    AND g.tenant_id = :verified_tenant_id

  UNION ALL

  SELECT
    parent.grant_id, parent.parent_grant_id,
    parent.issuer_principal_id, parent.grantee_principal_id,
    parent.tenant_id, parent.resource_id,
    c.depth + 1,
    c.visited || parent.grant_id
  FROM delegation_grants parent
  JOIN chain c
    ON parent.grant_id = c.parent_grant_id
   AND parent.tenant_id = c.tenant_id
  WHERE c.depth < :max_depth
    AND NOT (parent.grant_id = ANY(c.visited))
)
SELECT *
FROM chain
ORDER BY depth ASC;
```

**Never treat the SQL row count as sufficient proof.** The query may stop early because a parent was deleted, belongs to another tenant, forms a cycle, or exceeds max depth. The PIP must verify:

- A valid, unique leaf bound to the calling actor/action/resource exists.
- Every child actually points to the loaded parent; `issuer(child) = grantee(parent)`.
- No cycles; the final node genuinely has `parentGrantId=null`.
- The final node carries server-verified root proof.
- Every grant remains active, unrevoked/unexpired, and properly attenuated.
- Consistent snapshot across parents/grants/policy/memberships as required.
- Missing ancestors or DB timeouts mean **insufficient proof of authority**, never silently promoting a child to root.

**Never alter the SQL to mix tenants** just to find a grant when the parent has a different tenant. That must be treated as an invalid link or handled by a separately designed external delegation workflow.

## 16. Tenant Isolation and Bounds on Delegated Authority

Permission `document:read@org_a/doc_17` is not automatically valid on `org_b/doc_17` even when document IDs collide. In multi-tenant systems:

- Grant, parent, resource, membership, root authority, and actor must share the same tenant under this lesson's **same-tenant model**.
- Client-chosen `tenantId` in URL/body/header is only a parameter, never proof of authority.
- An admin in org_a cannot create delegation chains in org_b.
- If the root grant covers a folder, every parent–child edge must be verified within the same tenant.
- Multi-tenant principals must use **the role/membership in the resource's real tenant**, never their highest role anywhere.
- List/search queries, file contents, grant metadata, and audits must filter by authorized tenant/action.

### External Guests and Cross-Tenant Delegation

If an organization intentionally lets a user outside org_a read an org_a document, that is a **separate policy branch**:

```text
External grant:
  issuer         = party holding share authority in org_a
  grantee        = verified external principal
  resource       = doc_17@org_a
  action         = document:read
  audience       = designated application / client
  expiresAt      = specific timestamp
  redelegation   = false (safe initial assumption)
```

External grantees do not become tenant-wide members/admins. Never remove tenant checks in internal evaluators and implicitly let guests traverse internal chains. External sharing must verify issuer, recipient identity, link/capability binding, audience, action, resource, expiry, revocation, and field-level restrictions.

## 17. Revocation: Revoking One Link Invalidates the Entire Branch

```mermaid
flowchart TD
  A["G1 Alice → Bob"] --> B["G2 Bob → Carol"]
  A --> C["G3 Bob → Lan"]
  B --> D["G4 Carol → Dung"]
  R["Revoke G1"] -. "invalidates proof path" .-> A
```

When G1 is revoked, **G2, G3, and G4 no longer have a valid chain** under the lesson's continuous authority policy, even if child grant rows have not been deleted. Similarly, revoking G2 breaks G4's authority path while G3 remains unaffected if routed solely through G1.

**Two main implementation approaches:**

1. **Logical cascading:** retain child grants for audit while evaluators always verify all ancestors; once G1 is revoked, no descendant yields `Permit`.
2. **Materialized cascading:** mark descendants revoked and emit cache invalidation events for optimization; still handle races/partial failures and evaluate against sources of truth.

Physically deleting all child grants is not required. Retaining history aids auditing, provided read access and retention are governed.

### Triggers That Change Decisions

- Parent or child grant is revoked, expires, or changes action/scope.
- Issuer loses root authority, ownership changes, or role is revoked.
- Principal is disabled, leaves tenant, loses membership, or MFA ceases to satisfy policy.
- Document moves tenant/parent/owner, is archived, or changes classification.
- Policy version changes or a new deny is added.
- Request audience, purpose, or context differs from chain caveats.

**Never "extend G2" if G1 has expired** via a simple update on G2. Valid extension requires fresh authority and controlled grant creation/update workflows; never reset root authority.

## 18. Caching, Consistency, and Time-Dependent Authority

Decision caching depends on the **entire chain**, not just the leaf ID:

```text
cache key / revision context:
  subject + action + resource/tenant + audience/purpose
  + root-authority revision + grant-chain revision
  + issuer/membership/role revision
  + policy version + required context/expiry
```

Carol's cached `Permit` on G2 must never outlive:

- The shortest validity window among all grants in the chain.
- Shorter session/MFA or policy time constraints.
- The product's committed revocation latency bound.

**Short TTL is only part of the solution:** if immediate revocation is required, pair with invalidation/version checks/consistent reads or avoid caching sensitive decisions. Revoking G1 must invalidate or mark stale **caches of all descendants**.

### Usage-Time Races

```text
t0: Carol invokes document:update; G2 is active
t1: PDP returns Permit
t2: Bob has authority on G1 revoked
t3: API executes UPDATE using stale Permit
```

For write actions, require transactions/guards/re-evaluation upholding committed revocation and consistency policies. Comparing only `document.version` may miss G1's revocation because the document row itself didn't change. The system needs chain/authority revisions or corresponding action serialization.

## 19. Token Delegation, On-Behalf-Of, and Confused Deputy

A token issued to a service **does not automatically guarantee** the caller can re-delegate authority. Distinguish:

1. **Authentication:** which service/workload is calling, and does the token have valid issuer/audience?
2. **Actor attribution:** on whose behalf is the service acting, and which delegation chain is authorized?
3. **Authorization:** is the grant chain real, still active, and matching action/resource/tenant/audience/purpose?
4. **Execution:** is the service using strictly the bounded permission, or using its broad credential to do extra operations?

### Confused Deputy

```text
Carol calls report-service:
  "Export org_b data, I have a grant to read doc_17@org_a"

report-service has technical privilege to read multi-tenant data.
If the service checks only "caller authenticated"
and uses its admin/workload privilege to export org_b:
  Confused deputy / privilege escalation.
```

Services must **bind requests to the root actor, delegated grant, and target scope**, never turning infrastructure privileges into business permissions for users. With token exchange/on-behalf-of, validate issuer/audience/scopes and child-token issuance policies; narrow token scopes **do not replace** matching real grants, tenants, and revocations when the application requires it.

### Never Treat Bearer Capabilities as Human Identities

A capability can be used by whoever possesses the token. When policy requires **Carol as grantee**, bind the token/grant to authenticated Carol or an appropriate proof-of-possession. When policy intends an anonymous shared link, that is a separate model: the link is a bounded bearer capability requiring scope, TTL, audience, revocation, and leak protection rather than blindly applying this lesson's identity-based delegation checks.

## 20. Workers and Async Jobs: Check Both Enqueue and Execute

Suppose Carol holds `document:read` via G2 and requests creating an export job:

```text
POST /jobs/export
actor = Carol
resource = doc_17@org_a
delegationLeafGrant = G2
```

To stay secure:

- At **enqueue**, check the separate `document:export` action (`read` never implies export) and matching scope; never trust arbitrary grant IDs from body.
- At **execute**, the worker holds its own workload identity alongside the root actor and approved chain; re-check per policy or use a bounded capability with appropriate revocation support.
- If G1/G2 expired before execution, never rely indefinitely on an old `Permit`.
- `GET /jobs/{id}` and `/download` must enforce separate permissions on metadata and outputs.
- Events/outboxes must carry real tenant ID, resource, actor, grant chain reference, and policy version, avoiding turning a job ID into blanket authority.
- When a task fails or is denied in the worker, never emit responses/files of another tenant; audits distinguish accepted requests from business outcomes.

**`202 Accepted` does not mean export finished or stays authorized forever.** Never assume safety just because the enqueue API had authorization middleware.

## 21. Auditing Delegation: Tracing Back to the Root Grant

An audit event for Carol reading doc_17 could look like:

```json
{
  "requestId": "req_510",
  "actorId": "user_carol",
  "tenantId": "org_a",
  "resourceType": "document",
  "resourceId": "doc_17",
  "action": "document:read",
  "delegation": {
    "leafGrantId": "G2",
    "rootGrantId": "G1",
    "chainDepth": 2,
    "issuerPath": ["user_alice", "user_bob"],
    "grantee": "user_carol",
    "rootAuthorityRevision": "authz-221",
    "chainRevision": "grants-310"
  },
  "policyVersion": "delegation-v4",
  "decisionEffect": "Permit",
  "enforcementOutcome": "RESPONSE_ALLOWED",
  "timestamp": "2026-11-28T10:10:00Z"
}
```

The event above is **illustrative**, not real data. In multi-tenant environments, logged paths/grant histories may contain sensitive identities. Store only needed details with proper access/retention policies; general audits can record chain digests while keeping full details in a separately authorized audit store.

### What to Audit on Grant Creation and Revocation?

| Event | Attributes to Consider |
| --- | --- |
| `delegation:root-issued` | Root authority proof, issuer, grantee, action/scope, policy version |
| `delegation:child-issued` | Parent grant, issuer=parent grantee, attenuation, depth, expiry |
| `delegation:issue-denied` | Sender, action, reason, zero side effects |
| `delegation:revoked` | Grant, who revoked, reason, impacted descendant scope |
| `delegation:used` | Actor, leaf/root, resource/action/tenant, decision, and outcome |
| `delegation:indeterminate` | PIP/proof/consistency error, do not execute |

A PDP `Permit` does not prove a document was returned or a mutation committed; **decision** and **enforcement outcome** must be recorded separately. Grantees must never be able to alter/delete audit records, especially when holding resource admin rights.

## 22. Common Implementation Mistakes

| Mistake | Typical Scenario | Remediation |
| --- | --- | --- |
| Checking only the leaf grant | G2 unexpired while G1 revoked | Check entire chain from leaf to root |
| Skipping `canRedelegate` | Bob has read yet issues grant to Carol | Enforce child-grant issuance policy |
| Granting broader actions than parent | G2 has delete when G1 has only read | Enforce action subsets |
| Extending expiry past parent | G2 lives until 2027, G1 ends 2026 | Interval attenuation |
| Resetting depth | Every hop resets `remainingHops=5` | Decrement hops from parent |
| Splicing disparate grants | Taking resource from A, TTL from B | Parent grant ID + coherent path |
| Leaving root unverified | Grant with `parent=null` claims authority | Root issuer proof from PIP |
| Mixing tenants | G1@org_a issues G2@org_b | Same-tenant constraint |
| Blind to resource hierarchy | Folder grant used for out-of-branch document | Trusted scope/parent validation |
| Using client clock | Caller extends TTL via wrong time | Trusted server time |
| Trusting actor in body | Caller sends `issuerId=owner` | Authenticated issuer, server mapping |
| Ignoring audience/purpose | Web token used for internal export | Context/caveat validation |
| Using stale cached Permit | Parent revoked yet child still reads | Chain revision + invalidation |
| Inserting child before checking | API returns 403 yet G2 saved in DB | Guard before commit + no-side-effect tests |
| Skipping explicit denies | One allow path masks an applicable deny | Clear policy combining |
| Worker bypasses PEP | Admin service token runs org_b job | On-behalf-of + tenant/action checks |
| Using grant as authentication | Knowing G2 ID lets attacker pose as Carol | Identity binding or separate capability policy |
| Unbounded recursion | Cyclic chain or excessive depth | Visited set / max depth / fail closed |
| Treating missing parent as root | Orphan G2 granted access | Root proof and completeness |
| Auditing only 200/403 | Unknown who issued G2 or revoked | Events with grant path/decision/outcome |

## 23. Nested Delegation Test Matrix

Test using synthetic data in an authorized environment. Every test needs a positive control and verifies **zero DB/event/job/output changes on Deny**.

| # | Scenario | Expected |
| --- | --- | --- |
| 1 | G1 Alice→Bob read/update, G2 Bob→Carol read; Carol reads doc_17 | `Permit` if all policies hold |
| 2 | Carol updates doc_17 using only read G2 | `Deny` |
| 3 | Bob updates doc_17 via G1 update | May `Permit` |
| 4 | Bob issues read G2 within G1 bounds | Can create grant if `canRedelegate` |
| 5 | Bob issues delete G2 when G1 lacks delete | Cannot issue |
| 6 | Bob issues G2 for doc_18 when G1 covers only doc_17 | Cannot issue |
| 7 | Bob issues G2@org_b from G1@org_a | Cannot issue |
| 8 | G2.expiresAt after G1.expiresAt | Cannot issue |
| 9 | G2.notBefore before G1.notBefore | Invalid |
| 10 | G1 has `canRedelegate=false` | Bob cannot issue child |
| 11 | G1 has `remainingHops=0` | Cannot issue child |
| 12 | G1 remainingHops=1, G2 remainingHops=1 | Invalid |
| 13 | G2 remainingHops=0 yet canRedelegate=true | Invalid per sample policy |
| 14 | Carol tries issuing G3 from non-redelegable G2 | Cannot issue |
| 15 | G2 issuer differs from G1.grantee | Invalid chain |
| 16 | G2 parentGrantId points to forged G1 | Invalid chain |
| 17 | G2 parent=null lacking root proof | Grant no access |
| 18 | Parent deleted / unloadable | No `Permit` |
| 19 | Parent relations contain a cycle | No infinite loop, no `Permit` |
| 20 | Chain deeper than limit | No `Permit` |
| 21 | G1 revoked while G2 remains in DB | Carol cannot use G2 |
| 22 | G2 revoked while G1 remains active | Carol denied; Bob via G1 may still be permitted |
| 23 | G1 expired while G2 unexpired (corrupt data) | No `Permit` |
| 24 | G2 expired per trusted clock | No `Permit` |
| 25 | Alice loses root authority under continuous policy | Whole chain loses Permit |
| 26 | Actor Carol disabled or loses membership | No `Permit` |
| 27 | Carol alters `issuerId` or `rootProof` in body | Does not affect authority |
| 28 | Another user guesses G2 ID and calls read | Cannot impersonate grantee |
| 29 | Request audience/purpose differs from caveats | No `Permit` |
| 30 | MFA no longer satisfied when G1 requires MFA | No `Permit` |
| 31 | Explicit deny ACL on doc_17 | No `Permit` despite valid chain |
| 32 | Carol holds admin role in org_b yet grant@org_a | Role B never alters scope A |
| 33 | Bob holds two independent grants and tries merging action/TTL | Never forms forged chain |
| 34 | Folder grant, document moved out of branch | Never uses stale out-of-scope authority |
| 35 | Parent revoked between check and child commit | No unauthorized child written |
| 36 | Parent revoked between check and document update | Guarded per consistency policy |
| 37 | Cache holds G2 Permit after G1 revoked | Must invalidate within revocation SLA |
| 38 | Worker executes after G2 expires | Never bypasses expiry/revocation |
| 39 | Downloading job output using metadata-read-only grant | Cannot download out-of-scope content |
| 40 | PIP timeout or missing root proof | `Indeterminate`/safe error; do not execute |
| 41 | GraphQL/gRPC invokes equivalent REST action | Never bypasses chain/policy |
| 42 | Error response leaks another tenant's issuer name/ACL | Never disclose sensitive data |
| 43 | Deny returns 403 yet G2 was inserted in DB | Test FAIL due to unauthorized side effect |
| 44 | Audit logs both chain and outcome | Traceable without logging secrets |
| 45 | One path valid while another has active deny | Follows defined deny/allow combining rule |
| 46 | Client sends fake `tenantId=org_a` for B resource | Never uses forged scope |
| 47 | Credential switches to another principal between enqueue/execute | Worker checks actor/workload and scope |
| 48 | Disallowed self-delegation / principal cycle | Blocked or never resets permissions/TTL/depth |

### Illustrative Integration Tests

```ts
// Test pseudocode; helpers implemented by test suite.
test("revoke an ancestor invalidates nested delegate", async () => {
  const before = await api.get("/documents/doc_17", { as: "carol" });
  expect(before.status).toBe(200); // Positive control.

  await fixture.revokeGrantAsAuthorizedIssuer("G1");

  const after = await api.get("/documents/doc_17", { as: "carol" });
  expect([403, 404]).toContain(after.status);
  expect(JSON.stringify(after.body)).not.toContain("DOC_17_SECRET");
});

test("child grant cannot expand actions or tenant", async () => {
  const grantsBefore = await fixture.grantCount("org_a");
  const otherTenantGrantsBefore = await fixture.grantCount("org_b");
  const response = await api.post("/delegations", {
    parentGrantId: "G1",
    granteeId: "carol",
    actions: ["document:delete"],
    tenantId: "org_b"
  }, { as: "bob" });

  expect([400, 403, 422]).toContain(response.status);
  expect(await fixture.grantCount("org_a")).toBe(grantsBefore);
  expect(await fixture.grantCount("org_b"))
    .toBe(otherTenantGrantsBefore);
});
```

**Verify real data after Deny:** count grants, query DB by tenant, events/outboxes, jobs, and outputs. An endpoint returning `403` after creating a grant is still a **violation**. Positive controls must run with valid grants; otherwise, negative tests might pass simply because fixtures/services are broken. Tests assume G2 and G1 start active; production tests should reset fixtures for order independence.

## 24. Case Studies

**Scenario A — Permission received vs. permission to onward-delegate.** Alice grants Bob `document:read` on doc_17 yet G1 has `canRedelegate=false`. Bob still creates G2 for Carol because the API checked only whether Bob could read the document. Where is the bug?

**Answer:** `document:read` does not grant `delegation:create-child`. You must verify G1 `canRedelegate`, depth, action/resource scope, issuer, and source authority before saving G2.

**Scenario B — Non-decreasing TTL.** G1 expires on 30/11; Bob issues G2 to Carol until 05/12. If G2 carries a valid signature, can Carol read after 30/11?

**Answer:** No under this lesson's attenuation policy. G2 cannot have `expiresAt` past G1, and once G1 expires the chain stops returning `Permit`. Signatures verify token integrity, not chain policy.

**Scenario C — Splicing two grants.** Bob holds G1 to read doc_17 for one hour and H1 to update doc_18 for one week. Bob creates G2 to update doc_17 for one week. Is this valid?

**Answer:** No. There is no single **valid authority path** for `update@doc_17` for one week. Never splice action/resource/TTL from separate grants.

**Scenario D — Orphaned parent.** Carol has G2 specifying `parentGrantId=G1`, yet the DB cannot find G1 due to an error. A developer treats G2 as root and grants access. Is that acceptable?

**Answer:** No. Non-null `parentGrantId` proves it is not a root. Missing the source leaves the PIP lacking sufficient proof: never `Permit`, and log/investigate appropriately.

**Scenario E — Different tenant.** Alice holds rights only on `doc_17@org_a`. Bob uses G1 to issue a grant to Carol on `doc_17@org_b` (colliding ID). Why must this be denied?

**Answer:** Tenant is part of the scope. The server must verify the real tenant of the document and every grant; colliding IDs confer no rights. Cross-tenant sharing requires a dedicated external policy.

**Scenario F — Revoked while job queued.** Carol enqueues an export using G2, then Alice revokes G1 before the worker executes. Should the worker rely on the enqueue-time Permit?

**Answer:** Not by default. Under continuous authority, chain authority was lost. The worker must recheck or follow an approved scoped/TTL/revocation capability mechanism; `202` never creates eternal permission.

**Scenario G — Broadly privileged service.** Report service holds credentials able to read all tenants. Carol requests exporting org_b despite G2 only reading doc_17@org_a. The service uses its broad credential to export B. What is this?

**Answer:** **Confused deputy**. Technical workload authority must never substitute for the caller's delegated authority; bind actor, resource, tenant, action, and grant chain.

**Scenario H — Root owner changes.** Alice was owner when issuing G1, then transfers ownership to Lan. G2 has not expired. Does it remain valid?

**Answer:** **Depends on policy.** This lesson chooses continuous authority: losing root authority stops the chain from returning `Permit`. Products choosing an issued-grant-survives model must define clear rules/expiry/revocation and test consistently rather than guessing.

## 25. Implementation Checklist

- [ ] Clearly distinguish single-hop delegation, nested delegation, sharing, impersonation, role assignment, and workload on-behalf-of?
- [ ] Final actor authenticated, grant bound to exact grantee, never using grant ID as default authentication?
- [ ] Every child points to a real parent grant ID; `issuer(child)=grantee(parent)`?
- [ ] Root grant carries issuance-authority proof from a trusted server source, never relying on self-declared `parent=null`?
- [ ] System explicitly chooses **continuous authority** or **issued-grant survives** and enforces consistently?
- [ ] Every action in child is a subset of parent, never mixing actions from another chain?
- [ ] Tenant/resource scope, audience, purpose, and ABAC conditions never widen?
- [ ] `canRedelegate` verified **at every hop** and depth decreases relative to parent?
- [ ] Child time window fits inside parent window; expired/revoked grants at any hop halt access?
- [ ] Chain traversal is bounded, uses a visited set, and separates real roots from missing parents and source errors?
- [ ] Graph/ACL/issuer/role/relations loaded completely by PIP with consistent tenant/revisions?
- [ ] PEP always combines chain outcome with explicit denies, RBAC/ABAC, object/field policies, and context?
- [ ] Child-grant issuance endpoint uses DTO allowlist and validates issuer, recipient, and parent version in a transaction?
- [ ] Races involving revoke/role/owner/tenant changes before commit are handled per consistency model?
- [ ] Parent revocation invalidates or stales descendant caches within the revocation commitment?
- [ ] Workers/jobs, GraphQL/gRPC/downloads enforce action, tenant, and chain policies equivalent to REST?
- [ ] Audits capture leaf/root, actor/issuer path, tenant/resource, policy/authority revisions, decision, and outcome?
- [ ] Never disclose grant chains/owners/ACLs of another tenant to unauthorized callers?
- [ ] Negative tests assert **zero side effects**, covering action escalation, TTL, depth, splicing, tampering, revocation, and outages?

## 26. Conclusion

**Checking nested delegation** is not simply finding "a grant issued to Carol." To authorize a request, the system must prove **a continuous, trustworthy, non-expanding authority chain** from the issuing source to the current actor: **exact grantor and grantee at every hop; exact action/resource/tenant; strictly narrowed time windows, audience, purpose, depth, and conditions; every grant active; and root authority still valid per policy**.

Grounded in **RBAC, ABAC, object-level and tenant-level permissions**, nested delegation must be enforced at the **server PEP**, decided by the **PDP** using **PIP** evidence, alongside transaction guards, chain-wide revocation, cache/versioning, auditing, and tests covering secondary paths like workers, legacy APIs, and service-to-service calls. Whenever any link is missing or evidence is insufficient, **deny by default / fail closed** is the safe choice; delegation's flexibility must never open a privilege-escalation path beyond **least privilege**.
