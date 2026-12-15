# Inconsistent Endpoint Policy: Divergent Authorization Policies Across Endpoints

A system can enforce strict permission checks on its primary endpoint and still be bypassed through a secondary endpoint. For instance, `PATCH /api/documents/:id` denies a `viewer` from editing a document, whereas `POST /api/documents/bulk-update` or a GraphQL mutation calls the repository directly and succeeds in updating. This is **inconsistent endpoint policy**: the same business action or data boundary is guarded by differing conditions, missing conditions, or incompatible policy versions.

This lesson belongs to the **Common flaws** chapter of module **`SECURITY_AUTHORIZATION_FUNDAMENTALS`**. It applies the **subject – action – resource – context** model, distinguishing authentication from authorization decisions, RBAC/ABAC, object-level and tenant-level permissions, server-side checks, policy management, auditing, and testing access vulnerabilities. The objective is to detect inconsistency, design trustworthy enforcement points, and test every path executing an action.

## 1. Understanding the problem correctly

In authorization, an **endpoint** is a technical entry point; an **action** is the business operation requiring protection. Multiple endpoints can perform the same action. Conversely, a single endpoint can perform multiple actions depending on parameters or business branches.

For example, document renaming can appear through:

| Entry Point | Invocation | True Action to Protect |
| --- | --- | --- |
| REST detail | `PATCH /documents/:id` | `document:update` or `document:rename` |
| REST bulk | `POST /documents/bulk-update` | `document:update` for **each** object |
| GraphQL mutation | `updateDocument(id, input)` | `document:update` |
| WebSocket command | `document.rename` | `document:update` |
| Data import | `POST /documents/import` | `document:create` and possibly `document:update` |
| Async job | Worker processing rename request | Check delegation per job contract |
| Internal API | Service A calls document service | Identical resource boundaries, with service/delegation auth |

The flaw emerges when those paths do not enforce the same set of security invariants. For example, the REST route checks role and owner while bulk checks only role; GraphQL trusts `tenantId` from input; a worker ignores permission revocation; or one endpoint runs a new policy version while another runs a stale version beyond allowed limits.

**Not every path must return the exact same HTTP status or share the same UX.** Consistency must hold across business permissions, tenant boundaries, resource conditions, and zero unauthorized side effects. REST may return `403`, GraphQL may return a protocol-level application error, yet both must block the exact same unauthorized operation.

## 2. Running example: multi-tenant documents

A document management platform serves tenants A and B. Illustrative policy:

- `viewer` may read permitted documents within the tenant.
- `editor` may rename documents they own that are unlocked, in a tenant with an active membership.
- `tenant_admin` may rename other documents in the tenant, yet **cannot** override the rule forbidding edits to locked documents.
- No ordinary tenant role may edit data in another tenant.
- Every request must rely on verified session/token info and current permissions. Missing info or policy engine errors must **fail closed**.

Suppose Minh is an `editor` in tenant A; document `doc-A-own` belongs to Minh and is unlocked. Minh may rename that document via any supported entry point. However, Minh must not rename someone else's `doc-A-other`, locked `doc-A-locked`, or `doc-B-secret` in tenant B—whether sent via REST detail, bulk, or GraphQL.

Expected matrix:

| Subject | Resource | REST detail | Bulk | GraphQL | Worker |
| --- | --- | --- | --- | --- | --- |
| Editor A | Owned, unlocked, in A | Allow | Allow | Allow | Per valid delegation |
| Editor A | Owned by someone else in A | Deny | Deny | Deny | Deny |
| Editor A | Locked document in A | Deny | Deny | Deny | Deny |
| Editor A | Tenant B document | Deny/conceal | Deny/conceal | Deny/conceal | Deny |
| Viewer A | Any document in A | Deny for update | Deny | Deny | Deny |

This table defines **authorization**; exact error codes depend on protocol and object-concealment policy. For out-of-tenant data, many apps return `404` to avoid confirming existence. Error behavior must align with the information-protection model.

## 3. Symptoms and consequences

Observed indicators include:

1. The "Edit" button is hidden and the detail API returns `403`, yet the bulk API accepts unauthorized document IDs.
2. `GET /documents/:id` checks object rights; `GET /documents/search` returns metadata/counts for out-of-scope documents.
3. The export-creation API checks `report:export`, yet the worker pulls the job and reads all records by the `tenantId` in the message.
4. REST uses `requireRole("editor")` middleware while GraphQL checks only login status.
5. `DELETE` enforces deny on locked documents, yet an archive or soft-delete endpoint with equivalent impact omits the deny.
6. The same user switches tenants across two tabs; endpoint A uses tenant A's role while endpoint B merges roles from A and B.
7. Decision caches omit `action` or `resourceId`, serving a read `allow` to an update path.
8. One endpoint uses the latest policy revision while another service runs an outdated policy past the published revocation SLA.

Consequences include **BFLA** (*Broken Function Level Authorization*), **BOLA/IDOR** (*Broken Object Level Authorization/Insecure Direct Object Reference*), metadata leaks via search, cross-tenant edits, over-scoped exports, and broken ABAC rules.

An HTTP `403` returned after the database was already updated remains an authorization flaw. Outcomes must be verified by **effective access and actual side effects**, not response status alone.

## 4. Locating trust boundaries

```mermaid
flowchart TD
    A[REST endpoint] --> S[Document application service]
    B[GraphQL mutation] --> S
    C[Bulk/import endpoint] --> S
    D[WebSocket command] --> S
    E[Queue worker] --> S
    S --> I[Resolve verified identity and tenant]
    I --> R[Load resource with tenant scope]
    R --> P{Shared policy enforcement point}
    P -->|Deny| X[Reject + audit]
    P -->|Permit| W[Commit guarded operation]
    W --> L[Action audit / outbox]
    T[Current membership and policy] --> P
```

This is a **target design pattern**. To keep it secure, passing through the application service must be genuinely mandatory for every path capable of modifying resources. No public repository method in workers or resolvers may write directly bypassing enforcement.

The Policy Enforcement Point (PEP) must run on the server/service owning the data. The Policy Decision Point (PDP) evaluates `subject, action, resource, context`. The PEP enforces the result before triggering side effects. An API gateway can authenticate or perform coarse checks, yet lacks full object context to replace service-level checks.

Recognize distinct trust boundaries at queues and between services: a message carrying caller-supplied `userId`/`tenantId` is not proof of delegation. Workers must verify origin, scope, and permission-evaluation strategy at processing time.

## 5. Common root causes

| Root Cause | Example | Remediation Mechanism |
| --- | --- | --- |
| Authorization only at router | `PATCH` has middleware, `bulkUpdate` lacks it | Mandatory checks inside the application service |
| Duplicated conditions | Route A checks owner + lock, B checks role only | Share one policy/PEP per business action |
| Confusing endpoints with actions | `POST` treated generically without splitting create/update/delete | Explicit action catalog mapped per path |
| Mis-scoped roles | Editor rights in B used to edit A's document | Tenant-membership-scoped roles/grants |
| Client data used as authority | Input carries `isAdmin=true` or `ownerId` | Derive verified context and resources from trusted sources |
| Queries missing tenant scope | `findById(id)` returns metadata | Tenant-scoped queries and object-level checks |
| Filtering after pagination | Search counts/aggregates out-of-scope records | Filter at source before count/pagination/aggregation |
| Cache keys missing dimensions | Old `allow` reused across actions/resources | Key by subject/tenant/action/resource/context/version |
| Workers skipping checks | Job executes after permission revocation | Delegation contract and timely re-checks |
| Policy version drift too long | One instance runs superseded rules | Revision distribution, invalidation, staleness bounds |
| Catching errors and continuing | PDP timeout → route defaults to success | Uniform fail-closed across all paths |
| Checking permissions after writing | Updates first, then calls `authorize` | PEP before side effects; re-check for TOCTOU |

Fixing root causes at the **appropriate shared layer** beats patching individual routes. However, avoid creating an overly generic `isAuthorized(user)` helper lacking resource/action/context: centralizing code that still makes wrong decisions is just another form of inconsistency.

## 6. Action catalog and authorization contract

An entry-point-to-action mapping table is a practical tool:

