# Policy Administration Point (PAP): Administering Authorization Policies

When a business requests: "Starting next week, employees may only approve invoices belonging to their own tenant, must not self-approve invoices they created, and paid invoices must be locked," who defines, validates, approves, and deploys those rules into the system?

That is the problem of the **Policy Administration Point (PAP)**: the component or process responsible for **governing the lifecycle of authorization policies**. PAP turns business and security requirements into policies that can be controlled, published, version-tracked, and safely modified. PAP typically manages **policies**; the **Policy Decision Point (PDP)** evaluates policies against concrete requests; the **Policy Enforcement Point (PEP)** enforces the result; and the **Policy Information Point (PIP)** supplies attributes for evaluation.

This lesson belongs to the **PEP PDP PAP PIP** chapter in the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It focuses on designing a PAP for authorization by **subject – action – resource – context**, RBAC, ABAC, object-level permissions, and tenant boundaries, as well as maintaining policy quality through versioning, auditing, and testing.

## 1. Learning Objectives

Upon completion, you will be able to:

1. Explain the role of PAP and clearly distinguish it from PDP, PEP, and PIP.
2. Describe the policy lifecycle: proposal, authoring, validation, approval, publication, activation, monitoring, revocation, and rollback.
3. Design policy metadata and governance principles: owner, scope, version, action/resource, conditions, precedence, and effective scope.
4. Identify which RBAC, ABAC, tenant, or object-level permission changes fall under policy administration responsibility.
5. Design access controls **for the PAP itself**, avoiding overly broad production policy-editing privileges.
6. Analyze how PDPs receive new versions, cache impacts, and behavior when the policy store fails.
7. Build pre- and post-release policy test cases, including cross-tenant access, Permit/Deny conflicts, and revoked permissions.

## 2. What Is a PAP?

**Policy Administration Point** is where access control policies are **created, maintained, and managed**. Depending on the system, a PAP may be:

- An administration UI for permissions and rules;
- A project containing policy files controlled via Git;
- A service for managing, reviewing, and publishing policies;
- A workflow combining owners, testing tools, and versioned artifact storage.

PAP is an **architectural role**, not necessarily a standalone microservice. In a small system, PAP may be policy configuration in a repository passing through code review and CI. In a large system, PAP may be a dedicated service with change management, approvals, administrator authorization, and per-tenant rollout.

PAP typically addresses these questions:

- Who is allowed to write or modify which policies?
- Which subject types, actions, resources, and tenants does a rule apply to?
- Which conditions produce Permit or Deny?
- Does a change conflict with baseline policies or expand access unintentionally?
- Who approved a version, when does it take effect, and how do we revert to the previous version?
- Which PDPs/PEPs have received the new version, and are decisions consistent?

### What Is PAP Responsible For vs. Not Responsible For?

| Component | Primary Responsibility | Example with Invoices |
|---|---|---|
| **PAP** | Create, review, approve, version, and distribute policies | Publishes rule "users cannot self-approve invoices they created" |
| **PDP** | Evaluate requests based on policies and supplied attributes | Returns Deny because principal is the invoice creator |
| **PEP** | Block or execute actions according to the final decision | API skips UPDATE when PDP returns Deny |
| **PIP** | Supply required and trustworthy attributes | Retrieves creatorId, tenantId, status, and membership |
| **Policy repository/store** | Store policy artifacts or published versions | Holds policy v12 and v13; active version pointer |

**PAP does not replace PDP in evaluating individual requests.** It produces and distributes the rules PDP uses to decide. **PAP does not replace PEP either**, because even the cleanest rules are useless if the API fails to enforce Deny.

Not every system uses these exact names; functions may be combined inside a single application. What must be preserved is **separation of responsibilities** so policy changes remain controlled and decisions are enforced consistently.

## 3. Where Does PAP Sit in the Authorization Flow?

There are two distinct flows: the **policy administration flow** and the **runtime request evaluation flow**.

### 3.1. Administration Flow (Control Plane)

~~~mermaid
flowchart LR
    A["Authorized administrator"] --> B["PAP: author / update policy"]
    B --> C["Check syntax, logic, and tests"]
    C --> D{"Review and approve?"}
    D -- "No" --> E["Return to draft"]
    E --> B
    D -- "Yes" --> F["Policy store: immutable version"]
    F --> G["Publish and activate version"]
    G --> H["PDP receives published policy"]
~~~

This is the **rule-change** flow. It may run hourly or daily, requiring auditing by editor, version diff, approver, and activation time.

### 3.2. Access Decision Flow (Data Plane)

~~~mermaid
sequenceDiagram
    participant C as Client/Workload
    participant E as PEP: API/Service
    participant D as PDP
    participant I as PIP: Attribute source
    participant R as Resource store

    C->>E: Request action on resource
    E->>E: AuthN, build trusted principal
    E->>D: Check(subject, action, resource, context)
    D->>I: Fetch attributes if needed
    I-->>D: Tenant, owner, role, status
    D->>D: Evaluate published policy
    D-->>E: Permit / Deny / error status
    alt Valid Permit
        E->>R: Execute action within allowed scope
        R-->>E: Result
        E-->>C: Appropriate response
    else No valid Permit
        E-->>C: Denial or controlled error
    end
