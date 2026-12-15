# Batch function: secure authorization for bulk-processing functions

An employee authorized to approve **one** assigned invoice is not thereby permitted to submit a list of a thousand invoices for bulk approval. Likewise, someone allowed to edit documents in a project must not automatically use a **bulk delete** function to wipe documents across an entire tenant. When an application offers batch APIs, imports/exports, mass updates, background jobs, or multiple mutations in one request, **the blast radius of a single call grows**, and an authorization flaw can affect many objects at once.

A **batch function** in authorization is a function that performs or requests **multiple related operations in a single request, transaction, or background task**. It may accept a set of IDs, a filter, a list of commands, or an asynchronous job. Securing batch functions requires simultaneously:

1. Checking whether **the subject may invoke this batch function** (*function-level authorization*).
2. Checking **each affected object, action, and data boundary** (*object-level/attribute-level authorization*).
3. Enforcing the exact **all-or-nothing, partial-success, retry, idempotency, and audit** contract—never letting a denied item still be processed.

This lesson belongs to the **Function-level** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It connects to the **subject – action – resource – context** model, RBAC, ABAC, tenant isolation, server-side enforcement, policy management, and access-vulnerability testing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Define batch functions and distinguish them from single-object functions.
2. Distinguish **BFLA** (Broken Function Level Authorization) from **BOLA** (Broken Object Level Authorization) in bulk operations.
3. Design separate permissions for **batch invocation** and for **each item/action/resource** when required by business rules.
4. Determine required tenant, project, owner, status, quantity limits, and ABAC attributes.
5. Choose **atomic all-or-nothing** or **partial success** with an explicit contract so unauthorized data is never modified.
6. Build secure batch APIs in TypeScript and conditional SQL queries handling TOCTOU and idempotency.
7. Protect queues/jobs, workers, GraphQL batching, imports/exports, and derived resources.
8. Explain fail-closed behavior when lacking a Permit, when PDP/PIP is unavailable, or when roles/caches are stale.
9. Design auditing, resource limits, and a test suite covering function-level, object-level, and concurrency flaws.

## 2. What is a batch function?

A **single-object function** typically operates on one resource, for example:

~~~http
POST /api/invoices/I-101/approve HTTP/1.1
Authorization: Bearer <TEST_TOKEN>
~~~

A **batch function** operates on a set of resources:

~~~http
POST /api/invoices/batch-approve HTTP/1.1
Authorization: Bearer <TEST_TOKEN>
Content-Type: application/json

{
  "invoiceIds": ["I-101", "I-102", "I-103"]
}
~~~

Both involve **invoice:approve**, yet batching adds questions: is this user permitted to invoke multi-invoice approval, what is the maximum count, do they share the same tenant, did the caller create any of them, and if one item is forbidden, how must the entire request behave?

Batch functions are not limited to endpoints containing **batch** or **bulk**. They can be:

| Function type | Example | Affected resources |
|---|---|---|
| Batch by ID list | Approve 100 invoices | Each Invoice |
| Bulk by filter | Update status of all tasks in project P-10 | TaskCollection and each Task |
| Import | Import 500 members with new roles | TenantMembership and RoleAssignment |
| Export | Export CSV of multiple customers | DataCollection, ExportJob, File |
| Batch GraphQL | Send multiple mutations in one request | Objects targeted by each mutation |
| Async job | Request worker to process multiple invoices | Job, each Invoice, and derived data |
| Cleanup/admin | Bulk-delete old documents | DocumentCollection and each Document |
| Internal bulk API | Sync attributes of multiple accounts | Accounts/Principals and their properties |

Batching boosts throughput, cuts network round trips, and supports workflows. Yet batching **must never reduce the required permission checks**.

### 2.1. Batching does not allow collapsing all items into one decision

A request with three IDs is not a uniform resource if those three IDs differ in tenant, owner, project, or status. There may be a decision on the **collection** to permit invoking the function, while still requiring execution checks **on each item** or an audited, equivalent data predicate.

### 2.2. One request with many commands differs from one command on many objects

Distinguish two models:

- **Homogeneous batch:** One action applied to multiple resources, like approving 100 invoices.
- **Heterogeneous batch:** Multiple distinct actions in one request, such as reading D-101, updating D-102, and deleting D-103.

For homogeneous batches, the server can fix the action from the endpoint. For heterogeneous batches, **each operation requires its own policy and allowlist**—never check only a generic **batch:execute** permission and accept arbitrary client-supplied actions.

## 3. BFLA and BOLA in batch functions

**Broken Function Level Authorization (BFLA)** occurs when a caller can use a function they lack authority for—for instance, a Viewer invoking an Admin-only endpoint to bulk-delete documents.

**Broken Object Level Authorization (BOLA)** occurs when a caller may use the function yet acts on **objects outside their authority**—for instance, a legitimate Approver approving another tenant's invoice by adding its ID to a batch.

| Flaw | Omitted question | Example |
|---|---|---|
| **BFLA** | May the caller run this batch function? | Viewer calls POST /admin/bulk-delete |
| **BOLA** | May the caller act on this item? | Editor in T-ALPHA updates a T-BETA Task |
| **Property-level authorization** | May the caller read/edit this property? | Import sets `role=GlobalAdmin` unlawfully |
| **Tenant boundary** | Which tenant/project do the grants apply to? | TenantAdmin A removes tenant B memberships |
| **Workflow/SoD** | Does the item satisfy business rules? | Approver self-approves an invoice they created |
| **TOCTOU** | Do conditions still hold at execution time? | Invoice becomes paid after pending check |

A single batch API can have **multiple flaws simultaneously**. Fixing BFLA by adding a role check does not solve BOLA if the handler still processes all request object IDs without scope filtering.

### 3.1. A safe single endpoint does not make the batch endpoint safe

Having a PEP on **POST /invoices/:id/approve** does not automatically protect **POST /invoices/batch-approve**. The batch endpoint might call a different repository or service, bypass the single-endpoint policy evaluator, or execute via a worker holding broader credentials.

Test both paths, and when per-item authorization contracts match, **reuse the same domain-layer policy/action** rather than duplicating scattered role checks across controllers.

## 4. Subject – action – resource – context model for batches

Example of U-17 calling the function to approve three invoices:

| Component | Attributes to evaluate | Illustrative values |
|---|---|---|
| **Subject** | Identity, status, role assignments, tenant memberships | U-17, enabled, Approver in T-ALPHA |
| **Batch action** | Function category invoked | invoice:approve:batch |
| **Item action** | Operation applied per item | invoice:approve |
| **Collection resource** | Request scope, element count, resource kind | InvoiceCollection in T-ALPHA, 3 IDs |
| **Item resource** | ID, tenant, owner/creator, status, version | I-101, T-ALPHA, pending, v7 |
| **Context** | Verified active tenant, timestamp, policyVersion, quota | T-ALPHA, production, max 100 |
| **Decision** | Permit/Deny/Indeterminate | Batch outcome and per-item outcomes |
| **Enforcement** | Items modified, transaction, response, audit | 0 or 3 depending on atomic policy |

Keep two questions independent:

> **May the caller invoke the batch function?** — Checks permission at the function/collection level.

> **May the caller perform this action on each item?** — Checks permission by object, state, tenant, and context.

Some products use only **invoice:approve** for both single and batch calls if batching adds no extra functional risk. Even so, that choice must be **deliberately designed**; never infer "permission on one item means permission on all items" or "batch permission skips per-item checks."

## 5. Designing permissions at the function level

A permission catalog might include:

| Permission | Meaning | Boundary |
|---|---|---|
| **invoice:read** | Read a specific invoice | Object + tenant + fields |
| **invoice:approve** | Approve one eligible invoice | Item-level policy |
| **invoice:approve:batch** | Submit/execute a multi-invoice approval request | Function-level scope + limits |
| **invoice:export** | Export invoice data | Collection + each item/field |
| **member:import:tenant** | Bulk-import members | Tenant membership + target role |
| **document:delete:batch** | Delete multiple documents | Function-level + each document |
| **job:submit** | Create an allowed job | Specific job type and scope |
| **job:read / job:download** | Track/download job results | Owner, tenant, output sensitivity |

An **InvoiceApprover** role might hold `invoice:approve` without holding `invoice:approve:batch`. An **InvoiceBatchOperator** role adds batch rights in the **assigned tenant**, yet cannot bypass no-self-approval or `invoice.status`.

### 5.1. Do not use an unconditional "batch:execute" permission

An overly broad **batch:execute** permission can inadvertently let callers submit arbitrary `deleteUser`, `grantGlobalAdmin`, `exportAll`, or `approveInvoice` actions. If a unified batch orchestration endpoint is required, enforce an **operation allowlist** and check each action on the exact resource type, tenant, and fields.

### 5.2. Role assignments must be scoped

U-17 holding `InvoiceBatchOperator` in **T-ALPHA** does not allow operating in **T-BETA**. The frontend may display the **Bulk approve** button when viewing T-ALPHA, yet the backend must still verify the real tenant of every invoice.

### 5.3. Attributes and relationships remain in force

Batch permissions may enforce conditions:

- Subject is active with a matching tenant membership.
- Item count does not exceed the approved limit.
- Every item belongs to an in-scope tenant/project.
- Every item has status **pending**.
- Caller is not the invoice creator.
- Invoice amount does not exceed the caller's approval limit.
- No explicit Deny or newer policy revoking permissions applies.

Function-level roles are only one part of the decision.

## 6. Sample dataset for practice

A SaaS has two tenants, T-ALPHA and T-BETA:

| Invoice | Tenant | Creator | Status | Amount | Version |
|---|---|---|---|---:|---:|
| **I-101** | T-ALPHA | U-29 | pending | 2,000 | 7 |
| **I-102** | T-ALPHA | U-17 | pending | 3,000 | 4 |
| **I-103** | T-ALPHA | U-29 | paid | 900 | 8 |
| **I-104** | T-ALPHA | U-29 | pending | 80,000 | 2 |
| **I-201** | T-BETA | U-34 | pending | 2,500 | 5 |

Principals:

- **U-17:** Approver and BatchOperator in T-ALPHA, approval limit under 10,000, no self-approval.
- **U-29:** Viewer in T-ALPHA, lacks `invoice:approve`.
- **U-34:** Approver in T-BETA.
- **billing-batch-worker:** Workload processing verified batch jobs; must not be used as a global approval account.

Quick matrix:

| Request from U-17 | Item decision | Reason |
|---|---|---|
| Approve I-101 | Permit | Matching tenant, distinct creator, pending, valid amount |
| Approve I-102 | Deny | Self-approval |
| Approve I-103 | Deny | Already paid |
| Approve I-104 | Deny | Exceeds limit |
| Approve I-201 | Deny | Cross-tenant |
| Calls batch-approve without batch permission | Function-level Deny | Cannot use function, even though I-101 is eligible |

How should a batch of **[I-101, I-102]** be handled? The answer depends on **atomic all-or-nothing** vs. **partial success** and must be specified upfront—never emerge accidentally from how a loop is written.

## 7. Rules: batch decision vs. per-item decisions

We can visualize the flow:

~~~mermaid
flowchart TD
    A["Client sends list of IDs or filter"] --> B["PEP authenticates caller and validates request"]
    B --> C["PDP: permission to invoke batch function"]
    C --> D{"Permit for batch?"}
    D -- "No / error" --> E["Block entire batch, zero side effects"]
    D -- "Yes" --> F["Resolve scope and item list on server"]
    F --> G["Evaluate each item with the same item policy"]
    G --> H{"Execution mode?"}
    H -- "Atomic" --> I{"All items Permit and valid?"}
    I -- "No" --> E
    I -- "Yes" --> J["Transaction: conditional update on all"]
    H -- "Partial" --> K["Process only items with Permit"]
    J --> L["Audit and non-leaking out-of-scope response"]
    K --> L
~~~

**Security invariant:** No item may ever be read, modified, deleted, or exported outside permissions, even when the overall request contains at least one valid item.

### 7.1. Order of checks

A practical sequence:

1. Authenticate caller and verify active tenant from session/assignment.
2. Validate syntax, size, action, ID format, and idempotency key.
3. Check **batch-level permission**, role scope, quota, and context.
4. Resolve items from a trusted source; ignore client-supplied owner/tenant.
5. Evaluate each item against its **exact action** and all guardrails.
6. Execute according to the atomic/partial contract.
7. Guard writes with tenant/status/version conditions against concurrent changes.
8. Audit and return responses leaking no out-of-scope data.

Where errors could disclose ID existence, step 3 should precede returning per-item details.

### 7.2. Collection permission does not grant every action on every item

A user with **document:list** can see a filtered set of objects. That does not create a **document:delete** Permit for each object in the collection. Similarly, **invoice:approve:batch** only permits using the batch function within defined bounds; each invoice still faces its own approval rules.

## 8. All-or-nothing vs. partial success

### 8.1. Atomic all-or-nothing

**Atomic** means every item is valid and permitted so all succeed; otherwise **no item is modified**.

For example, U-17 sends [I-101, I-102]. I-102 is forbidden due to self-approval. In atomic mode, **I-101 is not approved either**.

Pros:

- Intuitive when business rules require uniform state.
- Prevents unexpected partial outcomes.
- Fits naturally with single-database transactions.

Cons:

- One invalid item fails the entire batch.
- Large batches or cross-system batches can make transactions costly or complex.
- Requires real rollbacks and race handling, not merely returning an error status.

### 8.2. Partial success

**Partial success** processes permitted items and reports unprocessable items per contract.

For example, U-17 sends [I-101, I-102]. The system may approve **I-101** and reject **I-102**; failure on I-102 must never cause the backend to skip permission checks and proceed anyway.

Pros:

- Useful for imports and independent bulk processing.
- Avoids retrying the whole batch when one item is invalid.

Risks:

- Per-item responses can leak whether IDs exist in another tenant.
- Clients must understand per-item statuses and retry safely.
- Easy to mis-handle denied items that still cause side effects.
- Execution ordering and inter-item dependencies can alter outcomes.

### 8.3. Never let the client pick the mode unchecked

