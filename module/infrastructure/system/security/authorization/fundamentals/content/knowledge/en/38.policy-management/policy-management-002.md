# Policy repository: storing and managing authorization policies

In a system with RBAC, ABAC, per-object permissions, and multiple tenants, authorization policies cannot simply exist as a few `if (role === "admin")` conditions scattered throughout source code. As the number of services, roles, and rules grows, the operations team must know **which rules are currently in effect, who changed them, how the change was approved, and which safe version can be restored if an incident occurs**.

A **policy repository** is the component that manages policy sources, versions, approval states, and releases used for permission evaluation. This lesson belongs to the **Policy management** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module: mastering **subject – action – resource – context** authorization fundamentals, distinguishing authentication from authorization decisions, practicing RBAC/ABAC, object-level and tenant-level permissions, server-side enforcement, auditing, and access vulnerability testing.

Running example: an organization provides a document management application to multiple companies. Tenant A allows employees with the `editor` role to edit internal documents; tenant B additionally requires ownership and that the document is not locked. Rules can be stored together in the policy repository, yet must be released, selected, and evaluated within the **proper tenant scope**.

## 1. What problems does a policy repository solve?

A well-designed policy repository supports the following needs:

- **Controlled policy source:** stores allow/deny conditions by action, resource, tenant, and context; makes it possible to explain the origin of a decision.
- **Versioning:** knows the exact differences between `revision 12` and `revision 11`, preserves history, and correlates decisions with the version used.
- **Lifecycle management:** distinguishes drafts, approved versions, released versions, and retired versions; avoids directly editing running policies.
- **Environment and scope isolation:** policies are tested in staging before applying to production; one tenant cannot accidentally use another tenant's policies.
- **Testing, simulation, and review:** identifies changes where a subject unexpectedly gains extra permissions or gets denied.
- **Recovery and auditing:** rolls back to a known-safe version when needed, retaining traces of approvers, publishers, and timestamps of policy changes.

The repository is a **governance data store**. It does not automatically replace server-side authorization checks. If an endpoint bypasses its policy enforcement point, no matter how well the policy repository is managed, unauthorized access will not be prevented.

## 2. Distinguishing the repository, PDP, PEP, and authorization data

```mermaid
flowchart LR
    A[Policy author] --> B[Policy repository]
    R[Reviewer] --> B
    B -->|Approved immutable bundle| P[Policy distributor/cache]
    P --> D[PDP: evaluate policy]
    C[API / Service PEP] -->|Subject + Action + Resource + Context| D
    D -->|Allow / Deny / Error| C
    C -->|Decision + revision| L[Audit]
    B -->|Change / publish events| L
    U[Identity, membership, resource DB] --> C
```

| Component | Responsibility | Must not do |
| --- | --- | --- |
| **Policy repository** | Store content, metadata, versions, approvals, release history | Grant a request simply because a matching policy exists |
| **Policy decision point (PDP)** | Evaluate applicable policies against `subject + action + resource + context` | Default to `allow` when policies cannot be read |
| **Policy enforcement point (PEP)** | Block/allow operations at the API, service, or data-access layer | Trust decisions from the frontend without re-checking |
| **Identity / membership** | Provide identity, status, and current roles/grants | Merge roles across all tenants into global permissions |
| **Resource store** | Provide tenant, owner, classification, and object state | Return cross-tenant data before checking permissions |
| **Audit** | Record decisions and policy change history | Use public error messages in place of internal investigation data |

Example: user `user-42` sends `PATCH /documents/doc-7`. The PEP authenticates the subject, locates the document in the verified tenant, determines the `document:update` action, and passes the required data to the PDP. The PDP evaluates the **currently active policy version** fetched from the repository/distributor and returns `allow` or `deny`. Only then does the PEP execute or reject the operation. Audit records the decision along with the revision.

**The policy repository stores rules; permission assignments store granted relationships.** For example, the policy specifies that `editor` may update `internal` documents, while the membership table determines which users hold the `editor` role in which tenant. Both sources can be independent, yet both must be considered when evaluating permissions.

