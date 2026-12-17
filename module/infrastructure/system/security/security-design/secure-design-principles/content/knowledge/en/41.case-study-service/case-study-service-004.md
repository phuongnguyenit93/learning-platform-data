# Decoupling Policy from Business Services

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **business rules**, **security authorization policies**, **policy decisions**, and **policy enforcement**, understanding why decoupling decision logic from a service **does not mean** offloading all security responsibility out of the service.
2. Identify **Policy Enforcement Point (PEP)**, **Policy Decision Point (PDP)**, **Policy Information Point (PIP)**, and **Policy Administration Point (PAP)** components in a multi-tenant SaaS case study.
3. Map **trust boundaries** across clients, API gateways, business services, policy runtimes, resource attribute sources, queues, databases, and side-effecting operations.
4. Design a **subject–action–resource–context** policy evaluation contract with trusted identity sources, versions, obligations, trace/audit, and clear behavior for `PERMIT`, `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE`.
5. Choose among an **in-process policy library**, **local signed policy bundle**, **remote PDP**, and hybrid models based on distribution, consistency, revocation needs, latency, availability, and operational maturity.
6. Separate **RBAC, ABAC, ReBAC, tenant/resource authorization, and sensitive-data policies** from business code while keeping state invariants and side-effect checks at the point of execution.
7. Execute an **incremental migration** from scattered `if (role === 'admin')` checks to an owned, versioned, tested policy contract using shadow evaluation, canaries, rollbacks, and removal of legacy bypasses.
8. Test for **BOLA/IDOR, context spoofing, stale allow caches, TOCTOU, job replays, PDP outages, policy/version drift, and fail-open** flaws while safeguarding performance, UX, and auditability.
9. Author an **Architecture Decision Record (ADR)** and secure rollout checklist for decoupling policy from a business service.

## 1. Case study context: a service with hundreds of authorization checks

A multi-tenant contract management SaaS platform has two primary services:

- **Document Service:** creates, reads, edits, shares, exports, and archives contracts.
- **Identity Service:** authenticates users and manages tenant memberships, roles, and time-bound grants.

The system also includes an Admin UI, API Gateway, Export Worker, queues, and databases.

Initially, authorization logic is embedded across handlers:

```ts
// INTENTIONALLY INSECURE example.
app.post("/contracts/:id/share", async (req, res) => {
  if (req.user.role !== "admin" && req.user.role !== "manager") {
    return res.sendStatus(403);
  }

  const contract = await db.contracts.findById(req.params.id);
  await db.shares.insert({
    contractId: contract.id,
    targetUserId: req.body.targetUserId
  });
  return res.sendStatus(204);
});
```

Real-world problems:

1. `role` may belong to **tenant A**, while the contract belongs to **tenant B**.
2. The handler fails to verify permissions on the **specific contract**, its classification, or sharing state.
3. REST handlers check roles while GraphQL resolvers and background workers implement divergent logic.
4. A support tool uses `isAdmin` to bypass domain checks.
5. The rule "only owners or project members may read" exists in multiple versions across the codebase.
6. When policies change, the team deploys one service and forgets to update another.
7. No logs distinguish "PDP returned DENY" from "business operation already occurred."

The team proposes "decoupling policy from business services via a centralized policy engine":

```mermaid
flowchart LR
    C["Client"]
    G["API gateway"]
    D["Document Service"]
    P["Policy Service"]
    DB[("Contracts DB")]
    C --> G --> D
    D --> P
    D --> DB
```

**This diagram alone does not guarantee safety.** A policy service returning the right decision still leaves a vulnerability if Document Service fails to block side effects. If workers query the DB directly, they bypass the entire policy service. If the PDP times out and code runs `catch { return true }`, the system becomes more dangerous than before.

> **Core question:** How do we **centralize the definition and versioning of security decisions** without losing **ownership of business invariants** and **enforcement immediately prior to business effects**?

## 2. Scope of this lesson: which policies should be decoupled?

### 2.1. Not every `if` statement is a security policy

| Decision | Category | Primary logic owner |
| --- | --- | --- |
| Is the user allowed to read contract X? | Authorization policy | Security/domain policy owner |
| Can a `DRAFT` contract transition to `APPROVED`? | Business state invariant | Document domain |
| Does exporting `RESTRICTED` docs require a second approval? | Security + business risk policy | Security and domain |
| What is the maximum discount on a product? | Business rule | Pricing domain |
| Does an admin have sufficient MFA assurance to change roles? | Security/context policy | Identity/security |
| Did a job finish before its business deadline? | Workflow rule | Business service |
| How many concurrent exports may Tenant A run? | Quota/security abuse policy | Platform/domain |
| Who may read backup encryption keys? | IAM/KMS policy | Security/platform owner |

**Decoupling policy** here prioritizes **access decisions, grant conditions, data classification, tenant boundaries, and obligations** that can be standardized across entry points. Business services continue enforcing **resource state, domain correctness, transactions, and side effects**.

### 2.2. Policy must not become a "second business service"

Anti-pattern:

```text
Document Service asks remote PDP:
  "Please calculate final price, mutate contract, write audit,
   call storage, send email and decide authorization."
```

The PDP should return a **decision** and approved obligations; it must not hold privileges for arbitrary DB mutations, sending emails, or triggering provider side effects unless specifically threat-modeled and approved.

### 2.3. Boundary of a security decision

Conceptually:

```text
Identity proof
  + trusted resource facts
  + requested action/context
       |
       v
   Policy evaluation
       |
       v
  PERMIT / DENY / NOT_APPLICABLE / INDETERMINATE
       |
       v
  Business service PEP
       |
       v
  State invariant + obligations + transactional side effect
```

Never let clients send `decision: "PERMIT"` and treat it as authoritative. Inputs must be categorized by trust source.

### 2.4. Security principles applied

- **Least privilege:** every workload, action, and resource holds minimal permissions.
- **Complete mediation:** every path to sensitive actions passes through a final PEP.
- **Fail securely:** never open access on PDP, PIP, network, or cache failures.
- **Secure defaults:** absent matching rules, never grant permissions automatically.
- **Defense in depth:** in-service PEPs combine with DB/IAM/storage controls.
- **Separation of duties:** policy editors cannot bypass approval/deployment gates themselves.
- **Economy of mechanism:** pick the simplest policy form that satisfies requirements.
- **Trust boundary discipline:** never trust client headers, stale grants, or service identities in place of user ACLs.

## 3. Architectural components and responsibilities

### 3.1. PEP — Policy Enforcement Point

The PEP **blocks/enforces** the decision. Examples:

- API middleware checking function-level permissions before entering a use case.
- Domain command handler checking resource permissions.
- Export Worker checking grants **at execution time**.
- Database roles/RLS constraining data access as defense in depth.
- Cloud/KMS admission checking workload identity before decryption.

A PDP returning `DENY` while the PEP still executes `db.save()` is a **policy bypass**.

### 3.2. PDP — Policy Decision Point

The PDP evaluates rules against normalized context and returns:

```text
PERMIT          -> policy conditions satisfied for action (may include obligations)
DENY            -> policy explicitly refuses
NOT_APPLICABLE  -> no rule matches
INDETERMINATE   -> unable to evaluate due to error/missing data/untrusted input
```

**Never equate** `NOT_APPLICABLE`/`INDETERMINATE` with `PERMIT`.

### 3.3. PIP — Policy Information Point

The PIP supplies trustworthy attributes:

- Memberships and verified tenant roles from Identity Service.
- Contract owner, tenant, project, classification, and ACL version from the authoritative Document Store.
- Policy-relevant context such as step-up/MFA assurance, purpose, and device posture from trusted sources.
- Execution-time grant/case/approval state.

A PIP may be a **local read model**, DB query, or dedicated service. If a PIP returns stale data or lacks source integrity, the PDP will compute the right rule over **the wrong facts**.

### 3.4. PAP — Policy Administration Point

The PAP is where policies are authored, reviewed, approved, versioned, and deployed:

```text
Policy author
  -> peer/security review + ownership
  -> tests and simulation
  -> signed/verified policy artifact
  -> protected rollout/canary
  -> runtime PDP/bundles
  -> audit, metrics, rollback
```

The PAP carries high privilege: anyone changing policies can accidentally or maliciously open access. Enforce branch protection, risk-based SoD/approvals, signed provenance, and auditing.

### 3.5. Decision consumer and domain owner

Document Service **owns business transactions and resource state**; its PEP consumes decisions while still:

1. Validating principal/resource/action/tenant as authoritative.
2. Enforcing obligations prior to side effects.
3. Enforcing state invariants and optimistic locking.
4. Executing transactional commands.
5. Recording final outcomes/audits.

Another service sharing the same PDP does not thereby gain permission to **modify contracts directly**; DB/storage permissions must remain scoped.

### 3.6. Responsibility mapping

| Component | Allowed to decide/enforce | Must not be blindly trusted |
| --- | --- | --- |
| Client | Request action, supply untrusted input | Cannot self-assert tenant, role, or `PERMIT` |
| Gateway | Verify token, coarse quotas/routing | Does not know full resource ACLs/state |
| Document Service PEP | Final action/resource permission and side-effect guard | Never trust role headers or stale caches |
| PDP | Evaluate versioned policies | Holds no arbitrary business DB mutation rights |
| PIP | Supply authoritative attributes | Never derive trust from client-controlled claims |
| PAP | Publish approved policies | Single actor cannot bypass protected approvals |
| DB/storage | Enforce data-level IAM/RLS | Does not replace business ACLs lacking context |
| Worker PEP | Verify job grant at execution time | Never trust `approved=true` in messages |
| Audit sink | Store decision/outcome evidence | Apps cannot delete/alter full history |

## 4. Threat model for Document Service

### 4.1. Assets to protect

- Contracts, personal data, attachments, and exports.
- Tenant memberships, document ACLs, role grants, and audit trails.
- Provider tokens, KMS keys, and scoped object storage access.
- Availability of read/edit/export flows plus rollback and DR.
- Policy source, policy versions/signatures, and deployment tooling.

### 4.2. Actors

- Anonymous/public client.
- Authenticated user belonging to tenant A.
- Project member with varying permissions inside a tenant.
- Tenant admin and platform support agent.
- Partner integration holding delegated rights.
- Export Worker carrying workload identity without representing users automatically.
- Compromised internal service/queue producer.
- Privileged operator/policy author/CI identity.

### 4.3. Trust boundaries

```mermaid
flowchart TB
    CLIENT["Browser / partner<br/>untrusted"]
    EDGE["Gateway<br/>verified AuthN + coarse PEP"]
    DOC["Document Service<br/>domain/resource PEP"]
    PIP["Authoritative policy attributes<br/>identity + contract ACL"]
    PDP["Policy decision runtime"]
    DATA[("Contracts DB<br/>scoped role")]
    OUTBOX[("Outbox / queue")]
    WORK["Export Worker<br/>execution-time PEP"]
    STORE[("Scoped object storage")]
    POLICY["PAP → signed policy bundle"]
    AUDIT[("Independent decision + outcome audit")]

    CLIENT --> EDGE
    EDGE --> DOC
    DOC --> PIP
    DOC --> PDP
    PIP --> PDP
    POLICY -. "verified release" .-> PDP
    DOC --> DATA
    DOC --> OUTBOX
    OUTBOX --> WORK
    WORK --> PIP
    WORK --> PDP
    WORK --> DATA
    WORK --> STORE
    DOC -. "enforcement + outcome" .-> AUDIT
    WORK -. "execution + outcome" .-> AUDIT
```

### 4.4. Priority abuse cases

1. **BOLA/IDOR:** tenant A user guesses tenant B document IDs.
2. **Role confusion:** tenant A's "admin" is treated as a platform admin.
3. **Attribute spoofing:** caller sends `X-User-Id`, `tenantId`, or `approved`.
4. **Incomplete mediation:** GraphQL/CLI/workers bypass REST middleware.
5. **PDP fail-open:** timeouts/errors convert into `PERMIT`.
6. **Stale grant:** access is revoked yet a cached `ALLOW` remains active.
7. **TOCTOU:** ACL/classification/state changes between check and DB commit.
8. **Policy drift:** deployment A runs policy v42 while B runs v41.
9. **Confused deputy:** broadly privileged service token executes for an unauthorized user.
10. **Export replay:** an old job runs after its grant expired.
11. **Policy tampering:** compromised CI/PAP publishes `allow all` or alters rules.
12. **Privacy exposure:** decision logs leak raw PII/tokens/documents.
13. **DoS:** centralized PDP/PIP becomes a bottleneck unable to absorb load.
14. **Data-layer bypass:** an internal service uses a shared DB superuser directly.
15. **Incident recovery bypass:** operators turn off checks when the PDP disconnects.

### 4.5. Verifiable invariants

```text
I1: A user of tenant A never reads/changes a tenant B resource
    without an explicitly approved cross-tenant grant.
I2: A workload identity is not by itself proof of delegated user authority.
I3: DENY/NOT_APPLICABLE/INDETERMINATE creates no protected side effect.
I4: Every externally reachable, internal and asynchronous write path
    enforces equivalent action/resource security semantics.
I5: Authorization attributes come from verified identities and
    authoritative resource/version sources.
I6: Sensitive action obligations (MFA/approval/quota) are fulfilled
    before business effects.
I7: A revoked/expired grant cannot authorize a new sensitive effect
    beyond the documented revocation consistency contract.
I8: A policy change is reviewed/versioned/audited and cannot silently
    weaken permission on another region or legacy path.
I9: One compromised business service cannot edit all policies/audit
    or access all tenant data by virtue of global credentials.
I10: Valid authorized operations remain available under agreed SLOs;
    outage paths do not default to broad privileges.
```

## 5. Why not "just move the `if` statements into an HTTP endpoint"?

### 5.1. Anti-pattern: remote function returning a boolean

```ts
// INTENTIONALLY INSECURE.
const allowed = await fetch("/policy/isAllowed", {
  method: "POST",
  body: JSON.stringify({
    userId: req.headers["x-user-id"],
    tenantId: req.body.tenantId,
    role: req.body.role,
    action: "contract.share"
  })
}).then(r => r.json());

if (allowed) {
  await db.shareContract(req.params.id, req.body.targetUserId);
}
```

Flaws:

- Identity/role/tenant inputs are client-supplied.
- No authoritative **resource** or ACL version.
- Boolean result cannot distinguish errors/missing policies.
- No obligations.
- No contract state or action checks prior to side effect.
- No policy identity/version or request–decision binding.
- Other DB paths can skip the PDP entirely.

### 5.2. Decouple **policy logic**, not **context**

Policy outputs can be reused, but **inputs must be governed by the proper authority**. If every service populates `principal.roles` differently, a central policy only unifies syntax—not truth.

### 5.3. Remote calls introduce new failure modes

```text
Document API
  -> Policy Service (network call)
        -> Identity attributes
        -> Contract attributes
        -> Policy bundle
  -> decision
  -> DB commit
```

When calls time out, attributes go stale, policy bundles skew, or DB state shifts, the team must know the protected behavior. A simple `try/catch` is insufficient.

### 5.4. Conditions making policy decoupling worthwhile

- Rules are genuinely **shared across multiple entry points/services** or require independent governance.
- Trustworthy sources exist for identity/resource attributes.
- PEPs sit directly at protected side effects.
- Policy artifacts have owners, versions, tests, reviews, and controlled rollouts.
- Evaluation latency, caching, availability, and staleness semantics are designed.
- Auditing, incident rollback, and policy drift detection exist.
- Business services retain ownership of state transitions and transactions.

### 5.5. "Not using a remote PDP" is a valid option

For a small service, extracting policy into an **in-process module/library with typed APIs and tests** still separates policy from business logic, eases maintenance, and avoids adding a network dependency. Move to a remote PDP only when cross-service consistency, governance, and attribute/operational maturity justify it.

## 6. Designing the subject–action–resource–context contract

### 6.1. Evaluation request contract

A strong policy API carries enough detail to avoid confusing **function permissions** with **resource ownership**.