If business rules mandate **atomic**, the client must not switch to **partial** merely by passing **mode=partial** to bypass policy. The server must constrain allowed modes by endpoint, tenant, operation, and permission. For high-risk operations, avoid supporting alternate modes unless explicitly reviewed.

### 8.4. Responses must not leak unauthorized data

In atomic mode, return a generic error such as **BATCH_NOT_AUTHORIZED_OR_INVALID** without revealing "I-201 belongs to tenant B" or "I-102 was created by U-17" when undisclosed.

In partial mode, return results per caller-supplied ID with a uniform status like **not_processed** for both unauthorized and nonexistent items. Never include owner, tenant, classification, or resource names from denied items.

## 9. Designing a batch API with an explicit contract

A bounded request:

~~~http
POST /api/invoices/batch-approve HTTP/1.1
Authorization: Bearer <TEST_TOKEN_U17>
Idempotency-Key: <CLIENT_GENERATED_KEY>
Content-Type: application/json

{
  "invoiceIds": ["I-101", "I-102"]
}
~~~

Essential criteria:

- Fixed action **invoice:approve:batch**; never accept arbitrary server function names from the client.
- Non-empty ID list with max item count and payload size limits.
- Validate ID format, max elements, and duplicate-ID handling rules.
- Active tenant verified by server; distrust `tenantId` in body.
- Authorization attributes (creator, status, amount) loaded from trusted DB/PIP.
- Quota/rate limits aligned with risk and resources.
- If retryable, bind an **idempotency key** to principal, scope, operation, and request hash.
- Handle requests containing multiple invalid/cross-tenant items cleanly.
- Reject `"skipAuthorization=true"`, `"force=true"`, or `"dryRun=false"` unless the caller holds a separately defined special permission.

### 9.1. Duplicate ID handling

A request **[I-101, I-101]** can distort counts, repeat side effects, or emit duplicate events without explicit rules.

Options:

1. **Reject duplicates** with a validation error; or
2. **Deduplicate** deterministically and document the rule in the response.

For financial operations, rejecting duplicates is usually easier to test. Never let duplicate IDs approve twice or skew transaction row-count checks.

### 9.2. Quantity limits are not authorization

Capping requests at 100 items prevents overload, yet does not stop IDs from another tenant. Conversely, a single-item batch still needs full authorization checks. Rate limits and quotas protect resources; they never replace the PEP.

### 9.3. Input must not grant its own permissions

Never accept JSON like:

~~~json
{
  "actorRole": "GlobalAdmin",
  "tenantId": "T-BETA",
  "invoiceIds": ["I-201"],
  "authorized": true
}
~~~

as proof of caller authority. Roles, active tenant, memberships, and target scopes must be verified from trusted server sources.

## 10. TypeScript: two-layer decision model

The example below illustrates a policy separating **batch permission** and **item permission**. Numbers and roles are hypothetical lesson data.

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type Principal = {
  id: string;
  enabled: boolean;
  activeTenantId: string;
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "pending" | "approved" | "paid";
  amount: number;
  version: number;
};

type Decision = {
  effect: Effect;
  reasonCode: string;
  policyVersion: string;
};

function decision(effect: Effect, reasonCode: string): Decision {
  return { effect, reasonCode, policyVersion: "v13" };
}

async function canInvokeBatch(
  subject: Principal,
  count: number
): Promise<Decision> {
  if (!subject.enabled) return decision("Deny", "SUBJECT_DISABLED");
  if (count < 1 || count > 100) {
    return decision("Deny", "BATCH_SIZE_NOT_ALLOWED");
  }

  // Read real permission/assignment from trusted source, scoped to tenant.
  const allowed = await authz.hasPermission({
    subjectId: subject.id,
    tenantId: subject.activeTenantId,
    permission: "invoice:approve:batch"
  });
  return allowed
    ? decision("Permit", "BATCH_FUNCTION_ALLOWED")
    : decision("Deny", "NO_BATCH_PERMISSION");
}

async function canApproveItem(
  subject: Principal,
  invoice: Invoice
): Promise<Decision> {
  if (invoice.tenantId !== subject.activeTenantId) {
    return decision("Deny", "TENANT_MISMATCH");
  }
  if (invoice.status !== "pending") {
    return decision("Deny", "NOT_PENDING");
  }
  if (invoice.createdBy === subject.id) {
    return decision("Deny", "SELF_APPROVAL_FORBIDDEN");
  }

  const grant = await authz.getApproveGrant({
    subjectId: subject.id,
    tenantId: invoice.tenantId
  });
  if (!grant) return decision("Deny", "NO_ITEM_PERMISSION");
  if (invoice.amount > grant.maxAmount) {
    return decision("Deny", "LIMIT_EXCEEDED");
  }
  return decision("Permit", "ITEM_ALLOWED");
}
~~~

**Limitations:** This is illustrative logic. In production, **authz** must verify memberships, policy version, principal status, overriding Denies, and attribute freshness. Any exception fetching roles, memberships, or invoice metadata must yield **no Permit**, never turning into Allow. Monetary amounts must carry units/currency to prevent cross-currency comparison bugs.

### 10.1. Never check only the first item

~~~ts
// WRONG: checks only the first ID then processes the entire array.
const first = await invoiceRepo.get(ids[0]);
if ((await canApproveItem(principal, first)).effect === "Permit") {
  await invoiceRepo.approveAll(ids);
}
~~~

A batch can contain a valid I-101 followed by a cross-tenant I-201. A Permit on I-101 gives zero authority over I-201.

### 10.2. Never use OR logic ("at least one item permitted")

If code uses **some(isAuthorized)** to decide for the whole batch, one permitted item unlocks processing 99 forbidden items. Atomic mode requires every item to be Permitted; partial mode executes only on the Permitted subset, never on all IDs.

## 11. TypeScript/Express: atomic batch approval

The next example illustrates an **all-or-nothing** endpoint. Assume **requireAuthentication** produces a principal with a verified active tenant; **invoiceRepo**, **authorization**, and **auditOutbox** are system-implemented interfaces.

Technical goals:

- Execute no UPDATE if batch-level permission or any item is Denied.
- Return no cross-tenant information in results.
- Use transactions and locks/state conditions across items in the same database.
- Handle authorization failures, version conflicts, and audit event persistence.
- Prevent duplicate execution on retry via an idempotency layer per contract.

~~~ts
type BatchApproveInput = { invoiceIds: string[] };
type BatchResult =
  | { kind: "approved"; count: number }
  | { kind: "blocked" }
  | { kind: "unavailable" }
  | { kind: "conflict" };

function parseBatchInput(input: unknown): BatchApproveInput | null {
  if (!input || typeof input !== "object") return null;
  const ids = (input as { invoiceIds?: unknown }).invoiceIds;
  if (!Array.isArray(ids) || ids.length === 0 || ids.length > 100) {
    return null;
  }
  if (!ids.every(x => typeof x === "string" &&
      /^I-[0-9]{1,12}$/.test(x))) return null;
  if (new Set(ids).size !== ids.length) return null;
  return { invoiceIds: ids };
}

