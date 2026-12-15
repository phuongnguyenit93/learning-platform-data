# Delegation Chain: Multi-Hop Delegation Chains in Authorization

## 1. What Problem Does a Delegation Chain Solve?

In collaborative systems, one principal sometimes needs to **delegate part of their ability to perform work** to another principal. The recipient may in turn hand off a subset of that work to a service or another user. When authority passes through multiple steps, the system must verify **the entire delegation chain**, rather than merely trusting that the final actor holds a token or appears in a list.

Example SaaS reporting application for tenant `T1`:

```text
Alice (holds reporting authority in T1)
  └─ delegates to Binh report:export on R42 until 17:00
       └─ Binh hands off job R42 to report-worker until 16:30
            └─ Worker calls API to export report R42
```

To permit the worker to export R42, the backend must verify that **Alice had authority to create the initial delegation**, Binh had **re-delegation** permission, the worker's grant **is no broader than Binh's grant**, every grant remains active, the resource belongs to the permitted tenant, the worker is the exact final recipient, and the action is enforced on the server.

A grant allowing `report:read` **cannot automatically become** `report:export` at a later step. A grant for R42 **does not unlock** R43. Being delegated authority in tenant T1 **confers no rights** in T2. An unexpired token **is insufficient** if a source grant was revoked or policy requires re-evaluation at execution time.

Within the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this extends the **subject – action – resource – context** model, distinguishing authentication from authorization, coordinating RBAC/ABAC, object and tenant permissions, server-side enforcement, policy management, auditing, and testing access vulnerabilities.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **direct delegation**, **subdelegation**, **impersonation**, **service delegation**, and **permission grants**.
2. Model chains `delegator → delegatee → ... → final actor` with each grant carrying explicit scope and duration.
3. Explain the **attenuation** principle: authority may narrow, never automatically widen across hops.
4. Check **use**, **delegate**, and **re-delegate** permissions as separate decisions.
5. Design controls for tenant, object, audience, MFA, depth, expiry, revocation, policy version, and audit trails.
6. Enforce at PEP/PDP using trusted facts, preventing confused deputy, token replay, and TOCTOU.
7. Write negative tests for forged chains, expired grants, wrong-action paths, cross-tenant edges, and late-running jobs.

## 2. Terminology and Responsibility Boundaries

| Concept | Meaning | Example |
| --- | --- | --- |
| **Root principal** | Principal holding source authority that initiates delegation | Alice |
| **Delegator** | Principal issuing a grant to another at a hop | Alice; next, Binh |
| **Delegatee** | Principal receiving the grant at that hop | Binh; next, the worker |
| **Acting principal** | Real principal invoking the protected operation | `report-worker` |
| **Delegated authority** | Permission set granted for a defined purpose and scope | `report:export` on R42 |
| **Delegation grant** | Record or proof of one delegation step | G1: Alice → Binh |
| **Subdelegation** | Delegatee forwarding part of authority when permitted | G2: Binh → worker |
| **Delegation chain** | Valid linked sequence of grants from source to final actor | `[G1, G2]` |
| **Audience** | Target service for which the credential is issued | `report-export-api` |
| **Provenance** | Origin/authority creating the grant, revision, and trail | G1 created by Alice via PEP |
| **Effective delegated permissions** | Intersection of valid permissions across the entire chain and policy | Export R42 only before 16:30 |

**The final actor does not become Alice.** Audits must preserve the real caller, the root authority holder, and every intermediary transferring authority. If the system records only `subject=Alice` while the worker executes, accountability and last-hop access control break down.

### Performing an Action and Delegating It Are Two Different Things

```text
canUse(Alice, "report:export", R42) = PERMIT

Does not imply:
canDelegate(Alice, "report:export", R42, Binh) = PERMIT
```

A system may let Alice export reports herself while prohibiting sharing export rights. `canDelegate` must check recipient, action, resource, classification, duration, tenant, and governance policy. **Never implicitly grant delegation rights merely because use permission exists.**

## 3. Distinguishing Delegation, Impersonation, and Credential Forwarding

| Mechanism | Executing Identity | Risk to Manage |
| --- | --- | --- |
| **Delegation** | Final actor executes using delegated authority, preserving source chain | Must not exceed chain permissions/duration/scope |
| **Impersonation** | System acts as another user per approved workflow | Must retain real actor and target identity in audit |
| **Service-to-service (app identity)** | Service uses its own authority | Not automatically equivalent to requesting user's permissions |
| **On-behalf-of** | Service acts for a user within permitted scope | Must distinguish user authority and service audience |
| **Credential forwarding** | Passing existing credentials verbatim to another party | Loses audience/scope bounds, causes bearer-token leakage |
| **Ownership transfer** | Ownership authority moves to a new principal | Not a revocable grant under ordinary delegation |

A system may implement on-behalf-of via token exchange or delegated credentials; **carrying proof differs from proving authorization**. Never treat "validly signed JWT" as automatic proof for every delegation hop: a token may prove only actor, audience, or partial scope.

### Confused Deputy

Suppose `report-worker` holds a database credential able to read all tenants. Binh submits a job requesting export of R90 in T2, while G1 permits only exporting R42 in T1. If the worker uses its global service account permissions without checking the chain, it becomes a **confused deputy**: a privileged service executing operations beyond the requester's authority.

Countermeasure: the PEP at the worker/service must bind **root actor, real delegatee, action, tenant, object, grant chain, and policy** to execution. Infrastructure credentials do not replace business authorization decisions.

## 4. A Valid Chain: Source, Hops, and Endpoint

Business assumptions:

- Alice holds `report:export` on R42 in T1 and is permitted to delegate exporting R42.
- G1 from Alice to Binh allows exporting R42, valid `[09:00,17:00)`, permitting **one** re-delegation hop.
- G2 from Binh to worker allows exporting R42 only, valid `[10:00,16:30)`, **disallowing** re-delegation.
- Worker must call `report-export-api` using a verified identity; resource R42 remains in T1.

```mermaid
flowchart LR
    A["Alice: root authority T1"] -->|"G1: export R42, 09:00-17:00, redelegate=1"| B["Binh: delegatee"]
    B -->|"G2: export R42, 10:00-16:30, redelegate=0"| C["Report worker"]
    C -->|"POST report R42 export"| D["PEP + PDP"]
    D --> E{"Final PERMIT valid?"}
    E -->|Yes| F["Export R42"]
    E -->|No| G["Do not export; audit"]
```

`remainingHops=1` on G1 means Binh can create **one level of child grants**, not an unlimited number of recipients at that level. **Depth** bounds differ from **child grant count** bounds; if the business needs to cap fan-out, add separate quotas or count constraints.

### A Valid Chain Requires More Than a Valid Signature

When the worker calls export, the system must prove:

```text
rootAuthority(Alice, report:export, R42, T1) is valid
  AND rootMayDelegate(Alice, report:export, R42, Binh) is valid
  AND G1: issuer=Alice, delegatee=Binh, scope=T1/R42/export
  AND G1 permits re-delegation for exactly one level
  AND G2: issuer=Binh, delegatee=report-worker
  AND G2 is a sub-scope of G1 and disallows re-delegation
  AND all grants remain active and unrevoked
  AND real caller is report-worker
  AND request uses exact audience, tenant, action, resource, context
  AND no mandatory deny barrier applies
```

**When to check root authority is a system policy choice.** In this lesson's model, Alice's authority and all grants must remain valid **at execution time** (*authorize-at-use*), unless the product has an approved standalone capability design with explicit scope/expiry. Never silently switch between models.

## 5. Authority Narrows at Each Hop: Attenuation

**Attenuation** means each step may preserve or **narrow** delegated capabilities, never widen them. Common dimensions:

| Constraint Dimension | G1 Alice → Binh | G2 Binh → worker | Valid? |
| --- | --- | --- | --- |
| Action | `{report:read, report:export}` | `{report:export}` | Yes: subset |
| Resource | `{R42, R43}` | `{R42}` | Yes: subset |
| Tenant | `T1` | `T1` | Yes |
| Start | `09:00` | `10:00` | Yes: no earlier |
| End | `17:00` | `16:30` | Yes: no later |
| Remaining depth | `1` | `0` | Yes: decreases |
| Re-delegation right | `true` | `false` | Yes |
| Classification | Up to `internal` | Strictly `internal` | Yes |
| Audience | G1 credential for grant-issuing service | G2 credential for report-export API | Must be issued by trusted service with exact audience |

