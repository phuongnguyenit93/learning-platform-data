# Policy version: versioning authorization policies

## 1. Why must authorization policies be versioned?

In a multi-user, multi-tenant system, policies change continuously: a role loses report export rights, confidential documents begin requiring MFA, owners can no longer self-approve invoices, or stricter regulations are applied to a tenant. When a request is denied, operations teams need to know **which exact policy made that decision**, rather than merely looking at the latest policy version.

A **policy version** is an identifier for an **immutable version of authorization logic/rules**. Combining `policy_id` and `policy_version` identifies the rule set used when evaluating **subject, action, resource, and context**. Attaching versions to decisions is foundational for auditing, change diffing, safe deployment, rollback, and cache management.

Example: at 10:00, policy `documents.read@v7` allows `viewer` to view internal documents within the same tenant. At 10:30, `v8` adds a condition requiring recent MFA to read documents classified as `RESTRICTED`. At 10:45, an access request receives `DENY`. If logs only record `policy_id = documents.read`, investigators cannot tell whether `v7` or `v8` took effect. Storing `policy_version = v8` lets them retrieve the immutable definition of `v8` to inspect the cause of the decision.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, policy version management supports RBAC, ABAC, object-level authorization, tenant boundaries, and server-side enforcement. **A valid token or session authentication does not by itself prove the user has permission**: the PEP/PDP must still evaluate the right policy version alongside current data.

## 2. Distinguishing different types of versions

In real-world implementations, several concepts are called "version", yet should not be collapsed into a single field:

| Field / concept | What does it represent? | Example |
|---|---|---|
| `policy_id` | Logical policy used for a decision category | `documents.read` |
| `policy_version` | **Immutable** definition of the policy | `v8` |
| `bundle_version` / `bundle_hash` | Set of policies, rules, schemas, or dependencies packaged and released together | `authorization-bundle@2026.11.4`, `sha256:...` |
| `deployment_revision` | Build/configuration of the running service or PDP | `pdp-2026.11.28.2` |
| `activation_revision` / `rollout_id` | Change event for the **effective version** in a scope | `rollout-184` |
| `subject_entitlement_version` | Version of the subject's permissions/roles/group memberships | `user-17-roles@23` |
| `resource_authz_version` | Version of permission-affecting resource attributes (owner, ACL, tenant, status) | `doc-42@12` |

For instance, someone leaves the `finance-reviewer` group: **the policy may still be at `v8`**, while the subject's permission data changed. Conversely, modifying a rule in the policy from `v8` to `v9` alters decisions even when user and resource remain unchanged. These dependencies must be handled separately in permission evaluation, caching, and auditing.

**A version is not an arbitrary timestamp:** storing an `updated_at` field is insufficient if the old definition is overwritten. You must be able to look up the exact content of `policy_id@policy_version` across multiple releases and rollbacks.

## 3. Components that need versioning

An authorization decision can be influenced by multiple layers:

- **RBAC:** `role -> permission` mappings, system roles, special privileges, and conflict rules; modifying mappings should produce a new policy version.
- **ABAC:** expressions over classification, status, time, MFA, and subject or resource attributes; changing conditions or attribute interpretation requires a new version.
- **Object-level / ACL:** logic interpreting owners, shared users, inherited permissions, or object relations can be versioned via policies; **specific ACL data** also carries its own version/modification timestamp.
- **Tenant:** tenant verification rules, cross-tenant delegation mechanisms, and precedence between global policies and tenant overrides; if tenant policies differ, you must know which version applies to which tenant.
- **Default/deny precedence:** shifting from "allow by default" to "deny by default", rule precedence order, or error handling are high-impact security behavioral changes.
- **Technical dependencies:** input schemas, policy engine versions, and custom functions used during evaluation. If a runtime change alters how the same bundle behaves, compatibility and deployment version traces must be managed.

A `policy_version` is meaningful only if operators can pinpoint the **accompanying logic artifact**. For a PDP combining multiple policies, decision events should record `bundle_hash`/`bundle_version` and, where needed, the set of participating policy/rule IDs.

## 4. Designing the lifecycle: Draft → Review → Published → Active → Retired