| Entry Point | Protected Action | Checked Target | Conditions |
| --- | --- | --- | --- |
| `GET /documents/:id` | `document:read` | Single document | Tenant + view rights + classification |
| `PATCH /documents/:id` | `document:update` | Target document | Tenant + role/grant + owner + lock |
| `POST /documents/bulk-update` | `document:update` | Each document in list | Same update policy per item |
| `POST /documents/export` | `document:export` | Dataset scope | Export scope, tenant, sensitive data, MFA |
| `DELETE /documents/:id` | `document:delete` | Target document | Dedicated delete rights, resource state |
| `POST /tenants/:id/roles` | `user:assign-role` | Target user's membership | Actor, target tenant, assignable roles |
| GraphQL `updateDocument` | `document:update` | Target document | Identical policy to REST |
| Worker `document.rename` | `document:update` or delegated task grant | Document at execution time | Scope, validity, timing, and target |

**Do not assign actions mechanically by route name.** For example, bulk update might change `ownerId` or `classification`; those may be distinct actions (`document:change-owner`, `document:classify`) needing higher privileges. Validate inputs and translate them into clearly scoped business commands.

Separate conditions into:

- **Global invariants:** valid authentication, active tenant membership, tenant isolation, default deny, never permit when policy is indeterminate.
- **Action conditions:** roles/grants for `document:update` differ from `document:read`.
- **Object conditions:** owner, lock, classification, state, object share grants.
- **Context conditions:** authentication level, time, policy version, delegation, processing purpose if required by policy.

The PEP must enforce these conditions under a consistent contract—not just identical helper names across endpoints.

## 7. TypeScript shared-service implementation example

This snippet illustrates sharing a PEP across REST detail, bulk, and GraphQL. Ports `getMembership`, `findDocumentWithinTenant`, `decide`, and `updateGuarded` must be implemented against real identity, repository, and policy engines. This is an educational example; token/signature verification and transport handling are omitted.

```ts
type Principal = Readonly<{ userId: string; sessionId: string }>;

type RequestContext = Readonly<{
  principal: Principal;      // From trusted auth middleware
  tenantId: string;          // Verified against membership on server
  requestId: string;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
  version: number;
}>;

type Membership = Readonly<{
  status: "active" | "suspended";
  tenantId: string;
  roles: readonly string[];
}>;

type PolicyDecision =
  | Readonly<{ effect: "Permit"; revision: number }>
  | Readonly<{ effect: "Deny"; revision: number; reasonCode: string }>
  | Readonly<{ effect: "Indeterminate"; reasonCode: string }>;

type Ports = {
  getMembership(userId: string, tenantId: string): Promise<Membership | null>;
  findDocumentWithinTenant(id: string, tenantId: string): Promise<Document | null>;
  decide(input: {
    subject: { userId: string; tenantId: string; roles: readonly string[] };
    action: "document:update";
    resource: Document;
    context: { requestId: string };
  }): Promise<PolicyDecision>;

  // Must check tenant, version, and critical conditions at write time.
  // Every operation with side effects must traverse the guarded path.
  updateGuarded(input: {
    documentId: string;
    tenantId: string;
    expectedVersion: number;
    actorId: string;
    newTitle: string;
  }): Promise<void>;
  auditDecision(input: {
    requestId: string;
    actorId: string;
    tenantId: string;
    resourceId: string;
    action: "document:update";
    decision: "Permit" | "Deny";
    revision: number;
  }): Promise<void>;
};

class NotFound extends Error {}
class Forbidden extends Error {}
class PolicyUnavailable extends Error {}
class InvalidRequest extends Error {}

export class DocumentService {
  constructor(private readonly ports: Ports) {}

  async rename(ctx: RequestContext, id: string, newTitle: string): Promise<void> {
    if (!newTitle.trim() || newTitle.length > 200) {
      throw new InvalidRequest();
    }

    const membership = await this.ports.getMembership(
      ctx.principal.userId, ctx.tenantId
    );
    if (
      !membership ||
      membership.tenantId !== ctx.tenantId ||
      membership.status !== "active"
    ) {
      throw new Forbidden();
    }

    // Query directly within the verified tenant to prevent IDOR.
    const doc = await this.ports.findDocumentWithinTenant(id, ctx.tenantId);
    if (!doc) throw new NotFound();

    const decision = await this.ports.decide({
      subject: {
        userId: ctx.principal.userId,
        tenantId: ctx.tenantId,
        roles: membership.roles
      },
      action: "document:update",
      resource: doc,
      context: { requestId: ctx.requestId }
    });

    if (decision.effect === "Indeterminate") {
      // Policy/attribute error -> must not execute.
      throw new PolicyUnavailable();
    }

    await this.ports.auditDecision({
      requestId: ctx.requestId,
      actorId: ctx.principal.userId,
      tenantId: ctx.tenantId,
      resourceId: doc.id,
      action: "document:update",
      decision: decision.effect,
      revision: decision.revision
    });

    if (decision.effect !== "Permit") throw new Forbidden();

    await this.ports.updateGuarded({
      documentId: doc.id,
      tenantId: ctx.tenantId,
      expectedVersion: doc.version,
      actorId: ctx.principal.userId,
      newTitle
    });
  }
}

// REST detail calls service.rename(ctx, id, title).
// GraphQL mutation calls the same service.rename(ctx, id, title).
// For bulk, iterate each ID through service.rename or run a transaction
// sharing the exact same PEP and conditions for EVERY object.
```