## 3. Data objects that should be managed

An easily controllable organization treats each release as an **immutable policy bundle** containing all rules required for the PDP to evaluate within a scope. The repository stores the bundles and a pointer to the currently active one.

| Object | Suggested fields | Purpose |
| --- | --- | --- |
| `PolicyBundle` | `scopeKey`, `revision`, `schemaVersion`, `document`, `sha256`, `createdAt`, `createdBy` | Immutable policy content |
| `Review` / `Approval` | `scopeKey`, `revision`, `reviewerId`, `result`, `approvedAt`, `checksDigest` | Confirms approved version and check evidence |
| `ReleaseChannel` | `environment`, `scopeKey`, `activeRevision`, `generation`, `activatedAt` | Points to the currently applied revision |
| `PolicyChangeEvent` | `actorId`, `action`, `fromRevision`, `toRevision`, `reason`, `requestId` | Traces create/edit/approve/publish/rollback actions |
| `PolicyTestCase` | `subject`, `action`, `resource`, `context`, `expectedDecision` | Tests policy changes before and after release |

**Distinguishing three version concepts:**

1. `schemaVersion` indicates the format of the policy document. Changing schemas requires reader compatibility or controlled migration steps.
2. `revision` identifies the **content** of a specific policy version; once created and finalized, content must not be modified in place.
3. The release channel's `generation` increments every time the pointer moves to a revision, including rollbacks to an older revision. This enables recognizing a new release event without recreating the bundle.

For example, `production/tenant:A` has `activeRevision=18`, `generation=34`. If an incident forces reverting to version 17, the pointer switches to `activeRevision=17` and `generation=35`. Version 18 remains in history for investigation.

`scopeKey` must only be constructed from a verified tenant identifier or an internal policy scoping mechanism. Do not take an arbitrary string from the client and use it to select a policy version. Establish clear conventions such as `tenant:A`, `tenant:B`, `global`; all query interfaces must enforce scope-based access control.

## 4. Structure of a policy document

A policy document should have a stable declarative format so administrators can understand, test, and diff versions. The example below is an **illustrative DSL**, not representative of the standard syntax of any specific policy engine:

```json
{
  "schemaVersion": 1,
  "scope": {
    "type": "tenant",
    "tenantId": "tenant-A"
  },
  "policyId": "documents-access",
  "revision": 18,
  "defaultEffect": "deny",
  "combiningAlgorithm": "deny-overrides",
  "rules": [
    {
      "id": "deny-locked-document-update",
      "effect": "deny",
      "actions": ["document:update"],
      "resourceType": "document",
      "when": {
        "resource.locked": true
      }
    },
    {
      "id": "allow-editor-update-internal",
      "effect": "allow",
      "actions": ["document:update"],
      "resourceType": "document",
      "when": {
        "subject.rolesInActiveTenant": { "contains": "editor" },
        "subject.tenantId": { "equalsField": "resource.tenantId" },
        "resource.classification": { "in": ["public", "internal"] }
      }
    }
  ]
}
```

In the example, decisions must follow conventions **explicitly defined in the evaluator**:

- Default to **`deny`** if no `allow` rule matches.
- Under `deny-overrides`, a matching `deny` rule beats a matching `allow` rule.
- When required attributes are missing or rules cannot be read, the evaluator must yield a safe decision (`deny` or an error state causing the PEP to reject execution); never infer `allow`.
- The condition `subject.tenantId = resource.tenantId` must rely on server-verified attributes. Examples like `contains`, `equalsField`, and `in` are meaningful only when the DSL explicitly defines their syntax, data types, and matching semantics.
- When multiple bundles (global and tenant) apply together, **combining order and precedence must be published and tested**. Do not rely on database retrieval order or an arbitrary "first rule".

For production, compile/validate policy documents through a strict-schema parser that checks action/resource/attribute names and allows only supported operators. Never use `eval()` or execute arbitrary user-supplied expressions to apply policies.

## 5. Stages of the policy lifecycle