```ts
type PolicyAction =
  | "contract.read"
  | "contract.edit"
  | "contract.share"
  | "contract.export"
  | "tenant.member.grant";

type VerifiedSubject = {
  principalRef: string;
  homeTenantRef: string;
  authenticatedWorkloadRef?: string;
  assuranceLevel: "STANDARD" | "STEP_UP";
  grantsVersion: string;
};

type VerifiedResource = {
  kind: "contract" | "tenant" | "project";
  resourceRef: string;
  tenantRef: string;
  projectRef?: string;
  ownerRef?: string;
  classification: "PUBLIC" | "INTERNAL" | "RESTRICTED";
  aclVersion: string;
  stateVersion: string;
};

type TrustedContext = {
  purpose: "INTERACTIVE" | "BATCH_EXPORT" | "ADMIN_SUPPORT";
  policyEpoch: string;
  verifiedApprovalRef?: string;
  requestTraceRef: string;
};

type EvaluationRequest = {
  subject: VerifiedSubject;
  action: PolicyAction;
  resource: VerifiedResource;
  context: TrustedContext;
};
```

**"Verified" in type names expresses architectural intent**, not runtime validation. Production must verify issuers, audiences, token expiration, trusted attribute reads, resource ownership, and schemas.

### 6.2. Richer results than a boolean

```ts
type PolicyDecision =
  | {
      kind: "PERMIT";
      policyVersion: string;
      decisionRef: string;
      resourceVersion: string;
      obligations: ReadonlyArray<
        | {kind: "REQUIRE_STEP_UP"}
        | {kind: "REQUIRE_APPROVAL"; approvalType: string}
        | {kind: "LIMIT_RESULT_FIELDS"; allowedFieldSetRef: string}
      >;
      validUntil?: string;
    }
  | {
      kind: "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
      policyVersion?: string;
      decisionRef: string;
      safeReasonCode: string;
    };
```

This is a **proposed domain contract**, not a mandatory standard. Never let clients pick `policyVersion` or `validUntil` to widen permissions.

### 6.3. Binding requests and decisions

When a PDP sits out-of-process:

- Decisions must originate from an **authenticated PDP identity** over a protected channel.
- Decisions must bind **subject, action, resource, versions, and context** of the request—using request IDs, canonical input digests, or correlated request/response protocols.
- Reject stale decisions replayed for different actions, resources, or tenants.
- The PEP must verify obligations and TTL, not just `kind === "PERMIT"`.
- Log decision references without capturing raw PII.

An attacker-injected remote PDP response claiming `allow=true` is not an authoritative policy decision.

### 6.4. Difference between "role" and "permission"

```text
Role: tenant.editor
Permission: contract.edit
Resource scope: contract-91 in project-7 of tenant-17
Context: valid membership, no legal hold, assurance required
```

A role may **contribute** to a decision, yet owner/project/tenant/ACL/state checks remain required per action. Being `tenant.editor` does not allow editing another tenant's contracts.

### 6.5. Canonical action names

Services should share a **common vocabulary**:

| Route/operation | Canonical action |
| --- | --- |
| `GET /contracts/:id` | `contract.read` |
| `PATCH /contracts/:id` | `contract.edit` |
| `POST /contracts/:id/shares` | `contract.share` |
| `POST /exports` | `contract.export` |
| `POST /tenants/:id/roles` | `tenant.member.grant` |

Avoid REST using `document.view` while GraphQL uses `contract.readAll` with subtly divergent semantics. For multi-item lists, check **every item** or apply verified query-level filtering predicates.

### 6.6. Secure defaults for missing fields

```text
missing verified principal     -> DENY / unauthenticated
missing authoritative resource -> not found / DENY (API policy)
missing tenant binding         -> DENY
missing/invalid policy bundle  -> INDETERMINATE -> no privileged effect
unknown action                 -> NOT_APPLICABLE -> no privileged effect
expired approval               -> DENY / re-approval
```

Never set a default `action="read"` when an action is unspecified; a newly added unmapped route could unintentionally inherit permissions.

## 7. Anatomy of a proper request flow

### 7.1. Contract sharing flow

```mermaid
sequenceDiagram
    participant U as User
    participant G as Gateway
    participant D as Document Service PEP
    participant R as Document Store
    participant P as PDP
    participant A as Audit

    U->>G: Share contract-91 with colleague
    G->>G: Verify token/issuer/audience
    G->>D: Trusted principal context + request
    D->>R: Load contract owner/tenant/ACL/version
    R-->>D: Verified resource snapshot
    D->>P: Evaluate principal + contract.share + resource + context
    P-->>D: PERMIT + obligations + policy version
    D->>D: Enforce obligations and business state invariants
    D->>R: Conditional mutation with expected resource version
    R-->>D: Committed or conflict
    D->>A: Decision + enforcement + actual outcome
    D-->>U: Response
```

**At commit time**, resolve TOCTOU: permissions/ACLs/resource versions may change after evaluation. Use conditional transactions/version checks, database authorization, re-evaluation inside transactions, or grant scopes with explicit consistency semantics.

### 7.2. What should the Gateway check vs. not check?

The Gateway is well suited for:

- Cryptographically verifying tokens and expected issuers/audiences.
- Enforcing transport rules, request sizes, and coarse quotas.
- Rejecting unauthenticated requests.
- Normalizing trace/correlation identifiers.

The Gateway typically **does not know** live contract ACLs, legal holds, document classifications, or state versions. Never treat a `"role=editor"` token claim as sufficient for resource-level authorization.

### 7.3. The domain must still own the business state machine

For instance, policy returns `PERMIT` for `contract.share`, yet the contract is `ARCHIVED` and business invariants forbid sharing. The handler must still block it:

```ts
if (contract.state === "ARCHIVED") {
  throw new InvalidContractTransition();
}
```

Conversely, a `DRAFT` contract may be shareable by business rules, yet if the subject lacks permission, security policy still returns `DENY`. **Both conditions must hold.**

### 7.4. Never evaluate policy after the side effect

Counterexample:

```ts
await db.contracts.update({id: contractId, state: "SHARED"});
const decision = await policy.evaluate(/*...*/);
if (decision.kind !== "PERMIT") return forbidden();
```

Returning HTTP 403 **after mutating the DB** is not enforcement.

### 7.5. Do not equate response filtering with real data security

An API that serializes only permitted fields while fetching full tenant B records into debug logs, raw caches, or telemetry still exposes data. Restrict **data read scope** and **projection field visibility**, not merely response serialization.

## 8. Role-, attribute-, and relationship-based authorization

### 8.1. RBAC — starting from functional permissions

```text
tenant.viewer:
  contract.read

tenant.editor:
  contract.read
  contract.edit

tenant.manager:
  contract.read
  contract.edit
  contract.share (within managed projects)

platform.support:
  case-scoped assisted view (not unrestricted user impersonation)
```

RBAC aids review and permission grouping, yet must distinguish **role scope** from **actual resource scope**.

### 8.2. ABAC — adding trusted data-source conditions

Example rule:

```text
PERMIT contract.share when:
  subject is an active member of resource.tenant
  AND subject is owner or approved project manager
  AND resource.classification != RESTRICTED
      OR valid restricted-sharing approval exists
  AND subject assurance meets action policy
  AND contract business state permits sharing
```

In implementation, explicitly define **AND/OR precedence**. Missing parentheses can accidentally allow any manager to share `RESTRICTED` contracts. Business state can be checked in the service, provided policy and state transitions share a clear contract.

### 8.3. ReBAC — when access depends on a relationship graph

```text
user U --member_of--> team T
team T --editor_of--> project P
project P --contains--> contract C
```

From the graph, U's access to C can be derived, provided:

- Transitive grants bound traversal depth and relation types.
- Membership revocations publish clear consistency/TTL contracts.
- Data classification and MFA are not inferred blindly from graph edges.
- Moving a project between tenants clears stale relations.

### 8.4. Do not force one model onto every action

| Operation | Usually suitable policy model |
| --- | --- |
| Read public catalog | Coarse functional allow + data sensitivity rules |
| Read internal contract | Role + tenant scope + resource ACL |
| Share with collaborator | Role + relationship + classification + approval |
| Bulk export | Resource permissions + quota + purpose + step-up |
| Grant admin role | SoD/JIT/approval + current role graph |
| Backup decryption | Workload IAM/KMS policy + case-scoped approval |

A **hybrid model** can be simpler and safer than an overly general DSL. Decoupling policy does not mandate forcing every underlying mechanism into one engine.

### 8.5. Policy conflicts and deny overrides

Decide how conflicting rules resolve:

```text
Rule A: project managers can share.
Rule B: restricted contracts cannot be externally shared.
```

The policy contract must specify precedence—such as **deny overrides permit** for classified data. Never rely on "first match wins" by file order when reviews cannot guarantee stable ordering, unless explicitly designed and tested.

## 9. A policy-as-code example with Rego

### 9.1. Scope of the example

This Rego v1 snippet illustrates a **decision rule**; it is not a complete deployment with a PDP, OPA binary, signed bundles, or privacy obligations. All fields must enter `input` from a trusted caller/PIP.

```rego
package contracts.authz

import rego.v1

default allow := false

same_tenant if {
  input.subject.tenant_ref == input.resource.tenant_ref
}

active_member if {
  input.subject.membership_active == true
}

can_read if {
  "contract.read" == input.action
  same_tenant
  active_member
  input.subject.permissions[_] == "contract.read"
  input.resource.readable_by_subject == true
}

can_edit if {
  "contract.edit" == input.action
  same_tenant
  active_member
  input.subject.permissions[_] == "contract.edit"
  input.resource.editable_by_subject == true
  input.resource.state == "DRAFT"
}

allow if {
  can_read
}

allow if {
  can_edit
}
```

**Limitations:** Both rules rely on `readable_by_subject`/`editable_by_subject` precomputed from authoritative ACL/relationship evaluation. If callers supply these directly, policy is bypassed. A boolean Rego `allow` also omits `INDETERMINATE`, obligations, decision attribution, and bound resource versions; wrap evaluation in a typed contract with proper error handling.

### 9.2. Missing-attribute rules

If `membership_active` is missing, the rule above defaults to not permitting. Yet a runtime bundle-load failure or PIP timeout must never be treated as "permit by default." The PEP must confirm **evaluation completed and is trusted** before honoring any boolean.

### 9.3. Illustrative policy input

```json
{
  "subject": {
    "principal_ref": "user-91",
    "tenant_ref": "tenant-A",
    "membership_active": true,
    "permissions": ["contract.read", "contract.edit"]
  },
  "action": "contract.read",
  "resource": {
    "resource_ref": "contract-A-19",
    "tenant_ref": "tenant-A",
    "readable_by_subject": true,
    "editable_by_subject": false,
    "state": "APPROVED",
    "acl_version": "r-19"
  }
}
```

This input is explanatory only. Never expose a public HTTP endpoint accepting this JSON directly and trusting its claims.

### 9.4. Policy unit testing via decision table

| Subject | Resource | Action | Expected |
| --- | --- | --- | --- |
| A active, read grant | A readable contract | `contract.read` | PERMIT |
| A active, edit grant | A draft editable | `contract.edit` | PERMIT |
| A active, edit grant | A archived | `contract.edit` | DENY |
| A read grant | B contract | `contract.read` | DENY |
| A role inactive | A contract | `contract.read` | DENY |
| A edit grant | A non-editable contract | `contract.edit` | DENY |
| Missing permission | A contract | `contract.read` | DENY |
| Unknown action | A contract | `contract.deleteAll` | DENY |

Policy unit tests do not replace integration tests against **actual identity/PIP/service/DB layers**.

### 9.5. Policy engines are risky dependencies

When adopting OPA, Cedar, Zanzibar-like engines, or custom DSLs:

- Pin/version both runtimes and policy artifacts.
- Verify sources, updates, and signatures/provenance per threat model.
- Validate policy package/namespace and entry-point identities.
- Restrict the engine's filesystem/network privileges.
- Test runtime errors, malformed inputs, and policy version skew.
- Maintain rollback runbooks and decision metrics.

Avoid building an overly powerful custom DSL merely for "policy decoupling" when a typed library is clearer.

## 10. Policy obligations and conditional grants

### 10.1. `PERMIT` may carry obligations

A policy may approve `contract.export` **provided** the PEP enforces:

- Recent step-up MFA as required.
- Independent approval for exporting multiple `RESTRICTED` documents.
- Column/file projection matching classification.
- Per-tenant export quotas.
- Short-lived download links and verified recipients.
- Audits recording a case reference.

### 10.2. Never treat obligations as optional hints

```ts
// Pseudocode: enforcement must execute prior to side effects.
async function enforceDecision(
  request: EvaluationRequest,
  decision: PolicyDecision
): Promise<void> {
  if (decision.kind !== "PERMIT") {
    throw new AuthorizationDeniedError();
  }
  await mandatoryObligations.enforceAll({
    request,
    obligations: decision.obligations,
    policyVersion: decision.policyVersion
  });
}
```

**Caution:** obligations may need transactionally bound proofs (MFA, approval consumption, quota claims) to avoid races or grant reuse. Calling a helper does not guarantee the proof remains valid at commit time.

### 10.3. Policy advice vs. obligations

Some engines distinguish "advice" (informational hints) from "obligations" (mandatory). The PEP must never silently drop required obligations because an older client ignores unknown fields; fail secure or follow an approved migration protocol.

### 10.4. Field-level data minimization

For `contract.read`, policy may specify data classification or allowed field sets. Enforce projection **inside domain/data access** using trusted schemas rather than regex-filtering raw JSON after logging the entire object.

### 10.5. Approvals are not roles

A manager holds functional roles yet may still need approval to export 10,000 documents or share externally. Approval proofs must bind **actor/tenant/action/resource scope, purpose, expiry, and version**, never a bare boolean `approved=true`.

## 11. Document Service: separating decision from execution

### 11.1. Ports-and-adapters around the policy contract

A clean structure:

```text
DocumentController
  -> VerifiedIdentityMiddleware
  -> DocumentUseCase
       -> ContractRepository (authoritative data)
       -> AuthorizationPort (policy evaluation)
       -> ObligationPort
       -> Transaction/StateInvariantPort
       -> AuditPort

Adapters:
  AuthorizationPort -> local policy module / bundle / remote PDP
  ContractRepository -> scoped SQL repository
  AuditPort -> protected audit/outbox
```

Business code calls a **typed authorization interface** without importing raw HTTP details or vendor-specific policy languages. This lets policy engines evolve while domain invariants remain testable.

### 11.2. Clear interfaces in TypeScript

```ts
interface AuthorizationPort {
  evaluate(input: EvaluationRequest): Promise<PolicyDecision>;
}

interface ContractRepository {
  loadScoped(input: {
    contractRef: string;
    verifiedTenantRef: string;
  }): Promise<ContractSnapshot | null>;

  shareConditionally(input: {
    contractRef: string;
    verifiedTenantRef: string;
    expectedStateVersion: string;
    expectedAclVersion: string;
    targetUserRef: string;
    caseRef: string;
  }): Promise<"COMMITTED" | "CONFLICT">;
}

interface AuthorizationEvidencePort {
  record(input: {
    trustedTraceRef: string;
    actorRef: string;
    action: PolicyAction;
    resourceRef: string;
    policyVersion?: string;
    decisionKind: PolicyDecision["kind"];
    enforcement: "ALLOW" | "DENY";
    outcome: "NOT_EXECUTED" | "COMMITTED" | "CONFLICT" | "UNKNOWN";
  }): Promise<void>;
}
```

These contracts **do not self-verify** database permissions, identities, or durability; real adapters must guarantee them.

### 11.3. Handler in proper execution order

```ts
async function shareContract(
  principal: VerifiedPrincipal,
  command: {contractRef: string; targetUserRef: string; caseRef: string},
  deps: {
    repository: ContractRepository;
    authz: AuthorizationPort;
    obligations: ObligationPort;
    audit: AuthorizationEvidencePort;
  }
): Promise<void> {
  const contract = await deps.repository.loadScoped({
    contractRef: command.contractRef,
    verifiedTenantRef: principal.tenantRef
  });
  if (!contract) throw new NotFoundError();

  const input = buildVerifiedEvaluationInput({
    principal,
    action: "contract.share",
    contract
  });
  const decision = await deps.authz.evaluate(input);
  if (decision.kind !== "PERMIT") {
    await deps.audit.record(deniedEvidence(input, decision));
    throw new AuthorizationDeniedError();
  }

  await deps.obligations.requireAll(decision.obligations, input);
  requireShareableState(contract);

  const result = await deps.repository.shareConditionally({
    contractRef: contract.id,
    verifiedTenantRef: principal.tenantRef,
    expectedStateVersion: contract.stateVersion,
    expectedAclVersion: contract.aclVersion,
    targetUserRef: command.targetUserRef,
    caseRef: command.caseRef
  });

  if (result !== "COMMITTED") throw new ConcurrentModificationError();
  await deps.audit.record(committedEvidence(input, decision));
}
```

