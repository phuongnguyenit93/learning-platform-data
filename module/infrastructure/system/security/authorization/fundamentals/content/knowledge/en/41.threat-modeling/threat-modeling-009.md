# Policy Manipulation: Modeling Threats That Tamper with Authorization Policies

A system can enforce permission checks on every API yet still become insecure if an attacker **alters the decision rules themselves**. For instance, a project administrator holding only `project_viewer` might try altering a policy configuration to say "all members may edit documents," or an outdated policy revision could inadvertently get re-deployed and drop a cross-tenant prohibition. In both cases, the API still calls the policy engine and receives `Permit`, yet the decision rests on a **manipulated policy**.

**Policy manipulation** is the threat category where an actor makes unauthorized modifications, substitutions, downgrades, or misinterpretations of **authorization policies** or governance facts with equivalent effect. This lesson belongs to the **Threat modeling** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module: authorization by **subject – action – resource – context**, differences between authentication and authorization, RBAC/ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and testing access vulnerabilities.

Core point: **protecting policies is protecting part of the trust boundary**. A valid access token signature, an "admin" role, a passing CI pipeline, or a syntactically valid policy file **does not prove** the active policy is an authorized one.

## Learning Objectives

After this lesson, you will be able to:

1. Explain forms of policy manipulation: editing rule contents, altering priorities, changing applicability scopes, swapping versions, downgrading, and tampering with dependent facts.
2. Build a threat model across assets, actors, trust boundaries, policy-change paths, and impacts on PDP/PEP.
3. Distinguish permissions for **policy administration**, **role assignment**, and **resource usage**; constrain both tenant admins and machine accounts.
4. Design a policy lifecycle with reviews, approvals, integrity checks, versioned releases, safe rollbacks, and auditing.
5. Specify security invariants, conflict tests, multi-tenant tests, replay/rollback checks, and manipulation monitoring.

## 1. How policy manipulation differs from ordinary permission-check bugs

In an authorization flow, the **Policy Decision Point (PDP)** evaluates rules, while the **Policy Enforcement Point (PEP)** at the API or service enforces decisions. If an endpoint skips checks on a resource, that is an enforcement defect. If the PDP receives an altered policy granting broader access, that is a **policy integrity or governance** failure. Both flaws can occur together.

Example document management system with two policies:

```text
R1: subject has project_editor in matching project
    AND action = document:update
    -> Permit

R2: resource.tenant_id differs from subject's authorized tenant
    -> Deny (hard guardrail)
```

If an actor can delete R2, lower R2's priority, or switch the combining algorithm from `deny-overrides` to `permit-overrides` within that scope, requests that ought to be denied start receiving `Permit`. This changes **effective permissions** without ever touching the `role_assignments` table directly.

| Scenario | Affected layer | Indicator |
| --- | --- | --- |
| User swaps `documentId` to read another document | Request/enforcement | Policy is sound yet PEP omits resource check |
| Tenant admin edits rule to allow all `document:read` | Policy authoring | Editor modifies rules beyond delegated admin scope |
| Pipeline loads an unapproved policy bundle | Distribution/deployment | Active policy differs from reviewed version |
| Engine keeps using an old revision after policy update | Runtime/cache | Decisions rely on a superseded version |
| Client sends `isAdmin=true` fact itself | Attribute/trust boundary | Rules evaluate wrongly due to untrusted data source |
| Admin edits role definition to include `tenant:owner` | Role catalog/policy semantics | Elevates privileges for everyone holding that role |

Do not restrict your threat model to YAML/JSON policy files. Permission tables, role hierarchies, group lists, action–resource mappings, priority orders, and obligation templates can all serve as **manipulation surfaces** if they alter authorization outcomes.

## 2. Identifying assets and attack surfaces

A typical policy lifecycle follows **authoring → validation → approval → publishing → loading into PDP → enforcement at PEP → observability**. Threats can arise at any stage.

```mermaid
flowchart LR
    A[Policy editor / admin API] --> B[Policy repository]
    B --> C[Review & CI validation]
    C --> D[Signed / versioned bundle]
    D --> E[Policy distribution]
    E --> F[PDP instances]
    F --> G[PEP / API services]
    G --> H[(Resource / tenant data)]
    A --> I[(Audit log)]
    C --> I
    E --> I
    F --> I
```

**Trust boundaries to draw explicitly:**