**Practical constraints to address in production:**

1. `ctx.tenantId` must be derived or verified from trusted membership. Forwarding client `X-Tenant-Id` straight into `ctx.tenantId` without validation is a flaw.
2. `updateGuarded` must enforce tenant bounds and mutable policy attributes (owner/lock/role) per the application's consistency model. Checking only document `version` does not catch a revoked role if memberships change independently.
3. `auditDecision` here logs the decision prior to mutation; auditing successful business execution requires a separate post-commit event (ideally via transactional outbox if durability is mandatory). Never equate `Permit` with a successful update.
4. If auditing is mandatory for an operation, handle audit-write failures explicitly; never silently ignore errors on sensitive paths.
5. Bulk operations may require **all-or-nothing** or **partial success**. Never assume looping over service calls and failing midway is atomic. Define the contract and guarantee zero out-of-scope items are modified, even within a shared transaction.
6. An authorized update may return `409 Conflict` when a resource changes concurrently; that is a state conflict, distinct from an authorization denial.
7. Control repository usage from other entry points; if a worker can still invoke a direct update bypassing the service, consistency is not yet guaranteed.

This shared pattern makes new routes less likely to drop PEPs, though you must still test real execution paths and audit other write points.

## 8. Bulk updates: one policy per object

Suppose the request is:

```json
{
  "documents": [
    { "id": "doc-A-own", "title": "New Name A" },
    { "id": "doc-A-other", "title": "New Name B" },
    { "id": "doc-B-secret", "title": "New Name C" }
  ]
}
```

The sender may update only `doc-A-own`. If the bulk endpoint checks the `editor` role once and runs `UPDATE documents SET title = ... WHERE id IN (...)`, the remaining two objects are modified illegally.

Two valid designs depending on contract:

**Atomic bulk:** evaluate permissions for all items within an appropriate snapshot/transaction; if any item is unauthorized, roll back everything so zero items change. Re-verify conditions that may mutate inside the consistency boundary.

**Partial bulk:** process each item independently, returning per-item permitted or denied results. Never let error messages for tenant B items leak out-of-scope metadata; forbidden data must remain untouched.

Either way, **per-resource** permission checks are mandatory. Checking a "representative item" or `documents[0]` alone is insufficient.

Check property-level rights too: if any item sets `ownerId` or `classification`, require the corresponding action permission or reject those fields. Never reuse `document:update` to implicitly permit tenant transfers.

## 9. List, search, and export: consistent read scope

Inconsistency does not only cause unauthorized writes; it also leaks data via lists, search, and exports.

**List/detail:** `GET /documents/:id` returns only documents the user may view, while `GET /documents` runs a default query returning all tenant documents. Enforce per-object read permissions or a provably equivalent query scope.

**Search:** applying policy after fetching a page of results allows `totalCount`, facets, or page offsets to reveal hidden documents. Push permissions into the query or apply a strategy guaranteeing **filtering before counting, sorting, and pagination** when those outputs depend on the permitted set.

**Export:** the frontend renders a filtered list while the export job queries the database directly by tenant. `document:read` does not imply `report:export`; enforce a dedicated action, dataset limits, and output file controls.

**Field-level:** the detail endpoint hides `internalNotes`, yet CSV exports include that column. Bind projections/serializers to data permissions across all protocols. Permission to view a document does not mean every field is viewable or every export format is downloadable.

Rule of thumb: define **visible objects** and **returnable fields** via testable policies, then ensure list/search/export all conform. Never treat "frontend filtering" as a security boundary.

