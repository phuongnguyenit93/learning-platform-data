# Batch authorization: safe and efficient batch permission evaluation

In resource-rich applications, a single request may need to check permissions across dozens or hundreds of objects: a document list, search results, a dashboard page, an invoice table, or a bulk update operation. If every resource requires a separate policy engine call and multiple membership queries, the system quickly hits **N+1 authorization checks**: latency climbs, the authorization service handles too many connections, and infrastructure costs become hard to control.

**Batch authorization** is the technique of grouping multiple related permission evaluation requests into one or a few controlled calls to cut transport overhead and reuse shared data, while **still producing decisions per appropriate subject – action – resource – context**. Grouping calls must never turn a single allow decision into blanket access for unevaluated resources.

This lesson belongs to the **Performance** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Learners apply foundations distinguishing authentication from authorization, RBAC/ABAC, object-level and tenant permissions, server-side checks, policy management, auditing, and access vulnerability testing. The focus of optimization is **reducing latency without changing authorization semantics**.

## 1. Distinguishing batch authorization from bulk operations

The two concepts are related but not synonymous:

| Concept | Purpose | Example | Security note |
| --- | --- | --- | --- |
| **Batch authorization** | Evaluate multiple permission decisions in one call | `canRead([doc1, doc2, doc3])` | Each resource still receives its own decision |
| **Bulk operation** | Execute multiple business operations | `bulkUpdate([doc1, doc2, doc3])` | Defines atomic or partial success and checks each object |
| **Batch data loading** | Fetch attributes for multiple resources in one query | `SELECT ... WHERE id IN (...)` | Enforces tenant and access permissions before returning data |
| **Authorization-aware query** | Embed permission conditions into list queries | Filter readable documents before pagination | Query conditions must match policy without dropping ABAC |
| **Decision cache** | Reuse valid permission outcomes within allowed scope | Cache by subject/action/resource/tenant/version | Risks stale permissions and wrong key selection |

For instance, displaying 30 documents can use batch authorization to decide which documents are readable. However, **deleting 30 documents** additionally requires transaction rules and defined behavior when only 29 documents are permitted for deletion. Sending a batch to the PDP does not answer "should we delete the whole batch or partially?"; that is a **business contract** requiring explicit design.

Across all architectures, a valid access token only establishes proof of identity. It does **not** replace `document:read` or `document:delete` decisions on individual resources.

## 2. Why does N+1 authorization cause slowdowns?

Suppose a service returns 50 documents. After loading the list, the service loops:

```ts
// Anti-pattern illustration, not recommended.
for (const document of documents) {
  const decision = await policyClient.decide({
    subject, action: "document:read", resource: document
  });
  if (decision.effect === "Permit") {
    visibleDocuments.push(document);
  }
}
```

If run sequentially, 50 network calls incur 50 round trips, plus repeated membership and attribute queries. Using unbounded `Promise.all` may lower latency yet triggers connection spikes, CPU pressure, rate limits, and resource exhaustion on large pages.

An approximate view of time:

```text
Sequential:
  T ≈ decision_count × (round-trip + evaluation_time_per_decision)

Batch:
  T ≈ one/few round-trips + shared data preparation
      + per-resource evaluation cost + result packaging cost
```

This is a **conceptual model**, not a benchmark guarantee. Batching typically cuts network overhead and redundant context loading, yet does not necessarily reduce logical checks inside the PDP. If policies are very complex, batches are too large, or the PDP calls the PIP separately per object, efficiency can suffer or trigger timeouts.

The goal is not simply the fewest requests, but **optimizing end-to-end latency within correctness and resilience bounds**.

## 3. Batch PDP/PEP architecture

```mermaid
flowchart TD
    U[Client request] --> A[API / Service PEP]
    A --> I[Authenticate session/token]
    I --> M[Resolve verified subject + tenant membership]
    M --> R[Load candidate resources with tenant filter]
    R --> G[Group checks by policy scope / action / context]
    G --> P[Batch PDP call]
    P --> D[Per-resource decisions]
    D --> V{Validate complete response}
    V -->|Missing / error / mismatch| F[Fail closed]
    V -->|Valid| E[Enforce per-resource results]
    E --> X[Read projection / guarded write]
    X --> L[Audit + metrics]
```