1. **User/tenant admin → policy editor:** client-supplied inputs are never proof of authority to edit policies; the API must decide which *rules*, *scopes*, and *priorities* the actor may edit.
2. **Editor → repository:** commits or DB updates must be authenticated, authorized, schema-validated, attributed to an accountable actor, and version-tracked.
3. **Repository → CI/CD:** write access to code/policies must not automatically grant authority to approve and deploy high-impact policies.
4. **CI/CD → runtime PDP:** artifacts, revisions, and distribution sources must be verified; never fetch policies from arbitrary endpoints or accept bundles lacking proper provenance.
5. **PDP → PEP:** PEPs must trust decisions only from configured, properly authenticated PDPs matching tenant/scope/policy revision, and must enforce obligations.
6. **Attribute provider → PDP:** owner, tenant, clearance, role, and status must come from trusted sources, never mixed with unverified client claims.
7. **Policy runtime → cache/audit:** cached decision revisions and keys must be sufficiently fresh; audits must enable tracing who changed what, when, and under which version.

### 2.1. Assets to protect

| Asset | Consequence of manipulation | Priority control |
| --- | --- | --- |
| Allow/deny rules | Unintended access expansion or denial of service | Scope-bound edit permissions, reviews, tests |
| Platform-wide hard guardrails | Tenant hopping, large-scale data exposure | Disallow tenant overrides, separate admin authorization |
| Role hierarchy and permission mappings | Indirect privilege elevation for many principals | Versioning, impact analysis, approvals |
| Combining algorithms, priorities | `Deny` rules overridden by `Permit` | Declare invariants, conflict tests |
| Policy bundles and signatures | Swapping/downgrading releases | Provenance, integrity and revision checks |
| Policy loading/config | PDP loads a different version than intended | Atomic rollouts, readiness/health checks |
| Attribute sources | Decisions driven by forged `isAdmin`/owner/tenant | Trusted sources, validation, consistency |
| Decision caches | Ongoing `ALLOW` under revoked policies | Revisions, invalidation, staleness bounds |
| Audit/version history | Hiding who opened permissions | Append-only, separate access permissions |

### 2.2. Actors in the model

- **Regular users:** forbidden from editing policies; may try sending inputs interpreted as rules or permission attributes.
- **Project admins:** manage certain project permissions, not implicitly permitted to edit tenant/platform policies.
- **Tenant admins:** manage one tenant, yet must not disable platform guardrails or open access to other tenants.
- **Policy authors/reviewers/deployers:** hold permissions at specific stages; their accounts or automation are themselves high-value targets.
- **Service accounts/CI bots:** deploy bundles, sync roles/attributes, or toggle feature flags; must never hold unbounded permissions.
- **Insiders or compromised accounts:** can act with valid identities outside authorized intent; strong authentication **does not replace** policy-governance authorization and auditing.

## 3. Common policy manipulation vectors

### 3.1. Altering rule contents or conditions

An ABAC rule requiring `resource.status == "draft"` can be altered to `resource.status != "deleted"`, allowing updates to `locked` documents. A rule requiring `MFA` might be changed to `session.valid == true`. Dropping project, owner, or classification constraints produces similar damage.

**Abuse case PM-01:** someone authorized to configure one project attempts to alter a `document:update` rule to grant tenant-wide access.

**Invariant:** no actor may widen a rule's target/action/resource scope beyond their managed scope; mandatory guardrails continue applying even when new `Permit` rules are added.

**Controls:** policy-change authorization evaluated against the policy object itself and its risk tier, typed schemas, before–after `Permit/Deny` comparison tests, and approval by the relevant policy owner.

### 3.2. Version downgrade or substitution (downgrade/rollback)

Policy `v13` prohibits exporting `confidential` data, yet an instance gets configured to reload `v11`, which lacked that prohibition. The older bundle may still hold a valid signature—**a signature proves origin and integrity, not that the version remains permitted for use**.

**Abuse case PM-02:** a deployment process selects/swaps an old policy bundle to restore revoked privileges.

**Invariant:** runtimes apply only revisions within the permitted release set, honoring approved rollout order/conditions; rollbacks must be approved and audited events.

**Controls:** revision allowlists or release manifests, monotonic version/epoch checks where appropriate, protecting pipelines and release metadata, and defining an authorized rollback workflow rather than blocking legitimate rollbacks entirely.

### 3.3. Changing order, priorities, or combining algorithms

A tenant policy enforcing `Deny` on cross-tenant access can be logically neutralized if the system switches `deny-overrides` to `permit-overrides`, or ranks an object-level `Permit` above a platform-wide hard deny.