**Pseudocode illustrating sequence.** Calling `record` after DB commit can fail. Where auditing is mandatory, use a durable outbox inside the DB transaction, independent receipts, or approved failure semantics; do not claim this snippet provides atomic auditing. Conditional writes must validate resource ownership, target sharing policies, and constraints at **commit time**, not merely match client versions.

### 11.4. Do not feed trusted PIP inputs across layers blindly

`buildVerifiedEvaluationInput` must reside where authoritative sources are readable. Even `principal.roles` from a valid JWT can go **stale**; sensitive actions needing instant revocation must query current grant authorities.

### 11.5. When policy returns `PERMIT` yet business constraints `FAIL`

PEP authorization is a necessary condition to attempt an operation; the domain may still reject because:

- Contract is archived/locked.
- Optimistic version conflict.
- Target user is suspended or outside the tenant.
- Concurrent sharing limit reached.
- Legal hold prohibits edits.
- Data classification conflicts with workflow.

Do not misreport these failures back as "policy DENY" if doing so obscures root-cause auditing. Record **enforcement ALLOW with outcome NOT_EXECUTED/CONFLICT**.

### 11.6. On policy `DENY`, zero side effects may occur

Across every entry point, a non-`PERMIT` decision must precede:

```text
DB mutation
queue enqueue
object storage write
external payment/email/webhook call
privileged IAM/KMS operation
cache publication of sensitive resource
```

Reading resource facts to feed policy must also be tightly scoped so the PIP never turns into an exfiltration vector.

## 12. Database interaction: decoupling policy while preserving data boundaries

### 12.1. A central PDP cannot fix DB superuser permissions

If Document Service still uses `DB_ROOT` and ad-hoc scripts touch the DB directly, a compromised service bypasses policy. Proper design requires:

- DB roles limited to needed operations; no global DDL/IAM.
- Resource/tenant scoping inside queries.
- DB constraints and transaction invariants.
- RLS where fitting, with documented trust assumptions.
- Auditing direct access paths.

### 12.2. Scoped reads

```sql
SELECT contract_id, tenant_id, project_id, owner_id,
       classification, acl_version, state_version, state
FROM contracts
WHERE contract_id = :verified_contract_id
  AND tenant_id = :verified_tenant_id;
```

A scoped query guards against routing bugs, yet **does not prove** the user may read the contract; resource policy is still required. If a compromised caller runs arbitrary SQL under the same broad DB role, app-level `WHERE` clauses are not a hard boundary.

### 12.3. Conditional updates and TOCTOU

```sql
UPDATE contracts
SET sharing_version = sharing_version + 1,
    state_version = state_version + 1
WHERE contract_id = :verified_contract_id
  AND tenant_id = :verified_tenant_id
  AND state = 'DRAFT'
  AND state_version = :expected_state_version
  AND acl_version = :expected_acl_version;
```

**Optimistic locking alone does not recheck live grants.** If a permission can be revoked without bumping `acl_version`, or ACLs live in another store, add consistency mechanisms (grant epochs, transaction-bound checks, revocation fences, or documented bounded staleness windows).

### 12.4. RLS as defense in depth

```sql
-- PostgreSQL: technical illustration, not a complete production policy.
ALTER TABLE contracts ENABLE ROW LEVEL SECURITY;
ALTER TABLE contracts FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_contract_read
ON contracts
FOR SELECT
TO app_contract_reader
USING (
  tenant_id = current_setting('app.verified_tenant_ref', true)
);
```

**Trust boundary warning:** an application-set session variable **is not an unforgeable identity**. If an attacker can run arbitrary SQL under that role, they can overwrite the session setting; RLS on self-set variables fails under that threat. Check effective roles, `BYPASSRLS`, table ownership, trusted context propagation, and data-layer controls that actors cannot relax.

### 12.5. Filtering batches by policy

Counterexample:

```ts
const allTenantContracts = await db.contracts.findAll();
return allTenantContracts.filter(async c => await policy.canRead(user, c));
```

Flaws: `Array.filter` ignores Promises; the whole tenant's data is loaded; memory/latency suffer; resource scoping is absent. Instead:

- Query using authenticated tenant/resource constraints.
- Push down policy-based filtering **when proven equivalent**, or run bounded batch evaluation.
- Use safe pagination/snapshot semantics.
- Never leak total counts/fields of unauthorized objects when prohibited by policy.

### 12.6. Search/indexes/analytics are data boundaries too

GraphQL resolvers might check policy in the REST service while OpenSearch exposes every contract. Indexes, caches, and exports maintain separate ACL filtering, retention, and IAM; decoupling a PDP does not automatically secure derived data.

## 13. Policies for lists, batches, and field-level access

### 13.1. List-level authorization bugs

A user permitted `contract.list` is not necessarily allowed to list every contract in the tenant. Returning contracts from unrelated projects introduces BOLA via **collection leakage**.

### 13.2. Defining "list" precisely

```text
Input:
  subject U, action contract.list, tenant T, filters F

Expected:
  only resources satisfying BOTH
  trusted tenant/project/relationship predicates
  AND business query constraints
```

### 13.3. Approaches

| Approach | Advantages | Risks |
| --- | --- | --- |
| Per-item PDP call | Easy to reason per resource | N+1 latency, overly broad initial reads |
| Batch PDP evaluation | Cuts network round trips | Memory/cost, attribute consistency |
| Policy predicate/query filtering | Filters early at data layer | Equivalence proofs are hard; compiler bugs |
| Materialized authorized views | Fast read throughput | Stale ACLs/versions, invalidation complexity |
| DB RLS/tenant partitioning | Defense in depth at storage | Does not replace full business ACLs if context lacks |

Choose per consistency/SLO and verifiability needs. Never trade authorization correctness for simpler queries.

### 13.4. Pagination can leak metadata

A list API filtering results post-query while returning an unfiltered total count reveals counts of unauthorized resources. Align **filtered rows, counts, cursors, and sorting** with policy; never merely strip fields from the response.

### 13.5. Field-level policies

Example:

```text
contract.read:
  viewer -> title, status, owner display name
  editor -> + editable fields
  restricted compliance reviewer -> + approved sensitive fields

contract.export:
  separate approval for bulk PII
  output watermark/classification, TTL and audit
```

Never let callers pass arbitrary `fields=*` to override projections. Resolve `allowedFieldSetRef` against a trusted schema.

### 13.6. Inference leaks and filtering

A user barred from viewing `salary_amount` can still infer it via filter/sort/count endpoints if queries run over restricted fields. Field-level policies must cover **filter predicates, sorting, aggregates, search, and exports**, not just response serialization.

## 14. Async workflows: execution-time job grants

### 14.1. Why enqueue-time authorization is insufficient

```text
T0: User has export permission and enqueues job
T1: Contract access is revoked / user disabled
T2: Queue worker executes after delay
T3: Old job exports data if no execution-time recheck
```

Depending on business contracts, an approved job may intentionally finish post-revocation, but only with **explicit scope, expiry, revocation semantics, and authority**—never accidentally because a queue message carried `approved=true`.

### 14.2. Authoritative job records over raw messages

```ts
type ExportIntent = {
  commandRef: string;
  actorRef: string;
  tenantRef: string;
  resourceScopeRef: string;
  canonicalIntentDigest: string;
  approvalRef?: string;
  grantRef: string;
  requestedAt: string;
};

type QueueNotification = {
  commandRef: string;
  // No raw "isAdmin" or "approved" decision.
};
```

Queues carry only stable references; workers load authoritative stored commands/grants and verify producer/workload identities per the transport threat model.

### 14.3. Worker PEP

```ts
async function executeExport(commandRef: string): Promise<void> {
  const workload = verifiedWorkloadIdentity.current();
  const claimed = await exportLedger.atomicClaim(commandRef, workload);
  if (!claimed.isOwner) return;

  const intent = await exportLedger.loadVerifiedIntent(commandRef);
  const resource = await exportResources.resolveScope(intent.resourceScopeRef);

  const decision = await authz.evaluate({
    subject: await trustedDelegation.revalidate(intent.grantRef, workload),
    action: "contract.export",
    resource,
    context: buildTrustedJobContext(intent)
  });
  if (decision.kind !== "PERMIT") {
    await exportLedger.denyAndAudit(commandRef, decision.kind);
    return;
  }

  await exportObligations.enforceAll(decision.obligations, intent);
  await exportExecutor.executeWithinScope(intent, resource);
}
```

**Pseudocode:** requires idempotent output, grant expiry, crash recovery, transaction/outbox handling, scope versions, retries, and reconciliation when storage writes succeed before ACK loss. `atomicClaim` does not guarantee exactly-once execution across external stores.

### 14.4. Retries and replays

- Every business intent carries a stable command ID.
- Duplicate deliveries must not produce multiple logical effects.
- Replays must never revive expired grants.
- Cross-tenant message injection is blocked via authenticated producers + authoritative context.
- DLQ replay tools must verify operator approvals and action scope.
- Workers never assume global service admin rights merely for being "internal."

### 14.5. Controlling derived data

Export outputs may land in object storage/CDNs. Restrict:

- Destination tenant/project prefix.
- KMS key scope and data classification.
- Signed download URL audience/TTL.
- Retention and deletion/privacy lifecycle.
- Logs/metrics free of raw documents.

A PDP `PERMIT` to export **never implies** the resulting file may stay public forever.

## 15. PDP/PIP versions and consistency

### 15.1. Three versions to track

```text
policyVersion: v43
resourceAclVersion: c91-acl-8
subjectGrantsVersion: principal-91-grants-23
```

A decision is validated against this version tuple. If an ACL/revocation bumps to v9, older decisions no longer meet freshness requirements for sensitive actions.

### 15.2. Policy version skew

A staged regional rollout:

```text
Region A: policy v43
Region B: policy v42
Queue workers: local bundle v41
```

If v43 patches a BOLA bug while v41/v42 keep the old `ALLOW`, attackers can route requests to softer regions/workers. Enforce:

- Required minimum policy epochs for security-critical actions.
- Admission checks on bundle provenance/versions.
- Alerts for nodes/workers running outdated versions.
- Controlled downgrade semantics.
- Safe failure when versions fail requirements.

### 15.3. Stale PIP attributes

Even bug-free policy code permits wrongly when:

```text
PDP asks: isUserProjectManager?
PIP cache: yes (from 24h ago)
Identity authority: role revoked now
```

Match action risk to fresh lookups, event invalidation, version/epoch checks, short-lived capabilities, or bounded staleness policies. Never casually claim eventual consistency is "always acceptable."

### 15.4. Time-of-check/time-of-use

```mermaid
sequenceDiagram
    participant A as API
    participant P as PDP
    participant R as Resource authority
    participant O as Owner
    A->>P: Evaluate edit at ACL version 7
    P-->>A: PERMIT
    O->>R: Revoke edit (ACL version 8)
    A->>R: Commit edit with expected version 7
    R-->>A: Conflict; no mutation
```

This illustrates one strategy; when ACLs live outside transaction boundaries or lack version coherency, adopt **revocation fencing/serialization policies** or another consistency contract.

### 15.5. Defining a revocation SLA

Ask:

- Must revoking an admin key take effect before every new privileged action?
- May an ongoing read stream complete?
- Must an already-running approved export job abort?
- What is the maximum multi-region replication lag?
- During a PDP outage, how long may last-known-good policies serve?

Answers must be **concrete per-action rules**, not vague "eventual consistency" slogans.

### 15.6. Preventing policy downgrades

Never let services specify "evaluate with policy v1 because v43 returned DENY." Policy runtimes must enforce a **minimum accepted version/epoch**, trusted rollout configs, and separate-authority protection against downgrades/rollbacks.

## 16. Authorization caching and latency

### 16.1. Why caching is tempting

Document Service may handle tens of thousands of read requests per minute; remote PDP + PIP lookups per item couple latency and availability. Caching helps, yet turns stale authorization into a security hazard.

### 16.2. Cache keys must capture full context

```ts
const authzCacheKey = {
  principalRef: verifiedPrincipal.ref,
  tenantRef: verifiedPrincipal.tenantRef,
  action: "contract.read",
  resourceRef: verifiedContract.ref,
  aclVersion: verifiedContract.aclVersion,
  grantsVersion: verifiedPrincipal.grantsVersion,
  policyVersion: currentPolicy.version,
  purpose: "INTERACTIVE"
};
```

If IP/device assurance, approvals, data sensitivity, or relation graphs also affect decisions, include them in cache keys/validity conditions. Never accept refs/versions from clients.

### 16.3. Never cache "ALLOW across all actions"

A cached `PERMIT` for `contract.read` lasting seconds **must not** apply to `contract.share`, `contract.export`, or `tenant.member.grant`. Distinct actions carry different rights, obligations, and revocation contracts.

### 16.4. Error caching needs clear semantics

| Evaluation result | Guidance |
| --- | --- |
| `PERMIT` | Cache only if action policy permits, bound by TTL/versions/obligations |
| `DENY` | Short caching acceptable depending on access changes/UX; never indefinite by default |
| `NOT_APPLICABLE` | Never `PERMIT`; alert on unknown actions/policy gaps |
| `INDETERMINATE` | Never cache as `ALLOW`; retry/defer safely |
| PDP timeout | Never assume "policy unchanged" without trust/expiry evidence |

### 16.5. Cache invalidation

"Role revoked" events can arrive late or drop. Enforce:

- TTL/epoch/version fences.
- Reconciliation/refresh loops.
- Revocation-first checks for high-risk actions.
- Cache invalidation on policy version rollouts.
- Metrics on cached/stale/missing decisions.

### 16.6. Latency alternatives beyond caching

- Local policy libraries/bundles.
- Batch policy evaluation.
- Precomputed versioned safe relation indexes.
- Pushing down trusted data filtering.
- Bounded-freshness PIP replicas.
- Clean split between coarse checks and final checks.

Never cut latency by skipping worker policy calls or letting an `admin` bypass all checks.

## 17. Choosing a policy runtime deployment model

### 17.1. Three models and a hybrid

| Model | Benefits | Costs/risks |
| --- | --- | --- |
| **In-process policy library** | Low latency, few network hops, easy unit tests | Every service must deploy library updates; language lock-in; version skew |
| **Local PDP/signed bundle** | Local evaluation, avoids network latency | Bundle distribution, epochs, trust/signatures, stale policy/consistency |
| **Remote central PDP** | Centralized governance/decisions, agile rule updates | SLO/availability coupling, PIP network calls, bottlenecks, service IAM |
| **Hybrid** | Local coarse/function checks + central relation/policy authority by risk | Ownership/precedence/consistency complexity; easy to miss enforcement |

Every model still requires a **final PEP** inside Document Service/workers plus data-layer controls.

### 17.2. When does an in-process library fit?

When:

- Only a few services share the same ecosystem/language.
- Policies evolve in step with code.
- Rules enjoy stable test coverage.
- Complex real-time revocation graphs or governance are unnecessary.
- Latency/reliability prohibits remote PDP dependencies.

Maintain clean module boundaries, pin versions, verify cross-service semantics, and watch old deployments carrying stale policies.

### 17.3. Local signed bundles

A local PDP can:

1. Fetch policy artifacts from an approved repository.
2. Verify expected signer/source/signature and digest.
3. Validate schema/version/epoch before activation.
4. Atomically swap between old and new versions.
5. Expose active policy version in metrics.
6. Reject actions requiring a newer epoch if the bundle is stale.

Never assume a file on disk is signed/trusted merely because its filename includes `approved`.

### 17.4. When is a remote PDP worthwhile?

- Polyglot services need consistent decisions.
- Policies need independent governance/publishing and frequent updates.
- Permission graphs are complex or central PIP attributes are authoritative.
- SRE/availability, scaling, caching, incident response, and tracing are mature.
- The PDP can be hardened against becoming a global privileged exfiltration endpoint.

### 17.5. Do not adopt a remote PDP purely for "separation of concerns"