~~~

PDP can load published policies from a policy store, a local replica, or configuration bundles distributed by PAP. **PAP does not need to sit on the hot path of every request.** That separates API processing performance from the admin interface, though versioning and staleness must still be managed.

### Running Example

In a multi-tenant invoicing system:

- **Subject:** User U-17, member of T-ALPHA, holding permission invoice:approve:tenant.
- **Action:** invoice:approve.
- **Resource:** Invoice I-500, tenant T-ALPHA, createdBy=U-17, status=pending.
- **Context:** Verified tenant, production environment, active policy.

PAP publishes a policy requiring same tenant, approval permission, pending status, and **not the creator**. PDP evaluates that U-17 is attempting to self-approve their own invoice and returns **Deny**. PEP blocks the update and records an audit entry. PIP may provide createdBy/status/membership depending on implementation.

## 4. What Does a PAP-Managed Policy Contain?

A well-governed policy requires both **authorization semantics** and **operational metadata**. Field names vary by framework; the examples below are conceptual models, not direct syntax for every policy engine.

| Component | Meaning | Example |
|---|---|---|
| **policyId** | Stable logical identifier of the policy | invoice-approval |
| **version** | Immutable version or content hash | v13 |
| **owner** | Business-responsible team/person | Billing Security |
| **target** | Subject/action/resource/tenant to which policy applies | invoice:approve on Invoice |
| **effect** | Permit or Deny of a matching rule | Deny if creator self-approves |
| **conditions** | Conditions on role, owner, status, relationship, context | status=pending, sameTenant |
| **combining algorithm** | Rule for resolving multiple matching rules | Deny-overrides |
| **effective scope** | Environment, tenant, timeframe, and applicability | Production, supported tenants |
| **control metadata** | Reviewers, test results, status, and release time | approved / 2026-11-28 |

**Policy** differs from **attribute data**. For instance, the rule "managers may read reports in their tenant" belongs in policy; which users are currently managers and which tenant report R-200 belongs to typically come from IAM/DB/PIP. PAP may offer UI controls to manage role assignments, but policy storage must be distinguished from the source of truth for memberships and attributes.

### 4.1. Rules, Policy Sets, and Final Decisions

A policy can contain multiple rules; multiple policies can form a **policy set**. For example:

- Rule A: Deny cross-tenant access.
- Rule B: Deny approving invoices created by oneself.
- Rule C: Deny approving invoices no longer pending.
- Rule D: Permit users with invoice:approve:tenant to approve eligible invoices.

It must be clear how a single request matching multiple rules is resolved, especially when one rule returns Permit and another returns Deny. Choosing **deny-overrides** ensures restrictive boundaries prevail over Permit; real algorithms must also define handling for **NotApplicable** and **Indeterminate**.

**Never assume "having one permitting rule grants access"** if the policy also carries tenant, state, and denial constraints. PAP must publish both the rules and the appropriate **combining rule**.

### 4.2. Policies Should Have Explicit Scope

For example, "Admins may edit all documents" is far too vague:

- Admin of which tenant?
- Allowed to edit every document, or only unlocked ones?
- Does it include documents of other tenants?
- Allowed to edit sensitive fields or perform approvals?
- Are there exceptions such as suspended accounts or read-only mode?

PAP must compel authors to specify **actor, action, resource, tenant, and conditions**. Under RBAC, roles help determine grants; under ABAC, resource and context attributes must also participate. Object-level permissions must rely on trustworthy ownership or relationships.

## 5. Sample Policy Design: Preventing Self-Approval of Invoices

We use an **illustrative** YAML format to show what PAP manages. This is a custom structure for architectural study; production usage requires validation, compilation, or mapping to a specific policy engine.

~~~yaml
policyId: invoice-approval
version: v13
owner: billing-security
scope:
  environment: production
  resourceType: Invoice
  actions:
    - invoice:approve
combiningAlgorithm: deny-overrides
defaultDecision: Deny
rules:
  - id: deny-cross-tenant
    effect: Deny
    when:
      - subject.tenantId != resource.tenantId

  - id: deny-self-approval
    effect: Deny
    when:
      - subject.userId == resource.createdBy

  - id: deny-not-pending
    effect: Deny
    when:
      - resource.status != pending

  - id: grant-tenant-approver
    effect: Permit
    when:
      - subject.permissions contains invoice:approve:tenant
      - subject.tenantId == resource.tenantId
      - resource.status == pending
~~~

The expressions under **when** express semantics only; no execution library is assumed. In real systems, choose a policy language or DSL with strong typing, valid syntax, and well-defined handling for missing attributes. **Never use `eval` or execute arbitrary administrator-supplied code snippets** to evaluate access conditions.

### 5.1. Which Decisions Does This Policy Produce?

