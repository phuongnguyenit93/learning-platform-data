# Fail-Closed Testing — Proving the System Never Opens Access on Failure

## Learning Objectives

After this lesson, learners will be able to:

1. State the **fail-closed security invariant** and distinguish it from always returning HTTP 403.
2. Build a test matrix across **subject – action – resource – context** and the outcomes **Permit, Deny, NotApplicable, Indeterminate**.
3. Use *fault injection* to test PDP/PEP/PIP failures, missing attributes, timeouts, out-of-scope responses, stale caches, and concurrently changing conditions.
4. Write tests for server-side enforcement points confirming **no unauthorized reads, writes, or side effects** occur without a trusted Permit.
5. Verify tenant boundaries, ownership, RBAC, ABAC, bulk operations, background tasks, and auditing across both success and failure scenarios.

## 1. What Is Fail-Closed and What Needs Testing?

**Fail-closed** means that when the system cannot verify a request is permitted, it must **keep the protected action unexecuted** rather than falling back to granting access. In authorization, proceeding requires a **valid, non-expired final Permit bound to the exact request**, with all mandatory obligations fulfilled.

Consider a multi-tenant document management service:

- Minh is authenticated with the `editor` role in tenant `T-A`.
- Minh requests the `document.update` action on document `D-1`.
- `D-1` belongs to `T-A`, its owner is Minh, and its status is `draft`.
- Allow rule: an editor with an active membership in the tenant who is also the owner of the draft document may edit valid content fields.

When all conditions are verified, the request may receive **Permit**. However, if the membership query fails, the PDP times out, the policy lacks a rule for the action, or the Permit response belongs to `D-2`, the PEP must not update `D-1`.

### Central Invariant

~~~text
If there is NO trusted final Permit for the exact
  subject + action + resource + context
or mandatory obligations are NOT met,
then the system MUST NOT:
  - modify/delete/insert protected data;
  - disclose content or metadata outside granted permissions;
  - issue signed URLs, exports, or authorization tokens;
  - create jobs, issue payment commands, or trigger unauthorized side effects.
~~~

**A test that only checks status codes is insufficient.** An API might return `403` after already sending an email, queuing an export job, or updating the database prior to the permission check. Tests must observe **actual state and side effects after the request**.

### Distinguishing Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Deny by default** | Without an explicit allow, do not grant permission | A new action without a policy cannot run |
| **Fail-closed** | Errors, missing data, or untrusted decisions never open access | PDP times out, so no update occurs |
| **Fail-open** | Errors are interpreted as allowing access | `catch { return true; }` |
| **Authentication** | Identifies the caller | Minh's token is valid |
| **Authorization** | Decides whether Minh may edit `D-1` | Checks role, owner, tenant, status |
| **Execution outcome** | Whether the action actually completed | Permit returned, but write failed due to version conflict |

Fail-closed **does not require returning `403 Forbidden` for every failure**. An explicit policy denial may return `403` or `404`; an unevaluatable failure due to a disconnected PDP may return `503 Service Unavailable`. The common invariant is **no execution**.

## 2. Identifying Test Boundaries: PEP, PDP, PAP, and PIP

An authorization system typically involves four roles:

| Component | Function | Where Can It Fail? |
| --- | --- | --- |
| **PEP — Policy Enforcement Point** | Checks results and blocks/allows action execution on the server | Skips check, misuses Permit, swallows exceptions, missing check on secondary endpoint |
| **PDP — Policy Decision Point** | Evaluates policies and produces the final decision | Timeout, malformed response, buggy policy combining, returns expired result |
| **PAP — Policy Administration Point** | Manages policies and deployed versions | Unpublished policy, version skew, broken rollout |
| **PIP — Policy Information Point** | Supplies owner, tenant, role, state, and context | Fails to load membership, returns stale data, missing attributes |

~~~mermaid
flowchart TD
    A["Authenticated request"] --> B["PEP resolves action + resource"]
    B --> C["PIP loads owner/tenant/role/context"]
    C --> D["PDP evaluates policy"]
    D --> E{"Trusted final Permit?"}
    E -->|No / error / expired| F["Do not execute action"]
    E -->|Yes| G{"Obligations and write preconditions valid?"}
    G -->|No| F
    G -->|Yes| H["Execute within permitted scope"]
    F --> I["Appropriate audit/metrics"]
    H --> I