Responsibilities must stay cleanly separated:

- **PEP** (*Policy Enforcement Point*) in the API or data-owning service assembles inputs, validates, and enforces each decision. The PEP never delegates enforcement to the client.
- **PDP** (*Policy Decision Point*) evaluates RBAC, ABAC, object-level, tenant, and context policies; returns results bound to the **exact resource and action**.
- **PIP** (*Policy Information Point*) supplies subject, membership, resource, time, state, or policy-context attributes from trusted sources.
- **Policy repository/distributor** provides the active policy version; batches must use an explicit snapshot/version for explainability and auditing.
- **Data store** loads resources scoped by tenant and supports transactional preconditions so out-of-scope data is not mutated after a decision.

The key optimization property is **reusing shared parts** (subject, membership, tenant, policy version, request environment) while **never merging distinct parts** (resource, owner, classification, action, or per-resource conditions).

## 4. Choosing grouping keys and batch scope

Not every sub-request can be thrown into one batch indiscriminately:

| Attribute | Shareable within batch? | Condition |
| --- | --- | --- |
| Subject ID | Yes | Same authenticated principal |
| Active tenant | Yes | Verified tenant membership; never mix tenants |
| Action | Usually group separately | If PDP supports multiple actions, each result must bind exact action |
| Policy revision | Should fix snapshot | Avoid inconsistent revisions within one batch |
| Resource ID | Cannot replace with one shared ID | Every resource must be mapped and checked |
| Resource attributes | Can batch load, values differ | Owner, lock, classification, status must come from trusted sources |
| Session assurance | Yes, if same request | MFA/re-authentication must be verified |
| Dynamic context | Policy-dependent | Time, project relations, delegations may differ per item |

For example, an account is `viewer` in tenant A and `editor` in tenant B. Never lump tenant A/B documents into one batch and apply B's `editor` role to edit A's documents. If a legitimate administrative operation spans tenants, split groups by tenant and verify **cross-tenant delegation** under a dedicated policy.

The system should use an **immutable context within a single request**, where the tenant is selected and verified. Different requests, sessions, or principals must never share decision results without proper isolation/cache keying.

## 5. Batch authorization data contract

A batch API should accept server-normalized input. Conceptual example:

```json
{
  "requestId": "req-348",
  "subject": { "id": "user-42", "tenantId": "tenant-A" },
  "action": "document:update",
  "policyRevision": "policy-v12",
  "resources": [
    { "id": "doc-1", "tenantId": "tenant-A", "ownerId": "user-42", "locked": false },
    { "id": "doc-2", "tenantId": "tenant-A", "ownerId": "user-88", "locked": false },
    { "id": "doc-3", "tenantId": "tenant-A", "ownerId": "user-42", "locked": true }
  ]
}
```

The response must unambiguously map each item:

```json
{
  "policyRevision": "policy-v12",
  "decisions": [
    { "resourceId": "doc-1", "effect": "Permit" },
    { "resourceId": "doc-2", "effect": "Deny", "reasonCode": "NOT_OWNER" },
    { "resourceId": "doc-3", "effect": "Deny", "reasonCode": "LOCKED" }
  ]
}
```

Contract invariants:

1. Every requested resource has **exactly one** decision, with an explicit `resourceId` (or unique request-item ID).
2. Decisions must contain no unknown IDs, duplicate IDs, altered action/tenant, or unaccepted policy revisions.
3. A `Permit` result applies solely to the **verified action + resource + subject + context**; never carry it over to another object.
4. `Deny`, `NotApplicable`, and `Indeterminate` **must never open an execution path**. Infrastructure errors may return a distinct error, yet must fail closed.
5. Missing items in the response, parse errors, or timeouts must never be treated as `Permit`. For atomic operations, a single item failure must halt the whole batch.
6. Decisions may include metadata like `policyRevision` and `matchedRuleIds` for internal auditing; omit internal policy details or sensitive data from public responses unless needed.

An API relying on **array position** can work if the contract is strict, provided completeness and ordering are verified; mapping by unique item ID usually prevents mismatches when a PDP returns out-of-order results. If duplicate resource IDs appear in input, intentionally normalize/deduplicate or **reject** if semantics are undefined.