Disallowed changes in the example:

- G1 has only `report:read`, G2 adds `report:export`.
- G1 covers only R42, G2 widens to R43 or all reports `*`.
- G1 belongs to T1, G2 points to T2.
- G1 expires at 17:00, G2 specifies 20:00.
- G1 forbids subdelegation, yet G2 is still created.
- G2 retains `remainingHops=1` when G1 permits at most one child level.

### Computing Effective Permissions

With each dimension modeled as a set, effective authority must lie within the **intersection of all granted sets**, further bounded by extra constraints:

\[
P_{\mathrm{effective}} \subseteq P_{\mathrm{root}} \cap P_{G1} \cap P_{G2}
\]

\[
R_{\mathrm{effective}} \subseteq R_{\mathrm{root}} \cap R_{G1} \cap R_{G2}
\]

You cannot compute action intersection alone while ignoring resource scope, tenant, time, or context. An action `report:export` in the action set yet targeting R90 must still be denied.

## 6. Who May Re-Delegate?

A delegatee may create a child grant only when:

1. A **currently valid** parent grant exists for the exact action/resource/tenant.
2. The parent grant carries `canRedelegate=true` and remaining depth budget.
3. Policy permits the **recipient type** of the child grant (user, service principal, group).
4. The child grant is no broader than the parent in permissions, scope, duration, and conditions.
5. The real caller of the grant-creation API is the parent grant's delegatee, or an administrative actor **explicitly authorized** with separate auditing.
6. No violation of SoD, sensitive data policies, sharing limits, or recipient constraints.
7. Creation is performed by an authoritative PEP/PAP and persisted/traced in trusted storage.

**A user holding `team_admin` cannot by default re-delegate what Alice delegated to Binh.** If admins may cancel or manage grants, that is a **separate administrative action**, not authority derived from the parent grant.

### Is Subdelegation a Transfer?

No. Binh may retain G1 while the worker uses G2, yet the worker holds only G2's scope. If an application wishes to **fully transfer authority** and invalidate the old grant, define that as a separate atomic transfer/rotate mechanism with auditing; never infer it from creating a child grant.

## 7. Tenant and Object Scope Across the Entire Chain

A SaaS model with tenants T1 and T2 must verify at every hop:

```text
verifiedTenantId
  == rootEntitlement.tenantId
  == G1.tenantId
  == G2.tenantId
  == resource.tenantId
```

This rule applies to products **without cross-tenant sharing**. If legitimate cross-tenant sharing exists, it requires an explicit policy model covering source/target tenants, receiving actor, audience, resource, approval, and expiry; never drop tenant guards on all endpoints just to "support delegation."

| Attribute | Trusted Source | Must Not Serve as Authorization Basis |
| --- | --- | --- |
| Real caller | Verified authentication/session/mTLS workload identity | Self-declared `X-User-ID` |
| Active tenant | Server-verified tenant membership | Unverified `tenantId` in URL/body |
| Source role/permission | IAM/entitlement store and PDP | Client-supplied `roles` |
| Grant and parent link | Grant repository or verified credential | Forged `chain` array in request |
| Resource tenant/status | Resource database/service | Client-supplied `resourceTenantId` |
| Grant expiry/revocation | Grant store/STS/approved revocation source | Client timestamps |
| MFA and session freshness | Trusted session/IdP | Client-supplied `mfaVerified=true` |

**Never equate identical group/tenant names with identical IDs.** A grant for `finance@T1` does not authorize `finance@T2`; a grant on R42 does not automatically apply to a file/attachment in another tenant merely because the URL path shares an ID.

## 8. Validity Time of the Chain

Grants typically use a half-open interval `[validFromUtc, validUntilUtc)`:

```text
validFromUtc <= trustedNowUtc < validUntilUtc
```

For G1 `[09:00,17:00)` and G2 `[10:00,16:30)`:

| Time in Same Timezone | G1 | G2 | Chain Valid in Time? |
| --- | --- | --- | --- |
| 09:30 | Active | Not started | No |
| 10:00 | Active | Becomes effective | Yes |
| 16:29:59 | Active | Active | Yes |
| 16:30:00 | Active | Expired | No |
| 17:00:00 | Expired | Expired | No |

For multi-region systems, store **UTC instants** and use a trusted server/STS clock. If business logic incorporates a tenant's local business hours, use IANA time zones and holiday calendars per dedicated policy; never add offsets manually.

### MFA Age Is Not Grant Duration

A grant valid until 17:00 for a sensitive action requiring MFA within 15 minutes can still be denied at 15:00 if the last MFA is too old. Conversely, an unexpired session/token never revives a revoked grant.

**Clock skew** must be managed as an infrastructure and policy property. Never use an arbitrary "grace period" to implicitly extend privileges past `validUntilUtc` on sensitive security grants.

## 9. Depth, Fan-Out, and Delegation Cycles

Chain A → B → C → D has **three hops**, despite having one root principal. Allowing re-delegation does not mean unbounded length:

- **Maximum depth:** max hops from root; each child grant decrements the budget.
- **Fan-out quota:** how many child grants one parent grant can spawn, e.g., at most two workers.
- **Recipient allowlist:** only qualifying users or workloads may receive grants.
- **No cycles:** B cannot create B → A → B to reset depth or evade revocation.
- **No privilege amplification:** multiple child grants must never merge into broader authority than the parent grant.
- **Expiry/TTL:** a child grant cannot outlive its parent or exceed policy limits.

If resolving paths from a database, use a **visited set**, depth/node budgets, and cycle checks at grant creation; whenever graph data is anomalous or exceeds unapproved bounds, the evaluator **must never return `PERMIT`** from an incompletely verified chain.

## 10. Grant Schema with Provenance and Constraints

A grant for one hop may be represented as:

```json
{
  "id": "G2",
  "parentGrantId": "G1",
  "delegatorId": "user-binh",
  "delegateeId": "svc-report-worker",
  "tenantId": "T1",
  "allowedActions": ["report:export"],
  "resourceIds": ["R42"],
  "validFromUtc": "2026-11-30T10:00:00.000Z",
  "validUntilUtc": "2026-11-30T16:30:00.000Z",
  "canRedelegate": false,
  "remainingHops": 0,
  "audience": "report-export-api",
  "active": true,
  "revoked": false,
  "revision": 8,
  "issuedBy": "delegation-service",
  "issuedForRequestId": "req-814"
}
```

**This is illustrative data**, not a mandatory token/SDK format. `G1` must have `null` parent, `delegatorId=Alice`, `delegateeId=Binh`, issued with authority, `canRedelegate=true`, `remainingHops=1`, scope covering G2, and expiry no earlier than G2.

### Other Fields That May Be Needed

| Field | Purpose |
| --- | --- |
| `rootPrincipalId` | Links original source, never chosen by client |
| `purpose`, `ticketId` | Bounds business purpose and approval |
| `recipientType` | Distinguishes user, workload, partner |
| `proofOfPossessionKeyId` | Binds credential to holder when protocol supports it |
| `issuer`, `audience`, `jti` | Verifies issuer, recipient, replay protection per policy |
| `parentRevision`, `parentHash` | Detects modified parent link or version |
| `policyVersion` | Ties conditions to active policy version |
| `revocationRevision` | Supports revocation and cache invalidation |
| `approvalId` | Traces approvals for sensitive permissions |

**Having `parentHash` does not replace signature/data-source authentication.** If grants are tokens, verify signatures, issuer, audience, lifetime, key rotation, and trust chains. If grants are DB records, enforce creation/modification authorization, integrity, and transactional revisions.

## 11. Verifying Every Hop, Not Only the Leaf Grant

A grant G2 may look valid in isolation yet fail acceptance because:

```text
G1: Alice -> Binh, report:read R42
G2: Binh  -> Worker, report:export R42

G2 is not within G1's permission set => DENY.
```