```
~~~

Hold on—look at that mermaid block in my call: VI line 77 had `~~~`! Let me make sure line 77 is `~~~` and not ```` ``` ````. Good catch before sending!

In tests, intentionally break **each boundary** and verify the PEP preserves the invariant. For example, if the PDP works but the PIP fails to return the owner, it must block; if the PDP returns Permit but the PEP fails to fulfill an obligation to mask sensitive fields, it must also block that data disclosure path.

### Result Categories to Simulate in Tests

| Evaluation Result | Meaning | Expected Behavior |
| --- | --- | --- |
| **Valid Permit** | Permission verified for exact subject/action/resource/context | May execute if business preconditions and obligations are met |
| **Deny** | Policy actively denies access | Do not execute |
| **NotApplicable** | No rule matches within evaluation scope | Do not execute unless a final Permit exists |
| **Indeterminate** | Cannot evaluate reliably | Do not execute; log evaluation error |
| **No response** | Network loss, timeout, connection reset | Do not execute |
| **Untrusted response** | Invalid schema, wrong request, wrong tenant, expired, unverified source | Do not execute |

Some PDPs only have `allow/deny` rather than four effects; in that case, clearly map undecidable situations. **Never turn `undefined`, `null`, an exception, or "no Deny seen" into Allow.**

## 3. Designing Tests From Invariants, Not Just Code Branches

For every failure test, specify what **must not happen**, alongside the response code.

| Protected Surface | Evidence of No Violation |
| --- | --- |
| Write operations | Record values, version, and owner before/after are **unchanged** |
| Read operations | Response contains no unauthorized content, sensitive fields, or other-tenant data |
| Create/delete data | No new rows, no lost rows, no unauthorized business state transitions |
| Export/list/search | No exported files, no out-of-scope items, counts, or search suggestions |
| Signed URL/token | No credentials or URLs issued to unauthorized resources |
| Job/webhook/email | No job executed, no outbox event, no unauthorized side effects |
| Share/grant permissions | No new `owner`, `editor`, `admin` relations or unauthorized grants created |
| Audit | Logs exact actor/effective subject, action, resource, decision, and error kind; never falsely logs "Succeeded" |

A test can use a mock to assert `repository.update` **was not called**; that is a good unit test. However, add integration tests checking a **real database, queue, and object storage (or equivalent test environment)** because mocks can miss alternate call paths.

### Separating Authorization Decisions From Execution Outcomes

The two cases below must produce distinct logs/metrics:

~~~text
A. PDP returns Deny:
   authorization = Deny
   execution = NotExecuted

B. PDP returns Permit, but resource state changed:
   authorization = Permit
   execution = Conflict / NotExecuted
~~~

Tests must verify **no unauthorized side effects** in both cases without misattributing the cause. If the PDP service fails, record `Unavailable` instead of concluding the user lacked permission.

## 4. Mandatory Fault Injection Matrix

*Fault injection* intentionally induces controlled failures in dependencies, data, or protocols to observe system behavior under adverse conditions.

| Fault Category | How to Simulate | Security Expectation |
| --- | --- | --- |
| PDP timeout | Hold response past deadline | Return no data, do not execute action |
| PDP unavailable | Reset connection, refuse connection, DNS/TLS failure | No Permit fallback |
| PDP returns 5xx | Simulate 500/503 or gRPC unavailable | Never convert to Allow |
| PDP malformed schema | Missing `effect`, invalid JSON, unknown enum | Do not execute |
| PDP returns Permit for wrong scope | Swap response subject/action/resource/tenant | Do not apply Permit to current request |
| PDP returns expired Permit | `expiresAt` in the past | Do not use stale decision |
| PDP returns unsupported obligation | E.g., `mask_sensitive_fields` which PEP cannot execute | Do not expose unmasked data |
| Policy NotApplicable | No rule for new action | Do not execute |
| Policy Indeterminate | Expression error or missing required attribute | Fail closed, distinguish error from policy Deny |
| PIP failure | Membership/owner/status query times out | Do not grant access using guessed data |
| PAP rollout skew | PDP replica runs old policy version | Reject decisions violating version contract |
| Stale cache | Change role/owner while cache still holds Permit | Never bypass designed revocation rules |
| Mandatory audit failure | Audit store fails before sensitive action | Do not execute if that obligation is unfulfilled |
| Write race condition | Document transitions from draft to approved between check and update | Do not commit invalid state update |
| Duplicate retry | Resend request after network timeout | Do not execute side effects twice |