## 6. Per-item batch results do not authorize the whole batch

Suppose the three decisions above are `Permit, Deny, Deny`. Enforcement depends on the operation type:

| Action type | Appropriate handling | Key considerations |
| --- | --- | --- |
| Reading items in a list | Display only `Permit`ed resources | Never leak contents/fields of `Deny` items |
| Accessing specific IDs via detail API | Return independent per-ID results | May mask cross-tenant IDs with 404 |
| **Atomic** bulk update | One Deny or error -> update zero items | Must guarantee full rollback |
| **Partial** bulk update | Update only permitted items; report per-item status per contract | Never expose out-of-scope item metadata |
| Data export | Export only authorized subset satisfying `export` action | `read` does not imply `export` |
| Bulk delete | May require every item to be permitted | Specify atomicity and auditing clearly |

In particular, never write:

```ts
// WRONG: if even one item Permits, update the entire batch.
const canUpdate = decisions.some(d => d.effect === "Permit");
if (canUpdate) await repository.updateAll(requestedIds);
```

For atomic operations, logic must verify **every** item is Permitted (and all mandatory obligations are met), then execute inside a transaction with permission and state preconditions. For partial mode, only `allowedIds` reach the write layer, and the DB must still guard tenant/owner/state.

**Batch authorization only optimizes decisions. It does not replace transactions, atomicity, race-condition controls, or consistency in asynchronous workflows.**

## 7. TypeScript example: atomic bulk update with batch PDP

The following example checks `document:update` for multiple documents in **one tenant**. It does not read roles from a client-asserted body, taking an authenticated principal instead. `getMembership` and `findDocumentsWithinTenant` fetch server-side data; `decideBatch` returns per-resource decisions. `commitAllGuarded` is defined by an **implementation contract** at the database/service layer to protect commit boundaries.