## 10. Sessions, tokens, policy revisions, and caches

The same action can evaluate differently when authorization data goes stale:

| Dynamic Change | Inconsistency Risk | Control |
| --- | --- | --- |
| Role revoked | REST queries fresh membership, worker trusts stale JWT role | Align freshness requirements and revocation |
| User switches tenant | Detail API uses new tenant, GraphQL uses global tenant variable | Immutable per-request context |
| Policy revision changes | Instance A uses rev 20, B stays on rev 17 | Propagate revisions, bound staleness, monitor |
| Resource owner/lock changes | Endpoint checks before update while state mutates | Conditional update/transaction/re-check |
| Authorization cache | Read `allow` reused for update | Key by subject/tenant/action/resource/context |
| Policy engine fails | Route A denies, route B `catch { return true }` | Uniform fail-closed across all paths |

Define **revocation latency targets** for roles/grants and policies. Some systems permit bounded caching for low-sensitivity reads, while exports or privilege mutations demand verification closer to execution time. Differing timing strategies across endpoints are consistent only when satisfying explicitly designed freshness and security requirements.

Decision caches need tight keys. A `Permit` for `subject=user-A, tenant=A, action=document:read, resource=doc-1` must never apply to `document:update`, `doc-2`, or tenant B. Whenever resource or grant state changes, include revisions in keys or re-evaluate.

## 11. Standardizing Deny, NotApplicable, and PDP errors

Endpoints sharing a PDP can still react inconsistently to its responses:

- REST route proceeds only when `decision.effect === "Permit"`.
- GraphQL resolver checks `decision.effect !== "Deny"`, accidentally admitting `NotApplicable` or `Indeterminate`.
- Worker catches timeouts and continues anyway "to avoid losing jobs".

The safe rule is **only a valid `Permit` unlocks execution**, alongside fulfilling all mandatory obligations.

| Status | PEP Handling | Typical HTTP |
| --- | --- | --- |
| No valid identity | Halt prior to policy evaluation | `401` |
| `Deny` | Do not execute, audit appropriately | `403` or `404` to conceal resource |
| `NotApplicable` | Deny by default | `403`/`404` per policy |
| `Indeterminate`, policy failed to load | Fail closed and raise ops error | Standardized `500`/`503` |
| `Permit` with unmet obligation | Block or route to obligation flow | Per API contract |
| `Permit` with all conditions met | Execute controlled operation | Success or business error |

Protocol-level responses may legitimately differ. The invariant is **zero paths may convert "unpermitted" or "indeterminate" into unauthorized side effects**.

## 12. Matrix testing across endpoints

Build a matrix mapping **action → entry points → subject/resource/context**, anchored to approved policy expectations.

| Test Case | REST detail | Bulk | GraphQL | Worker | Invariant |
| --- | --- | --- | --- | --- | --- |
| Editor A updates own/unlocked doc | `Permit` | `Permit` | `Permit` | Per valid delegation | Only valid doc changes |
| Editor A updates another's doc | `Deny` | `Deny` | `Deny` | `Deny` | DB unchanged |
| Viewer A updates own doc | `Deny` | `Deny` | `Deny` | `Deny` | DB unchanged |
| Admin A updates locked doc | `Deny` | `Deny` | `Deny` | `Deny` | Lock rule enforced |
| Editor A updates tenant B doc | `Deny`/`404` | `Deny`/`404` | `Deny`/conceal | `Deny` | B neither leaked nor edited |
| Membership A suspended | `Deny` | `Deny` | `Deny` | `Deny` | Stale role rejected |
| PDP timeout | Fail closed | Fail closed | Fail closed | Fail closed | Zero side effects |
| Resource owner changes mid-request | Check version/condition | Equivalent | Equivalent | Equivalent | No unauthorized write |

Coverage requires both **positive controls** (truly permitted actions) so solutions don't merely "block everything", and **negative tests** proving unauthorized paths are blocked.

Each test must assert response, audit, and post-operation state. For bulk, inspect every item and atomic/partial semantics; for exports, inspect files and job status; for search, inspect items, counts, and facets.

## 13. Property-invariant testing example

The example below defines a shared contract running identical scenarios across multiple adapters. `createLab` and `invoke` are harness ports for the application that must be wired to real test routes and storage. Tests never derive expected outcomes from the policy engine under test.