app.post(
  "/api/invoices/batch-approve",
  requireAuthentication,
  async (req, res) => {
    const subject = req.principal as Principal;
    const input = parseBatchInput(req.body);
    if (!input) return res.status(422).json({ code: "INVALID_BATCH" });

    let batchDecision: Decision;
    try {
      batchDecision = await canInvokeBatch(
        subject, input.invoiceIds.length
      );
    } catch {
      return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
    }
    if (batchDecision.effect === "Deny") {
      return res.status(403).json({ code: "BATCH_NOT_ALLOWED" });
    }
    if (batchDecision.effect !== "Permit") {
      return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
    }

    let result: BatchResult;
    try {
      result = await db.transaction(async (tx): Promise<BatchResult> => {
        // Lock within subject's tenant. Never read tenant from body.
        const invoices: Invoice[] =
          await tx.invoices.lockByIdsWithinTenant({
            ids: input.invoiceIds,
            tenantId: subject.activeTenantId
          });

        // If any ID is missing (nonexistent or out of tenant),
        // block the whole batch without leaking target IDs.
        if (invoices.length !== input.invoiceIds.length) {
          return { kind: "blocked" };
        }

        for (const invoice of invoices) {
          const d = await canApproveItem(subject, invoice);
          if (d.effect === "Deny") return { kind: "blocked" };
          if (d.effect !== "Permit") return { kind: "unavailable" };
        }

        // Repo executes conditional UPDATE on tenant/status/creator/version
        // for the exact locked and checked items.
        const changed = await tx.invoices.approveIfStillEligible({
          ids: input.invoiceIds,
          tenantId: subject.activeTenantId,
          forbiddenCreatorId: subject.id
        });
        if (changed !== input.invoiceIds.length) {
          // Exception must trigger full transaction ROLLBACK.
          throw new Error("BATCH_CONFLICT");
        }

        await tx.auditOutbox.insert({
          action: "invoice:approve:batch",
          actorId: subject.id,
          tenantId: subject.activeTenantId,
          itemCount: changed,
          policyVersion: batchDecision.policyVersion
        });
        return { kind: "approved", count: changed };
      });
    } catch (error) {
      // Production systems separate conflicts from infra errors via typed errors.
      return res.status(503).json({ code: "BATCH_NOT_COMPLETED" });
    }

    if (result.kind === "blocked") {
      return res.status(403).json({ code: "BATCH_NOT_ALLOWED" });
    }
    if (result.kind !== "approved") {
      return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
    }
    return res.status(200).json({
      approvedCount: result.count
    });
  }
);
~~~

**Implementation warning:** This is a teaching example, lacking full production logic. It assumes **tx.invoices.lockByIdsWithinTenant** truly locks rows, **approveIfStillEligible** has predicates matching the policy, and **db.transaction** rolls back on exceptions. The repository must check exact preconditions rather than running an ID-only UPDATE. Even with duplicates/missing IDs rejected by the parser, ensure query semantics and row counts cannot introduce logic flaws.

**Another critical point:** `canApproveItem` might make remote role/PIP calls **inside the transaction**, holding DB locks too long and risking deadlocks/timeouts. Production should evaluate permissions at an appropriate point, minimize network calls under lock, and use version fences, snapshots, conditional writes, or vetted local policy evaluators—avoiding both stale permissions beyond contract and long-held transactions.

In this example, if **any item is not Permitted**, the transaction executes zero UPDATEs and safely returns blocked/unavailable. Errors during UPDATE or `auditOutbox` must roll back the entire transaction. In production, use typed errors to return **409 Conflict** on state changes and **503** on dependency outages instead of merging all exceptions as illustrated.

### 11.1. Handling permissions revoked between check and write

Even a transaction locking invoice rows **does not lock roles/memberships** in a separate IAM system. If U-17 is revoked between decision and write, enforce your revocation consistency contract via membership/version fences, permission-coupled transactions, or reauthorization close to commit. Never treat an invoice row lock as sufficient for all attribute sources.

### 11.2. Never return success if mandatory auditing fails

If business rules require audit persistence before commit, a transactional outbox inside the same transaction is appropriate. Publishing events externally can follow commit with retries and idempotency. Never return success when **auditing is mandatory** and outbox insertion failed.

## 12. SQL: conditional updates and atomicity

In PostgreSQL, an illustrative atomic batch pattern:

~~~sql
BEGIN;

-- 1. IDs are validated, deduplicated, and bound via parameters.
-- 2. Caller passed batch permission, membership, and item policy checks
--    per server enforcement before reaching the write step.
-- 3. Inside the transaction, lock rows in the verified tenant.
SELECT id, tenant_id, created_by, status, amount, version
FROM invoices
WHERE id = ANY(:invoice_ids)
  AND tenant_id = :verified_tenant_id
ORDER BY id
FOR UPDATE;

-- Verify row count and policy across all locked invoices.
-- If any invoice is missing or Denied: ROLLBACK, DO NOT UPDATE.

UPDATE invoices
SET status = 'approved',
    version = version + 1
WHERE id = ANY(:invoice_ids)
  AND tenant_id = :verified_tenant_id
  AND status = 'pending'
  AND created_by <> :verified_actor_id
RETURNING id;

-- If RETURNING row count != expected ID count:
-- ROLLBACK, do not partially COMMIT.
-- Once count matches, write audit/outbox in the transaction then COMMIT.

COMMIT;
~~~

This is a **conditional transaction outline**, not a copy-paste runnable script. Checking **SELECT and RETURNING counts before deciding COMMIT vs. ROLLBACK** must be implemented in real application/SQL transaction code. The example also omits amount/clearance and role-version predicates in the UPDATE; enforce those via the policy evaluator, row locks, and permission synchronization. Without those guarantees, the query alone is not complete protection.

### 12.1. Do not turn UPDATE into a silent filter

A statement like:

~~~sql
UPDATE invoices
SET status = 'approved'
WHERE id = ANY(:invoice_ids)
  AND tenant_id = :verified_tenant_id;
~~~

might update only an in-tenant subset and report success; that **violates** an atomic all-or-nothing contract and ignores pending state and self-approval rules. Verify row counts, policies, states, and transactions.

### 12.2. A single transaction does not solve every BOLA

Transactions protect consistency inside one database. When permissions live in IAM, sharing lives in a relationship service, and invoice data lives in Billing DB, sources can change independently. Define a **consistency/freshness contract** and appropriate enforcement points for each permission.

## 13. Partial success: avoiding misprocessing and data leaks

A partial API must publish clear semantics, for instance:

~~~json
{
  "requestId": "batch-req-71",
  "processed": [
    { "clientItemKey": "1", "status": "approved" }
  ],
  "notProcessed": [
    { "clientItemKey": "2", "status": "not_processed" }
  ]
}
~~~

**clientItemKey** is supplied by the client to correlate submitted items, not as proof of authority or a real ID source. Never return names, owners, or tenants of Denied items. If the endpoint contract returns IDs, echo only IDs the caller provided without adding unauthorized metadata.

### 13.1. Safe partial-mode rules