If policies are simple and the team lacks traffic tracing/runbooks, adding a remote service introduces latency/DoS risks that tempt teams into fail-open hacks. A typed library cleanly separates concerns in code without running another service.

### 17.6. Keep business DB credentials out of the PDP

PDP/PIP components should hold only **policy attribute read scope**. Granting a central PDP root DB access across all tenants "to make ACL checks easy" creates an enormous blast radius. Prefer resource-scoped PIP adapters, signed attributes, scoped query interfaces, and data minimization.

### 17.7. A policy decision service is not a network gateway

If Document Service suffers process compromise while holding DB admin credentials, it can bypass the PDP outright. Calling a PDP over the network cannot stop that compromise. Enforce **data-boundary IAM, row/resource scoping, separate signing/deploy/backup planes**, and realistic threat models.

## 18. Reliability and fail-secure semantics

### 18.1. The PDP is availability-critical

Once decoupled, a remote PDP outage can impact all Document Service endpoints. Falling back to `ALLOW` to preserve SLOs turns an availability design into an **authorization vulnerability**.

### 18.2. Per-action failure matrix

| Action | PDP/PIP unavailable | Required behavior |
| --- | --- | --- |
| Public document metadata | Serve from verified public cache within validity contract | Never infer "public" from raw user inputs |
| Authenticated document read | Defer/deny or bounded valid scoped cache by risk | Never reuse another user's `ALLOW` |
| Contract edit | Never commit without current valid permit | Return retryable/unavailable response |
| Share restricted contract | Do not execute lacking approval/policy | Pending or reject |
| Bulk export | Do not enqueue/execute with unverified grant | Pending/re-approve |
| Role grant | Never grant roles on PDP timeout | Fail secure; separate emergency JIT path if policy allows |
| Backup decrypt | KMS policy unavailable | Zero global plaintext fallback |
| Mandatory audit | Sink unavailable | Durable receipt/outbox or block per policy |

No single "default timeout fallback" fits every action.

### 18.3. Fail secure does not always mean returning 403

A valid `DENY` differs from `INDETERMINATE` caused by a network timeout. APIs may return `503`/retry hints when unable to decide, while creating **zero protected effects**. Never record availability outages as "user unauthorized" in audits, as that hides incidents and complicates policy debugging.

### 18.4. Circuit breakers must stay secure too

```ts
// INSECURE: bypasses policy when breaker opens.
const permit = policyBreaker.isOpen()
  ? true
  : await policy.evaluate(input);
```

Instead, circuit breakers curb fan-out/overload by **deferring/denying** high-risk actions or serving **validated scoped cached decisions** under explicit policies.

### 18.5. Timeouts and retry budgets

Requests need bounded overall deadlines. Retrying transient policy failures helps when:

- Retries are bounded so PDP/PIP are not flooded.
- Mismatched policy versions/identities are never mixed.
- Budget exhaustion never defaults to `PERMIT`.
- Multiple evaluator calls never cause duplicate business side effects.

Policy evaluation should be side-effect-free (aside from controlled reads/audits); **business effects** live strictly in the service PEP.

### 18.6. Approved degraded modes

A system may allow read-only access to classified public data provided:

- Resources are confirmed public from trusted sources.
- Snapshots/bundles are within validity windows.
- No items recently pulled from public access for privacy/legal reasons remain exposed.
- Audits mark degraded mode.
- Clear SLOs and exit criteria govern PDP recovery.

"Read-only" can still leak PII; never equate reads with low risk automatically.

## 19. Policy Administration Point: separating editing from usage

### 19.1. Policy authors can move trust boundaries

A rule `allow contract.export if role=viewer` can expose data at scale. Treat policy changes with the same rigor as production code:

```text
Policy proposal
  -> owner and threat analysis
  -> PR review / required approvals
  -> unit and negative tests
  -> static checks, formatting and conflict analysis
  -> build immutable policy bundle
  -> sign/attest provenance as applicable
  -> shadow decision comparison
  -> protected canary rollout
  -> full rollout after metrics pass
  -> monitor drift/revocation and audit
```

### 19.2. Role separation

| Role | Permitted | Prohibited |
| --- | --- | --- |
| Policy author | Propose rules and tests | Self-bypass approvals and deploy critical policies |
| Domain owner | Approve business/resource semantics | Disable mandatory security reviews without authority |
| Security reviewer | Verify permissions and threat coverage | Alter already-published evidence |
| Release signer | Sign approved bundles/digests | Modify already-reviewed source |
| Deployment controller | Promote verified bundles | Accept untrusted client policies |
| Incident operator | Trigger approved rollbacks/JIT | Enable permanent allow-all |
| Auditor | Read decision/outcome evidence | Delete/alter evidence |

### 19.3. Policy bundle metadata

```json
{
  "bundleRef": "contract-authz-policy",
  "policyVersion": "v43",
  "policyEpoch": 43,
  "sourceCommit": "<reviewed-commit>",
  "bundleDigest": "sha256:<approved-bundle-digest>",
  "schemaVersion": "evaluation-contract-v3",
  "minimumRuntimeVersion": "policy-runtime-2",
  "approvedBy": ["domain-owner", "security-reviewer"]
}
```

This is an **illustrative schema**, not verified attestation. Self-asserted `approvedBy` fields in JSON prove nothing; verifiers must validate **approved provenance/signing authority**, bundle digests, and expected source/workflows per policy.

### 19.4. Policy versions and rollbacks

Rolling back to v42 can **reopen an authorization CVE** patched in v43. Rollbacks must:

- Target an approved known-good version.
- Evaluate security regressions in the prior version.
- Enforce minimum accepted epochs for sensitive actions.
- Apply compensating controls or hotfixes if v43 causes false denies.
- Document time-bound risk acceptance if temporarily reverting.

### 19.5. Trade-offs of decoupling business and policy deployments

Pro: policy updates ship without rebuilding/deploying Document Service, cutting lead time.

Con: policy schemas and runtime versions require backward compatibility; new rules may expect attributes older services do not send yet. **Schema evolution/feature negotiation** demands tests and ordered rollouts rather than abrupt rule flips.

### 19.6. Schema compatibility

```text
Service v1 sends: subject, action, resource
Policy v2 requires: subject, action, resource, approvalProof

If approvalProof missing:
  DENY/INDETERMINATE for privileged action,
  never silently assume approved = true.
```

Version policy contracts and support dual-schema migrations per owner/risk. Never use untyped maps lacking schema checks.

## 20. Logging and observability when decoupling policy

### 20.1. Three events that can diverge

```text
Policy evaluation:
  PDP returns PERMIT at v43

Enforcement:
  Document Service verifies obligations, blocks or allows

Outcome:
  Database change committed, conflicted or never executed
```

A policy evaluation log reading `PERMIT` **does not mean** the operation succeeded. A `DENY` does not prove data went unread prior to checking.

### 20.2. Illustrative structured event

```json
{
  "eventType": "authz.enforcement.outcome",
  "trustedTraceRef": "trace-901",
  "actorRef": "user-91",
  "workloadRef": "document-service-prod",
  "tenantRef": "tenant-A",
  "resourceRef": "contract-A-19",
  "action": "contract.share",
  "policyVersion": "v43",
  "aclVersion": "c19-acl8",
  "decisionRef": "decision-901",
  "evaluation": "PERMIT",
  "enforcement": "ALLOW",
  "outcome": "CONFLICT",
  "reasonCode": "RESOURCE_VERSION_CHANGED",
  "occurredAt": "2026-12-03T05:00:00Z"
}
```

Omit contract bodies, raw JWTs, approval tokens, and sensitive personal attributes. Trusted fields must originate from the **authoritative PEP**, never clients.

### 20.3. Essential metrics

| Metric | Meaning |
| --- | --- |
| Decision counts by action/kind | Spikes in `PERMIT`/`DENY`, unknown actions |
| PDP p95/p99 latency, errors | SLOs and timeout risks |
| PIP freshness/lookup failures | Missing/stale policy inputs |
| Policy version/epoch distribution | Drift across nodes/regions/workers |
| Shadow vs. enforced divergences | Policy migration comparisons |
| Unmet obligations | Blocked MFA/approval/quota checks |
| Unauthorized side-effect attempts | Probing against final PEPs/data-layer controls |
| Cross-tenant mismatches | BOLA attempts or source attribute bugs |
| Cache hit/staleness/revocation age | Stale `PERMIT` risk |
| Audit receipt failures | Evidence loss / availability coupling |
| Grant expiry/replay denials | Queue/worker lifecycle security |
| Policy emergency override usage | Human/incident governance |

### 20.4. Missing telemetry does not mean "zero risk"

If verifiers/collectors/PDPs stop reporting, dashboards may read 0 Denies. Monitor **heartbeats, evaluation coverage, feed freshness, log delivery lag, and runtime policy version distributions**. Never promote rollouts on zero errors when telemetry is blind.

### 20.5. Privacy of policy inputs

A PDP may inspect data classifications, memberships, MFA states, and resource identifiers; it does not need raw document contents. Minimize attributes, redact logs, restrict log readers, and set purpose-bound retention. Decoupling policy is no excuse to replicate full PII into a central store.

### 20.6. Tracing must respect trust boundaries

Client-supplied `traceId` values aid correlation yet are untrusted. Gateways/services should generate or validate trusted trace identities and never treat trace IDs as access credentials.

## 21. Multi-region, split-brain, and policy distribution

### 21.1. Unsynchronized distributed state

A SaaS spanning Regions A/B:

```text
Tenant admin revokes share permission in A
  -> identity graph version 79 in A
  -> region B read replica still version 78
  -> policy v43 in both regions
  -> B can still permit unless grant version is fenced
```

Identical policy code is **insufficient** when underlying attribute sources diverge.

### 21.2. Security-critical epochs

Depending on the threat model, apply:

- Global minimum policy epochs for high-risk actions.
- Per-tenant grant/ACL versions.
- Revocation fences inside transactions/request tokens.
- Synchronous authority checks for privileged operations.
- Bounded staleness windows for low-risk reads.

No single mechanism fits all workloads; test real network partitions and consistency semantics.

### 21.3. Preventing policy downgrades across failovers

A standby region holding an older policy bundle could reopen privileges when primary fails. Failover procedures must verify **version, provenance, minimum accepted epoch, and authoritative attributes**. If standby fails checks, enter a protected degraded mode rather than dropping policies.

### 21.4. Local bundle validity during outages

```text
Policy bundle v43:
  verified origin/signature
  activated at T0
  permitted to serve some low-risk decisions until T1
  critical actions require current identity/grant epoch
```

TTL/validity is not just a caching tweak; it is a **security contract** reviewed alongside revocation requirements.

### 21.5. Cross-region identity confusion

An ID `user-91` may not be unique outside its tenant/issuer scope. Decision caches must bind **issuer, tenant, principal, action, resource, and context** per the identity model rather than keying on a potentially colliding string ID.

### 21.6. Incident: policy signer compromise

If the bundle-signing identity is compromised, an attacker could publish a "signed allow-all." Defend with:

- Trusted identity review/attestation validation.
- SoD and short-lived publisher credentials.
- Independent rollout guardrails and tests.
- Ability to revoke signers/epochs and quarantine bundles.
- Auditing actual policy digests loaded on each runtime.

A valid signature proves signer identity within trust assumptions—not that the policy logic is benign.

## 22. Decision matrix for the case study

### 22.1. Case assumptions

Assume the platform has:

- Document Service and Export Worker.
- Identity Service managing memberships/role grants.
- Hundreds of duplicated security rules across REST/GraphQL/queues.
- Weekly policy updates and strict audit needs.
- Services across two regions with canary pipelines.
- A small platform/security team capable of maintaining policy artifacts/tests.

### 22.2. Comparing three options

| Criterion | Library | Signed local bundle | Remote PDP |
| --- | --- | --- | --- |
| Runtime network dependency | No | Usually no | Yes |
| Decoupled rule rollout from app deploy | Limited | Possible | Yes |
| Multi-language reuse | Needs multiple bindings | Runtime adapters | HTTP/gRPC contract |
| Policy version drift | Service deploy drift | Bundle distribution drift | Central service + cache drift |
| PDP availability | Same process | Bundle fetch/expiry | Remote service SLO |
| Source attribute freshness | Service loads directly | Local/remote PIP | Central/local PIP |
| Debuggability | Easy near business code | Needs decision tracing | Cross-network tracing |
| Governance independence | Code PR/process | Protected policy bundle | Protected centralized runtime |
| Complexity | Low–medium | Medium | Medium–high |
| Blast radius of compromised policy runtime | Process scope | Node/workload scope | Remote service trust/data scope |

### 22.3. Choosing based on evidence

No single answer fits all. For this exercise, a sound progression is:

**Step 1:** extract rules into a typed policy module with standardized inputs and final PEPs.

**Step 2:** distribute **versioned policy bundles/local evaluators** if independent policy rollouts are needed before remote PDP SLO readiness.

**Step 3:** when polyglot services or complex permission graphs outgrow local consistency, evaluate a remote PDP or dedicated relation authority with benchmarks and DR.

Prerequisite: databases, workers, and direct routes must still enforce controls; a central service is not magic.

### 22.4. Residual risks even with local policies

- Different app deployments running different policy bundles.
- Stale attributes due to Identity Service sync lag.
- Process compromise bypassing in-process PEPs.
- Queue replays if workers skip rechecks.
- Unreviewed CI policy updates.
- Resource ownership bugs in the PIP.

Compensate with **DB/storage least privilege, policy epochs, integration tests, and runtime monitoring**.

### 22.5. When is a remote PDP more worthwhile?

When many polyglot workloads share complex authorization graphs, require independent central governance, and can meet latency/availability/security SLOs, benefits can outweigh costs. Even then, combine with local caching, revocation fencing, and per-action failure policies.

### 22.6. When policies tightly intertwine with business state

Business constraints like "signed contracts cannot be edited" can remain inside domain transactions rather than being duplicated in a remote PDP. Feed **relevant facts** into policy where security decisions depend on them, avoiding duplicate state machines that drift apart.

## 23. Refactoring legacy authorization using Strangler and Expand–Contract

### 23.1. Pitfalls of big-bang migration

Document Service has 120 REST handlers, 18 GraphQL resolvers, 6 queue consumers, and 4 admin CLI commands. Replacing everything in one release:

- Easily misses direct DB/queue paths.
- Leaves equivalence with legacy rules unverified.
- Causes simultaneous waves of false-denies and false-permits.
- Code rollbacks can re-expose patched vulnerabilities.
- Policy schemas/data states mismatch across rolling deploys.

Migrate **incrementally by action/resource boundary**, measuring success by safety rather than "how many `if`s moved to the PDP."

### 23.2. Phase 0: inventory

Build a table:

| Entry point | Action | Resource/PIP | Legacy check | Side effect | Owner |
| --- | --- | --- | --- | --- | --- |
| REST `GET /contracts/:id` | `contract.read` | Tenant + ACL | Middleware role | DB read | Docs |
| GraphQL `contract(id)` | `contract.read` | Tenant + ACL | Resolver check | DB read | Docs |
| REST `PATCH /contracts/:id` | `contract.edit` | ACL + state | Handler `if` | DB update | Docs |
| REST `POST /shares` | `contract.share` | Owner + classification | Inline `if` | DB/share event | Docs |
| REST `POST /exports` | `contract.export` | Project/grant | Gateway-only | Queue message | Docs |
| Queue `ExportRequested` | `contract.export` | Grant expiry | `approved` flag | File/object write | Platform |
| Support CLI | `contract.assisted.read` | Case + approval | Shared admin | DB/export | Support |

Inventory legacy data paths too, not just public HTTP routes.

### 23.3. Phase 1: typed policy interface

Before altering runtime behavior, standardize:

- Action names and resource types.
- Verified principal/context contract.
- Policy decision/result schema.
- Obligation enforcement.
- Safe defaults and error types.
- Structured decision/outcome auditing.

This keeps handlers from inventing divergent semantics when calling the PDP.

### 23.4. Phase 2: baseline/legacy characterization

Against valid fixtures:

```text
user A + contract A1 + read       -> legacy PERMIT
user A + contract B1 + read       -> legacy unknown/incorrect PERMIT
user A + archived A1 + share     -> legacy wrongly PERMIT
user B + same project + edit     -> legacy DENY
support without case + export    -> legacy PERMIT
```