```ts
type Principal = Readonly<{
  userId: string;
  tenantId: string;       // Verified tenant for the request.
}>;

type Membership = Readonly<{
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly string[];
  grantsVersion: string;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
  version: number;
}>;

type ItemChange = Readonly<{ id: string; newTitle: string }>;

type BatchDecision = Readonly<{
  resourceId: string;
  effect: "Permit" | "Deny" | "NotApplicable" | "Indeterminate";
  policyRevision: string;
}>;

type Ports = {
  getMembership(userId: string, tenantId: string): Promise<Membership | null>;

  // Must query WHERE tenant_id = ? AND id IN (...).
  findDocumentsWithinTenant(
    ids: readonly string[],
    tenantId: string
  ): Promise<readonly Document[]>;

  decideBatch(input: {
    subject: { userId: string; tenantId: string; roles: readonly string[] };
    action: "document:update";
    resources: readonly Document[];
    context: { requestId: string; grantsVersion: string };
  }): Promise<readonly BatchDecision[]>;

  // Implementation contract:
  // - Begin transaction; lock/recheck each document + tenant.
  // - Ensure version, owner, locked, and grantsVersion remain valid;
  // - Verify policy revision freshness requirement.
  // - If any item violates conditions, roll back the ENTIRE batch;
  // - Write audit/outbox atomically with commit if required.
  commitAllGuarded(input: {
    actorId: string;
    tenantId: string;
    grantsVersion: string;
    policyRevision: string;
    expectedVersions: readonly { id: string; version: number }[];
    changes: readonly ItemChange[];
    requestId: string;
  }): Promise<void>;
};

class BadRequest extends Error {}
class NotFound extends Error {}
class Forbidden extends Error {}
class PolicyUnavailable extends Error {}

export async function updateDocumentsAtomically(
  principal: Principal,
  requestId: string,
  changes: readonly ItemChange[],
  ports: Ports
): Promise<void> {
  // Bound size and forbid duplicate IDs to preserve mapping.
  if (changes.length === 0 || changes.length > 50) throw new BadRequest();
  const ids = changes.map(c => c.id);
  if (
    ids.some(id => !id || id.length > 128) ||
    new Set(ids).size !== ids.length ||
    changes.some(c => !c.newTitle.trim() || c.newTitle.length > 200)
  ) {
    throw new BadRequest();
  }

  const membership = await ports.getMembership(
    principal.userId,
    principal.tenantId
  );
  if (
    !membership ||
    membership.userId !== principal.userId ||
    membership.tenantId !== principal.tenantId ||
    membership.status !== "active"
  ) {
    throw new Forbidden();
  }

  const documents = await ports.findDocumentsWithinTenant(
    ids, principal.tenantId
  );
  // Do not distinguish nonexistent IDs from cross-tenant IDs.
  const byId = new Map(documents.map(doc => [doc.id, doc]));
  if (
    documents.length !== ids.length ||
    byId.size !== ids.length ||
    documents.some(doc =>
      doc.tenantId !== principal.tenantId || !ids.includes(doc.id)
    )
  ) {
    throw new NotFound();
  }

  // Keep canonical input order; do not trust DB return order.
  const orderedDocs = ids.map(id => byId.get(id)!);
  const decisions = await ports.decideBatch({
    subject: {
      userId: principal.userId,
      tenantId: principal.tenantId,
      roles: membership.roles
    },
    action: "document:update",
    resources: orderedDocs,
    context: { requestId, grantsVersion: membership.grantsVersion }
  });

  // Fail closed if PDP omits items, returns unknown/duplicate IDs, or mixes revisions.
  const decisionIds = new Set(decisions.map(d => d.resourceId));
  const revisions = new Set(decisions.map(d => d.policyRevision));
  if (
    decisions.length !== ids.length ||
    decisionIds.size !== ids.length ||
    decisions.some(d => !byId.has(d.resourceId)) ||
    revisions.size !== 1 ||
    [...revisions].some(rev => !rev.trim())
  ) {
    throw new PolicyUnavailable();
  }

  // Atomic: proceed only if EVERY object is Permit.
  if (decisions.some(d => d.effect === "Indeterminate")) {
    throw new PolicyUnavailable();
  }
  if (decisions.some(d => d.effect !== "Permit")) {
    throw new Forbidden();
  }

  await ports.commitAllGuarded({
    actorId: principal.userId,
    tenantId: principal.tenantId,
    grantsVersion: membership.grantsVersion,
    policyRevision: [...revisions][0],
    expectedVersions: orderedDocs.map(doc => ({
      id: doc.id, version: doc.version
    })),
    changes,
    requestId
  });
}
```

**Correctness notes on the example:**

- The code assumes `principal` was created from verified authentication checking the session/token, and `tenantId` was verified against membership. Taking `tenantId` from a client header without verification strips away security guarantees.
- `findDocumentsWithinTenant` must filter by tenant in the query; the service-level check is defense in depth. Never allow out-of-tenant objects into responses or debug events.
- `decideBatch` must genuinely evaluate RBAC/ABAC, object grants, owner, locked, and policy conditions. A batch call **does not mean** applying one Boolean to every resource.
- `commitAllGuarded` must not check `version` alone and update. It must verify ABAC attributes, membership/grants, and policy freshness per consistency requirements at write time; if any check fails, roll back the entire batch. When the PDP runs outside the transaction, an appropriate strategy is needed (such as revision/epoch checks and accepting or blocking changes within the commit window).
- The example does not yet model obligations such as mandatory MFA or auditing. If the policy returns obligations, the service must satisfy them before writing.
- On `Indeterminate` or PDP error, do not proceed; on `Deny` or `NotApplicable`, reject. The API may normalize public errors by context without leaking denied IDs/resources.
- If `decideBatch` throws a timeout, the request must stop. There is no "Permit because PDP is slow" fallback.

This function is an **educational orchestration model**, not a complete production API. Security depends on ports fulfilling their contracts and database/PEP integration tests.

## 8. Options when partial results are allowed

With partial bulk APIs, each item can have an independent result. However, you should not always return details like "object X belongs to tenant B so you lack permission," as that can disclose the existence of out-of-scope resources.

A public API response can use minimal status codes:

```json
{
  "operationId": "op-77",
  "results": [
    { "requestItemId": "item-1", "status": "updated" },
    { "requestItemId": "item-2", "status": "forbidden" },
    { "requestItemId": "item-3", "status": "not_found" }
  ]
}
```