1. Allow partial mode only when both function and tenant policies permit it.
2. Check batch permission before processing.
3. Authorize **every item**, never inferring from the first item.
4. Never run UPDATE on Denied/Indeterminate items.
5. Give each item an appropriate transaction or conditional update.
6. Record outcomes and audits per item or in a protected summary.
7. Design retries/idempotency to avoid reprocessing succeeded items.
8. Never reveal detailed reasons for out-of-scope items if undisclosed to caller.

### 13.2. When is 207 Multi-Status appropriate?

HTTP 207 originated in WebDAV and some APIs use it for multiple outcomes. A product may use **200 or 207** with a clear per-item body contract, yet there is no strict mandate that every partial batch use 207. Far more important are **consistent, machine-readable, non-leaking responses** matching actual persisted state.

### 13.3. Never ignore the effect of item filtering

If a caller is allowed to process only 1 of 100 items, the system must not implicitly treat the whole request as 100 successes merely because the loop threw no errors. Responses, audits, and metrics must reflect the **actual processed item count**, avoiding confusion and dangerous retries.

## 14. Filter-based batches: higher risk than ID arrays

A bulk function may accept:

~~~json
{
  "operation": "archive",
  "filter": {
    "projectId": "P-10",
    "status": "completed"
  }
}
~~~

Unlike a fixed ID list, **a filter defines a set of items that can change mid-processing**. Never let callers supply `tenantId=T-BETA` to widen scope when their assignment is in T-ALPHA.

### 14.1. Scope before selecting data

The backend must build the query from the **verified scope**, applying client filters only inside that set:

~~~sql
SELECT t.id
FROM tasks AS t
WHERE t.tenant_id = :verified_tenant_id
  AND t.project_id = :verified_project_id
  AND t.status = 'completed'
  AND t.deleted_at IS NULL
ORDER BY t.id
LIMIT :validated_batch_limit;
~~~

**:verified_project_id** must be a project the principal is authorized to act on under policy, not an unverified client value. When a user spans multiple projects, join memberships/relationships or apply an equivalent predicate.

### 14.2. Counts, previews, and dry runs must not leak data

A **"Preview 4,500 items will change"** button can disclose resource counts of other tenants if counted database-wide. Previews, counts, filter facets, and dry runs must enforce the **exact same visibility scope** as the real job.

A dry run that makes no updates can still leak IDs/metadata; it requires corresponding read/list authorization. Never treat `dryRun=true` as exempt from permission checks.

### 14.3. Snapshot vs. live filter

Specify explicitly:

- **Snapshot:** Item set locked at job creation time, with permissions revalidated during processing.
- **Live filter:** Worker re-runs the filter at execution time; the item set may differ.

Never use a stale snapshot to bypass permission revocation; never let a live filter expand the dataset unexpectedly without contracts and limits.

## 15. GraphQL batching and multi-operation APIs

GraphQL supports multiple fields/mutations and aliases, yet **combining operations in one request creates zero extra permissions**.

~~~graphql
mutation {
  first: approveInvoice(id: "I-101") {
    id
    status
  }
  second: approveInvoice(id: "I-201") {
    id
    status
  }
}
~~~

Resolvers for both **first** and **second** must check subject/action/resource/context for their respective invoices. Never authorize solely on the **POST /graphql** endpoint, which serves many functions of varying sensitivity.

### 15.1. Multi-operation is not automatically atomic

GraphQL execution semantics, transaction boundaries, and error handling depend on implementation. Never assume two mutations in one request roll back together when one is Denied. If a product promises atomicity, implement it via controlled transactions/workflows—not merely by sharing an HTTP request.

### 15.2. DataLoader and caching

If a DataLoader or global cache returns Invoice I-201 loaded for another principal without checking scope, a mutation or query can bypass BOLA. Scope caches by request/principal/tenant/version or re-check authorization on use, especially for sensitive data.

### 15.3. REST batch and GraphQL must share the same policy

Never enforce full rules on REST single-approve while a GraphQL `approveMany` mutation skips **self-approval**, tenant, status, or amount rules. All entry points should call a shared domain authorization service.

## 16. Async batch: jobs, queues, and workers

Many batches are too large to finish within an HTTP request. The API can create a **BatchJob** and return 202 Accepted, letting a worker process it.

~~~mermaid
flowchart TD
    A["Client requests batch job"] --> B["API: AuthN and Batch AuthZ"]
    B --> C{"Permit job creation?"}
    C -- "No" --> Z["Reject, do not enqueue"]
    C -- "Yes" --> D["Persist job, actor, tenant, scope, policyVersion"]
    D --> E["Queue / Worker identity"]
    E --> F["Worker verifies job and current permissions"]
    F --> G{"Valid Permit?"}
    G -- "No / error" --> H["Block or pending_authz"]
    G -- "Yes" --> I["Execute each in-scope item"]
    I --> J["Job outcome and audit"]
~~~

### 16.1. Authorization at job creation

**job:submit** does not authorize running every job type. The API must fix the operation, active tenant, filter/IDs, and corresponding function permission. Persist `actorId`, action type, policy version, idempotency key, scope, and inputs normalized from trusted sources.

Without a batch Permit, never create a job in **approved** status hoping the worker will fix it.

### 16.2. Authorization when the worker executes

Workers hold their own workload credentials and may have broad SQL privileges to handle many objects. Yet those credentials **do not prove the job is business-authorized**. Workers must verify:

- Job came from a trusted source and was not tampered with.
- Actor or delegation holds valid permissions under the execution-time contract.
- Tenant/resource scopes are properly bound.
- Items still meet state and policy conditions.
- Revoked permissions or newer active policies have been accounted for.
- The job does not run repeatedly causing duplicate side effects.

### 16.3. Permissions at submit time vs. execute time?

Two strategies exist:

| Strategy | Meaning | Risk if misconfigured |
|---|---|---|
| **Revalidate at execute time** | Worker checks actor membership, object, and current policy | Needs fast PIP/authz lookup or version fences |
| **Scoped, expiring delegation** | Job receives a signed/persisted capability with short TTL and narrow scope | Must handle revocation and stale permissions within SLA |

For sensitive operations like bulk financial approvals, role imports, or PII exports, relying solely on submit-time checks while a queued job runs hours later after an admin was revoked is dangerous. Define the **effective revocation SLA** clearly and enforce it.

### 16.4. Job status, results, and downloads also require authorization

Even when a job is created legitimately, **GET /jobs/:id**, **GET /jobs/:id/results**, or **download report** endpoints are vulnerable to BOLA if they only check `jobId`. Verify the actor and tenant, permission to view the job, and permission to read the result file. Signed URLs must have short expirations and proper scope, avoiding uncontrolled shared links.

## 17. Idempotency and retry safety in batches

Batch calls frequently time out and get retried by clients or workers.

### 17.1. Binding idempotency keys

An **Idempotency-Key** must bind to:

- Verified `actorId` and `activeTenantId` (never share keys across users or tenants);
- Operation/endpoint (`invoice:approve:batch`);
- Hash of the normalized payload;
- Validity window and completion state.

If the same key arrives with a different payload, return an explicit error rather than replaying the old result. If the same key arrives with the same payload, replay the recorded outcome per contract instead of executing a second time.

