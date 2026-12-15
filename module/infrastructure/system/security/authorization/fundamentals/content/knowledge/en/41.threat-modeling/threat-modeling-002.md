# Abuse Case: Modeling Abuse Scenarios in Authorization

A feature can work properly for legitimate users while still leaving an access path open for unauthorized ones. For example, a project manager can open documents belonging to their project via `GET /documents/{id}`. If the API only checks that the caller is signed in, someone from project A could try a document ID from project B and receive data they are not allowed to read. Normal functional testing will not necessarily catch this issue.

An **abuse case** describes how an actor intentionally misuses, oversteps boundaries, or exploits a system feature to achieve an adverse goal. In **threat modeling**, abuse cases turn the question "how does the feature work?" into "who can do what beyond their granted permissions, through which path, and with what impact?". From there, the engineering team identifies required controls, tests, and operational evidence.

This lesson belongs to the **Threat modeling** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its scope focuses on authorization decisions based on **subject, action, resource, and context**, the difference between authentication and authorization, RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and access-vulnerability testing. Examples use a fictional project-management SaaS application; identifiers are for learning purposes only.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **use case**, **abuse case**, **threat**, **vulnerability**, and **security control**.
2. Construct abuse cases from protected assets, actors, entry points, trust boundaries, and authorization assumptions.
3. Recognize abuse patterns including BOLA/IDOR, horizontal/vertical privilege escalation, tenant hopping, confused deputy, and scope violations in bulk operations.
4. Translate each abuse case into security invariants, controls, and server-side enforcement tests.
5. Record risk levels, owners, test results, and audit signals to manage abuse cases across the development lifecycle.

## 1. Understanding abuse cases accurately

A **use case** documents a legitimate user goal: "a member reads documents of a project they participate in." An **abuse case** describes an unauthorized intent: "a member uses the document API to read documents from another project." The exact same endpoint may serve both; the difference lies in the **subject's permissions on the resource and context**.

| Concept | Question | Example |
| --- | --- | --- |
| Use case | What is the user allowed to do? | Member reads a document in their own project |
| Abuse case | How might an actor intentionally misuse the flow? | Member reads a document in a project they have no access to |
| Threat | What could harm an asset? | Cross-tenant data exposure |
| Vulnerability | What technical/process weakness creates the opportunity? | API fetches document by ID without checking tenant and ACL |
| Security control | What mechanism prevents, detects, or mitigates it? | Tenant-scoped query, object-level permission check, cross-tenant tests |
| Residual risk | What risk remains after controls are applied? | Delayed permission updates within a defined consistency window |

An abuse case **does not automatically prove a vulnerability exists**. It is an attack or misuse hypothesis that must be analyzed and verified. Nor is every abnormal usage malicious: sync bugs, outdated clients, or accidental mistakes can produce requests identical to an attack. Defensive policies must hold in both cases.

### 1.1. An abuser's goal often differs from the invoked action

An attacker may:

- Want to **read data** outside their permission scope: another user's documents, another tenant's records, sensitive reports.
- Want to **modify data** by changing resource IDs, abusing bulk-update endpoints, or exploiting background processing paths.
- Want to **expand privileges** by self-assigning roles, altering ACLs, or modifying policies via administrative APIs.
- Want to **retain revoked access** using still-valid sessions/tokens or stale decision caches.
- Want to **abuse higher-privileged services**: delegating work to workers/service accounts that skip caller authorization.
- Want to **hide activity** by using unaudited API paths or abusing log-administration privileges.

When writing an abuse case, state the **adverse goal** separately from the **execution technique**, so the team does not merely patch one specific endpoint while leaving equivalent paths open.

## 2. Identifying the system, assets, and trust boundaries

Before writing scenarios, understand **who can call what**, where data and permissions live, which components are trusted, and where authorization decisions are enforced.

Example SaaS architecture:

```mermaid
flowchart LR
    U[Browser / Mobile client] -->|Access token + request| API[API / PEP]
    API -->|Reads identity and policy facts| PDP[Policy Decision Point]
    PDP --> ROLE[(Role / ACL / Tenant store)]
    API -->|Tenant-scoped query| DB[(Document store)]
    API -->|Creates export job| Q[Queue]
    Q --> W[Export worker]
    W --> DB
    W --> OBJ[(Object storage)]
    API --> A[(Audit events)]
    W --> A
```