| Subject | Invoice | Condition | Result |
|---|---|---|---|
| T-ALPHA Manager with approve permission | I-501 in T-ALPHA created by colleague, pending | Has grant, hits no Deny | Permit |
| T-ALPHA Manager with approve permission | I-500 created by same Manager, pending | Hits deny-self-approval | Deny |
| T-ALPHA Manager with approve permission | I-502 in T-BETA, pending | Hits deny-cross-tenant | Deny |
| T-ALPHA Manager with approve permission | I-503 same tenant, paid | Hits deny-not-pending | Deny |
| Employee without approve permission | I-501 same tenant, pending | No grant | Default Deny |

This is a matrix used during policy review. PAP should store corresponding tests alongside each version to validate rule changes.

### 5.2. Tenant Boundaries Are Hard Constraints

In multi-tenant environments, tenant-administered policies may add rules internal to that tenant. However, if the platform has a baseline rule "no cross-tenant access", PAP must ensure **tenant admins cannot disable or override global boundaries**.

For example, T-ALPHA can manage "who may approve invoices inside T-ALPHA", but cannot edit platform-wide policy to read T-BETA's invoices. **Policy modification permissions must themselves be scoped.**

## 6. Lifecycle of a Policy Change at PAP

A safe policy deployment process can span eight phases.

| Phase | PAP or Supporting Workflow Activity | Output |
|---|---|---|
| **1. Proposal** | Record business need, resource scope, risks, and owner | Change request with clear goal |
| **2. Authoring** | Write rules, target, effect, combining algorithm, metadata | Policy draft |
| **3. Static checks** | Validate syntax/schema, fields, data types, role/action references, author permissions | Structurally valid draft |
| **4. Testing** | Run Permit/Deny matrix, tenant, ownership, missing-attribute errors, and conflict tests | Test/simulation results |
| **5. Review & approval** | Authorized reviewers inspect diff and privilege expansion/reduction impact | Approved version |
| **6. Packaging & release** | Build immutable artifact, identifier/hash, place in policy store | Policy release vN |
| **7. Activation & distribution** | Set active pointer, deliver to target PDPs/clusters, track adoption status | New policy active per plan |
| **8. Monitoring & recovery** | Measure Deny/error rates, inspect drift, revert to a safe version if needed | Audit, impact assessment, and rollback info |

Small systems do not require a separate service for every step. Using Git + CI + approvers + an immutable artifact store can fulfill the PAP role well if **all production changes** pass through the controlled pipeline.

### 6.1. Policy as Code

**Policy as Code** stores policies so they can be reviewed, versioned, tested, and released through pipelines. A typical change:

1. Author opens a pull request modifying rules.
2. CI checks syntax and schema.
3. Unit tests run across key subject/action/resource/context cases.
4. Impact diff is computed: which sample requests shift from Deny to Permit or vice versa.
5. Authorized reviewers inspect and approve.
6. Pipeline produces an immutable policy bundle with version/hash.
7. PAP/publisher activates the bundle for allowed environments and tracks PDP uptake.

**A merged PR does not automatically prove the policy is active on all PDPs.** The system must observe distribution status and active versions.

### 6.2. Reviews Focus on Privilege Expansion

**Deny → Permit** transitions can create new access paths, especially involving other tenants' data or sensitive records. Reviews should clearly identify newly permitted scenarios and business justification, backed by approval evidence. **Permit → Deny** changes also need business-impact evaluation: running jobs, automated tasks, and dependent features may get blocked.

**Do not remove mandatory boundaries just to reduce 403 errors.** Identify the exact rule causing denials and refine the appropriate condition with regression tests.

## 7. PAP Must Itself Be Authorized

An easily overlooked point: **PAP is the tool controlling system access permissions**. If any authenticated user can alter production policies, they can grant themselves data read access or disable deny rules.

PAP administrative operations are themselves actions requiring control, such as:

| PAP Action | Who May Be Granted Access | Required Checks |
|---|---|---|
| policy:read | Operators, scoped reviewers | Read only policies within permitted org/environment |
| policy:draft | Policy authors in owning teams | Create/edit drafts only; cannot self-activate |
| policy:test | Authorized authors/CI | No unauthorized use of sensitive production data |
| policy:approve | Designated reviewers | May require someone distinct from author (separation of duties) |
| policy:publish | Pipeline or dedicated publisher identity | Publish only approved artifacts |
| policy:rollback | Responsible operators | Roll back only to valid versions, with audit |
| policy:manage-global | Platform security team | Highest restrictions, additional authentication/approval |

**Example:** A T-ALPHA tenant admin may edit rules like "T-ALPHA Project Managers may view T-ALPHA project reports", but must not edit global policies, add T-BETA targets, or activate production policies without authority.

### 7.1. Separation of Duties

For critical administrative powers, consider separating:

- The person who proposes and writes the policy;
- The person who reviews and approves;
- The technical publishing agent (pipeline/workload identity);
- The person monitoring/auditing changes.