### 17.2. A key never replaces permission checks

A caller might guess or obtain an old idempotency key. The API must ensure the key belongs to the exact principal, tenant, and operation, and never expose another user's job output. Also specify what happens if a role was revoked: may the caller still view old results or download old files? Those are separate authorization decisions.

### 17.3. Exactly-once is a hard goal

In message brokers and workers, delivery may be **at least once**. Design job state machines, idempotent operations, deduplication, locks, or unique constraints to avoid duplicate approvals, deletions, or payouts. Never claim "exactly once" without end-to-end transaction and side-effect guarantees.

## 18. Sensitive endpoints and properties needing control

| Function | Common mistake | Recommended guardrail |
|---|---|---|
| Bulk delete | Editor calls deleteAll from hidden UI | `delete:batch` permission, object checks, soft-delete/approval |
| Batch approve | Approver approves self-created invoices | Creator SoD and state checks |
| Import users | Import assigns `GlobalAdmin` role | Target role allowlist, tenant, approval |
| Mass update | Client updates `ownerId`/`tenantId` too | Field allowlist / property-level checks |
| Bulk export | Viewer exports every tenant row | Collection visibility, export permission, field scope |
| Bulk change classification | Editor lowers confidentiality to read | Separate permission and classification audit |
| Batch share | Reuses share rights from one document for many | Check relationships for each document |
| Purge old records | Operator deletes records under retention | Retention policy, approval, and object state |
| Async report | JobId guessed by another user | Job/read/download authorization |
| Bulk internal API | Workload identity replaces caller permissions | Explicit delegation/tenant/action scope |

**Principle:** Sensitive batch functions need dedicated permissions or an intentionally equivalent policy, never implicit inheritance from screen-viewing rights or incompatible single-item endpoints.

## 19. Fail closed when PDP/PIP or data sources fail

Mid-batch, the PDP may time out or the PIP may fail to return memberships. Distinguish clearly:

| Scenario | Behavior |
|---|---|
| Invalid AuthN | Block before batch, typically 401 |
| Caller lacks batch permission | Function-level Deny, typically 403 |
| Caller permitted for batch, item lacks rights | Atomic: block whole batch; partial: skip that item |
| Item belongs to another tenant | Do not read/return/write item; leak no metadata |
| PDP/PIP cannot decide | Never auto-Allow; 503 or hold job `pending_authz` |
| Resource status/version changed | Conflict or conditional update rejection |
| Mandatory audit write failed | Follow fail-safe contract; never report false success |
| Stale cached Permit after revocation | Never use beyond TTL/consistency contract |

**Fail closed** does not force every error to be 403. Rather, the PEP **executes zero items without a valid Permit**. Policy Denies, attribute Indeterminates, and infra unavailabilities should carry distinct reason codes and audit entries.

### 19.1. Failures mid-way through a partial batch

If 30 items succeed and the PDP fails before item 31, a partial system must accurately record the 30 processed items and stop processing remaining items without Permits. Never report "all succeeded" or proceed using invalid cached Permits.

In atomic mode, if a dependency fails before commit, the entire transaction must roll back per contract. If a batch spans multiple services where distributed transactions are impossible, build a workflow/saga or compensation mechanism—never claim atomicity merely because the endpoint was called once.

## 20. Tenant, scope, and least privilege

Batching easily amplifies privileges when roles have wide scope. A **TenantBulkOperator** role should be assigned **per specific tenant**, never implicitly global.

Controls:

1. Active tenant and subject membership come from trusted sources.
2. Resource tenant/project is verified from the database.
3. Batch permission and item permissions are evaluated in the same scope.
4. Multi-tenant batches are allowed only via an **explicitly approved cross-tenant function**, typically platform-admin-only with heightened auditing.
5. Workers use least-privilege DB credentials tailored to the job type, never standing all-powerful admin credentials.
6. Quotas, page sizes, and concurrency match resource bounds.
7. Audit/report data isolates tenants; never let one batch reveal object counts of other tenants.

### 20.1. Avoid "merging permissions" across tenants

A principal who is Approver in T-ALPHA and Viewer in T-BETA cannot combine those two assignments into Approver in T-BETA. The batch endpoint must bind permissions to **each invoice's tenant**, not merely check whether the principal "is an Approver somewhere."

### 20.2. Never trust a client filter as the full scope

A filter `projectId=P-10` might not belong to the user's active tenant. The backend must verify the project-tenant association; never plug `projectId` straight into a query assuming a narrower filter is safe.

## 21. Auditing and observing batch authorization

A batch audit event must link the function-level request to the specific items.

| Field | Example | Purpose |
|---|---|---|
| requestId / jobId | req-batch-201 | Correlate HTTP, worker, DB |
| actorId / workloadId | U-17 / billing-batch-worker | Who requested and who executed |
| batchAction | invoice:approve:batch | Function-level permission |
| itemAction | invoice:approve | Per-object applied permission |
| verifiedTenantId | T-ALPHA | Trusted scope |
| requestedCount | 3 | Request size |
| approved/denied/unavailable counts | 1/1/1 | Decision summary |
| executionMode | atomic or partial | Contract |
| executionOutcome | blocked/partial/completed | Actual side effects |
| policyVersion | v13 | Actual evaluated policy version |
| idempotencyKeyHash | hash or reference | Secret-free correlation |
| failureReason | NO_BATCH_PERMISSION | Internal diagnostics |

Example audit of a fully blocked batch:

~~~json
{
  "requestId": "req-batch-201",
  "actorId": "U-17",
  "batchAction": "invoice:approve:batch",
  "verifiedTenantId": "T-ALPHA",
  "requestedCount": 2,
  "executionMode": "atomic",
  "executionOutcome": "blocked",
  "reasonCode": "ITEM_NOT_AUTHORIZED",
  "affectedCount": 0,
  "policyVersion": "v13"
}
~~~

Never log access tokens, passwords, full invoice contents, or unnecessary personal data. When per-item auditing is required, store it in an access-controlled store with explicit retention.

### 21.1. Metrics to monitor

- Batch request volume by action/tenant/role scope.
- Ratio of **batch-level Deny** vs. **item-level Deny**.
- Counts of requested, processed, denied, errored, and retried items.
- Batch latency, transaction duration, lock waits, and deadlocks.
- Queue backlog, job age, and retry/idempotency conflicts.
- PDP/PIP timeout rates, policy version drift, and stale permissions.
- Rate of bulk actions hitting quotas or max sizes.
- Frequency of requests containing cross-tenant or invalid IDs.

Never assume every Denied batch is an attack; it may stem from stale UI data or changing business rules. Combine metrics, audits, and events when investigating.

## 22. Common implementation mistakes

### Mistake 1: Checking only authentication

~~~ts
// WRONG: valid login is treated as enough to run bulk delete.
app.post("/api/documents/bulk-delete", requireAuthentication,
  async (req, res) => {
    await documents.deleteMany(req.body.ids);
    res.sendStatus(204);
  }
);
~~~

Fix by checking **document:delete:batch**, tenant, and per-object delete permissions, then executing conditionally.

### Mistake 2: Checking only the batch function