Critical trust boundaries:

1. **Client → API:** document IDs, roles, tenants, actions, filters, or `isAdmin` flags sent by the client are all untrusted inputs.
2. **API → policy/DB:** the API must fetch the verified identity and sufficiently fresh permission facts, scoped to the tenant and object.
3. **API → queue/worker:** a job validly created at submission time does not automatically allow the worker to skip permission checks during execution or result delivery.
4. **Worker → storage/download:** URLs or object keys must not become an unauthorized data-read path.
5. **Service → audit:** logs must prove who decided, who executed, and what the outcome was, while restricting read and modification access to history.

### 2.1. Asset and actor map

| Asset | Why it matters | Actors to analyze |
| --- | --- | --- |
| Documents, reports, attachments | May contain customer data and internal information | Valid users in other projects; members of other tenants |
| Role assignments and ACLs | A single misgrant can expose many resources | Regular members, tenant admins, service accounts |
| RBAC/ABAC policies | Wrong policies can alter permissions at scale | Policy editors, deployment bots, compromised admin sessions |
| Sessions, access/refresh tokens | Allow API calls and maintain sessions | Bearers of leaked tokens, old sessions, untrusted devices |
| Background jobs, object storage, exports | Can bypass initial API checks | Job creators, workers running with system privileges |
| Audit logs | Evidence of changes and access attempts | Log readers, administrators trying to erase trails |

Subjects can be human users, machine accounts, or automated processes. Never assume all **admins** are unconditionally trusted: tenant admins are usually allowed to manage one tenant, yet must not interfere with other tenants or alter platform guardrails.

## 3. Template for writing a verifiable abuse case

A useful record needs enough detail for developers to know where to block, QA to know what to test, and operations to know which signals to monitor.

| Field | Content to record |
| --- | --- |
| **ID and name** | E.g., `AB-01: Cross-project document read via ID` |
| **Abused use case** | Original legitimate API/flow |
| **Asset and goal** | Which data/permission is at risk, attacker's desired outcome |
| **Actor and starting point** | Regular user, tenant admin, service account; initial permissions |
| **Entry point** | Endpoint, event, worker, admin page, storage/download |
| **Preconditions** | Signed in, knows/guesses ID, holds token, allowed to create jobs, etc. |
| **Challenged trust assumption** | E.g., "having a valid session allows reading any document by ID" |
| **Abuse action sequence** | Steps detailed enough for authorization analysis and testing |
| **Unauthorized outcome** | Reading, modifying, granting permissions, or leaking info out of scope |
| **Security invariant** | Rule that must always hold, regardless of call path |
| **Controls** | Server-side authorization, scoped queries, deny by default, auditing, etc. |
| **Tests and detection signals** | Positive/negative cases, API outcomes and actual side effects, logs/metrics |
| **Risk/owner/status** | Priority, assignee, remediation evidence |

Short record example:

```yaml
id: AB-01
name: Doc access across project boundary
use_case: Member reads a project document
actor: user:u_42
actor_tenant: t_acme
actor_project: p_a
target_resource: document:doc_b
target_project: p_b
entry_point: GET /documents/{documentId}
attacker_goal: Read a document outside assigned project
precondition: Valid login; knows or obtains a document reference
trust_assumption: Authenticated user can fetch any existing ID
security_invariant: >
  Every document read requires permission on that specific
  document, in its authoritative tenant and scope.
expected_outcome: Access denied; response has no protected data
controls:
  - Authorize document:read on resolved document at server
  - Apply tenant and scope filters in data access
  - Audit denied cross-scope access attempts
tests:
  - Same project with read permission: allowed
  - Different project without grant: denied
  - Other tenant: denied without data disclosure
```

This is a **threat description template**; the YAML structure above is not lesson metadata and does not automatically configure a policy engine. Values such as `expected_outcome` must be verified with tests on the real system.

## 4. Process for building abuse cases

### Step 1: Enumerate use cases and execution paths