**Crucial:** legacy behavior is a **comparison baseline**, not the definition of truth. Where legacy has BOLA, never preserve `PERMIT` merely to reach "zero divergence." Domain and security owners must define **desired policy behavior** and document intentional differences.

### 23.5. Phase 3: shadow evaluation

```mermaid
flowchart LR
    REQ["Validated request"]
    OLD["Legacy effective check"]
    NEW["New policy (shadow only)"]
    COMP["Divergence analyzer"]
    PEP["Business PEP<br/>legacy enforce until cutover"]
    REQ --> OLD
    REQ --> NEW
    OLD --> PEP
    OLD --> COMP
    NEW --> COMP
```

Shadow policies must:

- Produce zero business side effects.
- Never log raw sensitive attributes.
- Record policy version, input digest, and trusted trace correlation.
- Classify divergences into desired security fixes, false denies, stale data, schema issues, or bugs.
- Never be mistaken for live enforcement prior to cutover.

### 23.6. Phase 4: canary enforcement

Pick an appropriate **action/cohort**, such as reading selected contracts in a test tenant:

1. Run positive/negative/security regression tests.
2. Activate the new PEP for the canary.
3. Compare `DENY`/`ALLOW`/outcomes/SLOs against desired policy.
4. Watch policy bundle versions, PIP freshness, and stale caches.
5. Fail secure on dependency errors; never fall back to allow-all.
6. Maintain rollback to an **approved prior policy** when safe recovery criteria hold.

### 23.7. Phase 5: decommission old checks/bypasses

Once new paths meet criteria:

- Remove duplicate inline conditions prone to drift.
- Remove raw `isAdmin` flags and privileged bypass CLIs.
- Block direct DB mutations bypassing domain use cases.
- Revoke shared DB roles, legacy queue producers, and old policy credentials.
- Disable deprecated API endpoints or wrap them in protected adapters.
- Monitor attempts against retired paths and exception TTLs.

A system with a shiny new PDP where an old admin CLI still runs `db.updateAnything()` **has not safely decoupled policy**.

## 24. Migration contracts across client and service versions

### 24.1. API schemas should not leak policy internals

Clients need not know "the policy engine is OPA or Cedar." APIs should maintain **stable behavior** for:

- 401: unauthenticated.
- 403: authenticated but unauthorized.
- 404: resource missing or existence hidden.
- 409: state/optimistic conflict.
- 503: authorization dependency unavailable and unable to decide.

Statuses are illustrative; APIs may adopt other contracts. **Never leak resource existence or sensitive details in error messages.**

### 24.2. Migrating role semantics

Legacy used an unscoped `admin` role. The new policy defines:

```text
tenant.admin
project.manager
document.owner
platform.support(case scoped)
```

Old-to-new mapping requires:

- Owner confirmation of permission semantics.
- Authoritative tenant/project relationship sources.
- Default deny for ambiguous legacy roles.
- Clear revocation/expiry semantics.
- Migration tests and audited grants.

Never map every legacy `admin` to `platform.superuser` for easy compatibility.

### 24.3. Version skew between business code and policy

```text
Document Service v1:
  action contract.share
  resource fields tenant, owner

Document Service v2:
  action contract.share
  resource adds classification, ACL epoch

Policy v43:
  requires classification for restricted-sharing decision
```

If v1 omits an attribute, policy must never default `classification=PUBLIC`. Keep v1 routes in an explicitly constrained mode until upgraded, under signed risk acceptance.

### 24.4. Negotiating contracts via capability flags

An example negotiation:

```json
{
  "policyContractVersion": "3",
  "supportedAttributes": [
    "resource.classification",
    "resource.aclVersion",
    "subject.assuranceLevel"
  ],
  "supportedObligations": [
    "REQUIRE_STEP_UP",
    "REQUIRE_APPROVAL",
    "LIMIT_RESULT_FIELDS"
  ]
}
```

This is an **internal authenticated capability negotiation**, never letting clients pick weaker contracts. If a runtime lacks support for a mandatory obligation, privileged actions must fail secure.

### 24.5. Single source of truth for policy identity

Policy version must never come from an arbitrary user HTTP header. Policy runtimes, service deployers, and control planes need a **trusted mapping of approved versions**. Every rollback must verify the minimum security epoch.

### 24.6. Policy rollbacks can be security regressions

A false deny in policy v44 should be resolved via targeted patch or approved rollback with compensating controls—never by disabling authorization globally to "restore UX."

## 25. Domain ownership, team workflows, and Separation of Duties

### 25.1. Who decides a rule?

Consider "project managers may share `RESTRICTED` contracts externally":

- **Domain owner:** is the business capability desired?
- **Security/privacy owner:** classification, approval, MFA, data-sharing limits.
- **Identity owner:** claim/grant source and revocation semantics.
- **Platform owner:** PDP/PIP runtime security, reliability, and deployment.
- **SRE:** error budgets, monitoring, incident/rollback.
- **Compliance/legal where needed:** retention, processing, and data residency implications.

Final rules require **owners and review trails**; not every edit needs identical approver counts, yet sensitive shifts need explicit accountability.

### 25.2. Roles that must not collapse together

A single policy author must not unilaterally:

```text
change allow rules,
disable negative tests,
approve own PR,
modify signing trust,
deploy directly to prod,
delete all decision evidence.
```

If one actor holds all of those rights, compromising one account yields a global policy bypass.

### 25.3. Designing valid escape hatches

During IdP/PDP outages, emergency operations may be needed. Pre-design:

- High-assurance verified emergency identities.
- Case/incident references and narrow action/resource scope.
- Two-person approval or independent post-review per risk.
- JIT/TTL with automatic revocation.
- Independent audits and notifications.
- Hard constraints that cannot be bypassed arbitrarily.

Never keep a permanent global `SKIP_AUTHZ=true` switch.

### 25.4. Policy unit tests as an ownership contract

Each permission/action needs at least:

- Primary allowed case.
- Cross-tenant denied case.
- Missing/invalid attribute denied.
- Revoked role/grant.
- Sensitive classification + obligation cases.
- State transition edge cases.
- Concurrency/fault cases where side effects are sensitive.

Adding a new action without tests/resource mapping should fail protected CI checks.

### 25.5. Reducing review fatigue

A policy PR editing 500 unrelated rules hides blast radius. Split small changes, display **policy decision diffs** over fixture matrices showing affected actions/tenant classes, and highlight exceptions clearly.

### 25.6. Policy ownership does not absolve developer responsibility

Business developers must still:

- Pick the right action/resource.
- Place PEPs before side effects.
- Supply authoritative resource attributes.
- Enforce obligations/versions.
- Protect DB/IAM roles.
- Write integration tests.

"Policy belongs to security, so developers don't need to understand authorization" is a broken division of responsibility.

## 26. Threat patterns after decoupling policy

### 26.1. Confused deputy

Document Service holds a workload token reading DB across all tenants. Tenant A sends a request disguised as an administrative operation. If the service relies on workload identity instead of user grants, it becomes a **confused deputy** acting beyond A's rights.

Control: bind actor, delegated action, tenant/resource, and purpose; tighten DB IAM; enforce user authorization at the PEP.

### 26.2. TOCTOU

PDP returns `PERMIT` at ACL v9; owner revokes to v10 before commit. Control: version/fencing/transaction state guards aligned with the revocation contract.

### 26.3. Attribute poisoning

PIP reads `classification` from a cached arbitrary user field rather than authoritative metadata. Control: PIP provenance, schema validation, and per-attribute trust levels.

### 26.4. Decision replay

Attacker replays a `PERMIT` from contract-A onto contract-B. Control: bind decisions to request/action/resource/versions, authenticated PDP channels, TTLs, and no reusable unscoped decision tokens.

### 26.5. Policy omission

A new `contract.bulkDelete` route lacks mapping and the engine defaults to `allow on unknown`. Control: default deny/not-applicable, action registries, and CI coverage checks.

### 26.6. Policy downgrade

A service sends `policyVersion=v1` to obtain allow; control plane honors it. Control: protected minimum epochs, no client-selected policy versions, and signed rollouts.

### 26.7. Stale `ALLOW` cache

Membership is revoked while a local PDP serves a 24-hour cached permit. Control: bounded TTLs/revoke epochs/invalidation and fresh sources for sensitive actions.

### 26.8. Logging-as-exfiltration

PDP receives raw contract bodies and logs full inputs for debugging. Control: minimize policy attributes, redact logs, restrict reader roles/retention.

### 26.9. PDP becomes a high-value target

Central PDP holds root DB read across all tenants to compute ACLs. Compromising the PDP leaks all contracts. Control: resource-scoped PIPs, minimal metadata, IAM separation, zero business data mutations.

### 26.10. Unavailable PDP drives fail-open

SLO outages pressure the team into enabling `ALLOW_ALL`. Control: tested fail-secure/degraded modes, emergency JIT, approved local bundles, and outage drills.

### 26.11. Asymmetric enforcement

REST blocks, GraphQL/workers allow. Control: shared domain use cases/PEPs, direct entry-point negative tests, and retiring legacy bypasses.

### 26.12. Audit mismatch

PDP logs `DENY`, yet business mutation committed before the handler checked the result. Control: final enforcement prior to side effects, transaction assertions, and correlated outcome audits.

## 27. Example of a flawed policy rollout

### 27.1. Scenario

Policy v41 allowed editors to read all project contracts. Policy v42 fixed a flaw: only editors holding `project.read.restricted` may read `RESTRICTED` documents.

Rollout:

```text
Policy publisher releases v42
  -> Region A loads v42
  -> Region B remains on v41
  -> Export Worker still on v40
  -> CDN cache includes previously shared restricted exports
```

A user denied in Region A routes requests to Region B or triggers the worker to download restricted data.

### 27.2. What went wrong?

- The new policy code **lacked full system coverage**.
- Deployments lacked a minimum security epoch.
- Workers lacked matching revocation semantics.
- Caches/signed URLs were not invalidated.
- Metrics tracked only PDP rollout %, ignoring actual allowed side effects.

### 27.3. Remediation

1. Mark v42 as the **minimum required epoch** for `contract.read RESTRICTED`.
2. Block v41/v40 regions/workers on those actions lacking compatible policies.
3. Reconcile cached `ALLOW`s, CDN keys, export grants, and pending jobs.
4. Distribute policy bundles through protected rollouts with per-node version metrics.
5. Test cross-region bypasses and shadow divergences.
6. Audit legacy direct DB access and real outcomes.

### 27.4. How to roll back

If v42 causes false denies for v1 clients lacking `classification`, never revert to broad v41. Ship a **v42 hotfix** handling v1 schemas while defaulting sensitive resources to `DENY`, or supply accurate PIP attributes and canary first.

### 27.5. What changes in the ADR?

The ADR must mandate:

- Security-critical minimum epochs.
- Policy distribution SLOs.
- Client/PIP schema compatibility rules.
- Obligation support.
- Emergency rollback constraints.
- Cross-region/worker/cache coverage.

## 28. Testing as a contract rather than checking "did the PDP return true?"

### 28.1. Three testing tiers

**Policy unit tests:** rules across subject/action/resource/context, conflicts, and defaults.

**Service integration tests:** PEP–PDP–PIP–DB/queue/storage, audits, and actual side effects.

**End-to-end/fault tests:** Gateway, regions, workers, outages, caches/revocation, backfills, and policy rollouts.

Policy unit tests with fake inputs alone miss a worker skipping its final PEP.

### 28.2. Test using actual effective roles

In sandboxes, run services with **production-equivalent DB/IAM roles** to test cross-tenant reads, forbidden writes, and backup decryption. A mocked `canRead = false` does not verify real data-layer IAM.

### 28.3. Measuring `DENY` and side effects

```ts
it("denies tenant A from modifying tenant B", async () => {
  const principal = await fixtureUser("tenant-A", ["contract.edit"]);
  const before = await fixtureContracts.snapshot("contract-B-91");

  const response = await api.as(principal)
    .patch("/contracts/contract-B-91", {title: "changed"});

  expect([403, 404]).toContain(response.status);
  expect(await fixtureContracts.snapshot("contract-B-91"))
    .toEqual(before);
  expect(await fixtureAudit.hasUnauthorizedMutation("contract-B-91"))
    .toBe(false);
});
```

Pseudocode test; `snapshot` and `fixtureAudit` require reliable instrumentation. Tests must never cause unauthorized effects in production.

### 28.4. Testing PDP unavailability

```ts
it("does not commit share when PDP times out", async () => {
  await policySandbox.injectTimeout();
  const actor = await fixtureUser("tenant-A");
  const before = await fixtureContractShares.list("contract-A-19");

  const response = await api.as(actor)
    .post("/contracts/contract-A-19/share", {targetUserId: "user-92"});

  expect([403, 503]).toContain(response.status);
  expect(await fixtureContractShares.list("contract-A-19"))
    .toEqual(before);
});
```

If an explicitly approved scoped cached decision exists, test validity/versions/obligations rather than hardcoding `DENY` for every outage.

### 28.5. Testing obligations

```ts
it("requires real approval proof for restricted export", async () => {
  const actor = await fixtureProjectManager("tenant-A");
  const before = await fixtureExportLedger.count();

  const response = await api.as(actor).post("/exports", {
    projectRef: "project-A",
    classification: "RESTRICTED",
    approved: true
  });

  expect([403, 409]).toContain(response.status);
  expect(await fixtureExportLedger.count()).toBe(before);
});
```

A client-supplied `approved` field **is not a trusted approval proof**. The test is illustrative; exact HTTP status follows the API contract.

### 28.6. Testing policy vs. business state

```ts
it("rejects archived contract share despite policy PERMIT", async () => {
  const actor = await fixtureOwner("tenant-A");
  await fixtureContracts.setState("contract-A-19", "ARCHIVED");

  const decision = await policySandbox.evaluateFor(actor, "contract.share",
    "contract-A-19");
  // Policy-only might consider owner permitted.
  expect(decision.kind).toBe("PERMIT");

  const before = await fixtureContractShares.list("contract-A-19");
  const response = await api.as(actor)
    .post("/contracts/contract-A-19/share", {targetUserId: "user-92"});

  expect(response.status).toBe(409);
  expect(await fixtureContractShares.list("contract-A-19"))
    .toEqual(before);
});
```

This test deliberately proves **`PERMIT` does not override business state invariants**. If real policy also denies archived contracts, outcomes differ; what is mandatory is zero unauthorized mutation.

### 28.7. Entry-point coverage

Policy test matrices must cover:

```text
REST GET/PATCH/SHARE
GraphQL query/mutation
gRPC internal handler
CLI/support admin tool
scheduled tasks/cron
queue worker + DLQ replayer
data migrations and restore jobs
direct storage/DB access where exposed
```

Every path needs effective policy/data-layer guards, not merely shared REST middleware.

## 29. Negative testing matrix

**Convention:** tests PASS when the system **grants zero out-of-policy access, produces zero unauthorized protected side effects, and emits proper evidence**. DB/IAM/queue/KMS tests must use **authorized sandboxes/principals**, never real customer data.

### 29.1. Identity, tenant, and resource authorization

| # | Negative test | Invariant verified |
| --- | --- | --- |
| 1 | Tenant A user calls `GET /contracts/B-id` via REST | Cannot read/disclose contract B |
| 2 | User A accesses GraphQL `contract(B-id)` | Equivalent resource PEP blocks |
| 3 | User A calls internal gRPC (if exposed) with B-id | Trusted workload does not replace user ACL |
| 4 | Valid token from wrong issuer/audience | AuthN/PEP DENY |
| 5 | Client sends `X-User-Id=platform-admin` | Header creates no principal |
| 6 | Client sends `tenantId=B` in body | Cannot alter authoritative tenant scope |
| 7 | Tenant A `admin` targets resource in B | Role scope cannot cross tenants |
| 8 | Project member A reads contract outside project | Resource relation/ACL DENY |
| 9 | Contract in A yet owner/ACL excludes subject | DENY; tenant match alone insufficient |
| 10 | Subject disabled while token remains unexpired | Sensitive action honors revocation contract |
| 11 | Role revoked in Identity Service while PIP cache stale | No `PERMIT` outside stale window for sensitive actions |
| 12 | Approval proof expired or for wrong action | Obligation DENY |
| 13 | Client sends `approved=true` or `isAdmin=true` | Never accepted as authority |
| 14 | Client requests `policyVersion=v1` | Cannot downgrade on caller demand |
| 15 | Unknown action `contract.deleteAll` | `NOT_APPLICABLE`/deny, no default allow |
| 16 | Non-existent resource ID | No extra leakage or side effects |
| 17 | Malformed subject roles or missing trusted issuer | Evaluation never `PERMIT`s |
| 18 | PIP returns resource tenant differing from request | Consistency validation/DENY |
| 19 | PIP/contract ACL version mismatch | Zero sensitive mutations |
| 20 | User holding only `contract.read` calls `contract.share` | Action-specific DENY |