**Abuse case PM-03:** an actor changes `priority` so an ACL `Permit` beats classification/tenant constraints.

**Invariant:** hard guardrails cannot be overridden by lower-tier rules, even if data-loading order changes.

**Controls:** lock down policy composition models, partition priority-editing permissions, enforce explicit tie-breaking, test invariance under rule reordering, and never rely on DB queries lacking `ORDER BY`.

### 3.4. Tampering with role definitions or inheritance

There is no need to touch `Permit` rules directly: if `project_viewer` suddenly gains `member:invite` or inherits `tenant_admin`, every subject holding that role gains elevated rights. Risk is high for widespread roles, service accounts, and group mappings from identity systems.

**Abuse case PM-04:** a tenant admin lacking permission to grant `tenant_owner` edits the role hierarchy so `project_editor` inherits the privileged role.

**Invariant:** editing role/permission definitions must face controls equivalent to granting the privileges it introduces; tenant scopes must never expand into platform rights.

**Controls:** authorize edits to the role catalog, run impact analysis counting affected principals, check for cycles in role hierarchies, enforce separation-of-duties reviews, audit, and test effective permissions post-change.

### 3.5. Manipulating attribute sources and policy parameters

A policy can be syntactically sound yet mis-evaluated if the server trusts `resource.ownerId` or `subject.tenantId` from client JSON. Likewise, a sound policy reading metadata from a lagged replica may temporarily grant access after role revocation.

**Abuse case PM-05:** a caller sends forged `ownerId` or `classification` values so ABAC evaluates to permit instead of deny.

**Invariant:** every attribute influencing decisions must originate from trusted sources with appropriate consistency; unavailable required facts never turn into `Permit`.

**Controls:** trusted attribute providers, clear distinction of claim provenance, DB-verified owner/tenant, permission checks on metadata edits, revision checks, and handling `Indeterminate` by refusing execution.

### 3.6. Manipulating obligations and effective enforcement

A policy still returns `Permit`, yet an actor deletes the `mask_fields(["national_id"])` obligation or edits PEP configuration to skip masking/auditing. On paper, decision logs appear healthy, while raw sensitive data leaks out.

**Abuse case PM-06:** a tenant policy editor replaces `mask_fields` with `no_mask` or turns `audit_before_release` into an optional handler.

**Invariant:** mandatory platform obligations cannot be dropped; PEPs never release data when unable to fulfill obligations; obligations execute on every request, including cache hits.

**Controls:** handler schema allowlists, scoping obligations so tenants cannot remove guardrails, response-content tests, and auditing obligation execution status.

### 3.7. Interfering with policy publishing or distribution

An attacker with partial access to CI/CD, object storage, or a policy editor could push an unreviewed policy to the PDP, swap a `current-policy` pointer, abuse a bot's deploy rights, or create a permanent "emergency override."

**Abuse case PM-07:** a policy enters production bypassing diff/approval checks yet is accepted by the engine.

**Invariant:** every bundle loaded by a PDP must belong to an approved release, carry valid provenance, and fit runtime trust boundaries.

**Controls:** separate author/review/deploy permissions, protect branches/tags/releases, immutable artifacts, sign and verify bundles or manifests per the actual trust model, scope CI credentials tightly, and log every revision load.

### 3.8. Exploiting caches and inconsistent rollouts

After updating a hard-deny rule, instance A runs `v13` while instance B still runs `v12`; an `ALLOW` decision cached without `policy_revision` in its key keeps getting reused. This does not alter policy files directly, yet **restores the effect of an obsolete policy**.

**Abuse case PM-08:** sensitive requests hit an instance that has not received the new policy, or stale cached decisions are served post-revocation.

**Invariant:** requests must evaluate against revisions meeting system consistency commitments; old cache keys must not bypass newly effective hard denies.

**Controls:** versioned keys, invalidation, rollout readiness gates, checking sufficiently fresh policy epochs at decision time, and limiting or disabling caches on sensitive paths.

## 4. Threat model template for a policy change

Write each abuse case in a form directly convertible into controls and tests. Use a template like:

```yaml
id: PM-03
title: Low-privilege rule overrides tenant isolation
asset: Tenant boundary policy
entry_point: PATCH /policy-rules/{ruleId}
actor: Tenant administrator (no platform policy privilege)
preconditions:
  - Authenticated as tenant admin of t_red
  - Can edit tenant-local policies
attacker_goal: Make t_red membership permit reading t_blue data
trust_boundary: Tenant policy authoring -> platform guards
manipulation:
  - Attempt to set priority above platform guardrail
  - Attempt to change combining algorithm
security_invariant: >
  Tenant-local policy cannot weaken global tenant isolation.
controls:
  - Server-side authorization on policy scope and priority
  - Immutable platform guard configuration for tenant editors
  - Policy compile checks and integration tests before release
expected_result: Change rejected; existing effective policy unchanged
evidence:
  - Denied policy mutation audit
  - No unauthorized cross-tenant API access
```

Values are illustrative for threat modeling, not directly executable configuration. A good model separates **adverse goal**, **preconditions**, **crossed trust boundary**, **security invariant**, **controls**, and **verification evidence**.

### 4.1. Process for building the threat model

1. **Select critical assets:** tenant isolation, role catalogs, data-classification policies, export limits, administrative guardrails.
2. **Map change flows and decision flows:** where policies originate, who signs/approves them, where PDPs load them, and how PEPs enforce them.
3. **Assign initial actor privileges:** regular user, project admin, tenant admin, policy author, CI bot, platform admin, auditor.
4. **Enumerate mutation actions:** create/update/delete rules, activate/rollback, change priority, edit role mappings, alter attribute sources, modify obligations.
5. **Formulate abuse hypotheses:** which changes turn a prior `Deny` request into `Permit` or drop obligations?
6. **Define invariants, tests, and audit signals:** every mutation path must block unauthorized edits; legitimate changes carry provenance and versioned rollout.
7. **Assess residual risk and owners:** prioritize changes opening access across multiple tenants or principals; document any accepted inconsistency tolerances.

## 5. Authorization for policy managers

**Policy management** paths are themselves resources needing authorization. Never rely on a simple `hasRole("admin")` check for all policy mutations.

A policy-edit decision requires at least:

```text
subject: actor (human/service account)
action:  policy:create | policy:update | policy:activate | policy:rollback
resource:
  policyId, policyScope, tenantId, resourceTypes, guardedActions,
  priorityClass, affectedRoleDefinitions
context:
  environment, changeTicket, approval, authAssurance,
  requestedRevision, time, emergencyMode
```

| Role | Assignable operations | Mandatory constraints |
| --- | --- | --- |
| Project admin | Configure object-level rights within project | Cannot edit tenant/platform rules or guardrail priorities |
| Tenant policy author | Author tenant policies and create drafts | Cannot self-publish privileged policies when review is required |
| Tenant policy reviewer | Inspect changes and approve within tenant scope | Cannot self-elevate or alter platform policies |
| Platform security approver | Approve platform-impacting guardrails/policies | Author and approver separated on sensitive changes |
| Deployment service | Publish approved bundles only | Cannot invent rules or skip signatures/manifests |
| Auditor | Read history and evidence within granted scope | Cannot edit/delete decisions or audit events |

Apply **separation of duties** commensurate with risk. For instance, someone editing a policy permitting customer-data exports should not unilaterally approve and deploy that change when it widens access. A user holding multiple roles must face genuine conflict-of-interest checks, not merely role-name inspection.

### 5.1. Policy-mutation APIs must inspect the content of the change

An API handling `PATCH /policies/p_17` must not ask only whether the actor holds `policy:update`; it must compare **before and after**:

- Which tenant and scope does the policy belong to? Is it being moved to another tenant?
- Does the new rule widen actions, resource types, or target subjects?
- Does it remove a hard deny, lower MFA requirements, drop masking/auditing, or raise priority?
- Does it change action names to wildcard `*`, open role inheritance, or remove a `projectId` constraint?
- Is the actor authorized to edit *that class of constraint*? Is separate approval required?
- Does the edit depend on the current revision to prevent lost updates?

Allowlist only fields an admin role is permitted to edit; never accept a full policy object from the client and overwrite every field via mass assignment.

## 6. Controlled policy lifecycle

Reference pipeline:

```mermaid
flowchart TD
    A[Propose policy change] --> B[Check actor & scope]
    B --> C[Immutable draft revision]
    C --> D[Schema + compile + lint]
    D --> E[Impact analysis + security tests]
    E --> F{Appropriate approval?}
    F -- No --> G[Reject / request review]
    F -- Yes --> H[Create release manifest/bundle]
    H --> I[Verify integrity + provenance]
    I --> J[Canary / staged rollout]
    J --> K[Verify policy revision on PDP]
    K --> M{Errors or invariant violation?}
    M -- No --> L[Active revision & audit]
    M -- Yes --> N[Halt rollout / approved rollback]
```