```ts
import { describe, expect, test } from "vitest";

type EntryPoint = "rest" | "graphql" | "bulk";
type Role = "viewer" | "editor" | "tenant_admin";

type Scenario = {
  name: string;
  role: Role;
  subjectTenant: "A" | "B";
  resourceTenant: "A" | "B";
  owner: boolean;
  locked: boolean;
  expectedAllowed: boolean;
};

const matrix: Scenario[] = [
  {
    name: "editor A edits own document",
    role: "editor", subjectTenant: "A", resourceTenant: "A",
    owner: true, locked: false, expectedAllowed: true
  },
  {
    name: "viewer cannot edit",
    role: "viewer", subjectTenant: "A", resourceTenant: "A",
    owner: true, locked: false, expectedAllowed: false
  },
  {
    name: "editor cannot edit cross-tenant document",
    role: "editor", subjectTenant: "A", resourceTenant: "B",
    owner: true, locked: false, expectedAllowed: false
  },
  {
    name: "admin cannot edit locked document",
    role: "tenant_admin", subjectTenant: "A", resourceTenant: "A",
    owner: false, locked: true, expectedAllowed: false
  }
];

type Snapshot = {
  id: string;
  tenantId: string;
  title: string;
  version: number;
};

declare function createLab(scenario: Scenario): Promise<{
  invoke(point: EntryPoint, title: string): Promise<{ allowed: boolean }>;
  readStoredResource(): Promise<Snapshot>;
  forbiddenSideEffectCount(): Promise<number>;
  close(): Promise<void>;
}>;

describe("Inconsistent endpoint policy regression", () => {
  for (const point of ["rest", "graphql", "bulk"] as const) {
    test.each(matrix)(point + ": $name", async scenario => {
      const lab = await createLab(scenario);
      try {
        const before = await lab.readStoredResource();
        const forbiddenEffectsBefore = await lab.forbiddenSideEffectCount();
        const title = "Edited by test";

        const result = await lab.invoke(point, title);
        expect(result.allowed).toBe(scenario.expectedAllowed);

        const after = await lab.readStoredResource();
        if (scenario.expectedAllowed) {
          expect(after.title).toBe(title);
          expect(after.tenantId).toBe(before.tenantId);
        } else {
          expect(after).toEqual(before);
          expect(await lab.forbiddenSideEffectCount())
            .toBe(forbiddenEffectsBefore);
        }
      } finally {
        await lab.close();
      }
    });
  }
});
```

Requirements for meaningful tests:

1. Fixtures must provision **real test users/tokens/sessions**, memberships, and cross-tenant/cross-owner resources—never merely passing client-supplied roles.
2. `invoke` exercises each transport's entry point and **normalizes results to allowed or denied**. Verify transport-specific HTTP/GraphQL contracts inside adapters.
3. `readStoredResource` reads test storage directly to assert postconditions independently of the API.
4. `forbiddenSideEffectCount` checks unintended side effects such as business events, files, or queues. Legitimate deny audits must not be miscounted as forbidden side effects.
5. For partial-success bulk, inspect every individual resource; a single top-level `allowed` flag is not a sufficient oracle.
6. Add tests for sensitive field edits, search/export, policy timeouts, role revocation, and concurrent requests.
7. Whenever code introduces a new endpoint performing `document:update`, register an adapter in the same suite while auditing remaining direct write paths.

Useful property invariant: **across every entry point capable of executing action X, every request denied by policy must produce zero X effects on unauthorized resources.** This is stronger than comparing two arbitrary status codes.

## 14. Analyzing findings when policy drift is detected

A finding report should contrast the two divergent paths:

| Element | Properly Protected Endpoint | Vulnerable Endpoint |
| --- | --- | --- |
| Entry point | `PATCH /documents/:id` | `POST /documents/bulk-update` |
| Subject | Tenant A editor | Same subject/token |
| Resource | `doc-A-other` | Same ID `doc-A-other` |
| Expectation | Deny (not owner) | Deny |
| Observed | `403`, DB unchanged | `200`, DB modified |
| Hypothesized cause | Service invokes PDP with object | Bulk writes directly to repository after role check |
| Remediation | Retain shared PEP | Bulk applies PEP/transaction per item |
| Retest | Unchanged | Blocked and DB unchanged |