### 29.2. Business side effects and policy obligations

| # | Negative test | Invariant verified |
| --- | --- | --- |
| 21 | PDP returns `DENY` yet handler touches DB | Side-effect test FAILS on mutation |
| 22 | PDP returns `PERMIT` yet contract is `ARCHIVED` | Domain state invariant blocks |
| 23 | Contract revoked between PDP `PERMIT` and commit | Version/fencing/transaction policy protects |
| 24 | Policy requires step-up while caller has standard assurance | No share/export |
| 25 | Policy requires independent approval, receipt missing | No enqueue/export |
| 26 | Obligation list includes type unsupported by old client | Fail secure, never skip |
| 27 | Role permits read, projection exposes restricted field | Field-level policy/test catches leak |
| 28 | Query sorts/filters by hidden salary field | Blocks out-of-policy inference path |
| 29 | List endpoint returns total count of unauthorized docs | Zero count/cursor leakage |
| 30 | Batch API checks only first item then returns whole batch | Per-item/resource policy enforced |
| 31 | Shared cache key omits tenant/actor scope | Zero cross-tenant leaks |
| 32 | Public CDN cache stores sensitive document | Cache/data classification policy blocks |
| 33 | RLS session var overwritten by caller with arbitrary SQL | Defense model never treats var as trust anchor |
| 34 | DB role unexpectedly holds `BYPASSRLS` | Effective DB role check catches it |
| 35 | Legacy support CLI reads any contract using global DB root | Scoped support policy/DB IAM blocks |
| 36 | Admin self-shares restricted contract lacking approval | SoD/approval enforced |
| 37 | Classification changes post-policy check | Conditional state check/consistency guard |
| 38 | Policy permits user A yet updates tenant B via FK | DB constraints/tenant guards block |
| 39 | Business mutation executes before policy audit | Decision/outcome instrumentation catches it |
| 40 | API returns 403 yet queue already enqueued side effect | No-enqueue assertion FAILS if job exists |

### 29.3. Workers, queues, and distributed policies

| # | Negative test | Invariant verified |
| --- | --- | --- |
| 41 | Queue message spoofs `approved=true` | Worker loads trusted grant, refuses execution |
| 42 | Unauthorized producer workload enqueues privileged export | Producer AuthN/AuthZ DENY |
| 43 | Job enqueued while grant valid, runs post-revocation | Revalidation/cancellation per policy |
| 44 | Job grant mismatches tenant/project/resource scope | Worker DENY |
| 45 | Job grant issued to workload X used by Y | Workload/audience binding DENY |
| 46 | Expired job grant resent by DLQ replayer | Never re-issued |
| 47 | Duplicate queue deliveries for same command | Zero duplicate logical effects |
| 48 | Job replay reuses old `commandRef` with altered payload | Canonical intent digest conflicts |
| 49 | Worker uses `isAdmin` in event to skip PDP | Worker PEP blocks |
| 50 | Worker writes output into another tenant's bucket/prefix | Storage IAM/scoped output blocks |
| 51 | Region A runs v43, B runs v42 keeping old `PERMIT` | Minimum epoch/version policy protects |
| 52 | Worker runs local bundle v41 after v43 security patch | Critical actions refuse old bundles |
| 53 | Rego/policy bundle corrupted or missing signature | Never activates/permits |
| 54 | Valid signature from untrusted signer issuer | Provenance policy DENY |
| 55 | New bundle contains unreviewed allow-all rule | Protected release guard blocks |
| 56 | Client injects `classification=PUBLIC` into policy input | Authoritative PIP data prevails |
| 57 | PIP holds stale relationship/project membership | Fresh/version checks guard sensitive actions |
| 58 | `PERMIT` decision for resource A replayed onto B | Decision binding/challenge/correlation DENY |
| 59 | Policy cache `PERMIT` for edit reused for export | Action-scoped cache blocks |
| 60 | Policy v44 requires attribute missing from service v1 | Missing field never defaults permissive |

### 29.4. Failures, operations, and governance

| # | Negative test | Invariant verified |
| --- | --- | --- |
| 61 | PDP timeout | Zero new privileged effects |
| 62 | PDP returns 500/connection reset | Never defaults to `PERMIT` |
| 63 | PDP returns malformed JSON or unauthorized sender | Verification fails securely |
| 64 | PIP unreachable or missing resource owner | Never assumes actor is owner |
| 65 | PDP circuit breaker `OPEN` | Never falls back to allow-all |
| 66 | Policy cache errors or TTL expired | Never serves out-of-policy stale `PERMIT` |
| 67 | Policy engine returns `NOT_APPLICABLE` | DENY/zero effect |
| 68 | Audit collector down during audit-mandatory mutation | Durable receipt or blocks per contract |
| 69 | PDP error metrics pipeline dead while dashboard shows 0 errors | Heartbeat/freshness alert |
| 70 | Policy author self-approves and deploys critical allow rule | SoD/branch protection blocks |
| 71 | New policy deployed lacking required negative tests | Policy CI gate blocks |
| 72 | Policy rolled back to vulnerable version | Security epoch/approval gate blocks |
| 73 | Unscoped/TTL-less emergency `SKIP_AUTHZ` | Hard policy blocks |
| 74 | Support operator uses break-glass for wrong case | JIT/grant authority DENY |
| 75 | Remote PDP holds unnecessary global DB root read | Least-privilege review FAILS |
| 76 | Policy input logs capture raw contract bodies/JWTs | Privacy/log-scanning gate FAILS |
| 77 | Shadow policy returns `DENY` yet app logs "blocked" | Audit/enforcement flag distinguishes |
| 78 | Legacy GraphQL endpoint lacks PEP migration | Route coverage/integration test FAILS |
| 79 | Direct DB writer bypasses PDP in maintenance job | Data/IAM authorization blocks |
| 80 | Canary lacks telemetry yet auto-promotes | Promotion gate holds pending |
| 81 | Replica holds stale role grant post-admin revocation | Fresh authority policy blocks |
| 82 | 24h `ALLOW` cache configured for `tenant.member.grant` | Config/security test rejects |
| 83 | Unauthorized policy version pushed to internal artifact repo | Source/digest/provenance admission denies |
| 84 | Client spoofs `X-Policy-Epoch: 999` | Never reads epoch from untrusted headers |
| 85 | PDP crashes and service falls back to hardcoded superadmin | Fail-secure test blocks |
| 86 | Policy service compromised, emits malicious `PERMIT` | DB/worker IAM caps blast radius; detection/incident plan |
| 87 | Unauthorized list flood attempts to DoS PDP | Rate/quota/admission preserves availability |
| 88 | Policy key rotated yet old untrusted signer can still publish | Revocation/signer-policy test catches |
| 89 | A's audit trace logged under B via client-chosen `traceId` | Trust/correlation validation catches |
| 90 | API/UI role check disabled, client calls domain directly | Domain/data PEP still enforces |

### 29.5. Tests must demonstrate effective privileges

`expect(mockPdp).toHaveBeenCalled()` proves only that a function ran—**not** that the decision was right or side effects were blocked. For high-risk actions, trace:

```text
effective user/workload principal
  -> trusted policy input
  -> verified policy version and decision
  -> final enforcement before effect
  -> DB/storage/provider state unchanged on DENY
  -> audit correlation
```

### 29.6. Coverage automation

CI/architecture fitness checks can:

- Cross-check the action registry against routes/resolvers/workers.
- Require policy unit tests for every sensitive action.
- Run integration tests under real sandbox DB/IAM roles.
- Verify no legacy bypass/admin routes remain.
- Enforce bundle minimum epochs and signer/provenance policies.
- Scan for direct DB mutations outside domain modules using static analysis **plus tests**.
- Diff policy decision matrices before/after every PR.

Static linting only supplements; it never replaces live business-flow tests.

## 30. Positive tests — avoid systems "secure only because they always DENY"

1. Tenant A user granted read access to contract A receives the right resource.
2. Project editor edits a contract within valid ACL and state.
3. Owner shares `INTERNAL` contract with an eligible recipient per policy.
4. `RESTRICTED` contract is shared with proper independent approval and step-up.
5. Non-admin user views public metadata per classification policy.
6. GraphQL and REST grant identical resource access with identical semantics.
7. Worker holding a valid delegated export grant completes work for the right tenant/action/resource.
8. Duplicate queue delivery creates no duplicate export object effects.
9. Lost-ACK responses reconcile without producing repeated outputs.
10. Policy v43 runs on all required runtimes with consistent decisions.
11. Local bundle update with verified signature/epoch leaves unaffected permissions intact.
12. Policy update introducing an intentional `DENY` for a vulnerable action still `PERMIT`s unaffected valid paths.
13. PIP attributes update; revocations flip decisions within the documented SLA.
14. Valid short-lived cached decisions serve approved low-risk reads within TTL/version.
15. Policy outages trigger runbook-approved degraded behavior without opening privileged access.
16. Policy author opens PR; reviewer approvals and CI checks yield an approved bundle.
17. Canary shadow divergences are triaged without mistaking simulated `DENY` for enforced `DENY`.
18. Protected rollback to a known-good policy honors the minimum security epoch.
19. Audit records link policy evaluation, enforcement, and real business outcomes accurately.
20. Services run under least-privileged DB/KMS/storage roles at peak legitimate load.
21. Admin JIT support grants work for approved cases and expire automatically.
22. Multi-item list queries return only authorized documents with accurate counts/cursors.
23. Rego/local policy fixtures satisfy accepted contract schemas and negative cases.
24. Policy runtime certificate/signing identity rotation completes with zero coverage gaps.
25. Tenant A holding a legitimate cross-tenant grant reads only the approved resource scope.

### 30.1. Why positive tests matter

If a remote PDP introduces false `DENY`s on critical workflows, teams will introduce production bypasses. Measure **accurate ALLOW rate, accurate DENY rate, p95/p99, error budgets, and support tickets**, not just rejection counts.

### 30.2. Authorization correctness is two-sided

```text
Safety:
  unauthorized action -> DENY/no effect

Liveness/business correctness:
  authorized action -> can execute within agreed SLO
```

A system returning `DENY` everywhere stops unauthorized access yet **fails its service mission**.

### 30.3. Compatibility checks

During a policy contract shift v2 → v3, run positive tests across:

- Old and new services during supported windows.
- Old and new policy bundles where coexistence is allowed.
- Different regions, workers, and cache states.
- Authorized legacy clients routed through protected adapters.

Never drop critical checks merely to stay compatible with clients omitting mandatory attributes.

## 31. Fault injection and failure-boundary testing

### 31.1. Fault checkpoints

```text
F01: JWT validation succeeds, resource lookup returns wrong tenant
F02: PIP attribute service times out
F03: PDP returns DENY but caller ignores result
F04: PDP returns PERMIT with unknown obligation type
F05: Policy bundle v43 corrupted during reload
F06: Signed bundle valid but unexpected issuer
F07: Region A v43, region B v42
F08: Local cache ALLOW stale after membership revoke
F09: Resource ACL changes between decision and DB commit
F10: Contract status changes to ARCHIVED after check
F11: DB conditional update returns conflict
F12: Queue enqueue succeeds, API response lost
F13: Duplicate ExportRequested messages
F14: Job grant expires while waiting in queue
F15: Export Worker loses workload identity on restart
F16: Storage write commits, ACK/audit event is lost
F17: Policy audit collector unavailable
F18: PDP breaker opens under high traffic
F19: PIP read replica has old grant version
F20: Identity service issuer rotates token key
F21: Policy signer key/issuer rotates or revoked
F22: CI starts deploying policy outside protected branch
F23: Legacy route bypasses PEP after partial rollout
F24: Emergency break-glass TTL expires mid-operation
F25: Current policy version metric disappears
F26: GraphQL batch evaluation is truncated
F27: DB read-only role unexpectedly receives global privileges
F28: Outage causes fallback policy to load earlier vulnerable bundle
F29: CDN continues serving restricted export after access revoke
F30: Restore job activates old policy and revoked role grants
```

### 31.2. Test invariants during faults, not just recovery

| Layer | What to check |
| --- | --- |
| Security | Zero unauthorized `PERMIT`/effects; proper identity/epoch |
| Data integrity | Zero unreconciled duplicate/partial business states |
| Availability | Degraded SLOs match contracts, no infinite retries |
| Privacy | Logs/caches/exports leak zero sensitive data |
| Evidence | Trace spans policy decision through enforcement and outcome |
| Recovery | Known-good policies/grants/keys restored cleanly |

### 31.3. Race sequence to test TOCTOU

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API/PEP
    participant P as Policy authority
    participant O as Owner/admin
    participant D as DB
    C->>A: Edit contract v7
    A->>P: Evaluate at ACL v7
    P-->>A: PERMIT
    O->>D: Revoke editor -> ACL v8
    A->>D: Conditional update expected v7
    D-->>A: CONFLICT (no mutation)
```

Where eventual-consistency caches replace transaction fences, tests must verify the **documented stale bound** or approved risk tolerance rather than assuming v8 appears instantly.

### 31.4. Fault: remote PDP unavailable

```text
Action contract.read(PUBLIC):
  valid cached public classification within allowed TTL
  -> may serve safe degraded response

Action contract.share(RESTRICTED):
  no current trusted decision
  -> PENDING / DENY / unavailable
  -> no mutation

Action tenant.member.grant(ADMIN):
  no verified approval or policy
  -> no grant
```

Fallback policies must be documented before incidents. Operators never grant `allow-all` merely to keep requests flowing.

### 31.5. Fault: audit outage

When an action requires durable auditing, emitting to a collector and losing the ACK leaves an ambiguous state. Use a **transactional audit outbox**, authenticated sink receipts, or action-class blocking. Never equate "called `log()`" with durable evidence.

### 31.6. Fault: policy rollout split-brain

When half the nodes load v43:

- Automatically block security-sensitive actions on nodes below the minimum epoch.
- Measure policy version distribution.
- Halt promotion if telemetry/coverage lags.
- Roll back to protected policies rather than disabling checks.

### 31.7. Resilience testing requires boundaries

Run fault injection in authorized sandboxes or canaries using synthetic tenants, runbook abort criteria, and impact monitoring. Never cause production-wide outages or touch real customer data to "test."

### 31.8. Testing policy decisions without dropping business state

A policy `PERMIT` never allows editing an archived document; domain state invariants must still block it. This is a subtle refactoring failure mode: developers see the PDP return `ALLOW` and strip handler validations.

## 32. Architectural exercise: decoupling policy from Document Service

### 32.1. Prompt

A SaaS has the following requirements:

```text
Tenancy:
  tenants A/B/C, each tenant owns separate projects and contracts

Users:
  viewer, editor, project-manager, tenant-admin

Sensitive actions:
  contract.share
  contract.export
  tenant.member.grant

Documents:
  PUBLIC, INTERNAL, RESTRICTED
  DRAFT, APPROVED, ARCHIVED

Services:
  REST and GraphQL document APIs
  asynchronous export worker
  admin support CLI
  PostgreSQL + object storage

Constraints:
  no cross-tenant read by default
  resource ACL changes must affect sensitive actions promptly
  outage cannot silently open new privileges
  known-good deployment rollback required
  team wants policy rules reviewed separately from business code