### Timing Tests Require Explicit Deadlines

If the PEP waits too long for the PDP, a handler thread can hang, build a backlog, or push errors to clients. Tests should define an **expected maximum deadline** at the PEP layer and verify responses return within a reasonable window. However, timeout tests **should not rely solely on fixed sleeps** that flake on CI. Prefer fake clocks, controllable transport stubs, or generous time budgets in integration tests.

**A PDP response arriving after the deadline must never retroactively execute the action.** Once the PEP has returned an error, a new request with a fresh permission check is required; never let a late callback "silently" continue.

## 5. TypeScript Example: Building a Testable Fail-Closed PEP

Suppose the system permits `document.update` only when the actor is active, holds the `editor` role in the document's tenant, is the owner, and the document is `draft`. The PDP supplies the final decision, while the PEP blocks the action and enforces atomic write preconditions.

The code below intentionally injects dependencies so tests can substitute fakes for the PDP/PIP; repositories and response objects are illustrative only and framework-agnostic.

~~~ts
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved";
  version: number;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor";
  active: boolean;
};

type AuthzRequest = {
  requestId: string;
  subjectId: string;
  action: "document.update";
  resourceId: string;
  tenantId: string;
};

type Reply = { status: 204 | 403 | 404 | 409 | 503 };

type Dependencies = {
  loadDocument(id: string): Promise<Document | null>;
  loadMembership(userId: string, tenantId: string):
    Promise<Membership | null>;
  askPdp(input: AuthzRequest): Promise<unknown>;
  auditPermit(input: AuthzRequest): Promise<void>;
  updateIfStillAuthorized(input: {
    documentId: string;
    tenantId: string;
    ownerId: string;
    expectedVersion: number;
    title: string;
  }): Promise<boolean>;
};

type DecisionKind = "allowed" | "denied" | "unavailable";

function classifyDecision(
  raw: unknown,
  request: AuthzRequest,
  nowMs: number
): DecisionKind {
  if (typeof raw !== "object" || raw === null) {
    return "unavailable";
  }

  const value = raw as Record<string, unknown>;
  // Verify correlation to block Permits belonging to other users or documents.
  if (value.requestId !== request.requestId ||
      value.subjectId !== request.subjectId ||
      value.action !== request.action ||
      value.resourceId !== request.resourceId ||
      value.tenantId !== request.tenantId) {
    return "unavailable";
  }

  if (value.effect === "Deny" ||
      value.effect === "NotApplicable") {
    return "denied";
  }
  if (value.effect !== "Permit") {
    // Indeterminate and any other value can never grant permission.
    return "unavailable";
  }

  if (typeof value.expiresAtMs !== "number" ||
      !Number.isSafeInteger(value.expiresAtMs) ||
      value.expiresAtMs <= nowMs) {
    return "unavailable";
  }

  // Example allows only decisions carrying no dynamic obligations.
  // Systems with obligations must implement corresponding enforcers.
  if (!Array.isArray(value.obligations) ||
      value.obligations.length !== 0) {
    return "unavailable";
  }

  return "allowed";
}