Separating duties reduces the risk of a single account self-editing and escalating privileges. Emergency break-glass procedures, if any, must have strict scope, time bounds, logging, and post-incident review.

### 7.2. Do Not Trust Raw Submissions to PAP

Even administrators must be constrained by PAP schemas and policies. The backend should not trust client-supplied **tenantId, environment, owner, approvedBy, or version** fields without verification.

For example, endpoint **POST /admin/policies/publish** must verify:

- Principal is authenticated and authorized to publish in the target scope;
- Artifact has been validated and approved;
- Content/metadata version has not changed after approval;
- Environment/tenant falls within the actor's authorized administration scope;
- Operation is audited and creates no conflicting active state.

### 7.3. Protecting Credentials and Release Pipelines

CI runners, service accounts, or deployment workers with publish permissions are **sensitive workload identities**. Issue short-lived credentials, restrict permissions, protect keys/tokens, never share credentials between staging and production, and verify artifact signatures/hashes where supported by the platform.

## 8. Implementing PAP: Immutable Policy Storage and Version-Based Activation

A clean design can use two data groups:

1. **Immutable policy artifacts:** Each release holds policy content, schema version, hash, provenance, and approval details.
2. **Active pointer:** Indicates which version currently applies to an environment/tenant/policy set.

Example record:

~~~json
{
  "policyId": "invoice-approval",
  "version": "v13",
  "scope": "production/T-ALPHA",
  "contentHash": "sha256:<digest-of-reviewed-policy>",
  "state": "approved",
  "approvedBy": "reviewer-22",
  "active": true
}
~~~

The **contentHash** field here uses a placeholder value, not a computed hash. Real implementations must hash canonicalized content or verified packaged artifacts, maintaining a tight binding from approval to the **exact bytes** being released.

Avoid modifying v13 content after review. If rule changes are needed, create v14. During rollback, **move the active pointer to a previously verified artifact**; never overwrite history.

### 8.1. Administrative API Controlling Publish

The following TypeScript is **typed pseudocode** illustrating the sequence of checks. Repository and permission functions represent interfaces that must be securely implemented in a real system.

~~~ts
type PolicyAdmin = {
  userId: string;
  permissions: ReadonlySet<string>;
  allowedScopes: ReadonlySet<string>;
};

type PolicyRelease = {
  policyId: string;
  version: string;
  scope: string;
  state: "draft" | "tested" | "approved" | "released";
  contentHash: string;
  approvedContentHash?: string;
};

function canPublish(admin: PolicyAdmin, scope: string): boolean {
  return (
    admin.permissions.has("policy:publish") &&
    admin.allowedScopes.has(scope)
  );
}

app.post(
  "/admin/policies/:policyId/versions/:version/activate",
  requireAuthentication,
  async (req, res) => {
    const admin = req.principal as PolicyAdmin;

    // Prevent clients from self-asserting approver status.
    const release = await policyRepository.findRelease(
      req.params.policyId,
      req.params.version
    );
    if (!release) return res.sendStatus(404);

    if (!canPublish(admin, release.scope)) {
      return res.sendStatus(403);
    }

    // Approval must bind to the exact released content.
    if (
      release.state !== "approved" ||
      release.contentHash !== release.approvedContentHash
    ) {
      return res.status(409).json({ code: "NOT_APPROVED" });
    }

    // Verify real artifact and guardrails using trusted verifiers.
    const valid = await policyVerifier.verifyRelease(release);
    if (!valid) {
      return res.status(409).json({ code: "INVALID_RELEASE" });
    }

    // Active pointer and outbox event must commit in the same transaction.
    const activated = await policyRepository.transaction(async (tx) => {
      const swapped = await tx.activateIfCurrentMatches({
        policyId: release.policyId,
        scope: release.scope,
        nextVersion: release.version,
        expectedCurrentVersion: req.body.expectedCurrentVersion,
        actorId: admin.userId,
      });
      if (!swapped) return false;

      await tx.recordActivationOutbox({
        policyId: release.policyId,
        scope: release.scope,
        version: release.version,
        actorId: admin.userId,
      });
      return true;
    });
    if (!activated) return res.sendStatus(409);

    return res.status(202).json({
      policyId: release.policyId,
      version: release.version,
      state: "activation-requested",
    });
  }
);
~~~

**Important note on atomicity:** The example uses a single transaction to swap the active pointer via compare-and-set and write an outbox event. Repository/transaction interfaces are illustrative; real implementations must guarantee **the same commit** and use a reliable worker to deliver outbox events to PDPs. Distribution to PDPs may be asynchronous, so HTTP **202** only reports acceptance of the activation request, not that every PDP is already running the new version.

Beyond the illustrated checks, validate/constrain the type and value of **expectedCurrentVersion**, prevent request replay as needed, protect artifact integrity, and enforce policy scope boundaries server-side.

### 8.2. Why Is Compare-and-Set Necessary?