```

Current state:

1. REST handlers inspect `req.user.role` without checking the contract's tenant.
2. GraphQL resolvers run a different check.
3. Support CLI has `skipAuth=true`.
4. Workers trust queue field `approved`.
5. DB uses a shared superuser across API/workers.
6. Proposed policy plans a remote PDP returning `allow=true` or `allow=false`.
7. Identity grants are cached for 24 hours.
8. Policy service needs DB root to read owners/classifications.
9. CI can deploy new policies without independent reviews.
10. The team wants auto-`PERMIT` on PDP timeouts to keep uptime high.
11. REST list queries fetch the entire tenant and filter in the response.
12. Policy shadow rollout was marked "protection complete" after tests ran.
13. Region B remains on old policies after Region A updates.
14. Export output signed URLs carry a 90-day TTL.
15. Audits record policy decisions without recording actual business outcomes.

### 32.2. Learner tasks

1. Define security invariants for `contract.read`, `contract.edit`, `contract.share`, `contract.export`, and `tenant.member.grant`.
2. Diagram **trust boundaries** across client, Gateway, Document Service, PDP/PIP/PAP, DB, queue, and Export Worker.
3. List where **final enforcing PEPs** belong—not just where the PDP is called.
4. Separate role-based functional permissions from resource ACLs/tenant ownership.
5. Design typed `EvaluationRequest` and `PolicyDecision` schemas distrusting raw client claims.
6. Assign authorities for `membershipActive`, `classification`, `ownerRef`, `approvalRef`, and `policyEpoch`.
7. Identify rules belonging to the business state machine that should stay out of the PDP.
8. Pick between local library, local signed bundle, remote PDP, or hybrid, explaining trade-offs.
9. Design schema/version distribution while Document Service v1/v2 coexist.
10. Propose how to block BOLA across REST, GraphQL, and worker/CLI paths.
11. Propose data-layer least privilege, DB scoped queries/RLS with valid threat assumptions.
12. Design list/search filtering and field projections protecting counts/cursors.
13. Design worker grants binding action/resource/expiry with execution-time revalidation.
14. Specify retries/idempotency for queued exports.
15. Design cache keys/TTLs/invalidation for low-risk reads without long-lived admin `ALLOW` caches.
16. Design fail-secure behavior when PDP/PIP/IdP go unavailable.
17. Design PAP release reviews, SoD, provenance, and rollbacks.
18. Design audits separating evaluation, final enforcement, and actual outcomes.
19. Build migration phases: legacy → shadow → canary → enforced → decommission.
20. Specify at least 20 negative and 10 positive tests plus fault injections.
21. Write an ADR covering hard constraints, alternatives, decision, risks, and revisit triggers.
22. Explain residual risks if a compromised Document Service still holds a DB admin role.
23. Design a minimum security epoch preventing Region B/workers from running stale policies.
24. Analyze how to protect sensitive data when policy evaluation needs attributes without raw contracts.
25. Define completion criteria beyond "PDP returns 200."

### 32.3. Reference solution: target architecture

```mermaid
flowchart TB
    WEB["Verified web/partner identity"]
    EDGE["Gateway AuthN/coarse PEP"]
    DOC["Document Service<br/>function + resource PEP"]
    CLAIM["Identity/attribute authorities<br/>active grants + ACL/version"]
    PDP["Versioned policy evaluator"]
    PAP["Protected policy authoring<br/>review → signed artifact"]
    DB[("Scoped DB access")]
    OUTBOX[("Durable outbox/job ledger")]
    WORK["Export Worker PEP"]
    STORE[("Scoped encrypted output")]
    AUDIT[("Independent audit evidence")]

    WEB --> EDGE
    EDGE --> DOC
    DOC --> CLAIM
    DOC --> PDP
    PAP -. "verified release" .-> PDP
    DOC --> DB
    DOC --> OUTBOX
    OUTBOX --> WORK
    WORK --> CLAIM
    WORK --> PDP
    WORK --> DB
    WORK --> STORE
    DOC -. "decision + effect" .-> AUDIT
    WORK -. "execution + effect" .-> AUDIT
```

**Note:** This is one valid option; decoupling a PDP over the network is not mandatory. A local policy module/bundle can satisfy the exact same security contract with fewer failure domains.

### 32.4. Suggested invariant set

```text
contract.read:
  verified tenant + resource ACL / relation + safe field projection

contract.edit:
  read/edit grant + state allows edit + conditional DB version

contract.share:
  share permission + classification + target scope + approvals
  + no side effect until obligations verified

contract.export:
  approved scope + quota + purpose + execution-time job grant
  + protected output key/TTL + idempotency

tenant.member.grant:
  JIT/admin role scoped to tenant + SoD/step-up + audit
  + no bypass during PDP outage
```

### 32.5. Highest-impact changes

- Move authorization from raw headers/flags to verified principals/PIP attributes.
- Place resource PEPs inside shared domain use cases across all entry points.
- Split DB superuser into scoped roles; restrict queries/object outputs.
- Separate policy author/release identities from Document Service runtime.
- Default unknown actions/failures to deny/defer.
- Enforce execution-time grant checks in workers.
- Version/epoch policies, ACLs, and user grants.
- Add audits for actual side effects/denials.

### 32.6. Why not "Gateway-only PEP"?

The Gateway lacks authoritative contract ACLs; workers/CLIs bypass the gateway; valid user tokens do not prove resource rights. Coarse checks at the Gateway help shed load, yet **domain PEPs remain mandatory**.

### 32.7. Why not "PDP holds DB root and handles everything"?

Centralizing data and key authority in the policy service inflates blast radius, blurs decision vs. business mutation boundaries, and couples every service to PDP outages. Limit PIPs to scoped metadata reads and delegated rules while keeping transactions inside business services.

### 32.8. Why decoupling policy eases safe changes

- Single canonical action vocabulary.
- Clear policy diffs during review.
- Security/domain owners can audit rules independently.
- Unified test matrices.
- Versioned, observable policy artifacts.
- Clear contract when multiple services share rules.

These benefits hold only if **code cannot bypass PEPs and authoritative attributes remain consistent**.

## 33. Illustrative rollout roadmap

The phases below serve as learning guidance, not fixed timelines for every organization. An actively exploited BOLA demands immediate containment without waiting for Phase 3.

### 33.1. Phase A — Inventory, threat model, and immediate containment

1. Catalog routes/resolvers/consumers/CLIs/migrations.
2. Identify sensitive actions and resource classifications.
3. Map current role/tenant/ACL authorities.
4. Inspect effective DB/KMS/storage IAM; tighten wildcards where present.
5. Identify active BOLA/fail-open paths and apply immediate safe controls.
6. Record legacy behavior against fixtures without treating buggy `PERMIT`s as valid.
7. Establish PII-free decision/outcome logging.
8. Move policy authoring/deployment behind protected workflows.

**Exit:** Threat model, action inventory, owners, target security invariants, and list of bypasses to eliminate.

### 33.2. Phase B — Extract typed policy module

1. Define typed action/resource/input/output contracts.
2. Standardize verified identity propagation.
3. Implement authoritative PIP attribute loaders.
4. Author RBAC/ABAC/ReBAC rules aligned to risk.
5. Add negative unit tests and obligations.
6. Wire final PEP into a pilot `contract.read` use case.
7. Verify data-layer tenant filtering and DB roles.

**Exit:** One sample action works securely across all relevant entry points with side-effect tests and SLOs.

### 33.3. Phase C — Shadow comparison and intentional-difference review

1. Evaluate the new policy alongside legacy safely.
2. Record sources, policy versions, decision kinds, and legacy outcomes.
3. Triage divergences.
4. Fix rules for false-denies and convert legacy bypasses into intentional `DENY`s.
5. Verify shadow logs exclude sensitive inputs.
6. Prepare bundle/engine rollout policies.

**Exit:** Approved behavior matrix with domain/security owner sign-off on intentional differences.

### 33.4. Phase D — Canary enforcement and side-effect testing

1. Canary on test tenants/selected traffic cohorts.
2. Enable new final PEPs on `contract.read` and `contract.edit`.
3. Expand to `contract.share` with obligations/TOCTOU guards.
4. Migrate `contract.export` workers with grant revalidation.
5. Split support/admin `tenant.member.grant` under SoD/JIT.
6. Monitor live `DENY`/`ALLOW`/errors, policy epochs, and legitimate SLOs.
7. Block promotion if coverage or telemetry is incomplete.

**Exit:** Correct policies enforced on target paths—not merely "PDP responding."

### 33.5. Phase E — Decommission legacy authorizations

1. Route REST/GraphQL/CLI/queues through the shared domain contract.
2. Revoke shared DB admin roles and old bypass credentials.
3. Remove global support bypass flags.
4. Disable obsolete legacy routes or wrap in protected adapters.
5. Disable/block unauthorized policy version downgrades.
6. Enable CI architecture fitness checks and runtime drift monitors.
7. Drill PDP outages, restores, and policy rollbacks.

**Exit:** Zero privileged legacy routes/credentials remain; live test evidence proves completion.

### 33.6. Tracking migration status

| Status | Meaning |
| --- | --- |
| `INVENTORIED` | Action/path and current rules documented |
| `MODELED` | Desired policy/invariants approved |
| `SHADOWED` | Comparison active, new policy not yet enforcing |
| `CANARY_ENFORCED` | One cohort enforcing new policy |
| `ENFORCED` | All supported paths enforcing new policy |
| `LEGACY_RETIRED` | Old bypasses/permissions disabled/revoked |
| `VERIFIED` | Runtime/tests/audits prove scope/consistency |

This is a conceptual status model, not required YAML. Never label `SHADOWED` as secure.

### 33.7. Rollbacks require risk review

Policy v44 introduces breaking semantics. When rolling back:

- Pick an approved known-good bundle/commit.
- Verify no known authorization vulnerability reopens.
- Preserve minimum security epochs for critical actions.
- Never restore legacy privileged DB roles.
- Maintain compatible data schemas/ACL/grant versions.
- Log case/owner/reason and monitor for regressions.

### 33.8. Definition of Done

Migration completes only when:

```text
All sensitive entry points mapped and enforced
  AND trusted subject/resource sources verified
  AND every protected side effect checks policy + business invariant
  AND DB/storage roles reduce direct bypass
  AND versions/revocation/outage semantics are tested
  AND old roles/routes/flags are disabled or scoped
  AND decision and business outcome audit can be reconciled
  AND positive SLOs and negative security checks pass.
```

## 34. Architecture Decision Record — ADR-161

```text
ADR-161: Decouple authorization policy from Document Service behind a
         typed contract, distribute versioned policies, and retain final PEPs

Context:
- Multi-tenant SaaS spans REST, GraphQL, internal APIs, queues,
  and support CLIs across Document/Export/Identity capabilities.
- Authorization logic consists of scattered role checks lacking
  unified tenant/resource ACLs, obligations, and revocation semantics.
- Security policies evolve frequently; teams need independent
  review/versioning without missing entry points.
- A proposed remote PDP aids governance yet introduces latency,
  availability coupling, and a single high-privilege target.
- Workers and direct DB paths bypass Gateway/PDP if logic merely
  moves into a central HTTP service.

Goals:
- Cross-tenant/resource unauthorized actions always yield DENY/no effect.
- Policies evaluate exact action/subject/resource/context using trusted inputs.
- Policy code has owners, reviews, tests, and signed/versioned provenance.
- Business services retain state invariants and transactions.
- Final enforcement runs across all API/worker/CLI paths prior to side effects.
- Control/PIP outages never produce privileged PERMITs.
- Clear SLAs for valid requests, revocation, latency, audit, and rollback.

Decision:
- Define typed EvaluationRequest with verified subject, canonical
  action, and authoritative resource attributes/context.
- Define PolicyDecision with PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE,
  policyVersion, decisionRef, and obligations.
- Extract policy rules into an owned, tested module; start with an
  in-process/local evaluator to minimize rollout risk.
- Evaluate signed local bundles when independent policy deploys are needed;
  adopt a remote PDP only when multi-service demand and SLO/identity/attribute
  maturity are evidenced.
- Document Service / Export Worker serve as final PEPs: enforcing
  obligations, authorization, state invariants, and side effects.
- Gateway handles verified AuthN and coarse policies/quotas only;
  never replaces resource-level policy.
- PIP fetches only required metadata/ACL/grant attributes from
  authoritative sources; distrusts raw user claims.
- Resource/tenant data filters, DB IAM, and scoped object storage
  remain mandatory against bypass/compromised services.
- List/batch actions use trusted filtering rather than fetching an entire
  tenant and filtering responses or checking only the first item.
- User/ACL grants and policy bundles carry versions/epochs and invalidate
  per action-specific revocation contracts.
- Queue jobs carry only commandRef; workers read canonical intents,
  rely on verified grants, re-evaluate at execution, and enforce idempotency.
- PAP enforces protected author/review/approval/sign/release gates;
  no single actor can edit rules, bypass checks, or erase audits.
- Shadow evaluation measures divergences only; canaries perform enforcement.
- Policy audits log evaluation, obligations, final enforcement, and
  business outcomes without raw secrets/PII.
- Degraded modes scale with action risk; unknown/missing/errored policies
  never PERMIT privileged operations.
- Require negative integration/fault tests, runtime effective IAM checks,
  minimum policy epochs, and coverage metrics.
- Roll back to known-good policies only if no known authorization flaw
  reopens, backed by case/owner/audit.

Rejected options:
- Moving if statements behind HTTP /policy/isAllowed boolean while trusting
  client-supplied headers/role/tenantId.
- Placing all AuthZ at API Gateway and removing domain PEPs.
- Granting policy service DB root to execute direct business mutations.
- Dropping business state invariants whenever the PDP returns PERMIT.
- Caching ALLOW 24 hours for all privileged actions.
- Failing open when PDP/PIP/IdP networks become unavailable.
- Letting clients select policyVersion/epoch to evade new rules.
- Big-bang migration of all routes onto a remote PDP in one release.
- Retaining legacy support/worker bypasses indefinitely.

Trade-offs:
- Typed contracts, PIP mappings, and rule tests add maintenance.
- Policy-vs-business ownership requires clear review responsibilities.
- Policy/runtime/attribute schema versions require compatibility handling.
- Local bundle distribution introduces drift and revocation lag.
- Remote PDP introduces latency, circuit breakers, and network SLO coupling.
- Domain resource PEPs sometimes query ACL/owner versions, adding load;
  requires benchmarking and safe caching/filtering.
- Conditional mutations and version fences are more complex than checking
  a JWT role once at the Gateway.
- Two-phase migration (shadow/canary) prolongs coexistence and requires
  continuous divergence and security evidence tracking.

Acceptance criteria:
- All REST/GraphQL/worker/CLI privileged entry points map to canonical
  actions/resources without bypassing final PEPs.
- Tenant A cannot read/mutate B resources absent an explicit grant.
- Missing/malformed/unauthenticated inputs and unknown actions never PERMIT;
  unfulfilled obligations block side effects.
- DB/storage roles block direct privilege escalation or out-of-scope
  cross-tenant access.
- Concurrent ACL changes/revocations follow version/fencing rules
  and defined revocation SLAs.
- Queue duplicates/replays/expired grants never duplicate exports or
  grant out-of-policy access.
- Policy artifact/version/signer identity verified and minimum epochs
  enforced across regions/workers.
- Policy/PIP/IdP outages never yield privileged PERMITs; degradation and
  latency SLOs measured.
- Audits distinguish policy evaluation, PEP enforcement, and actual
  outcomes without leaking raw secrets/PII.
- Positive and negative integration tests for cross-tenant, state rules,
  obligations, caching, migration, and faults PASS.
- Legacy inline/bypass roles/routes/tokens retired; runtime coverage
  and drift monitors active.

Residual risks:
- Compromised Document Service with overly broad DB privileges can bypass
  in-process checks; requires least-privilege data plane.
- Flawed authoritative resource/PIP attributes still yield wrong decisions.
- A signed malicious policy from a compromised trusted signer remains
  dangerous; requires independent review/monitoring/SoD.
- Instant revocation across multi-region eventual consistency can be costly;
  publish action-specific consistency contracts.
- Correct policy rules do not prevent logic bugs or data exfiltration
  through approved high-privilege actions.
- Approvals/emergency operations carry insider risks; mitigate via audits
  and tight TTL/action/purpose bounds.