Select features with important assets, such as reading documents, inviting members, assigning roles, exporting data, changing owners, issuing tokens, and managing policies. For each feature, specify the primary endpoint, alternative paths (GraphQL, batch APIs, background jobs), where permission state is stored, and where enforcement happens.

**Do not stop at the UI.** Hiding buttons or omitting menu items is merely presentation. Anyone with a session can send requests directly to the API, so every processing path needs server-side checks.

### Step 2: Place actors at different permission levels

At minimum, consider:

- Unauthenticated users.
- Authenticated users who have **no** permission on the target resource.
- Users with permissions on resource A attempting operations on resource B.
- Users with a high role in tenant A but no permissions in tenant B.
- Tenant administrators trying to grant themselves higher or platform-level permissions.
- Clients/service accounts, background processes, or tokens with different scopes.

For each group, vary request components using the model:

```text
subject   = who is acting?
action    = read / update / delete / grant / revoke / export / approve?
resource  = which resource, which owner/scope/tenant?
context   = session, MFA, time, active tenant, risk, status?
```

### Step 3: Find boundaries that could be crossed

Ask questions such as:

1. If `resourceId` is replaced with someone else's ID, does the server check permissions on the **new object**?
2. If `tenantId` is changed in path, query, or body, does the server derive the tenant from an authoritative source and verify membership?
3. If an operation is submitted via batch/worker instead of the interactive API, is the policy enforced equivalently?
4. If role, group, ACL, or resource owner changes mid-flight, is the prior decision still valid?
5. If a request retrieves multiple resources, is every single item filtered/checked individually?
6. If an actor can edit policies, what prevents them from bypassing guardrails or approving their own requests?
7. If the policy engine cannot evaluate, does the system block the operation and return an appropriate error or default to allow?

### Step 4: Write scenarios and define invariants

Write using the template:

> **As** [actor with initial capability], I can try [entry point and behavior] **to** [achieve unauthorized outcome], **because** [assumption that may be false or control point to test].

Example: "As a member of `t_red`, I try replacing `documentId` with an ID belonging to `t_blue` to read another tenant's data, because the endpoint might only check the login token while skipping owner and tenant."

Then turn it into a concise invariant: **No request may return document content unless the subject holds `document:read` permission on that document within the effective tenant/scope.**

### Step 5: Identify controls, tests, and owners

Controls must be tied to specific **enforcement points**: middleware, service authorization, repository filters, job executors, object storage. Testing must prove that unauthorized data access or state changes are impossible, rather than merely checking that the API returns a status code.

### Step 6: Prioritize and update as the system changes

Abuse cases are living documents. When adding endpoints, changing the tenant model, moving to background jobs, or modifying policies, revisit initial assumptions, risks, and test suites. A case may be **mitigated** yet not **verified** if controls are coded without integration evidence.

## 5. Key abuse cases in authorization

The table below provides a starter set for a SaaS application. Each row can be expanded into a full record following the template in Section 3.

| ID | Abuse case | Unauthorized outcome | Control focus |
| --- | --- | --- | --- |
| AB-01 | Swap object ID to read/modify another user's object (**BOLA/IDOR**) | Expose/modify out-of-scope document | Per-resource authorization |
| AB-02 | Use a role in tenant A to query tenant B | Cross customer boundary | Tenant binding from authoritative source |
| AB-03 | User self-assigns admin role or edits ACL | Vertical privilege escalation | Role-granting permissions, restrict self-grant, approvals |
| AB-04 | Submit batch/export containing out-of-scope objects | Data leaked via bulk path | Per-item filtering, verify before export |
| AB-05 | Leverage high-privilege worker/service account outside scope | **Confused deputy** | Bind original actor, tenant, scope, and execution-time policy |
| AB-06 | Access via cached `ALLOW` after revocation | Retain revoked permissions | Sufficiently fresh invalidation/revision, risk-based TTL |
| AB-07 | Change ABAC attributes between check and commit | Bypass time/state constraints | Transactions, version checks, TOCTOU protection |
| AB-08 | Use valid token/session to call out-of-scope action | Access beyond grant scope | Separate token authentication from resource permissions |
| AB-09 | Read sensitive fields via a "readable" endpoint | Field-level data leak | Field-level policy, server-side masking |
| AB-10 | Edit policy or role definition to disable guardrails | Broad privilege expansion | Policy-admin permissions, reviews, versioning, auditing |
| AB-11 | Use search/count/list to infer or fetch forbidden data | Leak via aggregate queries | Filter before aggregation/pagination, tenant isolation |
| AB-12 | View/delete/modify audit logs to hide permission grants | Loss of forensic evidence | Separate audit authorization, append-only, monitoring |