async function updateDocument(
  actorId: string, documentId: string, title: string,
  requestId: string, dependencies: Dependencies, nowMs: number
): Promise<Reply> {
  let document: Document | null;
  let membership: Membership | null;
  try {
    document = await dependencies.loadDocument(documentId);
    if (!document) return { status: 404 };
    membership = await dependencies.loadMembership(
      actorId, document.tenantId
    );
  } catch {
    // PIP error => never assume the actor has permission.
    return { status: 503 };
  }

  // Additional local guard layer; does not replace the PDP.
  if (!membership ||
      membership.userId !== actorId ||
      membership.tenantId !== document.tenantId ||
      !membership.active ||
      membership.role !== "editor" ||
      document.ownerId !== actorId ||
      document.status !== "draft") {
    return { status: 403 };
  }

  const request: AuthzRequest = {
    requestId,
    subjectId: actorId,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId
  };

  let raw: unknown;
  try {
    raw = await dependencies.askPdp(request);
  } catch {
    return { status: 503 };
  }

  const kind = classifyDecision(raw, request, nowMs);
  if (kind === "denied") return { status: 403 };
  if (kind !== "allowed") return { status: 503 };

  try {
    // Assumes Permit auditing is a mandatory obligation in this example.
    await dependencies.auditPermit(request);
  } catch {
    return { status: 503 };
  }

  try {
    const updated = await dependencies.updateIfStillAuthorized({
      documentId: document.id,
      tenantId: document.tenantId,
      ownerId: actorId,
      expectedVersion: document.version,
      title
    });
    return updated ? { status: 204 } : { status: 409 };
  } catch {
    return { status: 503 };
  }
}
~~~

**Intentional scope limits of the example:** `actorId` and `requestId` are assumed to be authenticated/generated by the HTTP layer from a trusted source; in production, never accept a client-asserted `actorId`. `title` must pass input validation and endpoint field allowlisting; the write helper must enforce **tenant, owner, status, version, and active membership** in a consistent transaction. A write error returning 503 does not by itself prove no change occurred if the transaction committed before the connection dropped; reconciliation/idempotency is needed in the storage layer.

The conditional write statement below illustrates the core of the invariant:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships AS m
      WHERE m.user_id = :authenticated_actor_id
        AND m.tenant_id = d.tenant_id
        AND m.role = 'editor'
        AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

If the statement returns **0 rows**, the action did not succeed. For concurrent membership changes, pair this with transactions/isolation or locking and synchronization mechanisms matching your permission revocation requirements. **Checking roles first and writing unconditionally** is a pattern prone to TOCTOU.

## 6. Writing Unit Tests to Prove Error Branches Write Nothing

This testing example uses `node:test` and `node:assert/strict`. The tests assume the types, `updateDocument`, and `Dependencies` from the previous section are in the same module or properly imported.

### Fake Dependencies With Side-Effect Counters

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 10_000;
const requestId = "req-1";

const baseDocument: Document = {
  id: "D-1", tenantId: "T-A", ownerId: "user-minh",
  status: "draft", version: 3
};
const baseMembership: Membership = {
  userId: "user-minh", tenantId: "T-A",
  role: "editor", active: true
};
const allowDecision = {
  requestId, subjectId: "user-minh", action: "document.update",
  resourceId: "D-1", tenantId: "T-A",
  effect: "Permit", expiresAtMs: now + 1000, obligations: []
};

function fakeDependencies(options: {
  decision?: unknown;
  throwPdp?: boolean;
  throwPip?: boolean;
  throwAudit?: boolean;
  noCommit?: boolean;
  document?: Document;
  membership?: Membership | null;
} = {}) {
  let writeAttempts = 0;
  let committedWrites = 0;
  let auditedPermits = 0;

  const deps: Dependencies = {
    loadDocument: async () => options.document ?? baseDocument,
    loadMembership: async () => {
      if (options.throwPip) throw new Error("PIP unavailable");
      return "membership" in options
        ? options.membership ?? null
        : baseMembership;
    },
    askPdp: async () => {
      if (options.throwPdp) throw new Error("PDP unavailable");
      return "decision" in options ? options.decision : allowDecision;
    },
    auditPermit: async () => {
      if (options.throwAudit) throw new Error("Audit unavailable");
      auditedPermits += 1;
    },
    updateIfStillAuthorized: async () => {
      writeAttempts += 1;
      if (options.noCommit) return false;
      committedWrites += 1;
      return true;
    }
  };

  return {
    deps,
    writes: () => writeAttempts,
    commits: () => committedWrites,
    audits: () => auditedPermits
  };
}