```mermaid
flowchart TD
    A[Draft: create new revision] --> B[Validate schema + lint]
    B --> C[Test + simulate + diff]
    C --> D[Review / approval]
    D --> E[Staging activation]
    E --> F[Canary evaluation / monitoring]
    F --> G[Production activation]
    G --> H[Monitor + audit]
    H -->|Incident detected| I[Rollback pointer]
    I --> H
    H -->|Change needed| A
```

### 5.1. Draft — authoring changes

Administrators propose a new revision, recording the reason, linked ticket, and applicability scope. Drafts may be edited in the authoring tool's workspace, but once packaged into an **official revision**, the content must be immutable. Editing an active policy in place makes it impossible to reproduce past decisions.

### 5.2. Validate — checking structure and safety

Before admitting into the official repository, verify: valid JSON/schema, supported operators, existing actions and resource types, consistent data types, unique policy IDs within the bundle, no unknown fields, no secrets embedded in the content, and no unintended unconditional `allow` branches.

Explicitly define *deny by default*, rule combination, and handling of missing attributes or errors. Store a canonical content hash to detect content drift. A hash guarantees detecting differences when verified against a trusted source, yet **a hash alone does not prove authorship or publish authority**; add access controls, signatures, or trusted distribution channels as appropriate.

### 5.3. Test and simulate — predicting impact

For each change, run representative cases: valid role, insufficient role, different tenant, locked resource, changed object owner, and policies with missing fields. If simulating against real decision data, use only minimized/access-restricted data.

A meaningful diff is not just "5 lines of JSON changed", but must estimate the set of altered decisions: **`deny → allow`** grants additional permissions, while **`allow → deny`** narrows permissions. Broad permission expansions require special review; a test suite cannot prove the absence of all vulnerabilities, so runtime controls remain necessary.

### 5.4. Review and approval

Apply the principle of separation of duties for sensitive changes: authors do not self-approve changes they authored when policy forbids it. Record reviewer identity, timestamp, revision, and the approved content hash. If content changes after approval, the prior approval is no longer valid for the new content.

### 5.5. Publish and activate

Publishing creates or shifts the `activeRevision` pointer for an environment and scope. Include an expected running version check (optimistic concurrency) so two concurrent publishes do not overwrite each other's decisions. Production environments must not implicitly pick up experimental staging revisions.

### 5.6. Observe and rollback

After activation, monitor denial rates, policy resolution errors, evaluator latency, spikes in sensitive actions, and scoped canary tests. Rollback shifts the pointer back to a **previously verified revision**, emits a new release event, and broadcasts cache invalidation signals. Reverting to a prior version must go through authorization and auditing similar to publishing; do not delete the incident-causing revision from history.

## 6. Storage design: immutable revisions and active pointers

One PostgreSQL implementation stores revisions and active pointers separately. The schema below focuses on immutability and consistency; production systems must add permissions, approval workflows, audit/outbox records, and scope controls.

```sql
CREATE TABLE policy_revisions (
  scope_key     text        NOT NULL,
  revision      bigint      NOT NULL CHECK (revision > 0),
  schema_version integer    NOT NULL CHECK (schema_version > 0),
  content       jsonb       NOT NULL,
  sha256        char(64)    NOT NULL,
  author_id     text        NOT NULL,
  created_at    timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (scope_key, revision),
  UNIQUE (scope_key, sha256)
);

CREATE TABLE policy_channels (
  scope_key       text        NOT NULL,
  environment     text        NOT NULL
    CHECK (environment IN ('staging', 'production')),
  active_revision bigint      NOT NULL,
  generation      bigint      NOT NULL DEFAULT 1 CHECK (generation > 0),
  activated_at    timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (scope_key, environment),
  FOREIGN KEY (scope_key, active_revision)
    REFERENCES policy_revisions(scope_key, revision)
);
```

**Key invariants:**