### 5.1. AB-01: BOLA/IDOR in object APIs

**Legitimate flow:** user `u_21` has `document:read` on `doc_1` in project `p_a`. The API receives `GET /documents/doc_1` and returns the content.

**Abuse case:** `u_21` changes the ID segment to `doc_2` belonging to project `p_b`, where the user lacks an appropriate role/ACL. If the server checks only the session or a generic `member` role, it may return `doc_2`'s content.

**Invariant:** permissions must be evaluated against the **actual retrieved resource**, including tenant, scope, owner, and relevant ABAC attributes.

**Controls:** combine tenant-scoped querying with object-level `document:read` checks; do not treat hard-to-guess IDs as authorization. Return `403` or `404` per existence-hiding policy, ensuring the response contains no resource data.

**Tests:** same user reads `doc_1` successfully; switching to `doc_2` is denied; test further with a resource sharing the same local ID in another tenant; verify response body, side effects, and audit logs.

### 5.2. AB-02: Tenant admin crossing the tenant boundary

**Legitimate flow:** an admin of `t_red` views the member list and documents of `t_red`. They hold strong permissions, but **only within the managed tenant**.

**Abuse case:** a request arrives at `GET /tenants/t_blue/documents` using `t_red` admin's token. If the handler prioritizes `tenantId` in the URL over the authorized tenant list or accidentally uses a cache key without tenant scope, the response may contain `t_blue` data.

**Invariant:** every query, decision, and action must stay within the tenant(s) the actor is authorized to manage; holding `tenant_admin` in one tenant grants no equivalent role in another.

**Controls:** validate the selected tenant against authoritative membership; resolvers, services, and repositories enforce tenant filters; cache namespaces and audit logs are also tenant-partitioned. If legitimate cross-tenant administration exists, it must use dedicated policies and explicitly granted identities.

**Tests:** use two tenants with colliding local user/resource IDs, testing list, detail, search, export, and mutation operations. Expect zero cross-tenant data leakage on any path.

### 5.3. AB-03: Self-granting permissions and vertical privilege escalation

**Legitimate flow:** a project admin is allowed to invite users and assign `project_viewer` within their own project.

**Abuse case:** the actor sends a request assigning `tenant_owner` to themselves or tampers with `targetId`/`roleId` in form input. If the server checks only `member:invite` without verifying whether the actor is **authorized to grant that specific role**, the actor can become a tenant-level admin.

**Invariant:** every role grant must check actor, target, role, scope, tenant, separation-of-duties rules, and approvals under current policy.

**Controls:** pair `role_assignment.grant` with constraints on grantable roles; restrict privilege self-grants, check scope/target, enforce policy reviews, and audit assignments atomically.

**Tests:** project admin granting `project_viewer` in valid scope succeeds; self-granting `tenant_owner` or granting roles in another tenant is denied. Verify the DB holds no new assignment and audit records the attempt per policy.

### 5.4. AB-04/05: Bulk, asynchronous, and confused deputy

**Legitimate flow:** a user creates an authorized document export job, and a worker reads storage to render and deliver the file.

**Abuse case:** the user submits a list containing permitted `doc_1` and unauthorized `doc_99`, or alters the job before the worker starts. If the API checks only part of the list while the worker reads all IDs using privileged service credentials, the file may include forbidden documents. The worker becomes a **confused deputy**: it exercises its system privileges for a purpose the original actor was not authorized for.

**Invariant:** a job may only process and disclose data that the actor—or an authorized delegation acting on the actor's behalf—is allowed to access under execution-time policy.