Production policies must not be edited directly whenever someone wants to test a condition. A controlled workflow makes changes reviewable and traceable.

```mermaid
flowchart LR
    A[Draft v9] --> B[Validate / Test]
    B --> C[Peer review / Approval]
    C --> D[Published immutable v9]
    D --> E[Staging / Shadow evaluation]
    E --> F[Canary / Phased activation]
    F --> G[Active v9]
    G --> H[Retired when replaced]
    G --> I{Rollback needed?}
    I -->|Yes| J[Switch active pointer to approved version]
    J --> K[Audit rollback + revalidate]
```

| State | Allowed actions / guarantees |
|---|---|
| `DRAFT` | Editable, lint/schema validation and unit tests can run. Never used as default policy for production traffic. |
| `REVIEWED` / `APPROVED` | Content and change impact reviewed; approvers and test evidence recorded. |
| `PUBLISHED` | Artifact becomes **immutable**, with a unique version and content hash; never silently modified after publishing. |
| `ACTIVE` | Registry maps scope (environment/tenant/service) to the version used for decisions. |
| `RETIRED` | Stops being selected for new requests, while retaining the artifact long enough for investigations and reconstructing historical decisions. |

This is an **illustrative model**: multiple versions may be concurrently `ACTIVE` across different scopes or canaries. `ACTIVE` should not be treated as a single property on the artifact if staging and production differ; manage it with separate **activation records**.

Permissions to *author*, *review*, *publish*, and *activate/roll back* policies must themselves be authorized server-side and audited. Sensitive permission-expanding changes may require two approvers, separation of duties, and precondition checks before execution.

## 5. Version identification and storing immutable artifacts

Versions can be named `policy_version = v9`, monotonically increasing revisions, or release IDs. SemVer (`MAJOR.MINOR.PATCH`) helps communicate compatibility, yet **does not inherently measure security risk**: a small change in an `OR`/`AND` condition can inadvertently grant broad access. Never infer policy precedence by comparing version strings lexicographically.

Example of a structured policy release record:

```json
{
  "policy_id": "documents.read",
  "policy_version": "v9",
  "content_hash": "sha256:example-hash-of-canonical-policy-artifact",
  "input_schema_version": "document-authz-v2",
  "created_at": "2026-11-28T09:00:00Z",
  "created_by": "policy-author-21",
  "approved_by": ["security-reviewer-4"],
  "change_reason": "Require MFA when reading RESTRICTED documents",
  "status": "PUBLISHED",
  "rules": [
    "subject and resource must share the same tenant",
    "subject has viewer role or is owner",
    "RESTRICTED resource requires mfa_level >= 2",
    "deny by default"
  ]
}
```

`content_hash` above is an **illustrative value**, not a real SHA-256 digest. In real systems, compute hashes from a **canonical, normalized** representation of the artifact. Artifacts may be signed or stored in an access- and integrity-controlled artifact repository. A single `policy_id + policy_version` must never point to different content after being `PUBLISHED`; modifying rules requires publishing a **new version**.

Clearly distinguish **artifact** from **activation**:

```json
{
  "scope": { "environment": "production", "service": "document-api", "tenant": "tenant-A" },
  "policy_id": "documents.read",
  "active_version": "v9",
  "activation_revision": 184,
  "rollout_id": "rollout-184",
  "activated_at": "2026-11-28T10:00:00Z",
  "activated_by": "policy-operator-7"
}
```

A version requested in an HTTP header like `X-Policy-Version: v8` from the client is **not a trusted source** for deciding which version applies. The PEP/PDP must resolve the active version from a protected registry or from a **server-controlled** canary context.

## 6. How do versions affect RBAC/ABAC decisions?

Suppose `documents.read@v8` applies these rules:

1. User and document must belong to the same tenant.
2. User must be the owner **or** hold the `viewer` role.
3. If the document is `RESTRICTED`, no extra MFA condition applies.
4. Any case failing conditions results in `DENY`.

Version `v9` keeps these rules while adding **`mfa_level >= 2` for `RESTRICTED` documents**. The exact same request can flip from `ALLOW` to `DENY`:

| Subject / resource / context | `v8` decision | `v9` decision |
|---|---|---|
| Viewer, same tenant, `INTERNAL`, no MFA | `ALLOW` | `ALLOW` |
| Owner, same tenant, `RESTRICTED`, MFA level 1 | `ALLOW` | `DENY` |
| Owner, same tenant, `RESTRICTED`, MFA level 2 | `ALLOW` | `ALLOW` |
| Viewer tenant A reads tenant B document | `DENY` | `DENY` |
| User is neither owner nor viewer role | `DENY` | `DENY` |

A policy change must be described **by observable behavior** via test cases like those above. Looking only at configuration line diffs can cause reviewers to miss impacts on admins, owners, shared objects, or tenant overrides.

Note: `policy_version` here versions **logic**. Reconstructing an old decision also requires knowing **role, owner, classification, and MFA values at evaluation time**; reading current data and re-running `v8` will not necessarily reproduce the historical result.

## 7. TypeScript example: resolving the active version and logging version in decisions

The code below illustrates a **PDP using a server-selected immutable policy snapshot**. Logic is simplified for the lesson; registry adapters, repositories, audits, and error classes must be implemented in real systems.

```ts
type Effect = "ALLOW" | "DENY" | "ERROR";

type Subject = {
  id: string;
  tenantId: string; // from verified identity + tenant membership
  roles: string[];
  mfaLevel: number;
};

type DocumentAuthzSnapshot = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "INTERNAL" | "RESTRICTED";
  authzVersion: number;
};

type PublishedPolicy = {
  id: "documents.read";
  version: string;
  contentHash: string;
  requiresMfaForRestricted: boolean;
};

type AuthzDecision = {
  effect: Effect;
  reasonCode: string;
  policyId: string;
  policyVersion: string;
  policyHash: string;
  resourceAuthzVersion: number;
};

function evaluateDocumentRead(
  subject: Subject,
  doc: DocumentAuthzSnapshot,
  policy: PublishedPolicy
): AuthzDecision {
  let effect: Effect = "ALLOW";
  let reasonCode = "PERMITTED";

  if (subject.tenantId !== doc.tenantId) {
    effect = "DENY";
    reasonCode = "TENANT_MISMATCH";
  } else if (
    subject.id !== doc.ownerId && !subject.roles.includes("viewer")
  ) {
    effect = "DENY";
    reasonCode = "PERMISSION_MISSING";
  } else if (
    policy.requiresMfaForRestricted &&
    doc.classification === "RESTRICTED" &&
    subject.mfaLevel < 2
  ) {
    effect = "DENY";
    reasonCode = "MFA_REQUIRED";
  }

  return {
    effect,
    reasonCode,
    policyId: policy.id,
    policyVersion: policy.version,
    policyHash: policy.contentHash,
    resourceAuthzVersion: doc.authzVersion
  };
}

async function readDocument(subject: Subject, documentId: string) {
  // Select version from a trusted registry/rollout, never use client version.
  // Registry and artifact store must satisfy committed consistency guarantees.
  const active = await policyRegistry.resolveActive({
    policyId: "documents.read",
    service: "document-api",
    tenantId: subject.tenantId
  });

  const policy: PublishedPolicy | null =
    await immutablePolicyStore.loadAndVerify(active.version, active.hash);
  if (!policy || policy.id !== "documents.read") {
    throw new ServiceUnavailableError("Authorization policy unavailable");
  }

  const doc = await documentRepository.loadAuthorizationSnapshot(documentId);
  if (!doc) throw new NotFoundError();

  const decision = evaluateDocumentRead(subject, doc, policy);
  await authorizationAudit.record({
    requestId: requestContext.requestId,
    subjectId: subject.id,
    action: "document:read",
    resourceId: doc.id,
    policyId: decision.policyId,
    policyVersion: decision.policyVersion,
    policyHash: decision.policyHash,
    resourceAuthzVersion: decision.resourceAuthzVersion,
    effect: decision.effect,
    reasonCode: decision.reasonCode
  });

  if (decision.effect !== "ALLOW") throw new ForbiddenError();

  // Must enforce at data-use time to prevent TOCTOU between policy check and query.
  return documentRepository.readWithAuthorizedPredicates({
    documentId,
    tenantId: subject.tenantId,
    resourceAuthzVersion: doc.authzVersion,
    subjectId: subject.id,
    roles: subject.roles,
    policyVersion: policy.version
  });
}
```