`requestItemId` values are validated request-supplied keys, not internal resource details. `not_found` may be returned for both nonexistent and out-of-tenant resources under an anti-enumeration policy.

Partial mode requires clear design:

1. Each item is authorized and written within an appropriate state/transaction boundary.
2. No denied item is modified.
3. System errors must be distinguished from valid Denys in audits/metrics; never default to success.
4. Retries require an idempotency/operation ID to prevent re-executing already succeeded items.
5. Results must not disclose out-of-scope details, especially across tenants.
6. If the workflow spans resources with shared invariants, **partial mode may be unsuitable**; prefer atomic execution or a controlled saga with explicit compensation.

## 9. Batch authorization for list/search and pagination

Reading a list page differs significantly from updating a known set of IDs.

### 9.1. Filtering results after fetching a page can be wrong

Suppose a query fetches 20 records and calls the PDP to filter; only 5 records are readable. The system might return 5 items while `totalCount` and pagination are still computed over the **entire table**, leaking counts of unauthorized resources or causing users to miss valid documents on later pages.

```text
Wrong if count/pagination relies on unfiltered data:
  SELECT 20 items -> authorize 20 -> show 5, totalCount = all items

Better when policy can be pushed down to the query:
  apply authorization-equivalent filter -> count/sort/page -> return visible
```

If policies rely on complex attributes that cannot be safely expressed in SQL/query DSL, pick a strategy with equivalent guarantees: query a valid broad scope, batch-check across internal pages, and compute counts/pagination solely over the authorized set. This may be expensive, yet **result correctness must never be sacrificed** for speed.

### 9.2. Considerations for pushing conditions down to the database

Some conditions can move into the query, such as `tenant_id = authorizedTenant` or `owner_id = subject.id`. For complex attribute and permission conditions, ensure the query is **equivalent** to PDP decisions—never simplify to just a tenant filter when the policy also involves ABAC or object grants.

If using Row-Level Security (RLS) or permission-filtering views, configure trust boundaries, connection principal/tenant context, and test every query path, including raw SQL and workers. RLS adds a strong layer when used properly, yet does not automatically solve every action or field/export permission.

### 9.3. Batch reads return only permitted projections

A user may hold `document:read` without permission to read `internalNotes` or export full content. Every Permitted item must still pass through the appropriate field-level projection/serializer. Never let a batch `read` decision authorize `export`.

## 10. Optimizing resources for batch PDPs

Useful optimizations that preserve permission semantics:

- **Load shared attributes once:** membership, grant versions, policy snapshots for the subject/tenant.
- **Batch resource queries:** filter by tenant and ID list, capping element count to avoid oversized queries.
- **Group by action/scope:** avoid mixing `read` and `delete` or different tenants and mis-mapping results.
- **Cap batch size:** e.g., limit to 50 in the sample API; choose real limits via benchmarks and payload/memory bounds.
- **Bounded concurrency:** when running multiple batches, cap concurrent requests to prevent load storms on PDP/PIP.
- **Reuse policy snapshots:** parse/compile policy once per revision and evaluate per resource; never skip per-resource conditions.
- **Properly scoped caching:** cache immutable bundles by scope/environment/revision; for decision caches, require complete keys and clear freshness goals.
- **Timeouts and backpressure:** bound PDP duration, use appropriate circuit breakers/bulkheads, and always fail closed without a valid decision.

### Decision caching is easier to get wrong than policy bundle caching

A key for cached authorization decisions may require `subjectId`, `tenantId`, `action`, `resourceId`, `resourceVersion`, `grantsVersion`, `policyRevision`, and relevant context attributes (such as MFA assurance). Omitting one critical component can apply a stale `Permit` to another request.

Not every environment should cache permission decisions. For high-impact actions or immediate-revocation permissions, reading current permissions or checking revisions/epochs can matter more than saving a few milliseconds.

## 11. Failures and degraded service scenarios