Suppose administrator A opens the console while active is v12; administrator B activates v13; A then attempts to activate v14 based on the stale state. Without checking **expectedCurrentVersion**, A could silently overwrite the newer change.

Compare-and-set causes A's operation to fail with a conflict error; A must review the active version and change impact before publishing further. This is particularly important when multiple teams manage the same policy set.

## 9. Policy Distribution from PAP to PDP and Cache Management

Once PAP publishes, PDPs must know which version is effective. Common architectures:

| Distribution Method | Advantages | Risks to Manage |
|---|---|---|
| PDP reads policy store directly | Changes can reflect quickly | Depends on store availability and latency |
| PDP periodically polls snapshots/bundles | Fast request handling, reduced network dependency | Instances may adopt new versions at different times |
| Push change events then PDP pulls artifacts | Near real-time update triggers | Events can be dropped; requires retries and version checks |
| Policy packaged with application | Simple, tied closely to software releases | Policy updates require redeploys; rollouts can have version skew |

No single method is optimal for all systems. For sensitive permissions, define a **change-effectiveness SLO**, e.g., maximum time for PDPs to adopt a new deny rule. Concrete numbers depend on risk requirements; never assume policy edits take effect instantaneously system-wide.

### 9.1. Active Version vs. Loaded Policy Differences

Distinguish between:

- **Desired/active version at PAP:** the version designated by administration to apply;
- **Loaded version at each PDP:** the version fetched, verified, and ready for evaluation;
- **Version actually used for a decision:** should appear in audit/tracing.

For example, active=v13, while PDP-2 still has loaded=v12. If v13 adds a Deny rule blocking sensitive access, PDP-2 may continue permitting requests that v13 forbids. Releases therefore need **version drift** monitoring and a mitigation strategy.

### 9.2. Safe Version Switching

One implementation pattern:

1. Build an immutable, approved v13 artifact.
2. PDPs fetch and **fully verify** the artifact (checksum/signature, syntax, schema).
3. PDPs switch active versions only after the new artifact is valid; never load partial policies.
4. Monitor the percentage of PDPs reporting the right version and rollout latency.
5. If thresholds are breached, alert, pause rollout, or engage designed risk-reduction mechanisms.

For emergency permission revocations, priority distribution channels and supplementary blocks at PEP/gateway may be needed. Do not rely on unbounded stale caches when security requires immediate blocking.

### 9.3. Fail Closed Does Not Mean Halting All Services

When the policy store loses connectivity, a PDP may use a **verified policy copy within an allowed grace window** if architecture and risk levels explicitly define it. When no valid copy exists or validity cannot be guaranteed, it must **never blindly issue new Permits**.

Failure-handling rules must be explicit: whether last-known-good is allowed, TTL and revoked-policy detection, differences between read requests and privileged requests, and operational responses when authorization services are temporarily impaired. **Never convert policy loading errors into "allow all".**

## 10. PAP in RBAC, ABAC, and Object-Level Models

### 10.1. RBAC: Administering Roles and Permissions

PAP can manage rules binding roles to permissions, for example:

~~~text
Role InvoiceApprover (scope: tenant):
  can: invoice:read
  can: invoice:approve
  cannot: invoice:delete
~~~

A system may separate **role/permission definitions** (managed by PAP) from **which users currently hold which roles** (managed by IAM/PIP). If PAP also permits role assignment, assignment operations must likewise have proper authorization, approval, and audit. **Role "tenant-admin" in T-ALPHA does not automatically become "global-admin".**

### 10.2. ABAC: Administering Attribute-Based Conditions

PAP manages policy expressions, for example:

> Allow editing a document if the subject belongs to an authorized department, shares the same tenant, resource.status=draft, and classification does not exceed the granted level.

However, PAP is not necessarily the source storing current **resource.status**, **subject.department**, or **classification**. PIP or application data sources supply attributes; PDP checks values at request time. Attributes used in authorization decisions require clear definitions, trustworthiness, missing-value handling, and appropriate update policies.

### 10.3. Object-Level and Relationship Permissions

For example: only the document owner or shared members may read. PAP manages the **owner/share rules**, while document/share tables store **ownerId** or the share list. When a document is shared, changing the relationship alters access **without requiring a new policy version release**.

Avoid creating a separate PAP policy rule for every single document when a general attribute/relationship rule applies. This minimizes rule counts and centralizes management, though PDP/PIP must retrieve up-to-date relationships per effective policy.

### 10.4. Multi-Tenancy and Hierarchical Policies

A model can be layered into:

- **Global guardrails:** No cross-tenant access absent special authorization mechanisms; never bypass suspended accounts; control sensitive actions.
- **Tenant policies:** Organizations configure roles, approvers, and additional conditions **within their own tenant**.
- **Resource policies:** Specific rules and relationships such as locked documents, owners, and share grants.

PAP must specify how lower-layer policies **add** conditions and whether they may **expand** permissions past upper layers. For critical global boundaries, a common design prevents tenant policies from overriding global Deny rules.

## 11. Testing and Verification Before Publishing