`readWithAuthorizedPredicates` is only an **illustrative interface**: real implementations must strictly enforce all policy branches (owner/role, classification/MFA, tenant, and data version) or use an appropriate transaction mechanism. Never assume passing `policyVersion` into a repository automatically confers security. If the policy engine/registry is unavailable, the system must **fail closed** for protected actions, with dedicated error logs/metrics, rather than falling back to an older policy that might grant broader permissions.

This example versions only the `requiresMfaForRestricted` flag; production systems typically store **complete policy definitions** (DSL, AST, rule data, bytecode, or bundles) interpreted by an engine. Ensure the mapping between artifact content and runtime behavior is controlled; never allow arbitrary policy fields to execute untrusted code.

## 8. Effective policy in multi-service and multi-tenant systems

A published `v9` does not mean every PDP is using `v9`. Multiple environments, tenant overrides, cohort rollouts, or composed policies may exist. Define **effective scope** and **application order**.

Example:

```text
global/default: documents.read@v8
production/document-api/tenant-A: documents.read@v9
production/document-api/tenant-B: documents.read@v8
```

When global and tenant policies coexist, specify whether tenant overrides can **further restrict** or **expand** permissions, how `DENY`/`ALLOW`/`NOT_APPLICABLE` are handled, and which policy holds higher precedence. Accidentally applying tenant A's `ALLOW` rule to tenant B is a severe tenant boundary violation. Rules blocking cross-tenant access should be invariants enforced from trusted sources rather than relying on unchecked tenant overrides.

A single request flowing through `gateway -> document-service -> export-worker` may be checked multiple times. Design related checks to share a **consistent policy snapshot** when required, or log full versions for each decision to understand mixed states. If `document-service` uses `v9` while `export-worker` still uses `v8`, the worker could inadvertently perform an operation revoked by the new policy.

Commonly used mechanisms include versioned registries, immutable bundles, atomic active-pointer updates, version-sync subscribers, and PDP health checks. When immediate blocking after activation is required, **emitting an asynchronous event alone is insufficient**: you may need to verify the latest active revision on the execution path or pause sensitive operations until components confirm synchronization.

### Avoiding concurrent activation overwrites

Two administrators could concurrently publish `v9` and `v10`. If the activation API fails to verify the current active version, the later update can silently overwrite the earlier one. Use **optimistic concurrency**: each activation call includes `expected_activation_revision`; the registry moves the active pointer only if the current revision matches, then increments the revision. On mismatch, return a conflict error and require the administrator to inspect the current state.

## 9. Safe rollout workflow for new versions

Manage policies like security changes that directly impact system behavior:

1. **Proposal:** record policy ID, base version, target version, business justification, affected action/resource/tenant scope, and expected permission changes.
2. **Differential analysis:** compare both rule definitions and the **decision matrix** across typical cases, tenant boundaries, privileged roles, objects owned by others, and sensitive data.
3. **Testing:** schema/lint, unit tests, PEP integration, default-deny checks, negative tests for BOLA/IDOR and BFLA; bundle-to-engine compatibility checks.
4. **Review/approval:** authorized reviewers confirm impact and extent of permission expansion/revocation; store reviewer identities, commit/release IDs, and test results.
5. **Publish immutable artifact:** generate version and hash; store originals in an access-controlled repository without ever mutating the same version.
6. **Shadow evaluation (when appropriate):** run the new policy in parallel to compare decisions **without using shadow outcomes to grant access**; protect comparison inputs and logs.
7. **Canary/rollout:** use a trusted, deterministic selector (e.g., by tenant or service cohort); monitor `ALLOW`/`DENY` ratios, `ERROR` rates, latency, permission complaints, and expected diffs.
8. **Full activation:** update the registry, confirm PDPs/PEPs sync within committed bounds; alert on instances still running old policies.
9. **Post-check and rollback if needed:** review audits, test sensitive permissions, and execute an approved rollback workflow.

**Tenant-based canary** is typically easier to control than per-request random canarying if a business workflow spans multiple services. Unintentionally varying versions mid-request produces hard-to-explain results and corrupted caches. Canary selectors must never let clients choose a version to evade the new policy.