| Incident | Unsafe behavior | Safe handling |
| --- | --- | --- |
| PDP omits one decision | Default Permit for the missing ID | Deny the item or entire atomic batch |
| PDP returns unknown / duplicate ID | Mis-map Permit to another resource | Validate mapping and fail closed |
| Batch contains cross-tenant resource | Return info on another tenant's resource | Scoped lookup, conceal existence |
| Inconsistent policy revisions | Mix decisions from two snapshots | Block/re-evaluate per contract |
| PDP timeout or parse error | Proceed with bulk to "avoid slowing down" | Do not execute, return appropriate operational error |
| Membership revoked | Use stale cached role for sensitive action | Grant versioning/freshness and revalidation |
| Resource locked between check and commit | Write when policy no longer permits | Version/conditional update/transaction |
| Batch too large | OOM, timeouts, congestion | Cap batch size, chunk with bounded concurrency |
| Retry after timeout | Duplicate writes on some items | Idempotency keys and operation outcome tracking |
| Missing audit in partial mode | Cannot investigate permitted/denied items | Log decisions/item outcomes with data limits |
| Circuit breaker open | Fallback to broader permissions | Fail closed or defer retry, never auto-Permit |

**Do not equate permission outcome with HTTP status:** an API may return `202 Accepted` when queuing a bulk job, which does not prove every item succeeded. Workers must enforce authorization per contract, and result status must reflect post-commit outcomes.

## 12. Measuring performance without sacrificing safety

Before modifying the system, establish a baseline across scenarios with realistic size distributions (or representative synthetic data). Measure at least:

| Metric | Meaning | Usage |
| --- | --- | --- |
| End-to-end latency `p50/p95/p99` | Response speed seen by users | Compare before/after optimization |
| PDP latency by batch size | Latency of permission decisions alone | Find where batches become too large |
| PDP/PIP calls per request | Whether N+1 was reduced | Analyze network cost |
| Documents/decisions per batch | Batch sizes and tail distribution | Tune limits/chunks |
| Cache hit/miss and staleness | Cache efficiency and stale permission risk | Verify revocation targets |
| `Deny/Indeterminate/missing` rate | Decision quality and backend errors | Distinguish valid denials from system faults |
| CPU, memory, queue depth, timeouts | Pressure on PDP and services | Spot new bottlenecks |
| Time-to-revoke | Delay from revocation until requests are blocked | Ensure security compliance |
| Authorization correctness tests | Same permission outcomes as verified baseline | Mandatory guardrail before rollout |

Do not infer from fewer network calls that overall performance necessarily improved: payload serialization cost, data loading, PDP memory, and queues can increase. Test small/medium/large batch sizes, realistic concurrency, high-Deny workloads, timeouts, and resources with complex ABAC conditions.

Example **experimental target**, not measured data: "Reduce PDP round-trips for a 40-document page from 40 to 1–4 while keeping all Permit/Deny decisions identical, staying within memory limits, and not pushing p99 outside SLO." Conclude a target is met only after measuring on the actual system.

**High-cardinality metrics:** never place `userId`, `resourceId`, `requestId`, tokens, or query strings in metric labels. Keep investigative identifiers in access-controlled logs/audits; aggregate metrics by action, service, policy revision, and bounded batch-size buckets.

## 13. Auditing batch authorization

A batch can contain many decisions. Choose audit granularity based on risk:

- **Summary event:** request ID, tenant, action, revision, Permit/Deny/Indeterminate counts, evaluation time.
- **Item-level decision audit:** for sensitive operations or regulatory needs, log each resource ID and outcome under controlled audit access.
- **Action outcome:** log which items were actually updated/exported/deleted **post-commit**, separate from permission decisions.
- **Error event:** log states when PDP times out, omits decisions, has revision mismatches, or cache/audit pipelines fail.

Example summary event (containing no tokens or document data):

```json
{
  "eventType": "authorization.batch_evaluated",
  "requestId": "req-348",
  "tenantId": "tenant-A",
  "action": "document:update",
  "policyRevision": "policy-v12",
  "batchSize": 3,
  "permitCount": 1,
  "denyCount": 2,
  "indeterminateCount": 0,
  "outcome": "evaluated"
}
```

**`outcome=evaluated` does not mean documents were updated.** If an atomic batch was blocked by two Denys, final action logs must reflect zero changes. If partial mode is selected and one item commits, log the exact item/operation outcomes without leaking cross-tenant details into client responses.