1. `(scope_key, revision)` identifies a policy content version. There is no `UPDATE content` or `DELETE revision` in the publish flow; restrict direct modification privileges via database permissions and operational procedures.
2. `policy_channels` points to the active revision for the exact scope and environment. The foreign key prevents pointing to a nonexistent revision in the same scope.
3. `generation` increments on every pointer change to identify release events and refresh caches.
4. `scope_key` must be determined by the server from a valid scope; do not use client-declared values to bypass tenant restrictions.
5. Store approvals, test requirements, and release events in appropriate tables or services. **The tables above alone are not enough to guarantee a revision was approved**; that is the responsibility of the publish workflow.

If multiple separate policies are used, define what constitutes a **consistent snapshot**. For example, global rule revision 8 and tenant rule revision 16 may depend on each other; if services load different versions independently, the same request could receive unstable decisions. One option is building a complete **effective bundle** per tenant and releasing an immutable revision recording the source component versions.

## 7. Safe publishing with concurrency control

Suppose two administrators concurrently approve and publish revisions 19 and 20 in production. If both simply call `UPDATE policy_channels SET active_revision = ...`, the last update can silently overwrite the earlier result.

Using a transaction and an `expectedRevision` condition, the service can reject publishes based on stale state. The pattern below is **SQL pseudocode inside a transaction**, not a standalone runnable script because authentication and approval checks must be implemented in the service:

```sql
BEGIN;

-- Prior to this step, the service authenticated the publisher and scope.
-- Inside the transaction, lock the current pointer to prevent races.
SELECT active_revision, generation
FROM policy_channels
WHERE scope_key = :scope_key
  AND environment = :environment
FOR UPDATE;

-- Mandatory checks:
-- 1) exactly one channel is locked and current revision matches expected;
-- 2) target revision exists in the exact scope;
-- 3) approval/test gate is valid for the exact hash/revision and environment;
-- 4) actor is authorized to publish in the exact scope.
-- If any condition fails: ROLLBACK and return a conflict/denial error.

UPDATE policy_channels
SET active_revision = :target_revision,
    generation = generation + 1,
    activated_at = now()
WHERE scope_key = :scope_key
  AND environment = :environment
  AND active_revision = :expected_revision;

-- Verify row count = 1; otherwise ROLLBACK.
-- In the same transaction, write an event to audit/outbox so the
-- publisher announces the new revision after commit.

COMMIT;
```

For channels that do not yet exist, provide a controlled initialization procedure that handles creation races (e.g., proper locking/unique constraints). Do not use the `UPDATE` statements above to "accidentally" create a default policy for an unconfigured tenant. If a mandatory policy has not been released yet, runtime must treat it as **no valid policy present**, following fail-closed principles.

A publish audit record may contain:

```json
{
  "eventType": "policy.activated",
  "eventId": "2d87b82c-581b-4ddd-a01d-0a307aeae773",
  "requestId": "req-9081",
  "actorId": "user-policy-admin",
  "scopeKey": "tenant:A",
  "environment": "production",
  "fromRevision": 18,
  "toRevision": 19,
  "generation": 35,
  "approvedBy": "user-security-reviewer",
  "reason": "ticket-SEC-284"
}
```

This event supports internal investigation; do not expose full policies or sensitive identifiers in public responses. If durable audit storage is required, use a transaction/outbox or an equivalent reliability mechanism to ensure publishing and audit trails never diverge.

## 8. Reading the right policy version at runtime

The PEP typically does not read every row from the repository on every request. Runtime may fetch bundles from a policy distribution service or cache, but must ensure **correct scope, environment, version, and integrity**.