### Rollback does not equate to returning to a safe state

Rollback usually points the active pointer from `v9` back to immutable artifact `v8`, accompanied by a new `activation_revision`, a new audit event, and cache refreshes. **Do not delete `v9` history.** If `v9` patched an authorization vulnerability where `v8` was overly permissive, reverting to `v8` reintroduces the vulnerability; evaluate risks beforehand or issue a hotfix `v10`. Policy rollback also does not undo business actions committed while `v9` was active.

## 10. Permission caching and policy version changes

An `ALLOW` result cached under `documents.read@v8` **must not be reused** once a request is subject to `v9`. A suitable cache key might contain:

```text
authz:{service}:{tenant}:{policy_id}:{policy_version}:{bundle_hash}:
     {subject_id}:{subject_entitlement_version}:{action}:
     {resource_id}:{resource_authz_version}:{context_fingerprint}
```

When the active pointer switches to `v9`, the system computes a different key and re-evaluates. Entries under `v8` can be evicted to reclaim memory, yet cache deletion is not sufficient proof that all instances have stopped using the old policy. TTL bounds lifetime; **TTL does not guarantee immediate revocation**.

Do not fetch `policy_version` from a stale cache and treat the resulting new key as safe. The version selector must provide consistency matching policy activation guarantees; if the registry is unavailable, apply a fail-closed policy or a verified fallback procedure. Caches must also vary when roles, memberships, ACLs, owners, tenants, or context change even if policy logic stays on the same version.

For sensitive data, repositories still need permission predicates at read/update time to handle **TOCTOU**: permissions or resources changing between PDP evaluation and DB execution. When multiple policies interact, cache keys must reflect **all dependent versions**, not just an arbitrary single `policy_version`.

## 11. Auditing: reconstructing which version computed a decision

Each authorization decision event should minimally include `subject`, `action`, `resource`, tenant scope, `decision`, `reason_code`, `policy_id`, `policy_version`, UTC timestamp, and `request_id`/`trace_id`. With multi-rule PDPs or canaries, also store `bundle_hash`, `activation_revision`, `rollout_id`, `enforcement_point`, permission-affecting data versions, and rule IDs where supported.

```json
{
  "event_id": "d99a8469-521e-459c-89a2-2b6f841cf4ae",
  "occurred_at": "2026-11-28T10:45:00Z",
  "request_id": "req-894",
  "service": "document-api",
  "subject_id": "user-104",
  "tenant_id": "tenant-A",
  "action": "document:read",
  "resource_id": "doc-42",
  "decision": "DENY",
  "reason_code": "MFA_REQUIRED",
  "policy_id": "documents.read",
  "policy_version": "v9",
  "bundle_version": "authorization-bundle@2026.11.4",
  "activation_revision": 184,
  "resource_authz_version": 12
}
```

**Policy management** audits must separately capture `DRAFT_CREATED`, `POLICY_APPROVED`, `VERSION_PUBLISHED`, `POLICY_ACTIVATED`, `POLICY_ROLLED_BACK`, and `POLICY_RETIRED`: actor, timestamp, before/after versions, affected scope, and reason. Systems querying/exporting logs or altering policies must themselves enforce server-side authorization.

**Historical reconstruction** is not just re-running `v9` on current data. Roles/entitlements, resource ownership, classifications, MFA contexts, and related configs may have changed. Investigations require minimal snapshots or immutable references to the entitlement data at evaluation time, subject to proper access control and retention. Never dump JWTs, tokens, document contents, or sensitive PII into audit logs just to capture "full context".

## 12. Testing versioning and deployment paths