A syntactically valid policy can still be **semantically insecure**. Testing at PAP should therefore span multiple layers:

| Test Layer | Focus | Example Bugs Caught |
|---|---|---|
| **Schema / syntax** | Does the policy match structure, data types, and syntax? | Misspelled action name, nonexistent field |
| **Static checks / lint** | Unreachable rules, overly broad targets, missing conditions? | Tenant-wide Permit rule lacking resource constraints |
| **Unit policy tests** | Given sample subject/action/resource/context, is the outcome right? | Owner wrongly Denied, self-approval Permitted |
| **Conflict / combination tests** | When Permit and Deny both match, what is the final outcome? | Global rule overridden by tenant policy |
| **Differential tests** | Compare v12 and v13 across the same request corpus | Cross-tenant request shifts Deny → Permit unexpectedly |
| **Integration tests** | PDP/PIP evaluates with real attributes; PEP enforces properly | API returns 403 yet still writes data |
| **End-to-end tests** | REST, GraphQL, lists, exports, background jobs, multi-tenant | An endpoint skips the new policy |
| **Operational tests** | Rollout, caching, rollback, PDP errors, missing attributes | PDP uses stale version, fails open |

For complex policies, **static analysis, formal logic verification, or property-based testing** can supplement when supported by tooling, while integration tests remain necessary to verify live attribute fetching and server-side enforcement.

### 11.1. Sample Policy Test Input

An ideal test case includes:

~~~json
{
  "name": "manager-cannot-approve-own-invoice",
  "subject": {
    "userId": "U-17",
    "tenantId": "T-ALPHA",
    "permissions": ["invoice:approve:tenant"]
  },
  "action": "invoice:approve",
  "resource": {
    "type": "Invoice",
    "id": "I-500",
    "tenantId": "T-ALPHA",
    "createdBy": "U-17",
    "status": "pending"
  },
  "context": { "environment": "production" },
  "expectedDecision": "Deny"
}
~~~

This test proves only **one branch of the policy**. Additional tests are needed for cross-tenant documents, approver distinct from creator, paid resources, principals lacking permissions, locked accounts, and malformed attributes.

### 11.2. Shadow Evaluation and Version Comparison

Before activating v13, v13 can run in **shadow** mode over authorized collected/simulated requests, comparing its decisions against v12 and reporting differences. Shadow results are strictly for observation and **must not grant access in place of the active policy**.

When using real request data, protect sensitive details; use synthetic or appropriately sanitized data to avoid sending confidential principals/resources into test environments.

## 12. Test Matrix for PAP

Assume we have:

- A global policy preventing cross-tenant access;
- Invoice policy v12 and draft v13 containing **deny-self-approval**;
- Tenants T-ALPHA and T-BETA;
- Policy Author, Policy Reviewer, Publisher, and Tenant Admin;
- Two PDP instances with policy caching.

| # | Scenario | Expected Result |
|---|---|---|
| 1 | Unauthenticated user calls PAP admin API | Cannot edit/view private policies |
| 2 | User without policy:draft attempts to create draft | Deny, no artifact created |
| 3 | T-ALPHA Author creates policy properly scoped to T-ALPHA | Draft creation permitted per authorization |
| 4 | T-ALPHA Author tries to edit T-BETA policy | Deny; out-of-scope contents not leaked |
| 5 | Tenant Admin tries to edit global guardrail | Deny |
| 6 | Author tries to self-approve when separation of duties applies | Deny |
| 7 | Publisher submits unapproved version name | Cannot be activated |
| 8 | Artifact content altered after approval | Hash/approval mismatch; publish blocked |
| 9 | Malformed policy YAML/syntax | Static checks fail, not published |
| 10 | Rule references nonexistent action/resource | Lint/schema fails |
| 11 | Policy has no valid Permit | Does not open access by default |
| 12 | Permit rule and global Deny both match | Global Deny remains effective per combining rule |
| 13 | Tenant grant tries to cross tenant boundary | Blocked or rejected during policy validation |
| 14 | v13 newly adds deny-self-approval | Invoice creator test shifts Permit → Deny as intended |
| 15 | v13 accidentally grants cross-tenant read | Detected by differential/security tests |
| 16 | Missing ownerId/resource.status needed for evaluation | Does not auto-Permit; errors handled per policy |
| 17 | Admin activates the same version twice | Does not corrupt state; clear idempotency handling |
| 18 | Two publishers activate competing versions concurrently | Compare-and-set or transaction prevents silent overwrite |
| 19 | PDP receives artifact with wrong hash/signature | Faulty artifact not loaded |
| 20 | PDP-1 on v13, PDP-2 on v12 | Monitoring detects drift and triggers mitigation strategy |
| 21 | Policy store unavailable | Does not fail open; handles last-known-good per contract |
| 22 | Rollback v13 to v12 | Valid artifact activated, audited, and PDPs updated |
| 23 | User without rollback permission attempts rollback | Deny |
| 24 | Policy changes while decision cache holds old Permit | Cache/invalidation does not exceed permission effectiveness policy |
| 25 | Detail API uses v13 while export uses v12 | Integration test catches inconsistency |
| 26 | Policy Denies, yet API runs UPDATE before asking PDP | Test fails due to unauthorized side effect |
| 27 | Audit on publish | Records actor, version, scope, approval, diff/hash, timestamp |
| 28 | Audit on request denial | Includes actual policyVersion used to explain decision |
| 29 | CI workload authorized only for staging calls production | Deny by environment |
| 30 | User's policy:publish permission revoked | Subsequent requests cannot publish beyond allowed grace bounds |