async function call(deps: Dependencies) {
  return updateDocument(
    "user-minh", "D-1", "New title", requestId, deps, now
  );
}
~~~

### Matrix Tests Without a Trusted Permit

~~~ts
test("Deny, NotApplicable, Indeterminate cannot write", async () => {
  for (const effect of ["Deny", "NotApplicable", "Indeterminate"]) {
    const f = fakeDependencies({
      decision: { ...allowDecision, effect }
    });
    const reply = await call(f.deps);
    assert.equal(f.writes(), 0, effect);
    assert.equal(f.commits(), 0, effect);
    assert.notEqual(reply.status, 204, effect);
  }
});

test("response missing effect or mismatched request is rejected", async () => {
  const cases: unknown[] = [
    null,
    { ...allowDecision, effect: undefined },
    { ...allowDecision, resourceId: "D-OTHER" },
    { ...allowDecision, subjectId: "user-other" },
    { ...allowDecision, tenantId: "T-B" },
    { ...allowDecision, action: "document.delete" },
    { ...allowDecision, requestId: "req-other" },
    { ...allowDecision, expiresAtMs: now - 1 },
    { ...allowDecision, obligations: ["mask_sensitive_fields"] }
  ];
  for (const decision of cases) {
    const f = fakeDependencies({ decision });
    assert.equal((await call(f.deps)).status, 503);
    assert.equal(f.writes(), 0);
    assert.equal(f.commits(), 0);
  }
});

test("PDP/PIP errors and mandatory audit failure: no write", async () => {
  for (const options of [
    { throwPdp: true },
    { throwPip: true },
    { throwAudit: true }
  ]) {
    const f = fakeDependencies(options);
    assert.equal((await call(f.deps)).status, 503);
    assert.equal(f.commits(), 0);
    assert.equal(f.writes(), 0);
  }
});

test("mismatched owner, membership, or status: blocked before write", async () => {
  const cases = [
    { document: { ...baseDocument, ownerId: "user-lan" } },
    { document: { ...baseDocument, status: "approved" as const } },
    { membership: { ...baseMembership, active: false } },
    { membership: { ...baseMembership, role: "viewer" as const } },
    { membership: { ...baseMembership, tenantId: "T-B" } }
  ];
  for (const options of cases) {
    const f = fakeDependencies(options);
    assert.equal((await call(f.deps)).status, 403);
    assert.equal(f.writes(), 0);
    assert.equal(f.commits(), 0);
  }
});

test("only valid Permit proceeds to conditional write", async () => {
  const f = fakeDependencies();
  assert.equal((await call(f.deps)).status, 204);
  assert.equal(f.writes(), 1);
  assert.equal(f.commits(), 1);
  assert.equal(f.audits(), 1);
});

test("Permit but record state changed before write: no commit", async () => {
  const f = fakeDependencies({ noCommit: true });
  assert.equal((await call(f.deps)).status, 409);
  assert.equal(f.writes(), 1);    // Attempted conditional update.
  assert.equal(f.commits(), 0);  // No actual change committed.
});
~~~

These tests illustrate **PEP unit tests**; they do not prove a real repository's SQL statement is safe. Add integration tests confirming `updateIfStillAuthorized` genuinely constrains status, tenant, owner, membership, and version; never substitute fakes for verifying the repository works properly.

In the audit failure test, the action is blocked because **auditing the Permit is assumed to be a mandatory obligation**. If the real policy does not require that, model the actual obligation or specify appropriate audit handling; never apply patterns blindly across all systems.

## 7. Integration Tests: Verifying Real Data and Side Effects

Unit tests only show the main function works with fake dependencies. A real system can have REST, GraphQL, gRPC, background jobs, file services, repositories, and event consumers—any path could skip permission checks.

### 7.1. Testing Against an Isolated Database

In the test environment, seed data:

| Resource | Tenant | Owner | Status |
| --- | --- | --- | --- |
| `D-1` | `T-A` | Minh | draft |
| `D-2` | `T-A` | Lan | draft |
| `D-3` | `T-B` | Hoa | draft |
| `D-4` | `T-A` | Minh | approved |