| Case | Expected outcome |
|---|---|
| `v8` and `v9` produce different decisions for `RESTRICTED` resource without MFA | Tests assert `v8=ALLOW`, `v9=DENY` per specification, with matching reason codes. |
| Tenant A subject accesses tenant B object on both versions | `DENY` on every version; tenant override never bypasses boundary. |
| Two users hold identical roles but different ownership | Policy evaluates object-level rules accurately, not just roles. |
| Client sends `policyVersion=v8` after `v9` activation | Ignored/rejected; server resolves active version independently. |
| Publishing same `policy_id@v9` with altered content | Rejected; published artifacts are immutable. |
| Two admins concurrently activate different versions | One operation conflicts on activation revision; no silent overwrite. |
| One PDP still uses `v8` when new policy takes effect | Caught by health/metrics; behavior adheres to system consistency commitments. |
| Cached `ALLOW` from `v8` after switching to `v9` | Never reused for requests governed by `v9`. |
| Subject role/ACL/resource changes while policy version stays constant | Decision recomputed from current authorization data; no stale cache reuse. |
| Policy registry/artifact store fails or hash mismatches | Fails closed for sensitive actions, emitting events/metrics distinguishing `ERROR` from `DENY`. |
| Rollback `v9 -> v8` | Creates a new activation revision/audit; permission-expansion risks verified beforehand. |
| New version references ABAC attribute absent on older PDPs | Schema compatibility check fails or policy evaluates fail-closed as designed. |
| Multi-service execution flow | Versions traceable at every PEP/PDP; no service enforces stale permissions violating commitments. |
| Post-deployment BOLA/IDOR and BFLA probes | Users cannot read others'/cross-tenant objects or invoke privileged actions merely by altering URL/body. |

During regression testing, run identical subject/resource/context sets across both the current and proposed policies, generating **`ALLOW -> DENY`** and **`DENY -> ALLOW`** tables. The former can disrupt valid business access; the latter represents **expanded access surface**. Both require explanation and approval, particularly for data export, user management, or permission-changing actions.

## 13. Practical exercise: MFA-gated document reading policy

A system has two versions of `documents.read`:

```text
v12:
  allow if same tenant AND (owner OR role=viewer)

v13:
  allow if same tenant AND (owner OR role=viewer)
       AND (classification != RESTRICTED OR mfa_level >= 2)
```

Before deployment, an `ALLOW` from `v12` was cached for `user-7` and `doc-90` in the same tenant. The document is classified `RESTRICTED`; the user is the owner with `mfa_level = 1`. An admin activates `v13` in production at 14:00.

**Task:** determine the right decision at 14:01, fields needed in audit, how to prevent stale cache reuse, and conditions to check before rolling back.

**Suggested solution:** Under `v13`, the request must `DENY` with a code like `MFA_REQUIRED`. Audit records `documents.read@v13`, subject/action/resource/tenant, policy or bundle hash, activation revision, minimal context showing `mfa_level` or unmet MFA condition, timestamp, and correlation ID. Cache keys must incorporate `v13` and relevant dependencies; the PEP fetches a sufficiently fresh active version from the registry rather than reusing `v12`'s `ALLOW`. Reverting to `v12` removes the MFA requirement, so rollback could **expand permissions** and requires risk review or an alternative hotfix. Authorization must still be guarded at data retrieval to handle concurrent resource updates.

## 14. Pre-production checklist for policy versions

1. **Clear identification:** each policy has a `policy_id`, immutable `policy_version`, stored content, and retrievable hash/bundle.
2. **Separate publish and activate:** published versions do not automatically take effect; activation binds environment, service, tenant, and rollout revision.
3. **Change control:** restrict who can author/approve/activate/roll back; store approvals, diffs, and test results.
4. **Compatibility management:** validate input schemas, engines, precedence, default deny, and RBAC/ABAC/object/tenant logic before rollout.
5. **Runtime consistency:** PEPs/PDPs use trusted policy snapshots; handle stale versions, delayed events, registry outages, and TOCTOU per security requirements.
6. **Version-aware caching:** never reuse `ALLOW` from older policies or when subject/resource/context changes; TTL is only a secondary safeguard.
7. **Auditing and monitoring:** record version/hash/activation revision in decision logs, audit policy management actions, and monitor rollout, `DENY`, `ERROR`, and update latency.
8. **Controlled rollback:** assess permission impact, confirm the older version remains safe, preserve activation history, and retest after switching.

**Policy versioning** allows a system to explain precisely which rules produced an authorization decision, deploy changes into production safely, and investigate incidents retrospectively. Security value is achieved only when versions are immutable, active versions are server-determined, subject/resource/context data is verified at the right time, and all PEPs enforce authorization outcomes.