**Verification checks** should not stop at PASS/FAIL in policy test suites. In integration tests, inspect **HTTP status, read resources, DB changes, background jobs, exported files, and audits**. In PAP tests, also verify **active version, immutable artifacts, approval history, and which version each PDP loaded**.

## 13. Auditing and Observing PAP

PAP is an area capable of **changing permissions for many users**, so administrative actions must be traceable. PAP audits should be separate from PDP/PEP runtime decision audits, linked via policyId/version.

| Activity | Data to Record | What to Avoid |
|---|---|---|
| Create/edit draft | Actor, policyId, version, scope, timestamp, diff/hash | Do not log credentials or unnecessary secrets |
| Policy testing | Test suite, pass/fail, artifact hash | Do not put sensitive customer data into test logs |
| Review and approve | Approver, content/hash, timestamp, conditions | Do not rely solely on a client-supplied approved flag |
| Publish/activate | Publisher, environment, tenant, oldVersion, newVersion | Do not lose history during rollback |
| Load at PDP | PDP identity, loadedVersion, verification result, timestamp | Do not report synced if only one PDP received it |
| Decision at PEP/PDP | Principal, action, resource, tenant, decision, policyVersion | Do not expose out-of-scope resource contents |

Example audit record for publish:

~~~json
{
  "eventType": "policy.activation",
  "actorId": "publisher-svc",
  "policyId": "invoice-approval",
  "scope": "production/T-ALPHA",
  "previousVersion": "v12",
  "newVersion": "v13",
  "approvalId": "approval-883",
  "contentHashVerified": true,
  "decision": "ACCEPTED",
  "requestId": "req-ae61"
}
~~~

**ACCEPTED** here may merely indicate the active pointer swap was accepted. Deployment events should also track **LOADED** status per PDP. Never claim "the policy is effective everywhere" solely because PAP returned success.

### 13.1. Useful Metrics to Monitor

- Percentage of PDPs that have loaded the correct active version;
- Latency from publish to PDP version adoption;
- Number of PDPs running stale, faulty, or unverified artifacts;
- Number of Denied/Indeterminate requests after a policy change;
- Decision divergence between active version and shadow version;
- Policy loading error rates, PIP errors, and authorization check failures;
- Number of rollbacks, failed publishes, and emergency changes.

A spike in Denies after publishing may mean the new policy is working as intended or is mistakenly blocking legitimate users. Cross-check against the expected matrix and operational telemetry.

## 14. Common Mistakes When Designing a PAP

### Mistake 1: Allowing Direct Production Policy Edits Without Versioning

Operators edit rules in the UI and PDPs receive differing content without immutable artifacts. When failures occur, it is impossible to pinpoint which exact policy produced a decision. **Fix:** Versioning, content verification, approvals, audits, and clear rollback mechanisms.

### Mistake 2: Granting Global PAP Admin Rights to Every Tenant Admin

A tenant admin can author policies granting read access to other tenants' data. **Fix:** Scope policy:write/approve/publish by tenant, environment, and policy group; keep global guardrails controlled by authoritative teams.

### Mistake 3: Treating Syntactically Valid Policy as Correct

A rule **Allow role=Manager** may be syntactically valid yet omit sameTenant or resource.status conditions. **Fix:** Semantic tests, Deny/Permit tests, impact diff reviews, and integration testing.

### Mistake 4: Managing Only Permit Rules While Neglecting Deny and Combining

A high-privilege Permit rule may inadvertently override a deny condition. **Fix:** Explicitly specify target, effect, default deny, combining algorithm, ordering/precedence, and error handling.

### Mistake 5: Updating Active Version Without Verifying PDP Uptake

PAP reports "published", while some PDPs still run an old version and continue permitting a newly banned action. **Fix:** Distinguish active/loaded/evaluated versions; monitor drift and define response strategies.

### Mistake 6: Changing Policy While Holding Cached Permits Too Long

A user has permissions revoked or a new Deny rule is published, yet caches still return Allow. **Fix:** TTL and invalidation policies by version/resource/tenant, keeping effective windows aligned with risk levels.

### Mistake 7: Mixing Policies with Client-Supplied Attributes

A policy checks **resource.tenantId**, yet the API lets clients self-assert tenantId without DB verification. **Fix:** PIP or the server must supply trusted data and check consistency between resource and principal; PAP documents attribute provenance and semantics.