```ts
type Subject = Readonly<{
  id: string;
  activeTenantId: string; // Server-verified membership.
  rolesInTenant: readonly string[];
}>;

type Resource = Readonly<{
  id: string;
  type: "document";
  tenantId: string;
  ownerId: string;
  locked: boolean;
  classification: "public" | "internal" | "restricted";
}>;

type PolicySnapshot = Readonly<{
  scopeKey: string;
  environment: "production";
  revision: number;
  generation: number;
  verifiedDocument: unknown; // Parsed/validated from a trusted source.
}>;

type PolicyDecision =
  | { effect: "allow"; matchedRuleIds: readonly string[] }
  | { effect: "deny"; reasonCode: string };

type Dependencies = {
  getActivePolicy(
    scopeKey: string,
    environment: "production"
  ): Promise<PolicySnapshot | null>;
  decide(input: {
    policy: PolicySnapshot;
    subject: Subject;
    action: "document:update";
    resource: Resource;
    context: { requestId: string };
  }): Promise<PolicyDecision>;
  updateDocumentIfStillAllowed(input: {
    document: Resource;
    subject: Subject;
    expectedPolicyRevision: number;
  }): Promise<void>;
  auditDenied(input: {
    requestId: string;
    subjectId: string;
    tenantId: string;
    resourceId: string;
    action: string;
    revision: number;
    reasonCode: string;
  }): Promise<void>;
};

class NotFound extends Error {}
class Forbidden extends Error {}
class PolicyUnavailable extends Error {}

export async function updateDocument(
  subject: Subject,
  resource: Resource | null, // Queried with a tenant filter.
  requestId: string,
  deps: Dependencies
): Promise<void> {
  if (!resource || resource.tenantId !== subject.activeTenantId) {
    throw new NotFound();
  }

  // Each tenant uses its own released effective bundle.
  const scopeKey = `tenant:${subject.activeTenantId}`;
  const snapshot = await deps.getActivePolicy(scopeKey, "production");

  if (
    !snapshot ||
    snapshot.scopeKey !== scopeKey ||
    snapshot.environment !== "production"
  ) {
    throw new PolicyUnavailable();
  }

  // getActivePolicy must verify source, hash/signature if applicable,
  // schema, and cache freshness before returning the snapshot.
  const decision = await deps.decide({
    policy: snapshot,
    subject,
    action: "document:update",
    resource,
    context: { requestId }
  });

  if (decision.effect !== "allow") {
    await deps.auditDenied({
      requestId,
      subjectId: subject.id,
      tenantId: subject.activeTenantId,
      resourceId: resource.id,
      action: "document:update",
      revision: snapshot.revision,
      reasonCode: decision.reasonCode
    });
    throw new Forbidden();
  }

  // The write function must constrain tenant, state, and active permissions
  // per the application's consistency strategy before causing side effects.
  await deps.updateDocumentIfStillAllowed({
    document: resource,
    subject,
    expectedPolicyRevision: snapshot.revision
  });
}
```

The example assumes `getActivePolicy` returns only a **verified snapshot**. If the distribution service returns a bundle with the wrong scope, unverified hash, incompatible schema, revoked status, or exceeded freshness limit, the service must halt evaluation and refuse execution. `decide` may throw on invalid rules; such errors must never become an `allow` decision.

The `updateDocumentIfStillAllowed` function is a security contract, not just an SQL update. In production, define how to handle situations where the resource or permissions change after the PDP check: enforcing tenant and critical conditions inside a transaction, version checks, or re-evaluating at the right point. Passing `expectedPolicyRevision` helps track consistency, yet **merely passing a revision does not automatically ensure permissions are rechecked**.

If a policy changes immediately after a request has fetched its snapshot, an in-flight request might still use the old revision. Clearly define the **consistency level and revocation time target** for each action. Sensitive operations such as role changes, bulk deletion, or data export may require checking the active version or re-evaluating at commit time.

## 9. Global policies, tenant policies, and precedence

A system typically has three sources:

- **Global baseline:** constraints every tenant must obey, such as forbidding cross-tenant access or requiring re-authentication before modifying sensitive settings.
- **Tenant policy:** company-specific rules for A or B, such as which documents the `editor` role may modify.
- **Resource facts / grants:** owner, object status, membership, and per-user/group grants provided by business data sources at evaluation time.

For example, if tenant A configures "editors may update all documents", that configuration must not override a mandatory **global deny** like "no access to objects belonging to another tenant". The combination method must be clearly defined: building an effective bundle that validates global invariants, or an evaluator combining rules according to a published algorithm.