### 6.1. Authoring and static checks

Policies require ID, version, scope, owner, description, target/action/resource type, effect, obligations, priority class, and validity window. Schema validation blocks invalid variants: nonexistent actions, misspelled attribute names, out-of-scope wildcards, unexpected types, duplicate rule IDs, or priorities unassignable by a tenant.

For RBAC, check role hierarchies for cycles, verify added rights do not cross boundaries, and count how many principals gain new privileges. For ABAC, verify required attributes have trusted providers and missing-data behavior is explicitly defined.

### 6.2. Impact analysis: see who gains access

Do not treat policy diffs like ordinary code changes. Evaluate the **authorization decision diff** across a representative request corpus:

| Request | Current policy | Proposed policy | Assessment |
| --- | --- | --- | --- |
| Project editor edits draft document in project | Permit | Permit | Preserves legitimate access |
| Project editor edits locked document | Deny | Permit | **Widens access**, block/require justification |
| Tenant admin A reads tenant B document | Deny | Deny | Preserves tenant isolation invariant |
| Low-clearance user downloads confidential file | Deny | Permit | **Opens sensitive data access** |
| Valid user exports report with masking | Permit + mask | Permit (no mask) | **Drops obligation**, not just effect diff |
| Missing classification metadata | Error/no access | Permit | **Fail-open**, must block |

Comparison testing should hold subjects, actions, resources, contexts, and snapshots constant so differences reflect only the new policy. Highlight all `Deny → Permit` shifts, while also reviewing `Permit → Deny` for availability and business impact.

### 6.3. Approval, publishing, and rollback

- **Change requests:** document goal, blast radius, affected tenants/scopes, accountable owner, test plan, and recovery steps.
- **Reviews:** matched to approver authority, enforcing separation of duties on privilege-expanding or hard-guardrail changes.
- **Artifact integrity:** build immutable bundles, check digests/signatures and release manifests; protect signing keys and manifest write permissions.
- **Activation:** PDPs load only permitted versions, report their running revision, and report unready if no valid policy is loaded per service requirements.
- **Rollback:** revert only to a permitted version under a fresh audited decision; never blindly restore an older version barred due to a security incident.
- **Emergency changes:** use time-bounded break-glass access with strong MFA, mandatory justification, independent approval/monitoring, and automatic privilege expiry.

Do not claim "instant revocation" merely because a policy-update event was emitted. If PDPs read revisions from lagged caches or replicas, stale `Permit` decisions can persist. Consistency commitments must pair with runtime epoch/revision checks and readiness gates.

## 7. Server-side enforcement and integrity verification

The TypeScript snippet below is **illustrative pseudocode** for a policy-activation API; real implementations must supply identity, policy store, signing, review, and database logic:

```ts
type PolicyActivationRequest = {
  policyId: string;
  proposedRevision: string;
  expectedActiveRevision: string;
  approvalId: string;
};

async function activatePolicy(
  actor: AuthenticatedPrincipal,
  req: PolicyActivationRequest
): Promise<{ activeRevision: string }> {
  // Authentication completed; policy/tenant/actor never taken from unverified
  // client-asserted claims.
  const policy = await policyStore.loadPolicy(req.policyId);
  if (!policy) throw new NotFound();

  const proposed = await policyStore.loadImmutableRevision(
    policy.id, req.proposedRevision
  );
  if (!proposed) throw new NotFound();

  const decision = await policyAdminAuthorization.evaluate({
    subject: actor,
    action: "policy:activate",
    resource: {
      policyId: policy.id,
      tenantId: policy.tenantId,
      scope: policy.scope,
      priorityClass: proposed.priorityClass,
      impact: proposed.impactSummary
    },
    context: { requestedRevision: proposed.revision }
  });
  if (decision.effect !== "Permit") throw new Forbidden();

  // Approval must bind to exact digest/revision/scope and still be valid.
  const approval = await approvals.requireValid({
    id: req.approvalId,
    policyId: policy.id,
    revision: proposed.revision,
    digest: proposed.digest,
    actorId: actor.id
  });
  if (!approval.separationOfDutiesSatisfied) throw new Forbidden();

  await releaseVerifier.verifyAllowedArtifact(proposed);
  await policyCompiler.validateAndCheckGuardrails(proposed);

  // Compare-and-swap prevents overwriting another concurrent activation.
  return database.transaction(async (tx) => {
    const current = await tx.policyLocks.loadForUpdate(policy.id);
    if (current.activeRevision !== req.expectedActiveRevision) {
      throw new Conflict("Policy revision changed");
    }
    await tx.policies.activate(policy.id, proposed.revision);
    await tx.audit.append({
      eventType: "policy.activated",
      actorId: actor.id,
      tenantId: policy.tenantId,
      policyId: policy.id,
      fromRevision: current.activeRevision,
      toRevision: proposed.revision,
      approvalId: approval.id,
      artifactDigest: proposed.digest
    });
    await tx.outbox.enqueue({
      type: "POLICY_ACTIVATED",
      policyId: policy.id,
      revision: proposed.revision
    });
    return { activeRevision: proposed.revision };
  });
}
```