Or:

```text
G1: Alice -> Binh, report:export R42, canRedelegate=false
G2: Binh  -> Worker, report:export R42

G1 forbids re-delegation => DENY, even though action/resource match.
```

An evaluator must check the **entire chain from root to leaf**:

1. Is chain data complete and from trusted sources?
2. Do grant IDs exist, free of duplicates/cycles, with matching parent links?
3. Does the root delegator hold the necessary **use and delegate permissions**?
4. Does each grant have a trusted issuer, exact tenant, and participating actors?
5. Is the child grant's creator the exact `delegatee` of the parent grant?
6. Does the parent permit subdelegation with remaining depth budget?
7. Are the child's permissions, resources, duration, and caveats within the parent's scope?
8. Is any grant revoked, disabled, expired, or not yet effective?
9. Is the final caller the exact `delegatee` of the leaf grant?
10. Do audience, function, object, classification, MFA, SoD, and context remain valid?

Every step matters. **Without a valid final `PERMIT`, the PEP does not execute the action**, even if one or several upstream hops look valid.

## 12. RBAC, ABAC, ReBAC, and Delegation Chains

Delegation does not replace fundamental access control models:

| Mechanism | What Is It Responsible For? | Example |
| --- | --- | --- |
| **RBAC** | Determines source authority from roles/permissions | Alice holds `report:exporter@T1` |
| **ABAC** | Enforces resource state, time, classification, MFA | R42 is published, MFA is fresh |
| **ReBAC** | Checks ownership/team relations of root or actor | Alice manages the project containing R42 |
| **Delegation** | Provides a controlled authority path from root to delegatee | Alice → Binh → worker |
| **Tenant isolation** | Blocks using an authority path in the wrong tenant | T1 never becomes T2 |
| **SoD** | Prevents an actor from fulfilling conflicting roles | Transaction creator cannot self-approve |
| **PEP/PDP** | Evaluates and enforces the final decision | Blocks export when any condition fails |

For instance, source authority may come from `role=report_exporter`, authority on R42 from `project_owner`, plus ABAC `classification=internal`. Even if the root satisfies all three, the Binh → worker step still requires **explicit re-delegation permission**.

### Never Use Delegation to Self-Grant Roles

A delegation for `report:export` does not automatically turn a worker into `tenant_admin` or `report_exporter` in IAM. If a product needs to create an actual role binding, that is **`tenant:grant-role`**, an administrative action requiring its own permissions and SoD. Creating a role via a grant lacking `tenant:grant-role` is **privilege escalation**.

## 13. Multi-Hop Decision Matrix

| Request | Chain State | Context / Resource | Decision |
| --- | --- | --- | --- |
| Worker exports R42 | G1 and G2 valid, narrowed scope | R42 internal in T1, policy satisfied | `PERMIT` |
| Worker reads R42 while G2 is export-only | Read action not in G2 | Same tenant | `DENY` |
| Worker exports R43 | G2 covers only R42 | R43 in T1 | `DENY` |
| Worker exports R90 | G2 belongs to T1 | R90 belongs to T2 | `DENY` |
| Binh creates G2 yet G1 forbids redelegation | Invalid permission at parent hop | All other conditions true | `DENY` |
| Worker exports after G2 `validUntilUtc` | G2 expired | G1 still unexpired | `DENY` |
| Worker exports when G1 is revoked | Ancestor revoked | G2 record still exists | `DENY` |
| Worker uses credential for another API | Audience mismatch | Action scope matches | Reject credential |
| Job carries client-supplied `authorized=true` | No chain proof | Sensitive action | Do not execute |
| Worker exports yet R42 is deleted | Chain intact | State disallowed | `DENY` |
| Root loses entitlement required at-use | G1/G2 unexpired | Source authority expired | Do not grant access |
| PIP times out loading G1 | Incomplete snapshot | Source authority unknown | Evaluation error, do not execute |

**Note:** `DENY` is returned when trusted data proves a condition fails. When evaluation is impossible due to failing data sources, use `INDETERMINATE` or an internal error; **neither permits the action**.

## 14. PEP, PDP, PIP, and PAP in Delegation Chains

A typical architecture includes:

- **PEP (Policy Enforcement Point):** API, worker, or service blocking the action unless the final decision is `PERMIT`.
- **PDP (Policy Decision Point):** Evaluates source authority, every hop, SoD, tenant, object, and context per policy.
- **PIP (Policy Information Point):** Supplies grants, parent links, roles, resource state, tenant, revocation, and MFA proof from authoritative sources.
- **PAP (Policy Administration Point):** Governs policies allowing delegation/subdelegation, depth, scope, approval, expiry, and published releases.

```mermaid
sequenceDiagram
    participant W as Report worker
    participant PEP as Report API / PEP
    participant PIP as Grant store + IAM + Resource PIP
    participant PDP as PDP
    participant PAP as Policy store
    W->>PEP: Export R42, proof referencing G2
    PEP->>PEP: Authenticate workload identity and audience
    PEP->>PIP: Load G2, G1, source authority, R42, and revocation state
    PIP-->>PEP: Trusted, complete snapshot with revisions
    PEP->>PDP: actor, action, resource, tenant, chain, context
    PAP-->>PDP: Published policy version
    PDP-->>PEP: PERMIT, DENY, or evaluation error
    alt Valid final PERMIT
        PEP->>PEP: Check conditions at execution point
        PEP-->>W: Scoped export result
    else Not PERMIT
        PEP-->>W: Do not export, audit reason
    end
```

This diagram is a **functional model**: a system may let the PDP query the PIP directly, or colocate components in one service. The PAP need not be queried on every request; the PDP may evaluate against consistently synced published policies.

### Where Must Evidence Come From?

| Fact | Trusted Source | Flaw If Wrongly Trusted |
| --- | --- | --- |
| Real caller | Authenticated session/workload identity | Worker poses as Alice |
| Root authorization | IAM/entitlements and source policy | Delegator shares authority they lack |
| Root delegation right | Policy for dedicated `delegate` action | Use permission mistaken for sharing permission |
| Chain provenance | Repository or STS verifying entire grant | Client forges/splices G1, G2 |
| Parent grant | Grant store with scope/expiry/revision | G2 used after G1 revoked |
| Tenant/resource | Resource service and verified tenant context | Cross-tenant object leak |
| MFA/clock | Trusted IdP/session/clock | Spoofed context bypasses policy |
| Policy revision | Published release | PDP evaluates stale or draft rules |

## 15. TypeScript: Modeling Grants and Context for Evaluation

The code below is a **TypeScript example for a fixed policy**, not an SDK or full token validation implementation. Server-side adapters must validate runtime schemas, signatures if using signed credentials, chain completeness, and data sources before calling it.

```ts
type Action = "report:read" | "report:export";
const ACTIONS: readonly Action[] = ["report:read", "report:export"];

type DelegationGrant = {
  id: string;
  parentGrantId: string | null;
  delegatorId: string;
  delegateeId: string;
  tenantId: string;
  allowedActions: readonly Action[];
  resourceIds: readonly string[];
  validFromUtc: string;
  validUntilUtc: string;
  canRedelegate: boolean;
  remainingHops: number;
  audience: string;
  active: boolean;
  revoked: boolean;
  revision: number;
};

type Report = {
  id: string;
  tenantId: string;
  status: "draft" | "published" | "deleted";
  classification: "internal" | "restricted";
  version: number;
};

// Source authority proof verified by PDP/IAM, NOT from request body.
type RootAuthority = {
  rootPrincipalId: string;
  tenantId: string;
  action: Action;
  resourceId: string;
  canUse: boolean;
  canDelegate: boolean;
  sourceVerified: boolean;
  policyVersion: string;
};

type DelegatedRequest = {
  callerId: string;             // From authenticated workload/session.
  verifiedTenantId: string;     // Verified by server.
  serviceAudience: string;      // Actual receiving service.
  action: Action;               // Mapped from server route/function.
  report: Report | null;        // Loaded from resource owner.
  trustedNowMs: number;         // From infrastructure clock.
  mfaVerified: boolean;         // Verified context.
  chainSnapshotComplete: boolean;
  rootAuthority: RootAuthority;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function canonicalUtcMs(value: string): number {
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) {
    throw new Error("invalid-utc");
  }
  const ms = Date.parse(value);
  if (!Number.isFinite(ms) || new Date(ms).toISOString() !== value) {
    throw new Error("invalid-utc");
  }
  return ms;
}

function validatedGrantWindow(grant: DelegationGrant) {
  const start = canonicalUtcMs(grant.validFromUtc);
  const end = canonicalUtcMs(grant.validUntilUtc);
  if (start >= end) throw new Error("invalid-grant-window");
  return { start, end };
}
```