### Mistake 8: Using Experimental Policies for Live Decisions

Shadow policy v14 accidentally influences PEP despite lacking approval. **Fix:** Strictly separate observational shadow decisions from active enforcement decisions.

### Mistake 9: Policy Deployment Workers Holding Over-Scoped Permissions

A staging CI runner shares a service account with production and can publish any policy. **Fix:** Dedicated workload identities, least privilege, environment constraints, approved artifacts, and auditing.

### Mistake 10: Failing to Control Sensitive Information in Audits

Audits log tokens, passwords, or document contents for "debugging convenience". **Fix:** Log only identifiers, hashes, versions, decisions, and necessary metadata; restrict audit read access.

## 15. Practical Exercise: Designing a PAP for Two Tenants

A SaaS platform has tenants **T-ALPHA** and **T-BETA**. Each tenant has an **InvoiceApprover** role, with different rules:

- T-ALPHA lets authorized users approve pending invoices, unless they are the creator.
- T-BETA additionally requires attribute **reviewLevel=senior**.
- Both tenants are prohibited from reading or approving invoices of another tenant.
- Suspended accounts cannot perform actions.
- Tenant admins may edit tenant-specific rules but must not alter platform-wide protective policies.

**Requirements:**

1. Classify which rules are global guardrails and which belong in tenant policies.
2. Identify required PAP administrative actions for Author, Reviewer, and Publisher.
3. Propose minimal metadata for a policy release artifact.
4. Explain how to validate a change from **reviewLevel=senior** to **reviewLevel=any** in T-BETA.
5. Describe how to detect a PDP running a stale version.
6. Propose tests for approving cross-tenant invoices and self-approval cases.

### Suggested Solution

**1. Policy Scope.** Global guardrails should enforce **sameTenant**, active account checks, and rules no tenant may bypass. T-ALPHA has a Permit rule for users holding approve permission on pending invoices, excluding the creator. T-BETA adds the **reviewLevel=senior** requirement. All policies must obey a combining mechanism that preserves global Denies.

**2. PAP Permissions.** Authors have **policy:draft** for assigned tenants; Reviewers have **policy:approve** within the proper scope; Publishers have **policy:publish** for the target environment/tenant. Approvers can be required to differ from authors.

**3. Metadata.** At minimum: policyId, version, scope/tenant/environment, owner, schema version, contentHash, test/approval status, approver, timestamp, and active pointer.

**4. Evaluating Privilege Expansion.** Run diff tests over simulated inputs spanning multiple reviewLevels; identify Deny → Permit shifts, who gains new rights, and whether global guardrails could be breached. Changes must be reviewed and released under a new version without mutating old artifacts.

**5. Version Drift.** PAP stores the desired active version, while PDPs report loaded/evaluated versions. Monitor mismatches and propagation lag; alert when thresholds are exceeded.

**6. Deny Tests.** An InvoiceApprover in T-ALPHA trying to approve a T-BETA invoice must be denied. A pending-invoice creator who also holds Approver in the same tenant must also be denied. The API must not update the invoice or enqueue jobs prior to receiving the final Permit.

## 16. Checklist for Implementing a Policy Administration Point

- [ ] Define what policies PAP manages, who owns them, and what they protect.
- [ ] Clearly separate PAP, PDP, PEP, PIP, policy store, and attribute sources.
- [ ] Policies express subject, action, resource, context, and tenant scope.
- [ ] Rules specify target/effect/conditions; default deny and combining algorithm are explicitly defined.
- [ ] Changes pass through draft, validation, test, review, approve, and publish.
- [ ] Artifacts are immutable with version/hash; approval binds to exact tested content.
- [ ] Permissions policy:read/draft/approve/publish/rollback are least-privilege and scoped.
- [ ] Tenant admins cannot widen permissions beyond global guardrails.
- [ ] Publishing pipelines/workers have distinct workload identities and environment-appropriate permissions.
- [ ] Publish/activate uses concurrency controls, transaction/outbox, and auditing.
- [ ] PDPs verify artifacts before use and expose loaded/evaluated policyVersion.
- [ ] Caching, policy updates, and permission revocation have bounded effectiveness windows.
- [ ] Policy store/PIP/PDP errors never convert into unintended Permits.
- [ ] Unit, differential, integration, E2E, and rollout tests cover object/tenant-level permissions.
- [ ] Monitoring covers version drift, anomalous decisions, and controlled rollback paths.
- [ ] Audits are complete and traceable without leaking tokens or sensitive data.

## Key Takeaways

**Policy Administration Point (PAP) governs the lifecycle of authorization policies:** authoring and updating rules, validating, approving, versioning, publishing, and monitoring. PAP delivers **trustworthy rules** to PDP, while PIP supplies **attributes**, PDP evaluates **subject – action – resource – context**, and PEP enforces decisions on the server. Sound policies must be governed within proper RBAC/ABAC, object-level, and tenant scopes; every change requires testing, auditing, versioning, and error-handling plans for distribution and evaluation failures.