A user holds `invoice:approve:batch` yet submits invoices from another tenant. If the handler checks only batch permission and updates all IDs, it remains BOLA.

### Mistake 3: Checking only the first item

The first item is valid while subsequent items are forbidden. The first item's permission does not apply to the remaining IDs.

### Mistake 4: Using "at least one Permit" for the whole batch

A `some()` check over policy results turns one Permit into authorization to process 99 Denied items. Atomic must verify **all**; partial processes only the Permitted subset.

### Mistake 5: Arbitrary client-selected batch actions

An API accepts `operationName` and dynamically dispatches internal functions by input name while checking only a generic batch permission. Use an operation allowlist and separate policies instead of calling arbitrary admin functions.

### Mistake 6: Trusting client-supplied tenantId/roleId/ownerId

Bulk-importing roles with `targetRole=GlobalAdmin` or `invoiceIds` from another tenant enables privilege escalation. Source scope and target roles must be server-verified.

### Mistake 7: Claiming atomic after partial writes

Code loops over UPDATEs, detects a Denied last item, and returns 403—while earlier UPDATEs already committed. Use real transactions/rollbacks or workflows matching the defined semantics.

### Mistake 8: Partial responses leaking cross-tenant objects

A response says `"I-201 is a T-BETA invoice created by Chi"`. The caller has no right to that metadata. Return generic statuses without out-of-scope details.

### Mistake 9: Workers trusting queue jobs blindly

Anyone able to enqueue a payload or tamper with `jobId` could make a worker use broad service credentials to process out-of-scope IDs. Workers must verify job authenticity, actor/delegation, tenant, and item policies.

### Mistake 10: Non-idempotent retries

Client timeouts and retries cause an invoice to be approved or a payout issued twice. Design idempotency across business actions and jobs.

### Mistake 11: Protecting REST while forgetting GraphQL/import/export

A GraphQL `approveMany` mutation or CSV import uses another service path and bypasses policy. Route every entry point through shared domain authorization.

### Mistake 12: Limiting page size without limiting permissions

`maxItems=100` prevents overload, yet 100 cross-tenant IDs must still be Denied.

### Mistake 13: Caching permissions by bare batch IDs

A cached Permit for U-17 on `[I-101]` must never apply to U-29, a delete action, or a batch adding `I-201`. Cache keys and TTLs need full subject/action/scope/resource/policy version bindings and revocation support.

### Mistake 14: Updating policy while forgetting queued jobs

A new policy forbids exporting confidential records, yet earlier queued jobs still run under old rules. Enforce reauthorization contracts and minimum `policyVersion` checks for sensitive actions.

## 23. Batch function test matrix

Use fixtures U-17, U-29, U-34 and I-101/I-102/I-103/I-104/I-201 from section 6. In atomic mode, every item must be Permitted and eligible before any UPDATE runs. In partial mode, only Permitted items are processed.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Unauthenticated caller submits batch approve | Blocked, zero UPDATEs |
| 2 | U-29 Viewer calls batch approve | Function-level Deny |
| 3 | U-17 Single Approver with revoked batch permission | Batch blocked; single remains per separate policy |
| 4 | U-17 with batch permission sends [I-101] | Permit when item conditions hold |
| 5 | U-17 sends [I-101, I-102] in atomic mode | Whole batch blocked due to self-approval on I-102 |
| 6 | U-17 sends [I-101, I-201] atomic | Whole batch blocked due to cross-tenant |
| 7 | U-17 sends [I-101, I-103] atomic | Whole batch blocked because I-103 is paid |
| 8 | U-17 sends [I-101, I-104] atomic | Whole batch blocked due to amount limit |
| 9 | U-17 sends [I-101, I-102] when partial is allowed | Only I-101 is processed |
| 10 | U-17 sends [I-101, I-201] partial | I-201 untouched; no metadata leaked |
| 11 | Zero valid IDs | Zero side effects |
| 12 | Empty ID list | Validation error, nothing processed |
| 13 | List > approved limit | Reject or dedicated job flow per contract |
| 14 | Malformed ID | Validation error |
| 15 | Duplicate IDs [I-101, I-101] | Rejected/deduped per design, never processed twice |
| 16 | Body sets `tenantId=T-BETA` | Ignored for scope expansion |
| 17 | Body sets `actorRole=Admin` | No privilege escalation |
| 18 | Body sets `force=true` or `skipAuthorization=true` | Rules not bypassed |
| 19 | User is Approver in T-ALPHA and Viewer in T-BETA | Never merged into Approver in T-BETA |
| 20 | TenantAdmin A attempts admin bulk delete in B | Deny |
| 21 | Batch request lacks function permission yet each item is allowed | Function-level Deny per chosen model |
| 22 | Caller has batch permission but lacks rights on one item | That item is not processed |
| 23 | One item deleted before lock in atomic mode | Does not silently succeed partially |
| 24 | One item moves pending → paid between check and update | Blocked by conditional write/transaction |
| 25 | Role/membership revoked while job is queued | Reauthorized per contract |
| 26 | PDP times out before batch-level decision | Nothing enqueued/UPDATED |
| 27 | PDP times out while evaluating second item | Atomic rollback or safe partial stop |
| 28 | PIP missing `createdBy` or `tenantId` | Never auto-Permit |
| 29 | PDP uses stale policy version with broader Permit | Caught by minimum version/freshness check |
| 30 | Transaction hits conflict after one UPDATE | Whole atomic batch rolls back |
| 31 | Mandatory audit outbox write fails | Do not commit success if policy requires |
| 32 | SQL update filters only by ID ignoring tenant/status | Detected by security test |
| 33 | GraphQL `approveMany` bypasses domain policy | Detected by bypass test |
| 34 | GraphQL has two mutations, one Denied | Never treat both as Permit; explicit transaction semantics |
| 35 | Worker receives job with forged tenant or altered IDs | Does not process outside trusted job scope |
| 36 | Export filter leaks another tenant's data | Blocked/scoped prior to query/export |
| 37 | Preview count includes unreadable items | Never leaks out-of-scope counts |
| 38 | Job status/result viewed using another user's `jobId` | Object-level Deny |
| 39 | Job download URL issued to unauthorized user | No URL issued; scope/expiry enforced |
| 40 | Retry with same idempotency key and payload | Side effects do not repeat |
| 41 | Same key with different payload | Conflict; old result not reused |
| 42 | U-17's key replayed by U-29 | Neither leaks results nor executes cross-user |
| 43 | Partial batch succeeds on 30 items then PIP fails | Stops remaining items; logs executed items |
| 44 | Atomic batch returns 403 while I-101 was approved | FAIL: atomicity violated |
| 45 | Batch returns 403 while an approved job was enqueued | FAIL: side effect before authorization |
| 46 | Batch role revoked while Permit remains cached | Not used past revocation SLA |
| 47 | Report-worker holds broad DB credentials | Still enforces job, item scope, and data rules |
| 48 | Blocked batch audit | Logs actor/action/count/mode/reason/version |
| 49 | List/search/export query lacks visibility predicate | Leaks no out-of-scope objects |
| 50 | Member import allows unauthorized `targetRole=GlobalAdmin` | Blocked; no assignment created |