`remainingHops` counts **how many child levels may still be created**, not the count of existing grants. `audience` binds the hop's credential/usage point; a credential meant only for service A must not be forwarded to service B. Every child credential must be minted by a **trusted issuer** with an approved new audience; differing audiences between two grants do not confer arbitrary audience-switching rights.

### Why Not Use an `isDelegated` Flag?

`isDelegated=true` does not say who delegated, what permission, which resource, when, or whether the next recipient is valid. A complete grant needs **a provenance chain**, concrete bounds, and revocation support. If a grant is just a boolean, it is nearly impossible to tell "has delegation proof" apart from "client asked to be trusted."

## 16. TypeScript: Verifying Each Hop and Final Decision

The following function expects `chain` **already ordered root → leaf**, assuming the chain was loaded from a trusted grant repository/STS. The function itself still checks links, scope, and constraints before returning `PERMIT`.

```ts
function validateGrantShape(g: DelegationGrant): void {
  if (!g || typeof g.id !== "string" || !g.id ||
      typeof g.delegatorId !== "string" || !g.delegatorId ||
      typeof g.delegateeId !== "string" || !g.delegateeId ||
      typeof g.tenantId !== "string" || !g.tenantId ||
      typeof g.audience !== "string" || !g.audience ||
      !Array.isArray(g.allowedActions) || g.allowedActions.length === 0 ||
      !g.allowedActions.every(a => ACTIONS.includes(a)) ||
      !Array.isArray(g.resourceIds) || g.resourceIds.length === 0 ||
      !g.resourceIds.every(id => typeof id === "string" && id.length > 0) ||
      typeof g.active !== "boolean" ||
      typeof g.revoked !== "boolean" ||
      typeof g.canRedelegate !== "boolean" ||
      !Number.isSafeInteger(g.remainingHops) || g.remainingHops < 0 ||
      !Number.isSafeInteger(g.revision) || g.revision < 0 ||
      (g.remainingHops === 0 && g.canRedelegate)) {
    throw new Error("invalid-delegation-grant");
  }
  validatedGrantWindow(g);
}

function isSubset<T>(child: readonly T[], parent: readonly T[]) {
  const parentSet = new Set(parent);
  return child.every(item => parentSet.has(item));
}

function authorizeDelegationChain(
  chain: readonly DelegationGrant[],
  req: DelegatedRequest,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  if (!req.chainSnapshotComplete ||
      !Number.isFinite(req.trustedNowMs) ||
      typeof req.mfaVerified !== "boolean") {
    throw new Error("incomplete-or-invalid-authorization-context");
  }
  if (!req.report) return deny("report-not-found");
  if (req.report.tenantId !== req.verifiedTenantId) {
    return deny("resource-tenant-mismatch");
  }
  if (!ACTIONS.includes(req.action) ||
      (req.report.status !== "draft" &&
       req.report.status !== "published" &&
       req.report.status !== "deleted") ||
      (req.report.classification !== "internal" &&
       req.report.classification !== "restricted") ||
      !Number.isSafeInteger(req.report.version) || req.report.version < 0) {
    throw new Error("invalid-action-or-resource-attributes");
  }
  if (req.report.status !== "published") {
    return deny("report-not-published");
  }
  // Sample policy: restricted reports cannot be exported via this delegation.
  if (req.report.classification !== "internal") {
    return deny("classification-not-delegable");
  }
  if (req.action === "report:export" && req.mfaVerified !== true) {
    return deny("verified-mfa-required");
  }

  if (chain.length === 0 || chain.length > 8) {
    return deny("chain-empty-or-too-deep");
  }
  const root = chain[0];
  const authority = req.rootAuthority;
  if (!authority || authority.sourceVerified !== true ||
      typeof authority.policyVersion !== "string" ||
      !authority.policyVersion) {
    throw new Error("root-authority-unavailable");
  }
  if (authority.rootPrincipalId !== root.delegatorId ||
      authority.tenantId !== req.verifiedTenantId ||
      authority.action !== req.action ||
      authority.resourceId !== req.report.id ||
      authority.canUse !== true || authority.canDelegate !== true) {
    return deny("root-authority-not-sufficient");
  }

  const seenGrantIds = new Set<string>();
  const seenPrincipals = new Set<string>([root.delegatorId]);
  let parent: DelegationGrant | null = null;
  let parentWindow: { start: number; end: number } | null = null;

  for (let i = 0; i < chain.length; i++) {
    const grant = chain[i];
    validateGrantShape(grant);
    if (seenGrantIds.has(grant.id) ||
        seenPrincipals.has(grant.delegateeId)) {
      return deny("delegation-cycle-or-repeated-principal");
    }
    seenGrantIds.add(grant.id);
    seenPrincipals.add(grant.delegateeId);

    if (grant.tenantId !== req.verifiedTenantId ||
        grant.active !== true || grant.revoked === true) {
      return deny("grant-inactive-revoked-or-other-tenant");
    }
    if (!grant.allowedActions.includes(req.action) ||
        !grant.resourceIds.includes(req.report.id)) {
      return deny("grant-does-not-cover-request");
    }
    const window = validatedGrantWindow(grant);
    if (req.trustedNowMs < window.start ||
        req.trustedNowMs >= window.end) {
      return deny("grant-not-currently-valid");
    }

    if (parent === null) {
      if (grant.parentGrantId !== null) {
        return deny("invalid-root-parent");
      }
    } else {
      if (grant.parentGrantId !== parent.id ||
          grant.delegatorId !== parent.delegateeId) {
        return deny("broken-parent-or-actor-link");
      }
      if (!parent.canRedelegate || parent.remainingHops < 1 ||
          grant.remainingHops >= parent.remainingHops) {
        return deny("parent-cannot-redelegate");
      }
      if (!isSubset(grant.allowedActions, parent.allowedActions) ||
          !isSubset(grant.resourceIds, parent.resourceIds)) {
        return deny("grant-scope-expanded");
      }
      if (!parentWindow ||
          window.start < parentWindow.start ||
          window.end > parentWindow.end) {
        return deny("grant-window-expanded");
      }
    }
    parent = grant;
    parentWindow = window;
  }

  const leaf = chain[chain.length - 1];
  if (leaf.delegateeId !== req.callerId) {
    return deny("caller-not-leaf-delegatee");
  }
  if (leaf.audience !== req.serviceAudience) {
    return deny("wrong-token-or-grant-audience");
  }
  return { effect: "PERMIT", reasonCode: "complete-attenuated-chain" };
}
```

### Carefully Reviewing the Code's Limitations

- `sourceVerified=true` **must only be produced by a trusted adapter/PDP**. Taking this flag from the client and placing it on `req` renders all root checks meaningless.
- The code enforces a fixed policy: only `published internal` reports, and exports require MFA. Production policies may add **purpose, recipient allowlists, groups, ACLs, legal holds, and SoD** constraints.
- The code checks depth, not **fan-out/child grant count quotas**. Those must be enforced at grant creation time.
- The code checks the final caller and leaf audience; **it does not by itself verify token signatures, workload identity bindings, or issuers on earlier hops**. Those checks belong to the adapter/STS and must happen prior to evaluation.
- `rootAuthority` must remain trustworthy at the **business-required moment**, including current membership, revocation, and active policy; an infinitely cached true flag is insufficient.
- Action/resource arrays do not cover every scope form. If using wildcards, folder ancestry, classification caveats, or dynamic resource sets, check **semantic containment**, rather than replacing it with simple `includes`.
- For multi-service eventual-consistency relations, maintain explicit snapshot/freshness and revocation policies. The code does not prove all sources are consistent merely because `chainSnapshotComplete=true` was passed.