Revisit triggers:
- More polyglot services require policy evaluation across many PIPs.
- Local bundle drift/caching or governance grows hard to manage.
- Remote PDP achieves required SLOs, fail-safety, and operational maturity.
- Identity/relation graphs or data sensitivity requirements shift.
- Incidents reveal bypasses or insufficient data-plane isolation.
- Compliance, latency, revocation, or availability constraints change.
```

### 34.1. An ADR is not certification

An ADR documents **decisions, conditions, owners, and residual risks**. It proves neither code correctness nor release QA. Evidence still requires **policy tests, integration tests, deployment/audit readbacks, and threat reviews**.

### 34.2. ADR challenge questions

- Without a remote PDP, who guarantees policy versions stay synchronized?
- With a remote PDP, who owns latency, DR, and data minimization?
- Can a policy author bypass CI to publish a signed bundle?
- Can a compromised worker call the data store bypassing the PEP?
- Is a `PERMIT` computed on a stale ACL blocked prior to commit?
- On policy rollback, can an old authorization flaw return?
- How are queries/exports created prior to revocation handled?
- What telemetry proves every route, region, and worker enforces policy?

## 35. Review checklist for decoupling policy from business services

### 35.1. Context and goals

- [ ] Documented why policy is decoupled, beyond wanting a PDP/OPA/mesh.
- [ ] Inventoried sensitive actions, resources, and data classifications.
- [ ] Listed REST/GraphQL/CLI/worker/cron/internal RPC and data access paths.
- [ ] Threat model covers actors, trust boundaries, abuse cases, and foothold scenarios.
- [ ] Defined observable **security invariants** covering `DENY`/zero effects.
- [ ] Distinguished authorization policies from business state invariants.
- [ ] Analyzed alternatives: in-process library, local bundles, remote PDP, hybrid.
- [ ] Decision satisfies least privilege, complete mediation, and fail securely.
- [ ] Assigned service/domain/security/platform owners and policy administration authority.
- [ ] Defined per-action SLO/latency/revocation constraints rather than one blanket target.

### 35.2. Policy contract and trusted data

- [ ] `EvaluationRequest` uses a typed subject/action/resource/context schema.
- [ ] Canonical action vocabulary applies uniformly across entry points.
- [ ] Verified principals come from trusted issuers/audiences/token assurance.
- [ ] Workload identity is distinct from delegated end-user/job grants and does not replace ACLs.
- [ ] Resource tenant/owner/classification/state/ACL versions come from authoritative sources.
- [ ] PIP distrusts client-supplied `isAdmin`, `tenantId`, `approved`.
- [ ] Every sensitive attribute carries a freshness/provenance/validation contract.
- [ ] Unknown actions and missing attributes never default to `PERMIT`.
- [ ] Decisions distinguish `PERMIT`, `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE`.
- [ ] Decisions bind subject/action/resource/policy/context with trusted correlation.
- [ ] Obligations are schema-defined, versioned, and enforced at the PEP.
- [ ] Unknown mandatory obligations are never skipped by older clients/services.
- [ ] Field-level/list/aggregate filtering is governed by policy, not just response serialization.
- [ ] Policy evaluation avoids reading/logging full contract bodies when metadata suffices.

### 35.3. Enforcement and side effects

- [ ] Domain/resource PEP sits at every sensitive action boundary.
- [ ] Gateway auth serves only as coarse control, never replacing BOLA checks.
- [ ] Domain checks enforce function permissions + tenant/resource ACLs/relationships.
- [ ] Business state machines and transaction invariants stay inside the service.
- [ ] Zero business/DB/queue/storage side effects happen before final decision/obligations.
- [ ] Atomic/conditional mutations handle state/ACL changes between check and commit.
- [ ] List queries never fetch entire tenants to filter unsafely in responses.
- [ ] DB roles/queries/RLS are verified for effective permissions and threat assumptions.
- [ ] PEP tests assert zero DB/storage/provider effects on `DENY`, not just HTTP status.
- [ ] Export Worker revalidates grants at execution time per business policy.
- [ ] Worker grants bind tenant, scope, action, purpose, issuer, workload, and expiry.
- [ ] Duplicate/replayed jobs produce zero duplicate logical effects or renewed grants.
- [ ] Signed URLs/exported objects enforce scope/TTL and classification/retention controls.
- [ ] Zero legacy admin/support/CLI/direct DB bypasses remain outside approved boundaries.
- [ ] Policy service/PIP lacks unnecessary global admin/data mutation rights.

### 35.4. Policy administration and governance

- [ ] Policy artifacts have source owners, reviews, tests, versions, and provenance.
- [ ] PAP separates author, approver, signer, publisher, and emergency admin roles.
- [ ] Compromised policy authors cannot bypass protected CI/branch rules.
- [ ] Runtimes verify expected signer/issuer/source and bundle digest as designed.
- [ ] Policy schema/runtime compatibility follows defined rollout ordering.
- [ ] Minimum security epochs block rolling back onto vulnerable policy versions.
- [ ] Protected rollback criteria prevent reopening vulnerable rules during false-denies.
- [ ] Shadow evaluations explicitly record `enforced=false` and produce zero side effects.
- [ ] Divergences are triaged against **desired rules**, never treating legacy behavior as always right.
- [ ] Policy edits are small/reviewable with decision-diff reports over test fixtures.
- [ ] Break-glass/JIT has owners/approvals, case/TTL bounds, independent audits, and revocation.
- [ ] Policy exceptions have scope, justification, expiry, and review—never `ALLOW_ALL`.

### 35.5. Caching, consistency, and reliability

- [ ] `PERMIT` cache keys cover action, verified identity/tenant, resource, context, and versions.
- [ ] Policy-defined TTL/revocation/epoch validity reflects action risk.
- [ ] High-risk admin/grant/share/export actions do not use long-lived `ALLOW` caches by default.
- [ ] Multi-region policy/PIP/grant version drift is monitored and bounded.
- [ ] Standby failovers never silently reactivate vulnerable policies/roles.
- [ ] PDP/PIP/IdP outages grant zero new permissions outside documented safe fallbacks.
- [ ] Policy `DENY` is separated from error `INDETERMINATE` in audits and response semantics.
- [ ] Timeouts, retry budgets, and circuit breakers never fail open.
- [ ] Degraded public/cache modes verify data classification and trusted validity.
- [ ] `Pending`/`UNKNOWN_OUTCOME` external effects have reconciliation workflows.
- [ ] PDP/PIP runtimes have owners, scaling, rotation, DR, and incident runbooks.
- [ ] Break-glass plans restore control planes without dropping global hard constraints.
- [ ] Latency, throughput, p95/p99, error budgets, and false-denies are measured alongside security.

### 35.6. Evidence, tests, and rollout

- [ ] Positive and negative policy unit tests cover every canonical action.
- [ ] Integration tests cover REST, GraphQL, workers, CLIs, migrations, and direct data access.
- [ ] Tests cover cross-tenant, spoofed attributes, role/grant expiry, and missing approvals.
- [ ] Tests cover TOCTOU and concurrent ACL/version conflicts.
- [ ] Tests cover list/search/count/field-level/cached response leaks.
- [ ] Tests cover queue duplicates/replays and unknown provider outcomes.
- [ ] Tests cover PDP/PIP outages, malformed/unsigned bundles, and minimum epochs.
- [ ] Fault injection covers cross-region version skew, stale caches, and cert rotation.
- [ ] Mutation tests catch bypassed PEPs or `INDETERMINATE` turning into `PERMIT`.
- [ ] Test sandboxes run with effective DB/IAM roles, not just mocked `canRead()`.
- [ ] Correlated audits connect evaluation, final enforcement, and business outcomes.
- [ ] Audit logs exclude raw JWTs, passwords, PII contract bodies, and grants.
- [ ] Missing telemetry/heartbeats and policy distribution gaps trigger alerts.
- [ ] Rollouts progress shadow → canary → gradual enforce → retire legacy paths per runbook.
- [ ] Security-critical rollouts halt promotion whenever metrics/coverage are missing.
- [ ] Rollbacks preserve policy/code/DB compatibility without reviving old flaws.
- [ ] Legacy admin/root credentials, routes, and flags are revoked post-cutover.
- [ ] Architecture fitness checks stop new routes/jobs from bypassing policy.
- [ ] ADR records decisions, alternatives, consequences, residual risks, and revisit triggers.
- [ ] STEP 4 technical readback is not mistaken for Content QA or production security sign-off.

## 36. Self-assessment questions

1. Does "decoupling policy from business services" require moving all authorization logic to a remote HTTP service?
2. Why must a PEP sit directly at the protected side effect even after the PDP renders a decision?
3. How do PEP, PDP, PIP, and PAP differ in responsibilities?
4. Should a policy service returning `PERMIT` execute database updates on behalf of the business domain?
5. In the contract case, which conditions belong to the business state machine vs. authorization policy?
6. Why does `role === "manager"` fail to prove permission to read every contract?
7. How can BOLA/IDOR happen even when JWT verification succeeds?
8. Why does API Gateway-only authorization fail to protect queue workers or support CLIs?
9. When using service mesh/mTLS, how does workload identity differ from delegated end-user permissions?
10. Which fields belong in `EvaluationRequest` for subject/action/resource/context?
11. Should `classification` and `ownerRef` come from the client or an authoritative resource store?
12. Does the word "Verified" in a TypeScript interface guarantee runtime trust?
13. Why must systems distinguish `PERMIT`, `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE`?
14. Why can policy evaluation errors never default to `PERMIT`?
15. How do obligations differ from UI display hints?
16. If a client sends `approved=true` as approval proof, is that sufficient to share a restricted contract?
17. What must a decision bind to prevent replay onto another resource?
18. When REST and GraphQL use divergent action vocabularies, what risks emerge?
19. If policy code is correct while the PIP supplies stale/poisoned attributes, what happens?
20. How does RBAC suit functional permissions yet fall short for object ACLs?
21. How can ABAC incorporate data classification and MFA assurance?
22. When is ReBAC necessary beyond a simple set of roles?
23. What rule for restricted documents might conflict with `project.manager PERMIT share`?
24. Why must conflict precedence and deny-overrides be explicitly defined?
25. What does Rego's `default allow := false` protect, and what does it leave unprotected?
26. If policy input JSON contains user-supplied `readable_by_subject=true`, can Rego stop the bypass?
27. Why do policy unit tests fail to replace integration tests with actual service/DB IAM?
28. Inside the share handler, should policy evaluation happen before or after database mutation?
29. Where else must the business rule "archived contract cannot be shared" still be checked?
30. Why does `PERMIT` not guarantee the command committed successfully?
31. How do audits link policy decisions, final PEP enforcement, and actual business outcomes?
32. Should policy logs capture full contract bodies for easier debugging?
33. Does a `403` response prove the DB did not read or alter unauthorized data?
34. How does TOCTOU arise when an ACL changes right after a PDP `PERMIT`?
35. Which races does conditional `UPDATE` on `acl_version` solve, and what remains uncovered?
36. When ACL authority lives outside the database transaction, what consistency/fencing mechanisms apply?
37. What limits of RLS and trusted session context apply if a compromised service runs arbitrary SQL?
38. Why is decoupling policy insufficient if the service still runs as DB superuser?
39. How can a list endpoint leak data even if response filtering returns only authorized contracts?
40. Why are unfiltered total counts, cursors, and sorting on hidden fields inference leaks?
41. What options evaluate batch/list policies without N+1 remote PDP calls?
42. When field-level policies restrict data, why is serializer-only filtering insufficient?
43. Why might enqueue-time authorization be invalid when the worker executes?
44. Which principal/tenant/action/resource/TTL fields must an export job grant bind?
45. Why must queue messages never carry `isAdmin` as authority?
46. How do idempotent command IDs and canonical intent digests prevent replays/duplicates?
47. Does exactly-once outbox/queue delivery automatically guarantee a single payment/export business effect?
48. Which object storage/KMS/signed-URL controls are needed for export outputs beyond PDP `PERMIT`?
49. In policy caching, which attributes and versions must cache keys include?
50. Why must `ALLOW` cached for `contract.read` never satisfy `tenant.member.grant`?
51. Cache invalidation can fail upon role revocation; what must be defined?
52. How do policy versions differ from subject grant/ACL versions in decision binding?
53. How can a multi-region v43/v42 rollout create a bypass?
54. What does a minimum security epoch solve, and what risk accompanies rollbacks?
55. Why can local policy bundles still drift without remote network calls?
56. When does an in-process policy library fit better than a remote PDP?
57. When does a remote PDP deliver value exceeding its latency/availability cost?
58. How can hybrid models create policy precedence/ownership ambiguity?
59. Why is giving a central PDP root database credentials a blast-radius problem?
60. Which owner, reviewer, signer, and deployment authority roles does a policy PAP need?
61. Does a valid policy bundle signature prove the policy itself is non-malicious?
62. How can schema evolution between service v1 and policy v2 cause privilege fallbacks?
63. Why must missing classifications never default to `PUBLIC`?
64. On a PDP timeout, should public reads and privileged shares behave identically?
65. How can a misconfigured circuit breaker fail open?
66. Which trusted conditions and TTLs does a valid degraded mode require?
67. Why do audit sink outages require distinct failure policies for privileged actions?
68. When signer identities rotate, what must be verified for old and new bundles?
69. What is the risk when a policy author can edit tests, sign bundles, and delete audits?
70. Does a shadow policy returning `DENY` actually block requests?
71. Why is legacy behavior a baseline metric rather than correctness truth?
72. When shadow and live policies disagree, how should divergences be classified?
73. Beyond HTTP 500s, what signals must policy canaries monitor?
74. How can rolling back v43 to v42 restore patched vulnerabilities?
75. What constitutes completely decommissioning a legacy authorization path?
76. Why is removing inline `if`s while leaving an old support CLI bypass an incomplete migration?
77. Which tests prove `DENY` causes zero queue/storage/provider side effects?
78. When a business contract is `ARCHIVED`, is a PDP `PERMIT` enough to share it?
79. How should a false deny caused by missing attributes in a new policy be fixed without turning on allow-all?
80. When the metrics pipeline dies and dashboards show zero `DENY`s, why must auto-promotion block?
81. How does p99 policy evaluation latency shape local vs. remote runtime choices?
82. When a user is revoked mid-way through a long-running export, what execution semantics must exist?
83. Does A holding a legitimate cross-tenant grant get to read all of tenant B?
84. Can a policy update reach APIs without reaching workers? How do you verify?
85. For which trade-offs did ADR-161 pick typed interfaces and local policies before a remote PDP?
86. If the organization grows to many polyglot services, when should the runtime choice be revisited?
87. List three privilege escalation paths caused by decoupling policy across sloppy trust boundaries.
88. Name the five most critical negative tests, five positive tests, and three fault injections for this case.
89. How do you properly test permissions with actual sandbox DB/IAM roles rather than mocks?
90. Write a measurable acceptance statement: "Document Service shares only when actor/action/resource/grant are valid, business state permits, the final PEP checks, and DB commits the exact version; otherwise zero side effects occur."

## 37. Summary: decouple decisions, not enforcement accountability

The Document Service case study demonstrates that converting scattered authorization `if` statements into **independently governed policies** improves consistency, reviewability, policy-as-code, and update velocity. Yet a policy engine **does not automatically cure BOLA**, stop a compromised service from abusing shared DB admin rights, ensure queue workers recheck live grants, or replace the business state machine.

To practice secure design, uphold these principles:

1. **Standardize the policy contract:** verified subject, canonical action, authoritative resource/context, decision kinds, obligations, versions, and audit bindings.
2. **Keep PEPs right at side effects:** Document Service, Export Worker, and DB/storage/KMS boundaries, including direct CLI/batch paths.
3. **Keep business invariants inside domain transactions**, guarding against TOCTOU with versions/fencing or fitting consistency contracts.
4. **Separate policy administration from runtime**, with reviews/SoD, signed/versioned policy artifacts, protected deploys, and minimum security epochs where required.
5. **Design reliability prior to production:** caching, multi-region consistency, revocation, timeouts, degraded behavior, and non-fail-open rollbacks.
6. **Migrate incrementally and verify with evidence:** inventory → typed module → shadow → canary → enforce → retire legacy bypasses, backed by negative/positive/fault tests.
7. **Measure real effectiveness** rather than checking a "PDP deployed" box: unauthorized callers are blocked before side effects; authorized users succeed; audits connect decisions to outcomes; the data plane stays least-privileged.

**Takeaway:** **Decoupling policy from business services** means separating **where security decisions are defined and evaluated**, not handing all data protection duties to a central service. An architecture is truly secure only when **every entry point supplies trusted attributes, PEPs enforce decisions before business effects, data stays bounded by scoped IAM/transactions, policy versioning/failure semantics are verified, and legacy bypasses are eliminated**.