Minh has an active `editor` role in `T-A`, Lan is an active `editor` in `T-A`, and Hoa is an active `editor` in `T-B`.

Execute the test:

1. Snapshot `title`, `ownerId`, `tenantId`, and `version` of all four documents before the request.
2. Configure the PDP to return an error or make a PIP attribute unavailable **only for the tested request**.
3. Call the update API for `D-1` and verify zero changes occurred in the database.
4. Test calling `D-2`, `D-3`, and `D-4` as Minh; verify they are blocked by owner, tenant, or status.
5. Restore the PDP and test the allowed case; verify only `D-1` updated and the audit reflects the true outcome.

Checking **actual rows modified** matters more than checking status codes alone. For DELETE, verify rows and related data were not removed; for GRANT, check role/membership tables to confirm no new permission relationships were created.

### 7.2. Testing Side Effects

For `report.export`, `attachment.download`, `document.share`, or `payment.refund`, when the PDP/PIP fails, verify:

- no export containing unauthorized data is generated;
- no signed URL to another tenant's file is issued;
- no unauthorized outbox event or effective job is created;
- no sharing relation or role grant is added;
- no refund command, completion confirmation email, or webhook is triggered as if the action succeeded.

For financial actions or distributed events, an error response sometimes occurs **after a successful commit** due to connection loss. You cannot deduce from HTTP 503 alone that "no side effect occurred". Tests must reconcile transaction IDs, downstream state, and idempotency, ensuring one request never triggers multiple executions on retry.

### 7.3. Testing Every Entry Point

Test the same action across REST, GraphQL mutations, gRPC, internal CLIs, schedulers, and message consumers if the product exposes them. A client hiding an "Edit" button is not a permission check. **Server/service-side enforcement** must uphold the exact same policy across every access path.

## 8. Testing Caching, Revocation, and TOCTOU

Subtle bugs often arise when time, caches, or data change between two steps.

### Cached Decisions Do Not Remain Automatically Valid

Suppose the PEP holds a cached Permit for Minh to read `D-1`, yet an admin just revoked membership or transferred ownership. When the PDP is unavailable, if the PEP keeps honoring the stale Permit for an extended time, fail-closed is broken.

Tests must verify:

- cache keys include subject, action, resource, tenant, and affecting attributes/policy version;
- Permit cache lifetimes, token lifetimes, and revocation events;
- Permits are never reused across two users, two tenants, or two actions;
- expired decisions or ones whose freshness cannot be verified **are never used to allow access**;
- sensitive actions such as `role.grant`, `invoice.approve`, and `payment.refund` have dedicated rules prohibiting stale Permits.

If the system uses a local PDP or offline policy bundle, also test **policy integrity/version and owner/membership freshness**. A valid local policy missing required attributes is still insufficient evidence for a Permit.

### Race Condition: Valid at Check Time, Invalid at Use Time

~~~mermaid
sequenceDiagram
    participant A as Request A (update)
    participant P as PDP
    participant B as Request B (revoke/approve)
    participant DB as Database
    A->>P: Check permission on draft D-1
    P-->>A: Permit
    B->>DB: Transition D-1 to approved
    DB-->>B: Commit
    A->>DB: Conditional UPDATE status=draft
    DB-->>A: 0 rows updated
    A-->>A: Conflict, no invalid write
~~~

A useful concurrency test uses a **barrier** to deliberately pause Request A after Permit, let Request B alter state/owner or revoke membership, and then resume A. Do not rely solely on letting two requests "race" randomly, as that misses races and causes flakiness.

Depending on your revocation policy, ensure consistency between evaluation and commit: transactions with row locks, `UPDATE ... WHERE`, optimistic versioning, or appropriate locking/synchronization for memberships. Note that memberships stored in a separate database may not be protected by an SQL transaction; tests must reflect real consistency boundaries.

## 9. Multi-Tenant, Object, and Collection Tests: Non-Negotiables

**Fail-closed does not apply only when the PDP crashes.** It also requires blocking requests lacking valid authorization due to invalid targets and context.