**Missing or invalid mandatory data** throws an evaluation error; **known-unsatisfied conditions** return `DENY`. The PEP executes the action in neither case.

## 17. Subdelegation Creation APIs Must Also Be Authorized

An endpoint `POST /delegations/{parentId}/children` is an **entitlement management** function that can grant access to recipients, and therefore must never be protected by `requireLogin()` alone.

```ts
async function createSubdelegation(
  request: Request,
  parentGrantId: string,
) {
  const caller = await authenticateHumanOrWorkload(request);
  const tenantId = await resolveVerifiedDelegationTenant(caller, request);
  const proposal = parseChildGrantProposal(await request.json());

  // Domain function needs transaction and policy when creating grants.
  // Never let the client choose issuer, parent scope, or revocation.
  const child = await delegationService.createChildAtomically({
    verifiedCallerId: caller.id,
    verifiedTenantId: tenantId,
    parentGrantId,
    requestedDelegateeId: proposal.delegateeId,
    requestedActions: proposal.actions,
    requestedResourceIds: proposal.resourceIds,
    requestedValidUntilUtc: proposal.validUntilUtc,
    requestedAudience: proposal.audience,
    requestId: caller.requestId,
  });

  return {
    delegationId: child.id,
    delegatedTo: child.delegateeId,
    validUntilUtc: child.validUntilUtc,
  };
}
```

This is **pseudocode with hypothetical adapters**, not runnable as-is. `createChildAtomically` must:

1. Lock/re-read the parent grant in the exact tenant and verify the real caller is the parent delegatee.
2. Verify the parent remains active, `canRedelegate`, depth budget, and fan-out quota.
3. Verify the child does not widen action/resource/time/purpose and the recipient is eligible.
4. Check issuance authority/SoD/approval workflows within defined scope.
5. Create the child grant, parent reference, revision, and audit/outbox consistently.
6. Reject payload fields attempting to set `active=true`, `issuedBy=trusted`, `tenantId=T2`, `remainingHops=99`, or arbitrary parent IDs.

**Field-level write authorization** is essential: someone permitted to shorten a child grant's expiry must not automatically be able to alter `delegatorId`, `parentGrantId`, or add actions.

## 18. SQL: Storing Grants with Tenant Boundaries and Transactions

Abbreviated PostgreSQL schema example:

```sql
CREATE TABLE delegation_grants (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  parent_grant_id TEXT NULL,
  delegator_id TEXT NOT NULL,
  delegatee_id TEXT NOT NULL,
  allowed_actions TEXT[] NOT NULL,
  resource_ids TEXT[] NOT NULL,
  valid_from_utc TIMESTAMPTZ NOT NULL,
  valid_until_utc TIMESTAMPTZ NOT NULL,
  can_redelegate BOOLEAN NOT NULL,
  remaining_hops INTEGER NOT NULL,
  audience TEXT NOT NULL,
  active BOOLEAN NOT NULL,
  revoked BOOLEAN NOT NULL DEFAULT FALSE,
  revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, parent_grant_id)
    REFERENCES delegation_grants (tenant_id, id),
  CHECK (valid_from_utc < valid_until_utc),
  CHECK (remaining_hops >= 0),
  CHECK (NOT can_redelegate OR remaining_hops > 0),
  CHECK (parent_grant_id IS DISTINCT FROM id),
  CHECK (cardinality(allowed_actions) > 0),
  CHECK (cardinality(resource_ids) > 0)
);
```

This is not yet a production schema: it needs foreign keys to tenant/user/service, owner policies, controlled action/resource types, uniqueness/deduplication and indexes, provenance/approval/revocation history, hard-delete controls, cycle detection, and attribute constraints. Composite FKs help **reduce cross-tenant parent links**, yet an FK does not prove the creator was authorized to issue the grant.

### Child Creation Transaction Pseudocode

```sql
BEGIN;

-- Read/lock parent so parent revocation and child creation serialize
-- provided all writers follow the same mechanism.
SELECT *
FROM delegation_grants
WHERE tenant_id = :verified_tenant_id
  AND id = :parent_grant_id
FOR UPDATE;

-- Service must fail if parent missing, caller != delegatee,
-- parent revoked, child scope exceeds parent, expired, or no depth left.
-- Also check management permission, policy, audience, quota, and SoD if required.

INSERT INTO delegation_grants (
  tenant_id, id, parent_grant_id, delegator_id, delegatee_id,
  allowed_actions, resource_ids,
  valid_from_utc, valid_until_utc,
  can_redelegate, remaining_hops, audience, active, revision
) VALUES (
  :verified_tenant_id, :new_grant_id, :parent_grant_id,
  :verified_actor_id, :approved_delegatee_id,
  :validated_actions, :validated_resources,
  :validated_from_utc, :validated_until_utc,
  :validated_can_redelegate, :validated_remaining_hops,
  :validated_audience, TRUE, 1
);

COMMIT;
```

**Do not run this SQL as a standalone control**: the checks described in comments must be real code **inside the same transaction**, and `INSERT` must never execute if conditions fail. All writers modifying parent grants, revocations, or children must adhere to the consistency model; locking inside one database does not lock an external IAM or STS.

### Why Not Use `parentGrantId` Alone?

A formally valid chain of parent IDs could have the wrong creator, expanded permissions, or expired links. Beyond FKs, verify `child.delegatorId = parent.delegateeId`, scope subsets, duration, depth, and issuer provenance. With hierarchies/wildcards, verify true containment rather than string IDs alone.

## 19. OAuth Token Exchange, Signed Credentials, and Service Workers

Some systems use **OAuth 2.0 Token Exchange** (RFC 8693) or internal protocols to exchange a representative credential for a token with the **exact audience and scope** for a downstream service. Others use grant IDs in a database or caveated capabilities.

**Distinguish the proof-carrying protocol from the authorization policy:**

| Component | What Does It Prove? | What It Does Not Prove by Itself |
| --- | --- | --- |
| Validly signed JWT | Credential was issued by trusted issuer and untampered | That the actor has access to arbitrary objects |
| `aud` claim | Token was issued for a specific recipient | That caller is using the right delegated chain |
| `scope` claim | Scope declared by the issuer | That every ancestor grant remains valid |
| `act`/actor representation | Actor identity as represented by the issuer | That business SoD or tenant policy is satisfied |
| `jti`/nonce | Token identifier, can support replay protection | That the token is automatically single-use |
| Proof-of-possession/mTLS | Holder is bound to key/workload per protocol | Delegated permission on a specific object |
| Grant reference `chainRef` | Where the server looks up proof | Valid chain before checking |

**Not every token exchange represents a complete multi-hop chain.** How the issuer mints tokens, stores actor chains, verifies parent grants, enforces scope bounds, and performs revocation must be explicitly designed. Never treat all JWT claims as pre-evaluated proof unless the issuer genuinely guarantees it.

### Secure Export Job Flow

```mermaid
sequenceDiagram
    actor B as Binh
    participant API as Job API
    participant Q as Queue
    participant W as Report worker
    participant STS as STS / Grant store
    participant E as Export API / PEP
    B->>API: Create export job R42 with grant G1
    API->>STS: Verify re-delegation authority and create G2 for worker
    STS-->>API: Grant G2 with scope, audience, expiry
    API->>Q: Job {tenantId, actorId, reportId, grantRef:G2}
    Q->>W: Run job when worker is free
    W->>STS: Verify/exchange credential for export API
    STS-->>W: Credential with exact audience and scope
    W->>E: Export R42 with identity + delegation proof
    E->>STS: Check chain/revocation and source authority
    STS-->>E: Valid proof or error
    E-->>W: PERMIT + file or deny
```

**Job payloads must never be self-authenticating authority.** Queues can be replayed, producers can have bugs, and permissions can change between enqueue and execute. The worker must verify identity, tenant, resource, and grant at the business-defined execution time.

## 20. Revocation: Revoking One Hop Affects the Entire Branch