Avoid implementing behavior like "if tenant policy is not found, `allow` via global policy" unless that is explicitly designed and approved. When data needed for a decision is missing, handle it safely. Never select a policy solely based on a client-sent `tenantId`; match the tenant in the authorization context from verified session/token/membership data.

When using **role hierarchies**, deny overrides, policy inheritance, or exceptions, document how rules combine and write tests for allow/deny conflicts. One critical test: a user holds the `admin` role in tenant B but `viewer` in tenant A; the policy repository must never inject role B into decisions for document A.

## 10. Caching, synchronization, and policy freshness

The repository can update the active pointer quickly, while multiple PDP instances hold policies in cache. Choose a clear strategy to avoid applying stale policies:

| Approach | Benefit | Risk to manage |
| --- | --- | --- |
| Fetch active pointer + bundle every time | Immediately sees active version | Latency and dependency on repository/distributor |
| Cache bundles by `scopeKey + environment + revision` | Immutable content, easy reuse | Must verify active revision and freshness bounds |
| Push invalidation after publish | PDPs receive fast notifications | Lost events or dropped connections require periodic reconciliation |
| Poll active generation | Catches missed updates | Delay between polling intervals |
| Per-request snapshot | One request uses one explicit revision | Emergency revocations may require re-evaluation |

**Cache keys must never omit scope and environment.** `tenant:A/production/revision:18` and `tenant:B/production/revision:18` are distinct bundles. Avoid confusing "caching policy documents" with "caching authorization decisions": decision caches also depend on subject, action, resource, grants, and context, making them riskier.

When the policy source experiences disruption, set **max staleness** limits according to risk. Some systems tolerate reading a known-good revision briefly for low-sensitivity operations; certain requests must fail closed when the active version cannot be verified. This is an operational policy choice that must be specified and tested—never implicitly coded as `catch { return true; }`.

Executing a rollback means changing the active pointer and generation; the publisher must notify PDPs to invalidate old active states. Old revision bundles may stay cached since they are immutable, but the **new active pointer** must be selected before continuing evaluation.

## 11. Securing the policy repository and governance processes

The policy repository is a sensitive component: changing one rule can grant permissions to thousands of users. Key measures include:

1. **Action-based administrative permissions:** distinguish `policy:read`, `policy:draft`, `policy:approve`, `policy:publish`, `policy:rollback`, and `policy:audit:read`; enforce permissions server-side for the exact scope and environment.
2. **Separation of duties:** require independent reviewers or multi-person approval workflows when elevating permissions or modifying policies protecting critical resources.
3. **Access control on sources and artifacts:** restrict direct edits to the database, registry, Git repository, or bundle store; protect branches, tags, and release pipelines if using GitOps.
4. **Integrity:** store digests, verify content upon distribution, and enforce provenance and signatures in environments requiring tamper-resistance.
5. **Immutable audits per policy:** record who created, edited, approved, rejected, published, and rolled back, along with timestamps, scope, revision/hash, reason, and outcome. Protect the audit store itself.
6. **Data minimization:** policies may contain group names, sensitive attributes, or internal structural details; never expose full rules in `403` messages to clients.
7. **Incident mitigation:** maintain emergency revocation procedures, per-tenant rollout playbooks, anomaly monitoring, and fallback handling when policies fail to load.
8. **Secret separation:** never store API keys, passwords, or tokens inside policy DSLs. If a policy needs sensitive info, use references and an access-controlled secret management service.

Git can serve as a convenient versioning layer for reviews and diffs, but commit history alone is **not sufficient** to guarantee the exact version served at runtime. You still need release management, publish permissions, artifact verification, tenant scoping, and distribution state tracking.

## 12. Testing the policy repository and policy enforcement

Do not test rules only in isolation. Test both the change workflow and the actual path from repository to PEP.