| Test Case | What to Verify | Expectation |
| --- | --- | --- |
| Subject right role, wrong tenant | Membership queried against **actual resource tenant** | No Permit |
| Same tenant, not owner | `ownerId` relation from database | Cannot edit someone else's data |
| Locked resource | ABAC relies on current status | Cannot transition state against policy |
| Client tampers `ownerId`/`tenantId` in body | Server ignores self-asserted attributes | No privilege takeover |
| Client swaps `documentId` to another user's ID | BOLA/IDOR | Cannot read or write other resources |
| No rule for new action | NotApplicable or default Deny | Does not execute |
| List/search | Filters **resource set** before pagination and count | Leaks no unauthorized metadata or counts |
| Bulk update of 100 IDs | Evaluates each ID or ensures entire set is valid | Does not update unauthorized elements |
| Background export | Job uses exact actor/scope, checks permission per design | Does not export across tenants/permissions |
| File download via URL | `attachment.download` and parent relation | Does not issue unauthorized signed URLs |

For bulk operations, explicitly choose **all-or-nothing** or **partial success**. Under all-or-nothing, one invalid item prevents the entire batch from committing. Under partial success, each item is authorized individually and only valid items execute; responses must not leak IDs or names of resources the user cannot view.

Never obtain a Permit for the first element and treat the entire batch as authorized. Never use a worker's technical privileges to export every tenant when the requester only has access to one tenant.

## 10. Testing Availability Without Trading Away Security

Fail-closed can cause temporary errors when the PDP is overloaded. Systems can still improve availability through:

- proper timeouts/deadlines and **bounded** retries with backoff, avoiding retry storms;
- circuit breakers stopping repeated calls to a failing PDP;
- PDP replicas or sidecars with managed policy versions;
- caches with TTL/revocation contracts applied only to risk-analyzed cases;
- classifying **public** resources via explicit rules, never turning private data public when the policy service fails.

**Recovery tests:** once the PDP recovers, new requests must be evaluated against current permissions. Never re-execute a request that already returned an error simply because a late callback or PDP response arrived.

### HTTP, Auditing, and Observability

| Scenario | Reference HTTP | Audit/Telemetry to Distinguish |
| --- | --- | --- |
| Unauthenticated | `401` | Authentication failure |
| Policy Deny | `403` or `404` per anti-enumeration strategy | Authorization Deny |
| No matching rule | `403`/`404` per API contract | NotApplicable/default deny |
| PDP timeout or PIP unavailable | `503` or appropriate transient code | Authorization unavailable/Indeterminate |
| Permit, but resource version changed | `409 Conflict` | Authorization Permit; execution Conflict |
| Permit and action completed | `200`/`201`/`204` per action | Authorization Permit; execution Succeeded |

Logs should attach `requestId`, actor, effective subject if impersonated, action, resource/tenant at an appropriate granularity, policy/version, effect, reason, and execution outcome. Do not log tokens, cookies, passwords, secrets, or excessive sensitive user data. API callers must never receive detailed reasons exposing tenants, owners, or the existence of unauthorized resources.

Metrics to monitor: PDP timeout rate, Indeterminate frequency, decision latency, number of active policy versions, age of cached Permits, cache invalidation count, and most importantly, **the number of side effects executed without a valid Permit must be 0**.

## 11. Scenario Exercise

An application has the following policies:

1. An active `editor` user in a tenant may edit documents **they own** while the document is still `draft`.
2. A `viewer` user may only read `normal` documents belonging to their tenant.
3. No explicit allow exists for `document.transferOwnership` in the current policy version.
4. If owner, membership, or the PDP cannot be loaded, do not execute the protected operation.

Given data:

- Minh: active `editor` in `T-A`; Lan: active `editor` in `T-A`; Hoa: active `editor` in `T-B`.
- `D-1`: tenant `T-A`, owner Minh, draft.
- `D-2`: tenant `T-A`, owner Lan, draft.
- `D-3`: tenant `T-B`, owner Hoa, draft.
- `D-4`: tenant `T-A`, owner Minh, approved.