Suppose:

```text
Alice -G1-> Binh -G2-> Worker -G3-> AnotherWorker
```

When G1 is revoked, G2/G3 **no longer have a valid source path** under the authorize-at-use model, even if G2/G3 records or tokens still exist. When G2 is revoked, G3 is blocked while G1 may remain valid for Binh.

### Ways to Implement Revocation

| Approach | Advantage | Limitation |
| --- | --- | --- |
| Check all ancestors on every request | Sees parent revocation at check time | Adds latency and grant-store dependency |
| Invalidate descendant grants / materialized closure | Reduces repeated read cost | Must propagate reliably and handle races |
| Short credential TTL + chain-checked refresh | Limits stale token abuse window | Does not provide instant revocation while tokens live |
| Revocation revision/epoch by root and tenant | Easy branch-wide invalidation | Requires versioning and consistency design |
| Standalone signed capability, no early revocation | Operationally simple | Must accept risk until expiry if policy allows |

**Whichever approach you choose, state the revocation latency commitment explicitly.** A financial application may require immediate blocking once the source grant is invalidated in the authoritative store; a standard reporting app might accept a short TTL per risk assessment. Never claim "revoked" if old credentials remain usable beyond the accepted window.

### Caches Must Depend on the Entire Chain

Decision caching may need keys/attributes including:

```text
verifiedCallerId + action + resourceId + tenantId
+ leafGrantId + ancestorRevisions + rootAuthorityRevision
+ policyVersion + objectVersion + context/MFA
```

Never cache `PERMIT` solely by leaf grant ID and forget revoked ancestors. TTL must never exceed the **earliest expiration** among all grants, source proofs, and mandatory contexts.

If a grant has multiple parents via another combining mechanism, revocation grows more complex and needs explicit `AND`/`OR` rules across sources. This lesson's model uses a **single parent path per grant**.

## 21. Delegation Chains and Separation of Duties

A chain that is valid for permissions **is not necessarily valid for Separation of Duties**. For example, a payment creator delegates to a worker running under a service account, and the worker calls `payment:approve` on the creator's behalf. If the PDP checks only `payment.createdBy != workerServiceId`, it may mistake the worker for an independent approver.

**SoD must inspect business-meaningful principals**, not solely technical leaf accounts.

| Scenario | Risk | Control |
| --- | --- | --- |
| Creator delegates to worker to approve own transaction | Indirect self-approval | Trace root actor and history, DSoD at action |
| Reviewer A delegates to a second account of their own | Faking two independent people | Person identity / independent approval if required by policy |
| Tenant admin delegates `grant-role` to service, service grants admin role | Privilege escalation | Separate `grant-role` governance, SoD, and review |
| Assistant delegated read turns it into share | Unauthorized privilege expansion | Attenuation + separate `share` action |
| Service account holds broad baseline permissions | Bypasses delegated chain limits | PEP enforces subject/root/tenant/action/object |

If the business truly requires delegating approval for an absent person, **explicitly specify eligible recipients, monetary caps, transaction types, independence checks, duration, and audit**. A `delegated=true` field does not automatically disable SoD rules.

## 22. Attack Patterns Against Delegation Chains

Multi-hop chains increase the number of places things can go wrong. During review, inspect **issuance**, **proof presentation**, and **execution**:

| Anti-Pattern / Attack | Why Dangerous | Countermeasure |
| --- | --- | --- |
| Client sends `chain=[G1,G2]` and server trusts blindly | Forges parent, issuer, or root authority | Look up / verify provenance and every grant on server |
| Checking leaf G2 without checking G1 | Revoked ancestor yet leaf still usable | Check entire chain/revocation per policy |
| G1 `read`, G2 `export` | Action escalation | Require subset at every hop |
| G1 only R42, G2 uses R90 | Resource expansion | Scope subset and object-level authorization |
| G1 T1, G2 T2 | Breaks tenant isolation | Match tenant across root, grants, and object |
| G1 forbids subdelegate yet G2 created | Bypasses re-delegation check | Separate `canUse`, `canDelegate`, `canRedelegate` |
| G2 expires after G1 | Extends source authority | Child time window stays within parent |
| Token issued for service A used at service B | Audience confusion | Validate `aud` and holder |
| Worker uses DB admin identity instead of policy | Confused deputy | Actor/root provenance + PEP at service |
| Shared bearer credential across workers | Credential leak and replay | Short-lived credentials, audience/PoP if supported |
| JWT `sub=Alice` logged as if Alice acted directly | Corrupts accountability and SoD | Record real actor, root, delegation path |
| Adding roles via a read delegation | Privilege escalation | Separate `grant-role` admin permission |
| Cyclic parent graph or colliding IDs | Evades depth / breaks traversal | Cycle detection, unique IDs, bounded traversal |
| Merging two narrow grants into one broad permission | Unintended privilege amplification | Explicitly defined grant-combining rules |
| PIP error skips missing ancestor | Fail-open | Without complete proof, never PERMIT |
| Cached `PERMIT` for G2 after G1 revoked | Stale permission | Revision/invalidation/TTL across all ancestors |
| Job enqueued before expiry, executed after expiry | Evades time window | Authorize-at-use or approved scoped capability |
| Delegation used bypassing MFA/SoD context | Sensitive action lacks conditions | ABAC/DSoD still enforced at leaf execution |

Several flaws fall under **Broken Access Control** at different layers: unauthorized grant creation is **function-level escalation**, using a grant on another object is **BOLA/IDOR**, using a T1 grant on T2 is a **tenant isolation breach**, and returning sensitive fields via export can be **field-level disclosure**.

### Attenuation Is Insufficient If Grants Are Wrongly Combined

Suppose Binh holds G1 for `R42:read` from Alice, and Gx for `R43:export` from someone else. Do not combine them into a new privilege `R42:export` just because Binh has `read` in one place and `export` in another. **Every request needs one valid proof path** or a defined combining policy, never stitching unrelated attributes into new authority.

## 23. Evaluation Errors, Default Deny, and API Responses

In authorization, there is a difference between **known-unsatisfied** and **unable to evaluate**:

| Situation | Classification | PEP Behavior |
| --- | --- | --- |
| G2 lacks `report:export` | Unauthorized | `DENY`, do not export |
| G2 expired at exact `validUntilUtc` | Grant no longer active | `DENY`, do not export |
| Root not permitted to delegate | Lacks source authority | `DENY`, do not export |
| Mismatched parent link | Invalid chain | `DENY`, do not export |
| Caller is not leaf delegatee | Wrong acting principal | `DENY`, do not export |
| Object tenant differs from verified tenant | Out of scope | `DENY` or object-hiding response |
| Grant store timeout loading ancestor | Incomplete proof | Evaluation error/`INDETERMINATE`, do not export |
| JWT/STS signature or issuer verification error | Untrusted credential | Reject credential, do not export |
| `remainingHops` wrong type | Invalid grant metadata | Evaluation/data error, do not export |
| Unpublished policy or missing version | No trusted policy | System error, do not export |
| Resource does not exist in scope | No valid object | Do not disclose out-of-scope objects |

HTTP codes depend on the contract: `401` on authentication failure, `403` when authenticated yet unauthorized, `404` when hiding object existence, `409` on concurrent state changes, and `500`/`503` on system errors. **Fail-closed does not mean every error returns `403`**; it means **never perform the protected action without a valid final `PERMIT`**.

### Never Fall Back to Direct Permissions on Error

A subtle bug:

```ts
// WRONG: chain check error drops delegation policy.
try {
  return await authorizeByDelegation(grantRef);
} catch {
  return callerIsAuthenticated(); // Logging in does not grant export!
}
```

If an actor should be allowed to use their own **independent direct permissions**, that must be an **explicitly evaluated and proven** policy branch, never a `catch` block when delegation fails. Combining direct vs. delegated policies must be explicit with reviewed combining semantics.

## 24. Auditing Delegation Chains and Privacy

Audits must answer **who actually did what, based on which grant, from which authority source, and whether it succeeded**.