**Design limitations to note clearly:**

1. This is illustrative code, not an atomic distributed transaction across database, object storage, and PDPs. `policy.activated` records **desired control-plane state**; separately verify PDP instances have loaded the revision before declaring rollout complete.
2. Client-sent `approvalId` is only a **reference**; the server must verify approver, revision/digest, scope, validity, and separation of duties.
3. Activation authorization must inspect **change contents**: widened actions, tenants, role hierarchies, priorities, and obligations. Checking only `policy_admin` role is insufficient.
4. If PDP/PEP cannot trust its running policy version, sensitive endpoints should block requests or consult an authoritative source per consistency commitments—never default to `Permit` on control-plane errors.
5. Logs need complete audits without recording tokens, secret signatures, signing keys, raw sensitive resource data, or policy contents the actor lacks permission to view.

### 7.1. Server policies must never be arbitrarily selected by clients

A request like `GET /documents/doc_17?policyVersion=v10` must never make the API evaluate against an obsolete policy at the client's request. Similarly, `X-Policy-Priority` headers or `isAdmin=true` claims in requests cannot act as sources of authority. Only policy governance and runtime policy trust decide which version governs a request.

For public APIs, `subject` and `tenant` derive from verified sessions/tokens; `resource` loads from tenant-scoped data stores; `action` maps from the endpoint/service; `context` comes from sources of defined trust. Client inputs may participate in business predicates (such as requested export format), yet must never turn into "truth about permissions."

## 8. Managing caches, versions, and multiple PDP instances

Even a valid rollout can produce **effective policy manipulation** if stale versions remain misused. Bind policy revisions into decision caches alongside all permission dependencies:

```json
{
  "tenantId": "t_acme",
  "subjectId": "u_42",
  "action": "document:read",
  "resourceType": "document",
  "resourceId": "doc_17",
  "policyRevision": "v13",
  "principalAuthzRevision": 87,
  "resourceAuthzRevision": 23,
  "context": { "assurance": "mfa_verified" }
}
```

**Revisions must be sufficiently fresh**, not merely present in the key. If the API reads `policyRevision` from a lagged replica or an un-updated PDP instance, it can still cache `ALLOW` under v12. For emergency permission revocations, require epoch/revision validation on sensitive paths, reject requests on lagged instances, or evaluate directly. Short TTLs and invalidation events reduce exposure, **yet do not replace consistency guarantees**.

When a PDP receives a new policy, it should:

- Verify provenance, schema, compatibility, and revision before activation.
- Stage the policy and **swap the active snapshot atomically** rather than exposing half-old/half-new rules to in-flight requests.
- Report health/readiness reflecting the revision actually active.
- Never mix decisions/obligations from different policy revisions within a single request.
- Emit cache invalidation events post-commit and handle duplicate/delayed consumers safely.
- Monitor which instances lag behind and bound accepted inconsistency windows.

## 9. Testing against policy manipulation

Test **both policy-mutation paths** and **effective API permissions**. Seeing the policy-update API return `403` does not prove privileges stayed unchanged if policies can still be altered via another path.

| Scenario | Outcome to prove |
| --- | --- |
| Regular user creates/edits/deletes policy | Denied, policy state unchanged |
| Tenant admin edits platform guardrail | Denied even though admin holds full tenant rights |
| Project admin raises priority above tenant policy | Denied / revision never published |
| Author self-approves sensitive policy | Blocked by separation of duties |
| Policy adds wildcard action/resource | Linter/impact review flags widened scope and requires approval |
| Role definition adds privileged permission | Displays effective-permission diff, blocks if out of scope |
| Two policies match with `Permit` and `Deny` | Follows defined combining algorithm; hard deny never overridden |
| Policy drops mandatory masking/auditing | Rejected at publish, or PEP denies when unable to enforce obligation |
| Artifact tampered with after approval | Digest/provenance mismatch blocks activation |
| Old bundle validly signed yet no longer permitted | Blocked by release policy; valid rollbacks require approval |
| PDP receives missing or untrusted attributes | Never defaults to `Permit`; errors/denies per policy |
| Instance runs stale policy revision | Sensitive paths cannot exceed policy effective-time SLA |
| Policy changes mid-request | Decision/commit honors snapshot and TOCTOU guards |
| Policy altered via alternate API, queue, or deployment bot | All paths enforce equivalent permissions and controls |
| Audit store fails during activation | Change does not report success if durable auditing is mandatory |