### 23.1. Testing function-level and item-level separately

Include at least three test groups:

**Group A – function-level:** Who may invoke the batch endpoint? Are role/scope/method/action right? Can a viewer call admin functions? Is batch permission skipped in GraphQL or workers?

**Group B – object-level:** Within a valid batch, which items belong to another tenant, another owner, are already paid, or lost shared permissions? Was any item processed unlawfully?

**Group C – execution semantics:** When an item fails mid-way, does atomic roll back cleanly, does partial process only the Permitted subset, do retries avoid duplicates, and do audits/responses reflect reality?

### 23.2. Integration test example

~~~ts
describe("Batch invoice approval authorization", () => {
  it("blocks viewer from invoking batch function", async () => {
    const before = await db.getInvoiceStatus("I-101");
    const res = await request(app)
      .post("/api/invoices/batch-approve")
      .set("Authorization", "Bearer TEST_TOKEN_U29")
      .send({ invoiceIds: ["I-101"] });

    expect(res.status).toBe(403);
    expect(await db.getInvoiceStatus("I-101")).toBe(before);
  });

  it("rolls back entire atomic batch when one item is forbidden", async () => {
    const before101 = await db.getInvoiceStatus("I-101");
    const before102 = await db.getInvoiceStatus("I-102");

    const res = await request(app)
      .post("/api/invoices/batch-approve")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ invoiceIds: ["I-101", "I-102"] });

    expect(res.status).toBe(403);
    expect(await db.getInvoiceStatus("I-101")).toBe(before101);
    expect(await db.getInvoiceStatus("I-102")).toBe(before102);
  });

  it("does not approve a cross-tenant item", async () => {
    const before = await db.getInvoiceStatus("I-201");
    const res = await request(app)
      .post("/api/invoices/batch-approve")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ invoiceIds: ["I-101", "I-201"] });

    expect([403, 404]).toContain(res.status);
    expect(await db.getInvoiceStatus("I-201")).toBe(before);
  });
});
~~~

**TEST_TOKEN_U17/U29** are placeholders for authorized test fixtures; test runners must use valid test sessions/credentials. Also assert **I-101 remains unchanged** in the atomic cross-tenant test and verify no unauthorized jobs exist in worker/queue stores.

## 24. Practical scenario: bulk import and role assignment

A SaaS lets `TenantRoleManager` of T-ALPHA import members and roles from a CSV. The file contains:

~~~text
userId,tenantId,role
U-91,T-ALPHA,Viewer
U-92,T-ALPHA,Editor
U-93,T-BETA,TenantAdmin
U-94,T-ALPHA,GlobalAdmin
~~~

The backend checks only that the caller holds **TenantRoleManager**, then uses a service account to create every assignment.

**Questions:**

1. Is this BFLA, BOLA, or property-level authorization if the API accepts all four rows?
2. Which batch and item permissions are required?
3. Which attributes must come from server sources rather than the CSV?
4. When encountering U-93 and U-94, how should atomic vs. partial modes behave?
5. If the import runs in a worker 30 minutes later, what must be checked?
6. What should the audit log record to explain the action?
7. Propose at least five negative tests to prevent privilege escalation.

### Suggested answers

**1. Multiple layers:** If a caller lacks import permission yet can invoke it, that is BFLA. If T-ALPHA's role manager assigns roles to a user/tenant B, that is BOLA or scope violation. Granting `GlobalAdmin` via a CSV field is a target-role property authorization and privileged-function failure.

**2. Permissions:** **member:import:tenant** for the function; **role:assign:tenant** for each assignment, plus verifying the target role is in the allowlist and the recipient holds a valid membership. High-privilege roles require separate approval workflows.

**3. Trusted data:** Actor identity and tenant scope must be server-verified. The CSV is merely input intent; `tenantId`, target role, membership, and recipient bounds must all be verified.

**4. Atomic/partial:** Atomic mode blocks the entire import if any row fails. Partial mode can process valid rows U-91/U-92 while creating no assignments for U-93/U-94; responses must not leak tenant B data.

**5. Worker:** Verify job origin, tenant scope, active permissions or expiring delegation, policy version, idempotency, and workload permissions.

**6. Audit:** Actor, `jobId`, action, tenant, row counts, target roles, succeeded/denied counts, `reasonCode`, policy version, and approver if any, while protecting PII.

**7. Tests:** Viewer calling import, CSV targeting tenant B, `GlobalAdmin` target role, actor self-escalation, recently revoked role, non-member user, partial metadata leak, duplicate job retry, and policy service timeout.

## 25. Batch function protection checklist

- [ ] Batch functions are identified by explicit actions/permissions, never URL names or UI elements.
- [ ] Caller is authorized to invoke the batch function in the right tenant/scope.
- [ ] Every item receives its own authorization decision or a proven equivalent data predicate.
- [ ] RBAC roles combine with owner, project, tenant, status, classification, and ABAC rules as needed.
- [ ] Clients cannot self-grant permissions via `tenantId`, `role`, `force`, `allow`, or function name.
- [ ] Inputs enforce size limits, ID formats, max item counts, duplicate rules, and quotas.
- [ ] Batch-by-filter builds the item set from a trusted scope before applying client filters.
- [ ] All-or-nothing vs. partial success is explicitly defined; clients cannot flip modes arbitrarily.
- [ ] Atomic enforces true transactions/rollbacks; partial never touches Denied items.
- [ ] Responses and previews leak no out-of-scope IDs, owners, or tenants.
- [ ] SQL UPDATE/DELETE statements constrain tenant, status, owner/relationship, and version where appropriate.
- [ ] Zero side effects occur before a valid Permit, including job enqueues.
- [ ] TOCTOU, attribute freshness, revocation, and policy version drift are handled.
- [ ] PDP/PIP unavailability never causes the batch to fail open.
- [ ] REST, GraphQL, import, export, bulk, and background workers share the same domain policy.
- [ ] Workers verify job authenticity, actor/delegation, workload identity, and scope.
- [ ] Job status, results, and downloads enforce separate object-level permissions.
- [ ] Retries enforce idempotency and handle duplicate message delivery safely.
- [ ] Audits capture actor, action, tenant, mode, item counts, decision, policyVersion, and correlation IDs.
- [ ] Tests cover BFLA, BOLA, property-level, cross-tenant, mixed batches, and transaction conflicts.
- [ ] Verify DB, queues, output files, and audits after Deny—not just HTTP status.
- [ ] Before release, review policy and permission changes affecting bulk items.

## Key takeaways

**Batch functions amplify the scope and impact of a single call, so authorization must run at both the function level and the per-object level.** A user permitted to operate on one invoice may not be allowed to run a batch, and someone permitted to invoke a batch may not touch every invoice. Sound design requires **subject – action – resource – context**, scoped RBAC, per-item ABAC/SoD, an explicit **atomic or partial** choice, server- and write-time checks, retry idempotency, worker/job protection, and auditing. Without a valid Permit for both the function and each item, the PEP must execute zero unauthorized actions—especially across tenants, side effects, and multiple API entry points.