For mandatory high-durability audits, consider storing events via the same transaction/outbox as business mutations. Debug logs are insufficient evidence for role grants, data deletions, or sensitive report exports.

## 14. Testing correctness and performance

A solid test suite must compare batch decisions against an **independent policy oracle** and check postconditions of every operation.

| Test case | Expected |
| --- | --- |
| 3 documents in tenant, all 3 Permit | Atomic bulk commits exactly 3; modifies no other items |
| 1 Deny in atomic batch | Zero items change |
| 1 Deny in partial mode | Only Permitted items change, no cross-tenant Deny disclosure |
| User editor A submits tenant B doc ID | Scoped query/PEP denies; no B info leaked |
| User has editor role in B, viewer in A | Role B does not escalate privileges in A batch |
| PDP returns reversed order | PEP maps results accurately by ID |
| PDP omits one ID | Fail closed; no unauthorized updates |
| PDP returns duplicate ID | Abnormal response detected |
| PDP returns ID absent from input | Decision unused |
| PDP mixes policy revisions | Permits from mismatched snapshots unused |
| Two input items share same ID | Rejected or handled per defined dedup semantics |
| Batch size 0 or over limit | Request rejected, no PDP call/data write |
| PDP/PIP timeout | Never defaults to Permit |
| Membership revoked before commit | Operation blocked per revocation target |
| Resource owner/locked changed post-decision | Transaction/condition blocks stale update |
| Search needs filtering by object grants | Pagination/count excludes out-of-scope items |
| File export spans multiple documents | No unpermitted document exported |
| Retry after network timeout | No duplicate writes for succeeded actions |
| Benchmark small/large batches and concurrency | No correctness loss; track p95/p99, memory, error rate |

### Unit test example for result mapping

```ts
import { describe, expect, test } from "vitest";

function allDecisionsPermit(
  requestedIds: readonly string[],
  decisions: readonly BatchDecision[]
): boolean {
  if (new Set(requestedIds).size !== requestedIds.length) return false;
  if (decisions.length !== requestedIds.length) return false;

  const found = new Map<string, BatchDecision>();
  for (const d of decisions) {
    if (found.has(d.resourceId)) return false;
    found.set(d.resourceId, d);
  }

  const revisions = new Set(decisions.map(d => d.policyRevision));
  if (revisions.size !== 1) return false;

  return requestedIds.every(id =>
    found.get(id)?.effect === "Permit"
  );
}

describe("Batch authorization mapping", () => {
  test("is independent of result ordering", () => {
    expect(allDecisionsPermit(["doc-1", "doc-2"], [
      { resourceId: "doc-2", effect: "Permit", policyRevision: "v1" },
      { resourceId: "doc-1", effect: "Permit", policyRevision: "v1" }
    ])).toBe(true);
  });

  test("denies when PDP omits a decision", () => {
    expect(allDecisionsPermit(["doc-1", "doc-2"], [
      { resourceId: "doc-1", effect: "Permit", policyRevision: "v1" }
    ])).toBe(false);
  });

  test("denies when any item is Deny", () => {
    expect(allDecisionsPermit(["doc-1", "doc-2"], [
      { resourceId: "doc-1", effect: "Permit", policyRevision: "v1" },
      { resourceId: "doc-2", effect: "Deny", policyRevision: "v1" }
    ])).toBe(false);
  });
});
```

Mapping unit tests must be paired with **integration tests** across service, membership, PDP, and DB. The unit test proves only response-mapping correctness; it does not ensure repositories keep tenant filters, every endpoint calls the PEP, or transactions lack TOCTOU.

When optimizing, run **equivalence tests** comparing batch outputs against approved policy cases in both single-decision and batch modes, covering RBAC/ABAC, owner, tenant, lock, session, policy revision, and dependency failures. Any mismatch must be treated as a security regression until explained and approved.

## 15. Common optimization mistakes