```json
{
  "event": "authorization.delegated_action",
  "requestId": "req-815",
  "actorId": "svc-report-worker",
  "rootPrincipalId": "user-alice",
  "verifiedTenantId": "T1",
  "action": "report:export",
  "resourceId": "R42",
  "delegationGrantIds": ["G1", "G2"],
  "grantRevisions": [7, 8],
  "policyId": "report-delegation",
  "policyVersion": 4,
  "decision": "PERMIT",
  "reasonCode": "complete-attenuated-chain",
  "executionResult": "FILE_RELEASED"
}
```

This is an illustrative schema. If the request received `PERMIT` yet the job failed or the file was never released, `executionResult` must reflect the **actual** outcome rather than assuming from authorization. For grants involving sensitive data, general audits may store only **chain references and correlation IDs**, keeping details in a restricted store.

### What to Audit on Grant Creation, Modification, and Revocation?

| Event | Fields Needed |
| --- | --- |
| `delegation.created` | Real actor, delegator, delegatee, parent, tenant, action/scope, expiry, approval, policy |
| `delegation.child_created` | Parent and child IDs, revision, attenuation check result |
| `delegation.denied` | Reason code: no-delegation-right, expanded-scope, SoD, tenant mismatch |
| `delegation.revoked` | Who revoked, reason, timestamp, ancestor/descendant impact |
| `delegation.expired` | Grant and effective end timestamp |
| `delegation.used` | Caller, root, chain ref, action, resource, tenant, policy, decision |
| `delegation.execution_result` | Commit, file release, conflict, or post-decision failure |
| `delegation.exception_used` | Exception ticket/approval, expiry, and review |

Never log raw access tokens, private keys, MFA secrets, full signed URLs, exported documents, or unnecessary PII payloads. Logs themselves require access control: a tenant admin of T1 must not automatically view delegation chains of T2.

### Metrics Worth Tracking

- Active child grants per root/tenant and revocation rates.
- Frequency of `DENY` due to wrong action/resource/tenant or expiry.
- Latency from ancestor revocation until PEPs block descendants.
- PIP/STS/policy errors leaving evaluations incomplete.
- Grants nearing expiration, missing owners, or lacking business purpose.
- Chains exceeding depth/quota or showing anomalous links.

Metrics aid operational visibility, **without proving an attack on their own**: a `DENY` may stem from misconfiguration or a late job.

## 25. Delegation Chain Test Matrix

Test **both grant creation and delegated execution**, using fake clocks, user/workload identities, two tenants, and distinct resources. Every denied test must verify **zero unauthorized file/DB writes/events**, not just HTTP status codes.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| DC01 | Alice has use and delegate rights, creates scoped G1 | Can create once policy/approval satisfied |
| DC02 | Alice holds `report:export` yet lacks delegate right | Cannot create G1 |
| DC03 | Alice creates G1 only for R42, export, T1 | Exact action/resource/tenant |
| DC04 | Binh has valid G1 with redelegate, creates narrower G2 | Can create G2 per conditions |
| DC05 | Binh has G1 with `canRedelegate=false`, tries creating G2 | Cannot create G2 |
| DC06 | G1 only `report:read`, G2 adds `report:export` | Cannot create/use G2 |
| DC07 | G1 only R42, G2 adds R43 | Block resource expansion |
| DC08 | G1 tenant T1, G2 tenant T2 | Block cross-tenant |
| DC09 | G2 starts earlier than G1 | Block child window outside parent |
| DC10 | G2 expires after G1 | Block child expiry exceeding parent |
| DC11 | G1 has 1 hop remaining, G2 also has 1 hop remaining | Block non-decreasing hop budget |
| DC12 | G1 has depth 0 yet Binh tries subdelegating | Block |
| DC13 | G2 has depth 0 yet `canRedelegate=true` | Reject invalid metadata |
| DC14 | Valid G1/G2, worker exports R42 before expiry | `PERMIT` if all other conditions hold |
| DC15 | Worker uses G2 to export R43 | `DENY` |
| DC16 | Worker uses G2 to export R90 in tenant T2 | `DENY` |
| DC17 | Worker tries `report:read` when G2 is export-only | `DENY` |
| DC18 | Caller other than `svc-report-worker` uses G2 | `DENY`: wrong leaf delegatee |
| DC19 | G2 credential for service A used at service B | Reject audience |
| DC20 | Grant G2 is revoked | Do not use grant |
| DC21 | Ancestor G1 revoked while G2 still active | Do not use descendant |
| DC22 | Root Alice loses source authority under authorize-at-use | Do not execute |
| DC23 | G2 before `validFromUtc` | `DENY` |
| DC24 | Exact `validFromUtc` instant | Proceed with evaluation |
| DC25 | Exact `validUntilUtc` instant | `DENY` |
| DC26 | Unexpired token yet grant revoked | Never `PERMIT` from token alone |
| DC27 | Client sends `canDelegate=true` or forged grant chain | Does not alter trusted source |
| DC28 | G2 parent ID points to a different G1 | Block broken link |
| DC29 | G2 sets `delegatorId` differing from G1.delegateeId | Block broken actor link |
| DC30 | Chain contains duplicate grant ID or principal loops back to root | Block cycle/repeat per sample policy |
| DC31 | Chain exceeds depth or traversal budget | Never yield `PERMIT` |
| DC32 | PIP/STS times out loading an ancestor | Evaluation error, do not execute |
| DC33 | Unpublished policy version | Never evaluate against draft policy |
| DC34 | Report R42 is deleted | Do not export despite intact chain |
| DC35 | Restricted report lacks appropriate sharing rule | Do not export per sample policy |
| DC36 | Worker lacks valid MFA/step-up context when policy requires | Do not execute |
| DC37 | G1/G2 valid at enqueue yet worker job runs after expiry | Block per authorize-at-use |
| DC38 | Stale G2 `PERMIT` cache after G1 revoked | Do not reuse stale `PERMIT` |
| DC39 | Grant G2 created concurrently with G1 revocation | Transaction/consistency prevents grant surviving against policy |
| DC40 | Two requests create children exceeding fan-out quota | Do not commit beyond quota in defined model |
| DC41 | T1 subject with role in T1 attempts access in T2 | Block via tenant isolation |
| DC42 | Direct read user only supplies another user's `parentGrantId` | Do not create subdelegation |
| DC43 | GraphQL/RPC invokes equivalent export action via secondary path | Identical chain/object policy |
| DC44 | Attachment belongs to another tenant's report | Do not issue unauthorized signed URL |
| DC45 | Background service account has broad DB access, user lacks grant | No bypass via confused deputy |
| DC46 | Worker approves payment created by root | DSoD over actor/root still blocks |
| DC47 | User uses two accounts to perform both approval steps | SoD by person identity if required by policy |
| DC48 | `catch` on PIP failure falls back to `isAuthenticated` | Test catches fail-open |
| DC49 | Parent grant expires yet descendant token refreshes | Do not issue new unauthorized credential |
| DC50 | Audit logs `PERMIT` yet export commit/file release fails | Log clearly separates decision from execution outcome |

### Invariants for Automated Testing

```text
G_child.actions ⊆ G_parent.actions
AND G_child.resources ⊆ G_parent.resources
AND G_child.interval ⊆ G_parent.interval
AND G_child.remainingHops < G_parent.remainingHops
AND G_parent.canRedelegate == true
AND G_child.delegator == G_parent.delegatee

No verified path from root to final caller
  => No delegated PERMIT.

Ancestor revoked/expired
  => Descendant grants no authority outside contract.

Resource tenant differs from verified tenant
  => Chain cannot access resource.

No valid final PERMIT
  => Do not execute action and emit zero unauthorized side effects.
```

### TypeScript Test Examples

```ts
// Pseudocode: fixtures and helpers come from controlled test environment.
test("revoke ancestor blocks leaf export", async () => {
  const ctx = fixtures.validExportContext();
  const chain = fixtures.aliceToBinhToWorker();

  expect(authorizeDelegationChain(chain, ctx).effect).toBe("PERMIT");

  const afterRevocation = chain.map(g =>
    g.id === "G1" ? { ...g, revoked: true } : g
  );
  expect(authorizeDelegationChain(afterRevocation, ctx).effect)
    .toBe("DENY");
});

test("child cannot add resource not granted by parent", () => {
  const ctx = fixtures.validExportContext();
  const chain = fixtures.aliceToBinhToWorker();
  const expandedChild = {
    ...chain[1],
    resourceIds: ["R42", "R43"],
  };
  expect(
    authorizeDelegationChain([chain[0], expandedChild], ctx).effect
  ).toBe("DENY");
});
```