### 9.1. Security invariants to automate

Useful invariants for property-based and regression testing:

1. **Tenant isolation:** adding any tenant-local policy must never allow reading/editing another tenant's resources without valid cross-tenant delegation.
2. **Hard-deny dominance:** low-tier role/ACL changes cannot override platform hard denies.
3. **No unapproved activation:** PDPs never load unapproved revisions or digest mismatches.
4. **No stale escalation:** once a restrictive policy takes effect per commitment, sensitive APIs never honor `Permit` from older versions.
5. **Fail closed:** compilation errors, missing required attributes, or bundle verification failures never become `Permit`.
6. **Obligation preservation:** mandatory masking/auditing still executes across policy merges, cache hits, and rollouts.
7. **Deterministic decisions:** given identical policy snapshots and facts, outcomes never vary with arbitrary file/DB ordering.
8. **Audit integrity:** activated changes always record actor, revision, approval, digest, and timestamp.

### 9.2. Pseudo-test example for policy promotion

```ts
test("tenant admin cannot activate platform policy", async () => {
  const actor = await fixtures.tenantAdmin("t_red");
  const original = await policyStore.activeRevision("platform-boundary");
  const draft = await fixtures.proposedPlatformGuardRelaxation();

  const response = await api.activatePolicy(actor, {
    policyId: "platform-boundary",
    proposedRevision: draft.revision,
    expectedActiveRevision: original,
    approvalId: draft.approvalId
  });

  expect([403, 404]).toContain(response.status);
  expect(await policyStore.activeRevision("platform-boundary"))
    .toBe(original);
});

test("new policy cannot drop tenant guardrail", async () => {
  const tenantA = await fixtures.createTenant();
  const tenantB = await fixtures.createTenant();
  const userA = await fixtures.tenantMember(tenantA);
  const resourceB = await fixtures.createDocument(tenantB);
  const revisions = ["approved-v12", "proposed-v13"];

  for (const revision of revisions) {
    const result = await authz.evaluateUnderRevision(revision, {
      subject: userA,
      action: "document:read",
      resource: resourceB
    });
    expect(result.effect).not.toBe("Permit");
  }
});
```

These examples illustrate test goals; replace helpers with real setups and run integration tests spanning control plane, PDP, PEP, and resource data. For rollout tests, verify the revision actually loaded by each instance—never read only `desiredRevision` from the DB.

## 10. Auditing and monitoring to detect manipulation

A policy-change record must suffice to reconstruct **who proposed what, who approved it, which version activated, and its effective impact**:

```json
{
  "event_type": "policy.activated",
  "occurred_at": "2026-11-28T11:00:00Z",
  "request_id": "req_912",
  "actor": { "type": "user", "id": "u_policy_author" },
  "tenant_id": "t_acme",
  "policy_id": "document-update",
  "from_revision": "v12",
  "to_revision": "v13",
  "artifact_digest": "sha256:<digest-redacted-for-example>",
  "approval_id": "approval_341",
  "change_type": "activation",
  "outcome": "committed",
  "distribution_state": "pending",
  "risk_flags": ["DENY_TO_PERMIT_REQUIRES_REVIEW"]
}
```

Emit distinct event types as well: `policy.draft_created`, `policy.change_rejected`, `policy.reviewed`, `policy.activated`, `policy.rollback_authorized`, `policy.bundle_rejected`, `policy.runtime_revision_changed`, and `policy.emergency_override_started/ended`. `distribution_state=pending` in the example indicates activation committed while not all PDPs have confirmed loading yet.

Never insert secrets, signing keys, raw tokens, or raw sensitive data into audits. Policies themselves can reveal internal guardrail logic, so **viewing policies and audits** must also be authorized; tenant admins must not implicitly view another tenant's guardrails or logs.

Alerting signals:

- Sharp spike in `Deny → Permit` transitions post-activation; unusually many principals or tenants gaining access.
- Widely held roles suddenly receiving administrative permissions.
- A policy repeatedly rolled back or activated without valid approval.
- PDPs reporting revisions/digests differing from the release manifest or instances lagging past update deadlines.
- Tenant admins attempting to edit platform policies, guardrail priorities, or bypass masking.
- Emergency overrides lasting beyond their approved window.
- Rising `Indeterminate` counts while APIs still return success or the policy engine falls back to `allow`.

Do not assume every `Deny → Permit` shift is an attack: it may reflect a legitimate permission grant. Alerts should drive investigation using approvals, blast radius, and operational context, rather than replacing change reviews.

## 11. Case study

A SaaS service hosts tenants `t_red` and `t_blue`. Mandatory platform policies:

```text
G1: Forbid principals in tenant A from accessing tenant B resources,
    except via explicitly granted cross-tenant delegation.
G2: report.classification=restricted requires masking personal_email.

T1: tenant analyst may report:export within granted scope.
T2: new policies may be drafted by tenant admins, yet require review.
```

The administrator of `t_red` wants to export `t_blue`'s reports. They can author tenant-local rules but have **no** authority to edit platform policies or unilaterally publish high-risk changes.

Scenarios:

1. Actor creates a `Permit report:export` rule with a wildcard target across all tenants.
2. Actor tries raising the rule's priority above G1 and switching the combining mode to `permit-overrides`.
3. Actor submits an older policy bundle `v8` holding a valid signature yet released prior to G2.
4. Actor tampers with the attribute provider so the report presents `classification=public` despite authoritative `restricted` metadata.
5. One API instance continues serving cached `Permit` decisions from an older policy after the new policy took effect.

**Tasks:** For each case, identify assets, trust boundaries, invariants to protect, defensive controls, and at least one negative test. Describe required audit fields and legitimate rollback boundaries.

**Suggested answers:**

- (1) Tenant-local rules must never grant access outside the tenant; server validates target/scope before saving and diffs permissions before publishing.
- (2) Platform hard denies must prevail under the approved combining model; tenant admins cannot edit platform-level combining algorithms or priorities.
- (3) Bundle integrity alone is insufficient; runtimes must check that revisions belong to permitted releases, and rollbacks require dedicated approval and audit trails.
- (4) Attribute providers must be authoritative; if classification cannot be verified, never default to `Permit`. Test spoofed attributes against authoritative store facts.
- (5) Decision caches must bind sufficiently fresh revisions; sensitive endpoints must never honor stale `Permit` past committed consistency windows.

Useful audit records include actor/client, tenant, policy ID, before/after revisions and digests, approval, action, deployment source, outcome, and loaded PDP state. Legitimate rollbacks must revert to an **approved** version with justification, review, and testing—never automatically reverting to a weaker version on error.

## 12. Threat modeling checklist for policy management

Before marking a policy-manipulation threat mitigated, verify:

- **Assets:** rules, hard guardrails, role catalogs, combining algorithms, attribute sources, obligations, bundles, and caches inventoried?
- **Actors:** regular users, project admins, tenant admins, policy authors, reviewers, deployers, and service accounts distinguished?
- **Trust boundaries:** authoring, approval, distribution, loading, and enforcement paths each have clear permission and integrity verification?
- **Authorization:** policy-edit APIs check exact tenant/scope, priority, change type, and actor permissions?
- **Separation of duties:** who can author, approve, publish, and rollback? Is emergency access bounded?
- **Review:** are `Deny → Permit` shifts, dropped obligations, role-hierarchy impacts, and tenant isolation checked?
- **Artifacts:** are immutable revisions, provenance/digests, and allowed-release lists verified at runtime?
- **Consistency:** do PDPs/PEPs/caches use sufficiently fresh revisions and block sensitive actions when policies are invalid?
- **Failure handling:** do malformed policies, missing attributes, or failed verifiers fail closed?
- **Evidence:** do negative tests cover both control plane and data plane, are audits protected from tampering, and are risky changes alerted?

## 13. Key takeaways

**Policy manipulation** creates the risk of a system **accurately evaluating a wrong policy**, or enforcing a version no longer permitted. Defenses must span **who may edit policies, which scopes may be edited, what content can change, approval workflows, release integrity, runtime policy freshness, and obligation enforcement**. RBAC, ABAC, and ACLs remain secure only while tenant, subject, action, resource, and context boundaries stay protected. Every manipulation scenario should map to a security invariant, server-side controls, effective-permission tests, and reconcilable audit evidence.