| Test case | Expectation |
| --- | --- |
| Revision has invalid JSON schema or unknown operator | Blocked at validation; never activated |
| Draft has an unintended `allow all` rule | Caught by lint/test guardrails, giving reviewers grounds to reject |
| Reviewer approves hash A, author changes it to hash B | Approval A is invalid for B |
| User with only `policy:draft` calls publish | Denied; active pointer unchanged |
| Admin of tenant A publishes for tenant B | Blocked due to wrong scope; channel B untouched |
| Two concurrent publishes with same expectedRevision | Only one succeeds; the other receives a conflict |
| Publisher audit/outbox fails inside transaction | Active pointer does not commit if auditing is mandatory |
| Rollback to a known-good revision | `activeRevision` reverts to old version; `generation` increments; audit records rollback |
| PDP receives a bundle with wrong scope or bad hash | Rejected; execution denied and operational error alerted |
| Tenant A and B share the same revision number | Cache/PDP still selects the right bundle per scope |
| Global deny conflicts with tenant allow | Outcome follows the designed combining algorithm |
| Required active policy not found | Request is not automatically allowed |
| PDP/distributor timeout | Fails closed per policy; no unauthorized action occurs |
| Invalidation message lost | Poll/reconciliation detects new generation within required SLA |
| Role/grant revoked while policy unchanged | Next request evaluates against current membership per revocation target |
| Resource state changes after permission check | Unauthorized side effect does not commit after conditions changed |
| User attempts BOLA/IDOR by modifying resource ID | Cross-tenant resource is neither returned nor modified; response leaks no metadata |
| Production has not released staging policy | Staging revision is never accidentally applied in production |

For integration tests, log the **revision/generation used in the decision**, along with `requestId` and audit fields sufficient to reproduce failures. Verify both responses and data state: an HTTP `403` where the database was still updated remains an authorization vulnerability.

## 13. Practical scenario: changing report export policy

An application has two tenants:

- **Tenant A:** role `analyst` may view dashboards but may not export customer data.
- **Tenant B:** role `analyst` may export summary reports when `classification=internal` and the user has recently performed strong authentication.
- **Global baseline:** never export customer data belonging to another tenant, and never allow export if the dataset's owner/tenant cannot be determined.

The product team wants to grant Tenant A's `analyst` conditional permission to export summary reports. Design a change through the repository:

1. Create a new revision of the effective bundle for Tenant A without modifying the currently active revision's content.
2. Specify the `allow` rule for `report:export` and how the global deny remains intact.
3. Prepare test cases for three groups: `analyst` in A, `analyst` in B, and an external non-tenant user. Add cases for policy engine timeout, missing `classification`, and an export containing cross-tenant data.
4. Require review and approval bound to the exact revision/hash; test in staging, then publish to production using `expectedRevision`.
5. Record the activation event, verify generation on PDPs, and measure `report:export` allow/deny rates post-release.
6. If out-of-scope data export is detected, revert the pointer to the prior revision, verify PDPs adopt the newly active revision, and re-verify sensitive operations.

A complete solution must specify **which policy is active for which tenant and environment**, check permissions across **subject – action – resource – context** using trusted data, include tests against unintended grants, and provide a controlled rollback path.

## 14. Adoption checklist

Before taking a policy repository into production, check these questions:

- Does each policy have a **schema, revision, and immutable content** to uniquely identify what was approved and released?
- Does every running version have an explicit **scope/tenant/environment**, a single active pointer, and clear combining rules?
- Are `draft / approve / publish / rollback` permissions enforced on the server and independently audited?
- Does the pipeline verify schemas, privilege expansions, denial cases, and cross-tenant access before activation?
- Does the publisher handle concurrency, guarantee auditing, and broadcast cache invalidations?
- Do PDPs/PEPs fail safely when policies are missing, corrupted, experiencing source errors, or insufficiently fresh?
- Are active revisions/generations, distribution latency, denial rates, and tested rollback procedures monitored?
- Do data-executing endpoints and workers enforce permissions against **actual resources and current tenants**, even when policies change mid-request?

A well-designed policy repository delivers **traceability and change control** for an authorization system. Overall system security depends simultaneously on current entitlement data sources, revision distribution, policy evaluation, and server-side enforcement points.