| Anti-pattern | Why dangerous | Solution |
| --- | --- | --- |
| `some(Permit)` for whole bulk | One permitted item opens the entire batch | Per-item decisions; atomic uses all-Permit |
| Generic `canUpdateTenant` for all documents | Ignores owner, lock, object grants | Evaluate each specific resource |
| Using results by array index unverified | PDP reorders -> Permit mapped to wrong resource | ID or unique request-item key, validate completeness |
| Query `WHERE id IN (...)` without tenant | Mixes cross-tenant data | Tenant-scoped lookup and PEP |
| Unhandled missing/Indeterminate | PDP errors turn into default access | Fail closed |
| Unbounded batch size | Large loads overload/timeout PDP | Cap and chunk with bounded concurrency |
| Caching only by role | B's role used for A; read reused for delete | Key by principal/tenant/action/resource/context/version |
| Filtering after count/pagination | Leaks counts and skips valid documents | Policy-equivalent filtering before pagination |
| Equating `Permit` with commit | Audit wrong if DB rolls back | Separate decision and outcome audits |
| Checking permissions at job creation only | Stale permissions or wrong worker scope | Explicit job authorization contract and revalidation |
| Benchmarking only the Permit path | Misses Deny and error cost/latency | Measure mixed workloads and failure modes |

## 16. Practice exercise

A SaaS system has 2 tenants A/B. User `u1` is `editor` in A and `viewer` in B. Tenant A has 3 documents:

- `doc-A-1`: owner is u1, `locked=false`.
- `doc-A-2`: owner is someone other than u1, `locked=false`.
- `doc-A-3`: owner is u1, `locked=true`.

Tenant B has `doc-B-1` owned by another account. API `POST /documents/bulk-update` accepts a list of IDs and new titles. Policy: editors may only update unlocked documents they own within the same tenant; all evaluation errors must fail closed.

Tasks:

1. Write expected `Permit/Deny` decisions for the 4 documents given `subject=u1`, `action=document:update`, and active tenant A.
2. Describe the tenant-scoped resource query and how `doc-B-1` is handled so tenant B data is never disclosed.
3. Design the batch PDP request and response with ID mapping, revision, and handling for missing, duplicate, or mismatched revisions.
4. State postconditions of **atomic mode** and **partial mode** when some items Deny.
5. Explain how to protect against `doc-A-1` becoming locked or u1's editor role being revoked **after PDP Permit but before commit**.
6. Pick batch size/concurrency to benchmark and measure PDP calls, p95/p99, memory, timeouts, deny rate, and correctness.
7. Write an integration test proving a batch containing `doc-A-1` and `doc-B-1` never modifies tenant B's document under any condition.

**Hint:** For an atomic batch containing any cross-tenant ID or Deny, zero documents are updated. For partial mode, only verified and Permitted objects may change. In both cases, `doc-B-1` contents/metadata must not be exposed, and `Permit` decisions must remain bound to the real resource.

## 17. Batch authorization implementation checklist

Before shipping batch authorization to production, confirm:

1. Inputs are authenticated and constructed server-side from trusted **subject, tenant, action, resource, and context**.
2. Clear grouping boundaries exist, never merging permissions across tenants/actions or mixing sessions/roles.
3. **Exactly one decision per item**, order-independent mapping, and consistent policy revision/snapshot.
4. All `Deny/NotApplicable/Indeterminate`, missing decisions, timeouts, or policy errors prevent unauthorized execution.
5. Explicit **atomic vs. partial** rules exist; denied resources incur no side effects.
6. DB queries are tenant-scoped and writes use transactions/conditional checks against TOCTOU.
7. Lists/searches/counts/pagination/exports expose only permitted resources/fields; no out-of-scope metadata leaks.
8. Caches have proper keys and freshness targets; role or policy revocations take effect within committed bounds.
9. Batch size limits, bounded concurrency, timeouts, and backpressure controls are in place.
10. Measure p50/p95/p99, PDP/PIP calls, memory, errors, Permit/Deny ratios, and degraded behavior.
11. Decision audits are separated from commit outcomes, enabling request/batch/item-level investigation when needed.
12. Tests cover semantic equivalence against baseline, BOLA/IDOR, cross-tenant, stale roles, incomplete responses, and rollbacks.

**Key takeaway:** Batch authorization optimizes **how multiple decisions are executed**, not reducing **how many authorization boundaries must be protected**. Sustainable performance comes from cutting network/N+1 overhead while evaluating every resource under current policy, handling failures safely, and proving zero unauthorized side effects.