When assessing severity, evaluate exposed/modified/deleted data, required roles, object count, cross-tenant reach, and repeatability. Never classify purely by status differences; primary evidence is **reproducible unauthorized access or impact**.

Reports should include redacted requests, `requestId`, fixture IDs, before/after state, policy revision, and impact summary. Never include raw access tokens, secrets, or sensitive production data.

## 15. Preventing recurrence through engineering process

Beyond patching code, establish processes so new endpoints do not drop authorization:

- **Action and owner catalog:** every action has documented policy, owning service, and known entry points.
- **API change reviews:** PRs adding REST/GraphQL/worker routes state the action, resource, tenant, subject provenance, and enforcement point.
- **Restrict direct write paths:** repository mutations are invoked only inside permission-enforcing application services; enforce via code review or architectural checks so controllers/workers don't bypass them.
- **Policy-as-code / central repository:** version and review policies while enforcing at runtime; policy files alone aren't enforcement.
- **Mandatory negative tests:** low roles, non-owners, cross-tenant, locked resources, policy failures, and revoked roles.
- **Multi-transport test runs:** reuse the business-action matrix across all active transport adapters.
- **Drift monitoring:** track deny/allow ratios, policy revisions, errors, and sensitive actions; PEP audits expose routes generating no decision records.
- **Post-fix retesting:** previously exploitable requests must now fail while positive controls remain green.

Govern policy evolution deliberately. If an endpoint legitimately requires different business rules, **define a distinct action or policy scope intentionally**, update documentation/tests, and review—rather than letting silent divergence creep into code.

## 16. Practice exercise

A project management app exposes:

- REST `PATCH /projects/:id`.
- GraphQL `updateProject(id, input)`.
- Bulk API `POST /projects/bulk-update`.
- Worker processing `project.rename` jobs.
- Tenant A has Minh (`member`) and Lan (`project_manager`); Tenant B has An (`project_manager`).
- Policy: `member` may edit only owned, unarchived projects; `project_manager` may edit projects within their tenant, still barred from archived projects; all cross-tenant operations are denied.

Tasks:

1. Map entry point → action → resource → context → expected PEP.
2. Write at least **10 test cases** covering valid/invalid roles, owner/non-owner, archived/unarchived, A/B tenants, suspended memberships, and policy service errors.
3. Suppose REST calls `authorizeProjectUpdate` while GraphQL only checks `isAuthenticated`. Trace the unauthorized mutation path and pinpoint where to fix in the service.
4. For bulk containing one permitted project and one forbidden project, describe both atomic and partial semantics with valid DB postconditions.
5. Propose a contract handling jobs queued prior to role revocation; specify when permissions must be re-checked.
6. Write a cross-entry-point test proving the same `member` cannot rename someone else's project over any transport.
7. Write a brief finding report covering impact, root cause, and retest.

A complete solution identifies the **shared policy enforcement point**, while preserving accurate action, resource, and tenant resolution on every request.

## 17. Checklist for preventing inconsistent endpoint policy

Before shipping a new API or workflow to production, verify:

1. Every entry point defines a concrete business action and **resource-level permissions**.
2. Enforcement lives in the service owning the data; gateways/UI act only as supporting layers.
3. RBAC/ABAC, owner, tenant, resource state, and obligation rules apply identically per policy contract.
4. No controller, GraphQL resolver, bulk handler, queue worker, or internal API writes directly bypassing PEP.
5. List/search/export enforce filters before count/pagination/aggregation and apply field-level permissions.
6. Never allow when membership/policy is indeterminate, PDP errors, cache is stale, or mandatory obligations fail.
7. Roles/grants never merge across tenants; session context binds per request with clear freshness limits.
8. Verify postconditions across data, files, events, and jobs on all denials—not HTTP statuses alone.
9. Maintain a test matrix covering every transport implementing the action, with both positive controls and negative tests.
10. Policy revisions, audit decisions, and business outcomes suffice to investigate discrepancies.
11. New endpoints and policy updates undergo review, regression testing, and safe rollback planning.

**Inconsistent endpoint policy** is an enforcement gap across multiple execution paths. To prevent it, decide based on **real subject, action, resource, and context** on the server, ensure every path to the same resource upholds shared authorization invariants, and verify via cross-endpoint tests confirming zero unauthorized side effects.