**Controls:** store `actor_id`, `tenant_id`, action, scope, policy context, request ID, and job delegation; validate every item, use scoped capabilities or worker-side authorization when needed; separately authorize result viewing/downloading, and restrict signed URLs and TTLs. Explicitly specify how revocations between job creation and execution are handled (cancel, re-evaluate, or apply an approved snapshot with clear limits).

**Tests:** mixed batches of valid and unauthorized items must match contract behavior (reject whole batch or export only valid items without leaking forbidden ones); test workers, files, download URLs, retries, and jobs from other tenants.

### 5.5. AB-06/07: Stale decisions and TOCTOU

**Legitimate flow:** a user with role `document_editor` may edit documents while `status=draft`.

**Abuse case:** the user gets a cached `ALLOW`, then their role is revoked before cache invalidation completes. Another variant: the PDP permits while the document is `draft`; before commit, the document changes to `locked`, yet the write proceeds based on the earlier check.

**Invariant:** operations must honor the system's consistency guarantees on permission effective times; revoked permissions or changed state conditions must not be bypassed due to unsynchronized caches or transactions.

**Controls:** use sufficiently fresh role/policy/resource revisions, appropriate TTLs and invalidation, commit-time condition checks, or consistent transactions/snapshots on sensitive operations. When authorization sources cannot be evaluated, never convert failures into `ALLOW`.

**Tests:** revoke role immediately between two requests; change `status` right before update; run concurrent access during cache hits; check final DB state and audit records.

### 5.6. AB-08/09/11: Scope misuse in tokens and queries

A valid access token authenticates the **caller** and a set of claims/scopes, yet holding `document:read` scope does not prove the user may read **all** documents. Similarly, a listing endpoint might return the right IDs but the wrong total count if `COUNT(*)` runs before the tenant filter. An endpoint allowed to read a profile could also expose `salary` or `national_id` if field-level permissions are absent.

**Controls:** combine token scopes with object- and attribute-level authorization in the API; apply tenant/scope filters before pagination, statistics, and search; enforce field-level authorization/masking on the server. Never send raw data to the frontend and hide fields there.

**Tests:** compare list, search, count, detail, export, and GraphQL resolvers against the same permission matrix; verify metadata, counts, exported files, and sensitive fields—not just status codes.

## 6. From abuse cases to policies and enforcement

A good abuse case should lead to **security invariants** enforceable across multiple processing paths. For example:

```text
AUTHZ-INV-01:
  An operation on resource R may proceed only if
  subject S has permission for action A on R itself,
  within the trusted tenant, scope, and context at execution time.

AUTHZ-INV-02:
  No role/ACL in tenant X grants permissions outside X,
  except cross-tenant flows explicitly permitted by policy.

AUTHZ-INV-03:
  A user cannot elevate privileges merely by modifying
  role, target, scope, or client-supplied attributes.

AUTHZ-INV-04:
  If required decision facts are missing, the system
  must not execute sensitive actions.
```

### 6.1. Server-side permission checks

The TypeScript snippet below illustrates placing controls on a document-read request. Functions represent hypothetical interfaces to be implemented per system:

```ts
async function getDocument(
  ctx: AuthenticatedContext,
  documentId: string
): Promise<DocumentView> {
  // ctx is constructed by the auth layer; never read actor/tenant from JSON body.
  const document = await db.documents.findInTenant({
    id: documentId,
    tenantId: ctx.tenantId
  });

  // Some products return 404 for both "non-existent" and "not visible".
  if (!document) throw new NotFound();

  const decision = await authorization.evaluate({
    subject: ctx.principal,
    action: "document:read",
    resource: {
      type: "document",
      id: document.id,
      tenantId: document.tenantId,
      projectId: document.projectId,
      ownerId: document.ownerId,
      classification: document.classification
    },
    context: {
      tenantId: ctx.tenantId,
      sessionAssurance: ctx.sessionAssurance,
      requestTime: ctx.requestTime
    }
  });

  if (decision.effect === "Indeterminate") {
    throw new ServiceUnavailable("Authorization cannot be evaluated");
  }
  if (decision.effect !== "Permit") {
    throw new Forbidden();
  }

  // E.g., policy maskedFields/row filters must be enforced server-side.
  return buildAuthorizedView(document, decision.obligations);
}
```