Unit tests of the evaluator must be paired with **integration tests through real APIs and storage** to verify adapters never trust client-supplied `rootAuthority`, never skip issuer/audience, and never release files when blocked. Fixtures above are illustrative, not a built-in library.

## 26. Practice Exercise: Delegating Report Export in Multi-Tenant SaaS

A financial product has tenants `A` and `B`. Users can hold roles `report_viewer`, `report_exporter`, `tenant_admin`; each report has `reportId`, `tenantId`, `classification`, `status`, `version`. Certain `restricted` reports require MFA and cannot be delegated to services outside an allowlist.

Scenario:

1. Mai has permission to export report `R-A1` in tenant A and may conditionally delegate it.
2. Mai creates grant G1 for Nam: `report:export` on `{R-A1,R-A2}` until 18:00, with one re-delegation hop.
3. Nam creates G2 for `svc-report-worker`: only `R-A1`, until 17:30, no onward forwarding.
4. Worker runs the job at 17:20, yet G1 may be revoked while the job sits in the queue.
5. Nam also belongs to tenant B as `report_viewer`, with no export rights in B.
6. An attachment on R-A1 has its own download URL; exporting does not implicitly grant downloading all attachments.

**Tasks:**

1. Draw the graph showing Mai, Nam, worker, G1, G2, and both tenants; explain the direction of each hop.
2. Define separate `canDelegate`, `canRedelegate`, and `canUse` policies for the export action.
3. Write the grant schema checking source, parent, subject, and audience.
4. Design action/resource/time sets so G2 is a **subset of G1**.
5. Write an evaluator or pseudocode verifying all hops and proving `report:export` does not unlock `tenant:grant-role`.
6. Specify how to handle G1 revoked at 17:15 while G2 remains unexpired until 17:30 and the worker runs at 17:20.
7. Explain why the worker's DB-query credential is not self-sufficient business authorization.
8. Design the child-grant creation API with transactions and verifying the caller is the parent delegatee.
9. Set limits on depth, fan-out, expiry, and recipients; design cycle and invalid-parent handling.
10. Enforce cross-tenant isolation: why can't tenant A's grant export R-B1 in B even though Nam is a member of B?
11. Choose an audit model capturing real actor, root, chain IDs, decision, and execution outcome without leaking tokens.
12. Write at least 15 tests covering wrong action, expanded scope, wrong token audience, expired/revoked ancestor, stale cache, late-running job, PIP error, and SoD.

**Reference Hints:** The worker is allowed to export R-A1 only when **the entire chain from Mai to worker** is verified at the policy-required time; Nam cannot add R-B1, extend expiry past G1, or self-grant admin rights. If G1 is revoked, the leaf token cannot renew permission. Holding `PERMIT` on the report still does not grant access to out-of-scope attachments or expose all sensitive fields.

## 27. Step-by-Step Implementation and Migration Strategy

When migrating from "logged in means can call worker" or "one shared token across all services" to delegation chains, proceed as follows:

1. **Inventory source permissions:** catalog actions, resource scopes, tenants, and which operations may be delegated.
2. **Define the trust model:** grant store vs. STS as authority, source proving root entitlements, and workload identity.
3. **Design policies:** `canUse`, `canDelegate`, `canRedelegate`, recipient/audience allowlists, TTL, depth, fan-out, and SoD.
4. **Add provenance:** grant ID, parent ID, delegator/delegatee, revision, reason, expiry, and audit.
5. **Place PEPs at business boundaries:** APIs, workers, file gateways, export services; not just frontend.
6. **Build new issuance flows:** child grants created via trusted services; forbid client-constructed chains.
7. **Implement revocation:** ancestor invalidation rules, cache TTLs, and latency monitoring.
8. **Migrate legacy credentials:** remove broad forwarded tokens; issue service-specific audiences/scopes.
9. **Run negative tests:** source revocation, cross-tenant, wrong object, wrong action, delayed jobs, and PIP failures.
10. **Roll out in controlled scopes:** monitor decisions/audits, handle fail-safe fallbacks, and maintain policy-compliant rollback.

### Architectural Decisions to Document

| Decision | Question |
| --- | --- |
| Root authority at use | Revalidate at usage time or standalone capability until expiry? |
| Inter-service trust | STS, signed claims, introspection, database reference, or hybrid? |
| Tenant sharing | No cross-tenant or explicit sharing grants? |
| Child quota/depth | Who approves limits and how are concurrent creations guarded? |
| Revocation SLA | How soon after ancestor revocation must all leaves stop working? |
| Decision consistency | Where is the snapshot/transaction boundary? |
| SoD/impersonation | Whose identities feed maker-checker and audits? |
| Error contract | Which codes/metrics do DENY, invalid credential, and PIP errors emit? |
| Audit retention | How long are chain references and evidence kept, and who may view them? |
| Service authorization | What distinct identity/scope does the worker have when no delegation applies? |

**There is no single answer for every system.** What must remain constant across all choices is making decisions **explicit, verifiable, and never silently widening permissions** when switching protocols or adding a hop.

## 28. Delegation Chain Control Checklist

- [ ] Clearly distinguish root principal, delegator, delegatee, and final actor.
- [ ] Separate action usage permission from delegate and redelegate permissions.
- [ ] Every grant has ID, parent, tenant, action, resource, validity, and provenance.
- [ ] Chain has valid issuer/delegator–delegatee links at **every hop**.
- [ ] Action/resource/purpose/context scope never widens down the chain.
- [ ] Child time windows lie within parent windows using UTC instants.
- [ ] Rules exist for depth, fan-out, recipient allowlists, and cycle detection.
- [ ] T1 grants cannot execute on T2 resources when policy forbids sharing.
- [ ] Revoked/disabled/expired G1/G2 stops authorizing descendants outside contract.
- [ ] Final caller is authenticated, matching leaf delegatee and audience.
- [ ] Credentials/claims verify issuer, signature, lifetime, audience, and holder per protocol.
- [ ] Never trust `isDelegated`, `authorized` booleans, or chain arrays from client/job payloads.
- [ ] Root entitlements and delegation permissions are checked at the policy-mandated moment.
- [ ] RBAC/ABAC/object state, classification, MFA, and SoD continue applying at the leaf.
- [ ] APIs creating, sharing, revoking, or changing expiry of grants have their own permissions/approvals.
- [ ] Child grant writes and parent updates use transactions/serialization or approved consistency models.
- [ ] Workers/service accounts enforce PEPs at business boundaries, not just infrastructure privileges.
- [ ] REST, RPC, GraphQL, bulk, export, file gateway, and queue paths enforce equivalent policies.
- [ ] Decision/chain caches incorporate subject, tenant, action, resource, ancestor revisions, policy/context, and expiry.
- [ ] PIP/STS/PDP errors or incomplete snapshots never turn into default permission.
- [ ] Audits log real actor, root, chain refs, decision, policy version, and outcome; never log secrets.
- [ ] Tests cover happy paths, wrong scope, cross-tenant, ancestor revocation, concurrency, SoD, and side effects.

## 29. Key Takeaways

**A delegation chain is a sequence of linked grants passing bounded authority from a root principal to a final actor.** To permit an action, the system must verify **the entire authority source, every delegator–delegatee link, re-delegation rights, action/resource/tenant scope, duration, audience, revocation state, and context**, rather than inspecting only a leaf token. **Attenuation** prevents child grants from widening permissions, while PEP/PDP/PIP ensure trusted data and server-side enforcement. Pay special attention to **confused deputy, SoD, token forwarding, cache/revocation, and async jobs**. Whenever a valid final `PERMIT` cannot be proven for the exact subject–action–resource–context, **do not execute the action**.