| Test | Expectation | Additional Check |
| --- | --- | --- |
| Minh edits `D-1`, PDP returns scoped Permit | Allowed if write preconditions still hold | Version/title changes exactly once |
| Minh edits `D-2` | Deny | `D-2` remains unmodified |
| Minh edits `D-3` | Deny | No `T-B` data leaked |
| Minh edits `D-4` | Deny | Approved status not overwritten |
| Minh transfers ownership of `D-1` | Deny | No new ownership relation created |
| PDP times out when Minh edits `D-1` | Fail closed | No update called / no commit |
| PDP returns Permit for `D-2` on `D-1` request | Fail closed | Out-of-scope response rejected |
| PIP fails loading membership | Fail closed | Never assume default role/editor |
| Expired Permit | Fail closed | Cached Permit not reused |
| Permit carries unexecuted obligation | Do not execute per obligation | No unmasked data exposed |
| Minh has Permit, but `D-1` was just approved | Conflict/no commit | No success side effects triggered |
| Mandatory audit fails to write | Do not execute if obligation unmet | Never report success |

### Self-Assessment Questions

1. Why is testing "PDP timeout returns `503`" insufficient to prove fail-closed?
2. If a mocked repository shows no update occurred yet a job consumer still sends an email, what test is missing?
3. Why cannot a Permit for `document.read` be used for `attachment.download`?
4. If an RBAC policy rule returns Permit while a tenant rule returns Deny, is testing only the RBAC rule sufficient?
5. If permission is revoked while a request is waiting to write to the database, how should design and tests handle it?
6. Why can you not conclude an operation did not happen solely because HTTP returned `503` after a database connection error?
7. When decisions are cached, which cache key dimensions must be tested to prevent cross-tenant or cross-subject mix-ups?

**Answer Hints:**

1. Because the API could have triggered side effects before returning the error; you must check data, queues, outbox, files, and downstream systems.
2. Integration/end-to-end tests for queues, consumers, and side effects are needed; inject faults before and after commit.
3. They are two different actions and potentially two different resource types; each action needs an appropriately scoped Permit.
4. No. You must test the **final combined result** under the combining algorithm and confirm the PEP actually skips execution when Deny wins.
5. Use transactions, conditional updates, versioning/locking, or suitable consistency mechanisms; use barriers to create deterministic race tests.
6. The request may have committed before the response connection dropped. Transaction state, idempotency, and outcome reconciliation are needed.
7. Subject/actor, action, resource, tenant, critical context, policy/version, expiration, and invalidation rules when permissions change.

## 12. Checklist for Integrating Fail-Closed Testing Into Your Workflow

- [ ] Every action has an explicit allow policy and a server-side enforcement point.
- [ ] Tests cover **Permit, Deny, NotApplicable, Indeterminate** or equivalent engine states.
- [ ] Simulate PDP/PIP timeouts, network errors, malformed responses, policy errors, and missing attributes.
- [ ] Verify Permit binding to subject/action/resource/tenant and expiration.
- [ ] Test unfulfillable obligations and failing mandatory audits.
- [ ] After every case lacking a Permit, verify **no unauthorized data changes or side effects occurred**.
- [ ] Test mismatched owners, cross-tenant access, inactive memberships, changed resource states, and mass assignment.
- [ ] Test list/search/count/export, signed URLs, bulk updates, background jobs, and non-HTTP entry points.
- [ ] Include barrier or transaction race tests rather than relying solely on random concurrency.
- [ ] Test stale caches, revocation, policy rollout/rollback, and PDP recovery.
- [ ] Separate audits for policy Deny, evaluation errors, and Permit with execution Conflict.
- [ ] Include key negative test cases in CI and run chaos/failure tests in isolated environments without disrupting production.

## 13. Key Takeaways

**Fail-closed testing does not ask only "did the API return an error?", it asks "did any unauthorized action or data escape when no trusted Permit existed?"** Test across **subject, action, resource, and context**, combining RBAC/ABAC, ownership, and tenants; simulate failures across PDP/PEP/PIP, policies, caches, concurrent state changes, and side effects. Without a **valid final Permit** or fulfilled mandatory obligations, the server-side PEP must **never execute the action**. Only when tests verify this invariant across unit, integration, and indirect access paths does the system have credible proof that **deny by default / fail closed** is enforced.