In a real application, ensure `buildAuthorizedView` enforces **all mandatory obligations** and returns no data if an obligation fails. `Permit` is valid only for the exact tenant, resource, and context evaluated. If multi-tenancy is supported, resolve the active tenant from the authenticated context and membership policy; do not permanently lock to a user's single default tenant.

Returning `404` for both non-existent resources and cross-tenant resources can reduce information disclosure; however, `404` **does not replace** service-layer permission checks. For write operations, check within a transaction or use conditional updates to prevent TOCTOU.

### 6.2. Layered controls

| Layer | Control | Mitigated abuse cases |
| --- | --- | --- |
| Entry point | Session/token authentication, rate limits, input validation | Unauthenticated requests, spam/anomalous queries |
| PEP/API | Authorize exact action and resource, default deny | BOLA/IDOR, UI bypass, out-of-scope actions |
| PDP/policy | RBAC, ABAC, ACL, tenant guardrails, role-granting rules | Privilege escalation, tampered attributes/context |
| Data access | Tenant/scope-bound queries, filter before aggregation | List/search/count leaks, cross-tenant reads |
| Background worker | Propagate trusted actor/scope, verify permissions at execution | Confused deputy, batch/export |
| Caching | Keys with tenant/resource/context and revision, invalidation | Stale `ALLOW`, decision mixing |
| Audit/monitoring | Log denials, role changes, policy changes, exports/downloads | Abuse investigation and anomaly detection |

**Rate limiting**, hard-to-guess IDs, and logging provide defense in depth, but **cannot replace** per-object authorization checks. A user can send a single unauthorized request without ever hitting a rate-limit threshold.

## 7. Turning abuse cases into security tests

Every case needs at least one test for the legitimate flow and one for the unauthorized flow. For authorization, inspect the **actual resource state** and returned payload in addition to HTTP status codes.

### 7.1. Representative test matrix

| Case | Prepared fixture | Action | Expectation |
| --- | --- | --- | --- |
| AB-01 horizontal | U1 has doc A, U2 has doc B in same tenant | U1 reads/edits B | Neither returns content nor writes changes to B |
| AB-02 tenant isolation | Admin of tenant A, documents in tenant B | Query detail/list/export of B | Zero data or counts from B |
| AB-03 vertical | Project admin may only grant viewer | Submit tenant owner grant | No new assignment; attempt audited |
| AB-04 batch | Batch with 1 valid item and 1 unauthorized item | Run export | No unauthorized item leaked in file or logs |
| AB-05 confused deputy | Worker has broad service credentials | Job created by narrow-privilege user | Worker does not use its credentials to expand scope |
| AB-06 stale cache | U gets `ALLOW` then is revoked | Retry before cache TTL expires | Enforcement honors revocation guarantees |
| AB-07 TOCTOU | Document changes `draft` → `locked` | Concurrent update | Commit blocked under new policy state |
| AB-08 token scope | Valid token, no access to resource B | Call B | Valid token is still denied on B |
| AB-09 field-level | User permitted to read basic profile | Read profile with sensitive fields | Forbidden fields removed/masked server-side |
| AB-10 policy tampering | Tenant admin cannot edit platform guardrails | Submit policy update | Denied, policy unchanged, audited |
| AB-11 aggregation | Tenants A and B both have data | List/search/count as A | Results reflect only A's data |
| AB-12 audit tampering | Admin manages roles, lacks audit delete rights | Attempt to edit/delete event | Blocked, original records remain intact |

### 7.2. Integration test example

TypeScript pseudo-test example using two accounts with different permissions and real resources in the test environment:

```ts
test("cannot read document from another project", async () => {
  const tenant = await fixtures.createTenant();
  const projectA = await fixtures.createProject(tenant);
  const projectB = await fixtures.createProject(tenant);
  const alice = await fixtures.createUser(tenant);
  await fixtures.grantRole(alice, "project_viewer", projectA);
  const docA = await fixtures.createDocument(projectA);
  const docB = await fixtures.createDocument(projectB);
  const session = await fixtures.signIn(alice);

  // Positive: same user, authorized resource.
  const allowed = await api.getDocument(session, docA.id);
  expect(allowed.status).toBe(200);

  // Negative: change only the resource ID.
  const denied = await api.getDocument(session, docB.id);
  expect([403, 404]).toContain(denied.status);
  expect(denied.body).not.toContain(docB.secretMarker);
});

test("cannot assign role beyond administrator scope", async () => {
  const { tenant, project, manager, target } =
    await fixtures.projectAdminScenario();
  const session = await fixtures.signIn(manager);
  const before = await db.roleAssignments.forTarget(target.id);

  const response = await api.grantRole(session, {
    tenantId: tenant.id,
    targetId: target.id,
    roleId: "tenant_owner",
    scopeType: "tenant",
    scopeId: tenant.id
  });

  expect([403, 404]).toContain(response.status);
  const after = await db.roleAssignments.forTarget(target.id);
  expect(after).toEqual(before);
});
```

The test code is illustrative, not a specific library's API. Tests should actually create tenants, roles, ACLs, policies, and data before invoking the HTTP or service interface used by the application. Do not merely mock `authorize` and conclude the system is secure.

### 7.3. Mutation testing and invariant checks

An effective technique is **varying one dimension of a request** while holding the others constant:

- Same subject and action, swap resource.
- Same resource, swap subject/role/group.
- Same subject/resource, change action from `read` to `update` or `delete`.
- Same role, swap tenant or scope.
- Same request, change status from `draft` to `locked`, owner, or classification.
- Same access token, revoke role before retrying.
- Same job, swap an item in the list or try downloading output as another user.

These variations expose authorization checks missing any component of **subject – action – resource – context**. Also test scoped role inheritance, time-bound policies, and PDP error handling to uncover fail-open paths.

## 8. Assessing and prioritizing risks

Not every abuse case needs the same priority. One starting point is scoring **impact** and **likelihood** on a 1–5 scale, then discussing practical factors rather than treating scores as absolute truth.

| Factor | Analysis question |
| --- | --- |
| Impact | Does it expose another tenant's data, admin privileges, or sensitive records? |
| Exploitability | What initial privileges are required? Is the API path common and easily reachable? |
| Blast radius | One document, one project, a whole tenant, or multiple tenants? |
| Detection | Are audits, alerts, rate limits, or violation signals clear enough? |
| Existing controls | Is enforcement in place across API, worker, data layer, and regression tests? |
| Permission freshness | Are role/policy/cache updates reflected within commitments? |

For example, crossing tenants to read customer data generally has higher impact than a user briefly experiencing delayed new permissions due to negative caching. However, **likelihood** must be grounded in architecture and current evidence—never downgrade a score just because a flaw "looks hard to exploit."

Each abuse case should carry workflow statuses such as `identified`, `triaged`, `mitigating`, `verified`, and `accepted_with_rationale`. If accepting residual risk, record the approver, conditions, and review date; never turn a failing test into "resolved" via explanation alone.

## 9. Auditing and monitoring abusive behavior

Without audit logs, a team may block an operation yet struggle to explain who attempted what, via which API, and whether repeated probing occurred. For access attempts and permission changes, a standardized event should include:

```json
{
  "event_type": "authorization.decision",
  "occurred_at": "2026-11-28T11:00:00Z",
  "request_id": "req_91",
  "trace_id": "trace_902",
  "tenant_id": "t_acme",
  "actor": { "type": "user", "id": "u_21" },
  "action": "document:read",
  "resource": { "type": "document", "id": "doc_2" },
  "outcome": "deny",
  "reason_code": "NO_RESOURCE_PERMISSION",
  "policy_revision": "v12",
  "source": "documents_api"
}
```

Depending on privacy policy, logs may record minimized resource references rather than document content. **Never log passwords, JWTs, refresh tokens, API keys, or raw sensitive data.** Sensitive events such as role grants/revocations, policy edits, export creation, and administrative privilege usage require dedicated auditing protected against unauthorized alteration or deletion.

Monitoring signals linked to abuse cases:

- One actor repeatedly denied across multiple different resource IDs or tenants.
- One actor attempting to grant privileged roles or alter out-of-scope policies.
- Export jobs reading numerous denied items, or outputs downloaded by a principal other than the grantee.
- Unexpected `ALLOW` decisions after a role/ACL revocation event.
- Rising `Indeterminate` errors where endpoints still complete operations.
- Audit access permissions changed or attempts to delete/alter trails.

A single `403` does not prove malicious intent; identifying abuse requires correlating event sequences and context. Alerting systems must also enforce tenant-scoped log-read permissions to avoid turning investigative tools into data-leak channels.

## 10. Practice exercise: deriving abuse cases from use cases

A fictional application has:

- Tenant `t_red` containing two projects `p_1`, `p_2`; tenant `t_blue` is another customer.
- User `u_dev` holds `project_editor` on `t_red/p_1`, with no permissions on `p_2` or `t_blue`.
- User `u_mgr` can invite members and grant `project_viewer` in `p_1`; cannot grant `tenant_owner`.
- APIs `GET /documents/{id}`, `PATCH /documents/{id}`, `POST /exports`, `POST /role-assignments`.
- Export worker runs with a service credential able to read across multiple projects.

### Tasks

1. Write an abuse case where `u_dev` changes `documentId` from a `p_1` document to a `p_2` document.
2. Write an abuse case where `u_mgr` submits a request to self-assign `tenant_owner`.
3. Write an abuse case where `u_dev` creates an export job containing `t_blue` documents and the worker reads the ID list without authorization checks.
4. For each case, specify **actor – action – resource – context**, threatened asset, invariant, control enforcement point, and at least one negative test.
5. Specify the audit events needed to investigate if a request is denied.

### Suggested answers

**Case 1 — Same-tenant BOLA:** actor is `u_dev`; action `document:read` or `document:update`; resource belongs to `p_2`; context is a valid session lacking role/ACL on `p_2`. Invariant: `p_1` permissions do not apply to `p_2`. API/service checks the actual resource and scope; negative test verifies `p_2` documents cannot be read or modified.

**Case 2 — Self privilege escalation:** actor `u_mgr`, action `role_assignment.grant`, target is the actor themselves, requested role `tenant_owner`, scope `t_red`. Invariant: permission to invite members / grant `project_viewer` does not authorize creating `tenant_owner`. PEP/service must check the specific role, scope, actor/target, and self-grant rules; negative test confirms the DB creates no assignment.

**Case 3 — Confused deputy via worker:** actor `u_dev`, action `report:export` or `document:export`, resource resides in `t_blue`, context is a `t_red` job submitted by the actor. Invariant: service credentials do not allow the worker to export data outside permissions delegated to the job. Worker must check each item/tenant at execution time and download outputs require separate authorization; negative test verifies exported files contain no `t_blue` data.

For all three cases, audit logs should record actor, tenant, action, storable resource reference, outcome, reason code, timestamp, request/job ID, and policy revision. Do not use logs containing secret data as evidence.

## 11. Checklist when reviewing an abuse case

Before closing a case, verify:

- **Scope:** have assets, actors, use cases, entry points, and background paths been fully identified?
- **Permissions:** are subject, action, resource, tenant/scope, and context clearly described?
- **Assumptions:** are preconditions and challenged trust boundaries stated?
- **Invariants:** can they be written as automated tests verifying actual permissions?
- **Controls:** is enforcement present at API/service/data layer/worker as needed, with default deny when indeterminate?
- **Permission changes:** are role/ACL/policy updates, caching, and TOCTOU addressed?
- **Testing:** are both positive and negative tests present, checking returned data and side effects?
- **Auditing:** is forensic evidence sufficient without exposing tokens/secret data?
- **Tracking:** are owner, risk level, test results, and reopening conditions recorded?

## 12. Key takeaways

An **abuse case** turns an abusive actor's goal into **authorization invariants, control points, and provable tests**. Good documentation clarifies who is acting, what they are doing, on which resource, within which tenant/scope/context, and why that privilege is disallowed. For authorization systems, cross-object/cross-tenant paths, self-assigned roles, broadly privileged background jobs, and stale cached decisions all warrant modeling. To reduce risk, the server must check decisions against actual resources, enforce policies and obligations properly, emit required audit records, and test every execution path capable of altering permissions or disclosing data.
