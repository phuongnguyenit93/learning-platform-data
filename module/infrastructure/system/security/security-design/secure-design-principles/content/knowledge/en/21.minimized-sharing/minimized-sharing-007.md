# Shared Mutable State and Its Risks

A SaaS system has two customers, tenant A and tenant B. The reporting service wants to reduce query count, so it places a `currentTenantId` variable at module scope, assigning it whenever a request begins:

```ts
// INTENTIONALLY UNSAFE.
let currentTenantId: string;

async function handleReport(req: Request) {
  currentTenantId = req.user.tenantId;
  const report = await loadReport(req.params.reportId);
  return renderReport(report, currentTenantId);
}
```

Tenant A's request starts, sets `currentTenantId = A`, and pauses at `await`. Meanwhile, tenant B's request sets `currentTenantId = B`. When request A resumes, it may use B as its tenant context. If that variable controls queries, caches, audits, or download link issuance, **tenant data can be mixed solely through how state is shared**.

An attacker does not need a private key, broken cryptography, or direct database access. Valid API calls alone can leak data when two tasks interleave. This is one reason **Minimized sharing** is essential in secure design.

The lesson **"Shared Mutable State and Its Risks"** explains how **shared state that can change** causes race conditions, identity confusion, data leaks, privilege escalation, broken invariants, and error propagation; it also presents methods to reduce shared state via **clear ownership, immutable data, scoped isolation, transactions, concurrency control, and least privilege**.

This content belongs to the *Secure Design Principles* module: applying **least privilege, secure defaults, defense in depth, fail-secure error handling**; identifying **trust boundaries**, reducing attack surface, and evaluating architectural decisions before deployment.

> **Central question:** If two requests, workers, tenants, or privilege levels can read and modify the same state, what prevents one party from altering **the data, permissions, or side effects** that the other relies on?

## 1. What Is Shared Mutable State?

**State** is information the system retains between computation or communication steps: in-memory variables, objects, caches, sessions, database records, status messages, runtime config, tokens, counters, or service data.

**Mutable** means the content or value of that state can be updated after creation.

**Shared** means multiple principals or execution flows can access the same state, directly or indirectly.

Examples of shared mutable state:

- Global variables `currentUser`, `currentTenant`, `lastAuthorizationResult`.
- Singleton services holding `currentAccountId` or `activeAccessToken`.
- A configuration object modified at runtime and used across all requests.
- A query result cache shared across multiple tenants and roles.
- Session stores or authentication contexts shared across the wrong scope.
- Balance, inventory, quota, or approval-status records.
- Queue/job states, retry counters, lock or lease states.
- Temp files with shared names, shared upload folders, or shared-permission object storage.
- IAM permissions, policies, feature flags, or credential mappings modifiable by other actors.
- Connection pools retaining uncleaned tenant/session context.

Not all shared data is dangerous. **Immutable configuration**, pure library code, and read-only schemas carry far less risk than an object holding tokens or permission decisions mutated by multiple callers.

### Three Conditions That Sharply Raise Risk

State warrants top priority review when all three apply simultaneously:

1. **Multiple parties access it:** different requests, tenants, workers, processes, or roles.
2. **One party can modify it:** directly, via an API, job, cache, or control plane.
3. **Another party trusts that value to decide actions:** who gets access, which state transitions, what data returns, or what command runs.

The wider the **trust/privilege gap** among parties sharing the state, the greater the risk.

## 2. Why Is This a Security Issue, Not Just Thread Safety?

Thread-safety bugs are often framed as wrong computation outputs. In multi-tenant systems, wrongly shared state can affect:

| Security property | Scenario |
| --- | --- |
| **Confidentiality** | Cache or tenant context gets overwritten so user A reads B's content |
| **Integrity** | Two requests overwrite approval, balance, ACL, or version |
| **Availability** | One tenant alters shared config or submits jobs exhausting resources |
| **Authorization** | `isAdmin` flags, roles, or policy decisions get stored/carried across requests |
| **Accountability** | Global `currentUser` changes mid-request and audit logs wrong actor |
| **Isolation** | Credentials/tokens or temp files get reused across tenants/environments |

Concurrency bugs and authorization bugs routinely **amplify each other**:

- Authorization may hold at check time yet fail at use time because state changed.
- A cache lacking tenant-scoped keys can serve another tenant's valid result.
- A high-privilege worker may trust a message or job state altered by a lower-privilege party.
- An export file created within the right scope has its output link updated to point to another file.

**Shared data does not only live in process memory.** Databases, Redis, queues, cloud IAM, and object storage are shared mutable state at distributed-system scale.

## 3. Distinguishing Minimized Sharing from Related Principles

| Principle | Core question | Role in multi-tenant examples |
| --- | --- | --- |
| **Minimized sharing** | Is there shared state or a shared resource that isn't genuinely needed? | Avoid global `currentTenantId`, avoid wrong-scoped caches |
| **Least common mechanism** | Does a shared mechanism couple trust/privilege levels that ought to be independent? | Do not let users and admin workers share broad state/credentials |
| **Least privilege** | Who may read/write which state, with which actions? | Workers modify only their own jobs; APIs lack IAM admin rights |
| **Compartmentalization** | Does compromising one zone spread to another? | Separate caches/secrets/data boundaries by tenant or privilege class |
| **Complete mediation** | Does every resource use verify appropriate permissions? | Never reuse cached `"ALLOW"` outcomes for other objects |
| **Encapsulation** | Who owns state changes and upholds invariants? | Only `reserveInventory` mutates inventory per contract |
| **Fail securely** | When state is invalid or unclear, what does the system do? | Never infer `isAuthorized=true` or payment success |
| **Defense in depth** | What independent layers stop damage if the app fails? | DB constraints, IAM, tenant scoping, storage policies |

Minimized sharing **does not demand banning all shared resources**. Many systems share databases, brokers, or caches for scale and cost. Good design **eliminates unneeded sharing points and guards those that must remain shared**.

## 4. Four Scopes of Sharing to Analyze Separately

### 4.1. Sharing Within a Single Request

Functions inside one request pass the same `context` object. If one function mutates `context.isAdmin` or `context.tenantId`, downstream functions are affected.

**Risk reduction:** immutable contexts or read-only objects with clear verified provenance; separate mutable inputs from identity/authority info.

### 4.2. Sharing Across Requests

Globals, singletons, pools, or caches reused across multiple requests. One request can affect another.

**Risk reduction:** request-scoped contexts, properly scoped cache keys, never storing principals/tokens in singleton state, concurrency testing.

### 4.3. Sharing Across Workers / Processes / Services

Instances connect to the same database, Redis, queue, object storage, coordinator, or external provider. An in-memory mutex in one process **does not synchronize other processes**.

**Risk reduction:** transactions, atomic compare-and-set, unique constraints, idempotency, leases/fencing where needed, authoritative sources of truth.

### 4.4. Sharing Across Privilege Levels or Tenants

State readable/writable by both normal users and admins, or tenants A and B. This is typically higher risk because bugs become **privilege-boundary crossings**.

**Risk reduction:** separate roles/namespaces/identities, store or data partitioning, per-operation scope checks, restricting who modifies policies and shared resources.

## 5. Race Conditions: Outcomes Depend on Interleaving Order

A **race condition** occurs when an outcome depends on the relative order or timing of operations that can interleave, and those interleavings are not properly controlled.

Inventory counter example:

```text
Initial stock: 1 item

Request A reads stock = 1
Request B reads stock = 1
Request A determines "in stock"
Request B determines "in stock"
Request A writes stock = 0
Request B writes stock = 0
Both A and B confirm an order

Outcome: two orders accepted for only one item.
```

Each request individually passes `stock > 0`. The flaw is a **non-atomic read–check–write**.

### Race Conditions Can Be Privilege Escalation Vulnerabilities

An endpoint checks `canApprove(invoiceId)` and then updates `status=APPROVED`. Between those two steps, the amount or payee changes. The final record may be approved in a state where the original authorization decision no longer holds.

Another example: a user's permission is revoked in request A, while request B uses a previously cached role to export data. This is a **freshness and consistency flaw in authorization decisions**.

### Things Never to Assume

- Running JavaScript on a single event loop **does not serialize all requests**. `await` points interleave multiple tasks.
- An application-level mutex **does not synchronize other instances**.
- Having a transaction **does not automatically fix** every race; isolation levels, constraints, and operation ordering matter.
- A single-threaded test passing **does not prove** code is safe under concurrent execution.

## 6. Real-World Example: Request Context Bleed Across Tenants

A frequent mistake:

```ts
// INTENTIONALLY WRONG: global state used across all requests.
let activeTenant: string | null = null;
let activeUserId: string | null = null;

export async function middleware(req, next) {
  activeTenant = req.verifiedUser.tenantId;
  activeUserId = req.verifiedUser.id;
  return next();
}

export async function getInvoice(invoiceId: string) {
  const invoice = await db.invoice.findById(invoiceId);
  await audit.record({ invoiceId, actor: activeUserId });
  return filterInvoiceByTenant(invoice, activeTenant);
}
```

When requests A and B interleave, data or audit entries can attach to the wrong tenant. Even though `verifiedUser` was authenticated, **authentication cannot rescue code that stores the result in shared mutable state**.

### Dangerous Execution Order

```mermaid
sequenceDiagram
    participant A as Tenant A request
    participant G as Global mutable context
    participant B as Tenant B request
    participant D as Database
    A->>G: activeTenant = A
    A->>D: await load invoice A1
    B->>G: activeTenant = B
    B->>D: await load invoice B1
    D-->>A: invoice A1
    A->>G: read activeTenant
    G-->>A: B
    Note over A: A proceeds with tenant B (wrong)
```

Depending on where it is used, consequences include **data leakage**, **erroneous denials**, **wrong-actor audits**, **cache poisoning**, or **wrong authorization**.

### Better Design: Explicitly Passed Context

```ts
type VerifiedActor = Readonly<{
  id: string;
  tenantId: string;
  roles: ReadonlyArray<string>;
}>;

type RequestContext = Readonly<{
  actor: VerifiedActor;
  requestId: string;
}>;

async function getInvoice(
  context: RequestContext,
  invoiceId: string
) {
  const invoice = await invoiceRepository.findWithinTenant({
    invoiceId,
    tenantId: context.actor.tenantId
  });
  if (!invoice) throw new ResourceUnavailable();

  const decision = await policy.evaluate({
    principal: context.actor,
    action: "invoice.read",
    resource: invoice
  });
  if (decision !== "ALLOW") throw new AccessDenied();

  await audit.record({
    actorId: context.actor.id,
    tenantId: context.actor.tenantId,
    invoiceId
  });
  return selectAllowedFields(invoice, context.actor);
}
```

**Crucial requirement:** `RequestContext` must be built from server-verified authentication/tenant membership. Never accept client-submitted JSON and treat it as `VerifiedActor`. TypeScript's `Readonly` helps prevent accidental mutation at compile time yet **does not freeze objects at runtime** and is not a security boundary against malicious code.

### Can Request-Local Storage Be Used?

Some runtimes offer mechanisms to store context per async call chain, such as Node.js `AsyncLocalStorage`. They avoid passing `context` through every function, provided:

- Scope is initialized properly per request/job.
- The same mutable context object is never reused across requests.
- Propagation is tested across callbacks, workers, queues, and third-party libraries.
- Request-local storage is never treated as authentication or authorization proof.
- It is not relied upon across processes, message brokers, or services.

**Passing context explicitly** is usually easier to audit on security-critical paths. Request-local tools are code-organization aids, not trust boundaries.

## 7. Shared Mutable Cache: Data Leakage Even with Correct SQL

Suppose a backend fetches a report per user and caches the result:

```ts
// WRONG: key omits tenant and field visibility.
const key = "report:" + reportId;

async function getReport(actor, reportId) {
  const cached = await cache.get(key);
  if (cached) return cached;

  const result = await reporting.readForActor(actor, reportId);
  await cache.set(key, result, { ttlSeconds: 600 });
  return result;
}
```

Reports with the same ID can hold **different contents by tenant, role, field visibility, or grant timing**. Cache can return sensitive fields populated when an admin accessed it earlier.

### Why Is This Shared Mutable State?

- Multiple principals read/write the same key.
- The value depends on the caller and policy.
- One principal's write determines what another reads.
- TTL keeps the bug alive past the request that caused it.

### A Scoped Cache Design

```ts
async function getReport(actor, reportId) {
  const meta = await reports.loadMetadataScoped(reportId, actor);
  if (!meta) throw new ResourceUnavailable();

  const decision = await policy.evaluate({
    principal: actor,
    action: "report.read",
    resource: meta
  });
  if (decision !== "ALLOW") throw new AccessDenied();

  // Cache key must include attributes affecting returned data.
  const key = makeCacheKey({
    tenantId: meta.tenantId,
    reportId: meta.id,
    projection: decision.allowedProjection,
    dataVersion: meta.version,
    policyVersion: decision.policyVersion
  });

  const cached = await cache.get(key);
  if (cached) return validateCachedProjection(cached, decision);

  const result = await reports.readAllowedProjection(meta, decision);
  await cache.set(key, result, { ttlSeconds: 60 });
  return result;
}
```

**This is pseudocode.** Not every PDP returns `allowedProjection` or `policyVersion`. Real designs must decide whether to cache data and authorization together or separately, handle grant revocation consistency, verify content-affecting attributes, and tune TTLs.

### Three Cache Isolation Strategies

| Strategy | Strength | Risk to consider |
| --- | --- | --- |
| Cache per user/tenant/action | Reduces cross-principal mixing | Higher memory use; still needs invalidation on permission change |
| Cache scoped underlying data, check authz on every read | Decouples data from permission decisions | Must still guard output projections per role |
| Separate cache stores/namespaces per privilege class | Limits blast radius between users and admins | Ops overhead; wrong IAM/cache keys still allow bypasses |

**A cache hit is not `ALLOW`.** Readers must hold valid authorization per contract even when data sits ready in cache. For highly sensitive data, consider not caching per-user responses or caching only reduced-sensitivity data.

### Cache Poisoning and Negative Caching

An actor can cause **cache poisoning** if allowed to write under a key trusted by another actor—for example, a user job inserting admin results under `dashboard:global`.

Negative caching is also risky: caching `not found` for tenant A keyed only by resource ID blocks tenant B from reading a valid resource with a matching ID. Both **confidentiality and availability** can suffer.

## 8. Shared Configuration and Policy Flags

Another dangerous pattern is global configuration state mutable by requests or jobs:

```ts
// WRONG: one request can disable checks for other requests.
const securityConfig = { enforceTenantFilter: true };

async function exportReport(req) {
  if (req.body.debug === true) {
    securityConfig.enforceTenantFilter = false;
  }
  return queryReports(securityConfig);
}
```

If one caller toggles `enforceTenantFilter` in shared config, subsequent requests run without tenant scoping, even requests lacking the debug flag.

### Design Direction

- **Security defaults** change only through authorized administrative paths, never user payloads.
- Experimental flags or support operations are scoped per principal/tenant/action, never a global mutable bypass.
- Never include `skipAuthorization`, `ignoreTenant`, or `runAsAdmin` flags on ordinary APIs.
- Version policies and policy distribution when instances update asynchronously.
- Define behavior before instances receive new policies: never grant permissions via overly broad fallbacks.
- Audit all configuration changes affecting permissions.

When rolling out feature flags, control **who can edit**, **blast radius**, **expiry**, and **safe behavior if the flag service fails**. Not every feature flag is a security control, but any flag affecting policy must be treated as a privileged control surface.

## 9. Tokens, Secrets, and Credentials Must Not Be Shared Mutable State Across Tenants

An integration service handling multiple partner accounts might store the current token in a singleton variable:

```ts
// WRONG: later account's token overwrites earlier account's token.
let partnerToken: string;

async function callPartner(accountId, operation) {
  partnerToken = await credentials.getToken(accountId);
  const data = await prepareRequest(operation);
  return http.post("/partner", data, {
    Authorization: "Bearer " + partnerToken
  });
}
```

When two accounts interleave, account A's request can be sent with B's token—causing wrong-account access, wrong-tenant writes, or credential leaks.

### How to Design It

- Resolve credentials from a **trusted account/tenant → credential mapping** per operation.
- Keep tokens scoped within the function/request, avoiding a global `partnerToken` variable.
- If caching tokens, key caches by provider, account, audience, scope, environment, and lifecycle.
- Synchronize refreshes scoped per key, avoiding a global lock/token that couples unrelated accounts.
- Verify destination, audience, and account mapping on every outbound call; tie responses to requests.
- Never log tokens to logs, queues, or error reports.
- Use least-privilege credentials separating prod/staging and sensitive tasks.

**Properly keyed credential caches do not replace business authorization.** A service holding a valid partner token must still verify the caller is permitted to act on that object/tenant.

## 10. Shared Session and Authentication State

A session store becomes risky shared mutable state when multiple requests/devices/workers read and mutate sessions or authorization attributes concurrently.

Risks:

- Routine user sessions elevated without rotating or marking appropriate state.
- Global `currentUser` or `currentRoles` overwritten across requests.
- Session caches keeping revoked roles without proper TTL/invalidation.
- Two accounts sharing overly broad cookie scopes.
- One API mixing user and admin operations under ambiguous authn/authz state.
- Workers reusing a prior caller's session/token due to pooling or object reuse.

### Distinguishing Principal Identity from Policy Decisions

**Identity:** "this is `user_17` of tenant A, authenticated in session X."

**Authorization:** "at this time, `user_17` is allowed `invoice.approve` on invoice I under condition Y."

An authenticated session should not store **a global boolean `isAuthorized=true`** applying to all resources/actions. Permissions can differ per object and change during a session's lifetime.

### Consider Revocation Consistency

If admin privileges are revoked, which components still hold cached roles or unexpired tokens? There is no universal "instant revocation." Depending on sensitivity, use:

- Short token TTLs and narrow scopes.
- Session introspection or revocation lists.
- Policy versions/epochs.
- Rechecking privileged operations at execution time.
- Revoking capabilities or shortening signed URL lifetimes.
- Separating user and admin sessions when the threat model warrants it.

**Never promise instant revocation** while unrevoked bearer tokens or issued URLs remain valid.

## 11. Shared Mutable Databases: Lost Updates, Write Skew, and Invariants

Databases are shared state across many requests and services. Simply opening a transaction does not guarantee every invariant holds.

### 11.1. Lost Update

Two requests read the same version V, modify two different attributes, and write back the whole object. The second write overwrites the first change.

```text
Read invoice version=7, amount=100, description="A"

Request A edits description="B" from snapshot version=7
Request B edits amount=200 from snapshot version=7

A writes whole row: amount=100, description="B"
B writes whole row: amount=200, description="A"

Outcome: A's description change is lost.
```

Use **field-specific updates** or optimistic concurrency where suitable.

### 11.2. Check-Then-Act Race

Two requests both check `quotaRemaining > 0` and then insert new jobs. If checking and decrementing quota are not atomic, jobs can exceed limits.

### 11.3. Write Skew

Two transactions read a shared condition across multiple rows and then update **disjoint rows**, breaking a global invariant despite never writing the same row. For example, policy requires at least one active approver; two admins simultaneously deactivate each other after each observes "another approver is active."

Depending on isolation level, **single-row** optimistic versioning may not prevent write skew. Properly designed constraints, range/invariant locks, serializable transactions, or data-model adjustments may be needed.

### 11.4. Authorization Scope Can Change Mid-Transaction

A record transfers tenants, a grant is revoked, or an amount is edited post-approval. Using an old snapshot to authorize and then writing without checking version can violate policy.

**What must be protected is the invariant at commit/side-effect time**, not just when the handler begins.

## 12. Optimistic Concurrency via Versions and Conditional Writes

A common way to stop lost updates is verifying the current version inside an atomic update:

```sql
-- PostgreSQL illustration. Tenant value comes from trusted context.
UPDATE invoices
SET description = $4,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND version = $3
  AND status = 'DRAFT'
RETURNING id, tenant_id, version;
```

If zero rows update, handle as **conflict, not found, or unauthorized** per policy—never retry by dropping tenant/version/status predicates.

### Separating Authorization from Concurrency Checks

The SQL above does not verify the actor holds `invoice.edit_description`. The use case must:

1. Authenticate actor from a trusted source.
2. Load metadata, verify action/resource, and check policy.
3. Compute valid edits, allowing only editable fields.
4. Execute conditional update matching tenant/status/version.
5. If conditions no longer hold, never blindly reuse the stale snapshot's permission decision.

### When Does Optimistic Concurrency Fit?

- Contention on the same object is relatively rare.
- Callers can handle `409 Conflict` or rerun the entire use case per contract.
- Invariants can be expressed via versions/conditions.

For high-consequence or high-contention operations, stronger locking within transactions may be required. Retries must **re-evaluate permissions and state**, not merely replay raw writes.

## 13. Atomic Updates and Constraints for Finite Resources

Inventory example: decrement one unit when in stock.

```sql
UPDATE inventory
SET available = available - 1
WHERE sku = $1
  AND available >= 1
RETURNING sku, available;
```

In DBMSs supporting atomic row updates, this condition prevents two requests from decrementing below zero when implemented properly. However, if the system also creates orders, charges payments, and ships items across systems, add transactions/state/correlation to protect the **entire workflow**.

### Uniqueness Constraints Against Duplicates

```sql
CREATE TABLE payment_attempts (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  order_id uuid NOT NULL,
  operation_key text NOT NULL,
  request_fingerprint text NOT NULL,
  status text NOT NULL,
  UNIQUE (tenant_id, operation_key)
);
```

This constraint prevents **one key within one tenant** from creating multiple payment attempts. Still, bind the key to action/resource/payload so a second request reusing a key with a different payload cannot receive the wrong result.

### Why DB Constraints Matter

Applications run multiple replicas or crash. An in-memory `Set` or mutex protects only a single process and cannot uphold database-wide invariants.

**Enforce expressible invariants at the authoritative state store**, then layer application policies for permissions and business state.

## 14. Locks: Useful Yet Easily Misunderstood

**Locks** serialize concurrent access to protected state. Their effectiveness depends on **scope and enforcement location**.

### In-Process Mutex

A Node.js `Mutex` serializes code sharing that mutex within that single process. It **does not block** requests hitting another process, pod, or machine.

### Database Row Locks

Inside a transaction, `SELECT ... FOR UPDATE` locks target rows to guard conditions within scope. Design lock ordering, timeouts, deadlock retries, and transaction boundaries carefully.

### Distributed Locks

A Redis lease or distributed lock helps coordinate workers, yet consider:

- Locks expiring while a worker is still running.
- Network partitions and long GC pauses causing two workers to believe they hold ownership.
- Clients crashing without releasing.
- Target databases/storage not checking who holds the lock before applying side effects.
- Lock keys chosen too broadly or too narrowly.

When risk requires it, use monotonically increasing **fencing tokens** verified by the side-effect target, or transactions/conditional updates at the target datastore. A distributed lock **does not guarantee correctness alone** if the target resource cannot reject stale leases.

### Never Use Locks as Authorization

Holding a lock does not prove a user may view reports or issue refunds. Locks solve **ordering/contention**, while authorization solves **authority**. Both are needed when sensitive mutations face concurrency.

## 15. Queues and Workers: Shared State Across Time

Queues carry messages from multiple producers to multiple consumers. Under retries/replays, the same job can execute multiple times.

```mermaid
flowchart LR
    U[User/Producer A] --> API[API: authorize job]
    API --> J[(Trusted Job Store)]
    API --> Q[Queue carrying jobId]
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    W1 -->|Atomic claim| J
    W2 -->|Atomic claim| J
    J --> P[Policy + current state / scoped grant]
    P --> D[(DB / Private output)]
```

Workers must not treat self-declared messages as authorization, especially when workers hold broad technical credentials.

### Job State Machine

```text
PENDING → CLAIMED → RUNNING → COMPLETED
              \           \
               \           → RETRYABLE / FAILED
                → EXPIRED / CANCELLED

Every transition requires conditions and appropriate permissions;
workers must never alter jobType, tenant, or scope on their own.
```

### Illustrative Atomic Claim

```sql
-- Simplified example for unleased jobs; real systems must handle
-- lease expiry, owner, attempt count, cancellation, and audit.
UPDATE export_jobs
SET state = 'CLAIMED',
    worker_id = $2,
    version = version + 1
WHERE id = $1
  AND state = 'PENDING'
RETURNING id, tenant_id, job_type, version;
```

Only the worker winning the claim proceeds. **Atomic claim does not replace authorization**: the worker must still verify job origin, scope, and execution-time permissions per the chosen model, without permitting privilege escalation via `jobType`.

### Replay and Idempotency

- Messages can redeliver after crashes even when side effects succeeded.
- Outbox publishers can emit duplicate events.
- Users may resend HTTP requests after timeouts.
- Admins may replay DLQs after grants expire.

Use stable operation IDs, unique constraints, inbox/deduplication, and **idempotent side effects**. Never retry with admin credentials when a routine job lacks authorization.

## 16. Shared Mutable State and TOCTOU in Authorization

**Time-of-check to time-of-use (TOCTOU)** occurs when state used to grant permission changes before the action executes.

Example:

```text
t0: User U granted document.read(D1)
t1: API checks permissions and enqueues export(D1)
t2: Owner revokes U's permission
t3: Worker runs export, relying on t1's ALLOW decision
t4: Export file created and link sent to U
```

Security at t3 depends on the defined model:

- **Recheck at execution:** worker checks current permissions at t3.
- **Durable scoped grant:** t1 creates a bounded grant with scope, expiry, and revocation terms; worker verifies that grant at t3.
- **System-owned job:** scheduler operates with a dedicated system identity and scope, not impersonating a user.

There is no absolute rule that every job must abort when a user loses a role: some committed tasks are system-owned. However, **handling must be intentional, documented in the contract, and never become a bypass**.

### Approval State Can Be Mutated Post-Approval

Suppose a payment is approved for `amount=100`, then another request edits amount to 1,000 before execution. If approval is merely `approved=true`, the worker may pay an unapproved amount.

Solution: bind approvals to **the version and fingerprint of approved content**; enforce transactional/conditional transitions or re-verify before side effects. Never allow a lower-privilege caller to alter amounts post-approval while preserving approval flags.

## 17. Data Snapshots: Where Immutability Helps and Its Limits

**Immutable data** prevents one party from mutating an object while another uses it. For example, instead of mutating a shared `currentReportFilters`, construct a dedicated filter object per request.

```ts
function makeReportQuery(input: ReportInput, verifiedTenantId: string) {
  const fields = [...input.fields]; // copy rather than retaining caller's mutable array
  return {
    tenantId: verifiedTenantId,
    fields: Object.freeze(fields),
    reportId: input.reportId
  } as const;
}

const queryA = makeReportQuery(requestA, "tenant_A");
const queryB = makeReportQuery(requestB, "tenant_B");
```

In JavaScript, `Object.freeze` performs **shallow freezing by default**, not deep-freezing nested objects. `as const` is a type-level aid, not runtime proof. Shallow copying is likewise insufficient with deeply nested mutable structures.

### Separating Requested Data from Authoritative Data

Building a reliable snapshot requires more than copying client-sent payloads. `tenantId`, permissions, owner, and state must come from verified authoritative sources.

### Snapshots Can Become Stale

An immutable object prevents unexpected in-memory mutation, yet **cannot stop the database or policies elsewhere from changing**. A snapshot from t1 does not authorize actions at t2. Sensitive operations require rechecking or version-based conditional writes.

**Data immutability** and **authorization freshness** are separate requirements.

## 18. Ownership: Every State Should Have an Accountable Writer

One pattern to minimize sharing is **single writer or clear ownership**, where one module/service owns updates to a set of states and others interact via contracted operations.

For instance, `InventoryService` owns sellable stock counts:

- Other APIs call `reserveStock(orderId, sku, qty)`.
- Only the inventory module updates counts and reservations.
- Other modules can read authorized projections/cached views without writing the table directly.
- Each reservation binds to an order, idempotency key, state, and TTL where needed.
- Admin/migration paths have separate policies and audits.

### Write Authority Graph

```mermaid
flowchart TD
    C[Checkout API] -->|ReserveStock command| I[Inventory ownership boundary]
    R[Reporting] -->|Read authorized projection| Q[(Inventory read model)]
    I -->|Atomic update| D[(Inventory source of truth)]
    I -->|Event| Q
    C -. No raw UPDATE .-> D
    R -. No writes to inventory .-> D
```

This represents logical ownership. If every service still holds a DB credential able to `UPDATE inventory`, code-diagram ownership lacks technical enforcement.

### When Does Single Writer Work Well?

- Strong invariants require coordinated updates.
- Multiple writers cause lost updates or scatter validation logic.
- Every mutation carries sensitive side effects needing audits and authorization.
- Eventual consistency on read paths is acceptable.

Single writer is no silver bullet: it can create bottlenecks or single points of failure, requiring availability/scaling design, idempotency, and reconciliation. **Logical single-writer** designs can still run multiple replicas if the underlying datastore handles concurrency properly.

## 19. Partitioning Shared Mutable State by Tenant and Privilege Level

Not all sharing across tenants is banned. SaaS platforms routinely share DB clusters, cache clusters, and brokers. What matters is **enforcing real logical boundaries and permissions**.

| Shared resource | Bounding controls | Extra checks |
| --- | --- | --- |
| Database | Roles, schemas, tenant query scope, RLS where suitable | Can connections bypass roles? Does pooling leak context? |
| Redis / cache | Key namespaces, ACLs, TTLs, policy-aware caches | Could admin responses be served to normal users? |
| Queue | Topic/queue ACLs, job types, trusted job records | Can actors publish or admin-replay outside rights? |
| Object storage | Buckets/prefixes, IAM, private objects, TTL capabilities | Are signed URLs leaked or overly long-lived? |
| Session store | Scoped session IDs, fixation protection, TTL/revocation | Any mutable global roles or cross-account leaks? |
| Secret manager | Per-workload/account secret policies | Can lower-privilege actors read privileged secrets? |
| Worker pool | Queues/privilege classes, quotas, separate credentials | Do high-privilege workers handle arbitrary user messages? |
| CI/CD runners | Isolate untrusted code from deploy credentials | Do caches/workspaces retain prior-run secrets? |
| Control plane | RBAC/IAM, change reviews, audits | Can actors alter identities/policies to break partitions? |

**Namespaces alone do not create isolation.** Two differently named topics lack isolation if one credential can publish to both; two schemas can still both be read by a database superuser.

### When Is Stronger Physical Separation Needed?

When data is highly sensitive, compliance demands it, blast radius is high, or untrusted parties can execute arbitrary code, consider:

- Isolating workloads/processes from privileged secrets and credentials.
- Separate databases, cloud accounts, or projects.
- Dedicated brokers/queues or cache clusters.
- Separate encryption keys and KMS grants.
- Separating user planes from privileged planes.

Physical separation raises cost and complexity; base decisions on **threat models and operational capacity**, not "more clusters automatically equals safer."

## 20. Connection Pools: State Outliving a Single Request

Connection pools reuse DB connections across requests. Session-level settings applied in an earlier request can persist into the next request if unmanaged.

Risk example:

```sql
-- INTENTIONALLY RISKY if context persists on pooled connections:
SET app.tenant_id = 'tenant_A';
SELECT * FROM invoices;
-- Connection returns to pool without resetting session setting.
```

Request B borrows the connection still holding `app.tenant_id = tenant_A`. If RLS or queries rely on that session variable, **cross-tenant data access** occurs.

### Design Considerations

- Use **verified** tenant context scoped strictly to the transaction/request.
- In PostgreSQL, `SET LOCAL` or `set_config(..., true)` inside a transaction scopes lifetime; verify actual pool modes and transaction boundaries.
- Never use a DB role with `BYPASSRLS`/superuser for routine app requests.
- Reset or guarantee clean session state when returning connections to the pool.
- Test interleaved A/B requests through the **same pool under real concurrency**.
- Never rely solely on RLS if a compromised app can set any tenant context; scoped DB roles/identities or stronger partitioning may be needed.

### Illustrative Transaction-Local Context

```sql
BEGIN;
SET LOCAL app.tenant_id = 'tenant_A';
SELECT id, total_amount FROM invoices;
COMMIT;
```

This illustrates session-variable scoping, **not a complete secure pattern**: `'tenant_A'` must come from an authoritative principal; DB roles and RLS policies must apply properly; behavior varies by driver and pooler mode.

## 21. Shared Mutable State in Approval Workflows

Sensitive approval flows typically involve:

- Proposer.
- Content requiring approval.
- Approvers, limits, and permissions.
- Current approval state.
- Side-effect execution such as fund transfers or role grants.

### Mutable Approval Risks

A record tracks `approved=true` without binding to a **content version**. The proposer edits the amount or recipient after approval, while the worker checks only the boolean flag.

**Better design:**

- Bind approvals to action/resource, content version/hash, approver, and expiry.
- Approved content cannot be freely altered while preserving approval; material changes invalidate approval and require re-approval.
- Separation of duties: creators do not self-approve when policy requires it.
- Transactional/conditional transitions verify version and state before triggering execution.
- Workers execute only **the exact approved content**, never reading an arbitrary mutable object with high privileges.
- Audit proposer, approver, and executor.

### Illustrative State Diagram

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: Submit version V
    Submitted --> Approved: Approve V + policy
    Submitted --> Draft: Revision invalidates request
    Approved --> Executing: Claim if version V unchanged
    Approved --> Draft: Material change invalidates approval
    Executing --> Completed: Side effect confirmed
    Executing --> Reconcile: External result unknown
    Reconcile --> Completed: Confirmed
    Reconcile --> Failed: Confirmed failed
```

Real transitions may vary. Specify authorization conditions and atomicity for every edge, not just state labels.

## 22. Shared Counters, Quotas, and Cost Limits

Rate-limit or quota counters are commonly shared. If two requests read `remaining=1` and both enqueue jobs before decrementing, quotas can be bypassed.

### Anti-Pattern

```ts
// WRONG under multi-request / multi-instance execution.
const remaining = await quotaStore.get(tenantId);
if (remaining > 0) {
  await quotaStore.set(tenantId, remaining - 1);
  await scheduleExpensiveJob();
}
```

### Better Strategies

- Atomic increment/decrement or compare-and-set in an appropriate store.
- Stateful reservations with transactions/unique keys.
- Concurrency limits separate from total request counts.
- Timeout/retry budgets for external side effects.
- Quotas per principal/tenant/action so one tenant cannot exhaust shared resources.
- Define policy when quota stores fail so neither privileges open up nor the whole system locks up unnecessarily.

**Quotas are not authorization.** A request staying within quota can still access out-of-tenant resources if object-level policy is missing.

## 23. Temp Files and Object Keys Are Shared State

A worker writes temp files using a fixed name:

```text
/tmp/current-export.csv
```

When two jobs run concurrently, job B can overwrite job A's file or read leftover bytes. If the worker holds read access across all tenants, shared filenames create direct data leaks.

### Risk Reduction

- Create dedicated workspaces per job with proper filesystem permissions.
- Never use caller-supplied filenames/paths to access sensitive data.
- Clean up per lifecycle; guard against symlinks/path traversal per threat model.
- Bind object keys and buckets/prefixes to trusted resource/job/tenant values; block clients from overwriting others' keys.
- Keep storage private and authorize downloads separately; never rely solely on unguessable names.
- Bound file sizes, file counts, and retention.
- Audit sensitive data-export operations.

When running multiple containers on the same host/volume, inspect actual mounts and permissions: **separating folder names is insufficient if all processes share read/write access across the entire volume**.

## 24. Shared Mutable State in the Control Plane

Control planes manage IAM roles, policies, deployments, service accounts, secrets, and network config. They are shared mutable state too—except **changes here alter the security boundaries themselves**.

For example, a low-privilege service able to edit:

- A privileged worker's `NetworkPolicy`.
- A payment service's IAM role.
- Secret-to-Pod mappings.
- A `disableAuthz` feature flag.
- CI workflows signing artifacts or deploying production.
- ACLs on admin queues or job stores.

lets a compromised actor **rewrite defenses before attacking the data plane**. Even if normal APIs check permissions, mutable control-plane state creates new bypasses.

### Design Direction

1. Separate permissions to **use** a feature from permissions to **change policies** for that feature.
2. Enforce exact resource, action, and environment boundaries in IAM/RBAC.
3. Require separation of duties or approvals for high-risk edits.
4. Audit changes to identities, secrets, networks, and policies; detect drift.
5. Avoid long-lived shared admin credentials across services.
6. Check indirect paths like `PassRole`, `AssumeRole`, or launching workloads under another service account.
7. Never let a user-plane "debug switch" alter privileged-plane configuration.

**Minimized sharing applies to configuration-edit rights**, not merely in-memory objects.

## 25. Defining Trust Boundaries for Shared State

During threat modeling, map **who can read, who can write, and who relies on the state**.

```mermaid
flowchart LR
    UA[User/tenant A] --> PA[API A]
    UB[User/tenant B] --> PB[API B]
    PA --> S[(Shared mutable state)]
    PB --> S
    AD[Admin worker] --> S
    S --> D{Permission / side-effect decision}
    D --> DB[(DB / Storage)]
    PA -. Risk: mutating state trusted by Admin .-> S
```

Flag these edges:

- **Writes** from low-privilege actors into state read by privileged workers.
- **Reads** by low-privilege actors from state containing privileged data.
- **Policy updates** that can alter scope.
- **Reuse** of contexts/caches/sessions across different tenants.
- **Concurrent writes** capable of breaking invariants.
- **Replay** of stale state after revocation or state transitions.

### Questions per State Element

| Question | Examples to answer |
| --- | --- |
| Who owns it? | `InventoryService` alone or multiple microservices writing? |
| Who reads/writes? | User API, admin worker, batch jobs, support tools? |
| What scope binds it? | Tenant, principal, action, object, version, environment? |
| What is its lifecycle? | Per request, transaction, job, session, process, or permanent? |
| How trustworthy is it? | Verified, user-supplied, partner-supplied, or cached? |
| Synchronization method? | Transactions, compare-and-set, locks, leases, events? |
| Mutation conditions? | Approvals, roles, versions, TTLs? |
| Enforcement points? | PEP at API, worker, DB, storage? |
| Failures and recovery? | Rollback, retries, reconciliation, revocation? |
| Evidence? | Negative tests, fault injection, audits, effective policies? |

Do not stop at "Redis has a password" or "DB is in a private subnet." Those do not answer **who may modify which state for which purpose**.

## 26. Reference Design: Multi-Tenant Report Exports

Problem: multiple users request exports, yet **each job may access only data within its granted scope**.

### What Never to Share

- Global `currentUser` or `currentTenant` inside workers.
- Shared mutable `currentReportQuery` across jobs.
- `isAdmin` flags read from queue messages.
- A DB superuser credential shared across all jobs.
- Predictable output file keys or shared paths.
- `ALLOW` decisions cached by user ID without action/resource.
- A job table where any producer can overwrite tenant/scope.

### Model with Clear Ownership and Scope

```text
HTTP request:
  verified actor
  -> authorize export on target report IDs
  -> write trusted job {owner, tenant, scope, expiry, version}
  -> outbox publishes jobId

Worker:
  -> atomically claim job
  -> load trusted job record
  -> verify job type, scope, and execution permissions
  -> read data using scoped DB role/query
  -> write private output under job ID
  -> commit result state and audit

Download:
  -> verify user's permission on job/output
  -> stream or issue appropriate short-lived capability
```

### TypeScript Pseudocode

```ts
async function runTenantExport(
  message: { jobId: string },
  worker: VerifiedWorkloadIdentity
) {
  assertCanConsume(worker, "TENANT_EXPORT");

  const claim = await jobs.claimAtomically(message.jobId, worker.id);
  if (!claim) return;

  const job = await jobs.loadTrusted(claim.jobId);
  if (!job ||
      job.kind !== "TENANT_EXPORT" ||
      job.state !== "CLAIMED" ||
      job.expiresAt <= nowUtc()) {
    throw new InvalidJob();
  }

  const decision = await exportPolicy.evaluateExecution({
    requestedBy: job.requestedBy,
    tenantId: job.tenantId,
    reportIds: job.reportIds,
    fields: job.allowedFields,
    authorizationRef: job.authorizationRef
  });
  if (decision !== "ALLOW") {
    await jobs.reject(claim, "NOT_AUTHORIZED");
    return;
  }

  const rows = await reportingRepository.readScoped({
    tenantId: job.tenantId,
    reportIds: job.reportIds,
    fields: job.allowedFields
  });
  const outputKey = serverGeneratedPrivateKey(job.id, job.tenantId);
  await privateExportStorage.writeIfAuthorized(outputKey, rows);
  await jobs.finishWithVersion(claim, outputKey);
}
```

This is **pseudocode**, incomplete for production: it still needs duplicate side-effect prevention, lease/version checks during writes, cancellation, data limits, crash recovery between storage and commit, cleanup, audits, and idempotency.

Crucially, **each job has its own state record**, no global mutable variables hold scope/identity, and workers never accept message-asserted scopes.

## 27. Failing Securely When State Is Uncertain or Contested

A system with shared mutable state will encounter times when state is:

- Not yet synced to replicas/caches.
- Mutated mid-request.
- Contested by two writers.
- Unreadable due to connectivity loss.
- Actively processed by another worker.
- Revoked while a token remains within its lifetime.
- Unconfirmed at an external provider.

### Handling Rules

| Situation | Safe behavior | Anti-pattern |
| --- | --- | --- |
| Unable to verify tenant/identity | Access no sensitive data | Use global `lastTenantId` |
| Policy timeout | Execute no permission-gated action | `catch { return true }` |
| Version conflict | Return conflict or restart use case with fresh state | Drop version check to force UPDATE |
| Job already claimed by another worker | Do not execute duplicate against contract | Ignore job lease |
| Credential cache wrong-account mismatch | Send no request with wrong token | Fall back to admin token |
| User role just revoked | Follow defined permission model; never widen scope | Cache ALLOW indefinitely |
| External payment timeout | Record uncertain state and reconcile | Retry with new key causing double charge |
| Quota store unavailable | Safely degrade per policy | Temporarily drop all quotas/permissions |
| Cache holds wrong-scoped data | Reject, purge/investigate | Return raw object to avoid latency |
| Distributed lock expired | Verify fresh claim/fencing ownership | Old writer keeps writing arbitrarily |

**Fail securely does not require halting every feature.** Public read-only pages can keep serving per contract. Never infer authorization, payment success, or broad data scopes when mandatory conditions go unverified.

## 28. Observing Shared Mutable State to Detect Bugs

Race bugs are hard to reproduce with isolated tests. Instrument audits and telemetry on critical paths.

| Signal | What it may indicate |
| --- | --- |
| User A receives tenant/resource B | Broken context/cache/data isolation |
| Unusually high version conflicts | Real races or excessive retries |
| Two jobs process the same operation ID | Broken claim/idempotency |
| Same payment attempt generates multiple provider keys | Retries amplifying side effects |
| Unreviewed policy/role changes | Control-plane shared state tampered |
| Audit actor differs from authenticated principal | Global context/tracing bleed |
| Admin cache entry served to regular user | Wrong cache key/projection or authz |
| Config edit rate spikes after user requests | Invalid path updating shared config |
| One tenant clogs worker queue | Resource contention / missing quotas |
| DB sessions retain tenant across requests | Pooled context leakage |

Log `requestId`, `traceId`, verified principal/workload, tenant/resource scope, action, state version, operation/job ID, decision, and outcome. **Never log raw tokens, secrets, plaintext, or unneeded sensitive data.** Logs are also shared state requiring proper access controls and retention.

### Using Invariant Monitoring

Periodic checks might assert:

- No grant resolves to resources outside its tenant where policy forbids it.
- No `paymentAttemptId` has two successful business captures.
- No `COMPLETED` job wrote outputs outside its designated prefix.
- No active approval references a content version differing from the approved version.
- No privileged session remains active past policy/SLA revocation thresholds.

Monitoring catches escaped defects; **it never replaces enforcement at mutation time**.

## 29. Negative and Concurrency Test Matrix

| Scenario | Expected outcome |
| --- | --- |
| Tenant A/B requests interleave through same instance | Never mix `tenantId`, actor, or audit context |
| Two requests edit same invoice from version V | Only one succeeds as designed; other conflicts/retries safely |
| Two requests buy item with stock=1 | Never confirm two reservations exceeding stock |
| Two approvers deactivate each other simultaneously | Minimum-one-approver invariant preserved |
| User A reads report after admin caches expanded view | Privileged fields never exposed |
| Users A and B share identical report ID in cache | Contents never bleed across tenants/scopes |
| User request toggles `debugDisableAuth` | Global security config remains untouched |
| Workers A/B simultaneously claim one job | No duplicate side effects beyond contract |
| Job message replayed after grant expires | Never executes outside permission scope |
| Two tenants concurrently refresh partner tokens | Account A's request never uses B's token |
| DB pool reuses connection after tenant A | Tenant B inherits no context from A |
| User role revoked between check and use | Behaves per policy, never widens scope |
| Approval granted for amount=100 then amount edited | Never executes new amount under old approval |
| Quota remaining=1 and two parallel requests create jobs | Never exceeds quota against policy |
| Two export jobs run concurrently | Never overwrite or read cross-tenant files |
| Redis lock expires while old worker still runs | Old worker blocked from writing past version/claim |
| Policy engine times out | Never runs actions requiring ALLOW |
| Low-privilege worker tries modifying NetworkPolicy/IAM | Control plane denies |
| Cache holds stale state post-revocation | Never grants privileges beyond contract |
| Outbox republishes same event | Consumer stays idempotent or handles duplicates safely |
| External payment times out after succeeding | Reconciles and retries with exact attempt/key |
| One tenant floods requests | Quotas/capacity prevent out-of-scope impact |
| Valid concurrent flows under load | Continue working without lost data or permissions |

### Testing with Forced Interleaving

Use a **test barrier** to pause two requests at dangerous points:

```ts
// Conceptual test sample, not a full test runner.
it("does not mix tenants when two requests interleave", async () => {
  const pauseA = createControlledBarrier();
  const api = makeTestApi({ pauseAfterLoad: pauseA });

  const a = api.getReport(verifiedActorA, "report_A1");
  await pauseA.waitUntilReached();

  const b = api.getReport(verifiedActorB, "report_B1");
  await b;

  pauseA.release();
  const resultA = await a;

  expect(resultA.tenantId).toBe("tenant_A");
  expect(resultA.rows.every(r => r.tenantId === "tenant_A")).toBe(true);
});
```

Tests must mirror real runtimes: single process, multiple processes/replicas, real transaction isolation, and actual caches/pools. **Simply increasing iteration counts without controlling interleaving rarely catches races reliably.**

### Gherkin

```gherkin
Scenario: Two requests do not share mutable tenant context
  Given user A in tenant A and user B in tenant B
  And the service processes two requests with interleaved async steps
  When A and B request reports nearly simultaneously
  Then A receives only tenant A's data and audits
  And B receives only tenant B's data and audits

Scenario: Shared cache does not expose privileged results
  Given an admin viewed report R containing sensitive fields
  And user U is permitted only a restricted projection of R
  When U requests R after the admin cache entry was populated
  Then U's response contains no privileged fields
  And authorization is evaluated for the exact action/resource

Scenario: Concurrent updates do not corrupt state
  Given invoice I at version 7 in DRAFT status
  When two requests edit I simultaneously based on version 7
  Then no lost update occurs against contract
  And the conflicting request is notified or retried validly

Scenario: Worker does not execute jobs with stale out-of-contract authority
  Given job J in tenant A with a specific export scope
  And J's grant is no longer valid when the worker runs
  When the worker pulls J from the queue
  Then the worker exports no unauthorized data
  And never switches to administrative credentials

Scenario: Approval binds to content version
  Given payment P was approved for version V
  And P's amount is changed creating version V2
  When a worker tries executing P based on V's approval
  Then the system sends no payment command for V2
  And requires re-verification or re-approval per policy

Scenario: Idempotency blocks duplicate side effects across retries
  Given a payment attempt sent a command to the provider
  And the provider timed out after possibly processing it
  When the client retries the same operation
  Then the system creates no new attempt outside contract
  And uncertain status is reconciled safely
```

## 30. Fault Injection: Testing Even When State Breaks Mid-Flight

Race conditions and broken shared state often surface during failures. Inject faults at:

```text
A. Before DB write.
B. After DB commit but before HTTP response.
C. After publishing event, before marking published.
D. When worker lease expires while worker still processes.
E. When Redis/cache temporarily disconnects.
F. When request A holds a pooled connection and request B arrives.
G. When user is revoked while job sits in queue.
H. When provider performs side effect yet response times out.
I. When two writers read an invariant condition together.
J. When policy updates propagate asynchronously across replicas.
```

For each scenario, document:

- Which asset/state could have changed?
- Can retries cause a second side effect?
- Can permissions widen or tenant data mix?
- Is there an `UNKNOWN/RECONCILE` state when results are unverified?
- Can it be audited and recovered?
- When a dependency fails, could the service fall back to "last known success" to grant new access?

Never check only HTTP status codes. Inspect **DBs, caches, queues, storage, and external sandboxes**.

## 31. Sample ADR: Removing Global Tenant Context and Bounding Shared State

```text
Decision:
  Do not use mutable process-global tenant/auth context.
  Isolate requests, jobs, and data permissions per verified scope.

Context:
  Multi-tenant SaaS; API handles concurrent requests;
  report cache and worker pool shared across tenants.
  Some modules hold global currentTenantId, currentUser, or isAdmin.

Security invariants:
  - One request never uses another request's actor/tenant.
  - No cache hit bypasses object-level authorization.
  - Workers run only jobs with valid owner/scope/grants.
  - Mutations preserve version, quota, and approval invariants.
  - Policy/cache outages never widen permissions.

Options:
  A. Keep global state and add in-process mutexes.
  B. Request-scoped immutable context + policy-aware caches,
     DB conditional updates, scoped worker identities/job stores.
  C. Isolate every tenant into separate physical clusters.

Decision:
  Choose B as baseline.
  - Never store principal/tenant/tokens in mutable singletons.
  - Construct context only from verified identity/membership.
  - Pass context explicitly or via properly lifecycle-bound
    request-local tools; never equate TypeScript readonly with isolation.
  - Cache keys reflect tenant, action, data projection/version.
  - All sensitive cache hits remain governed by authz contracts.
  - DB transactions/uniques/versions protect invariants.
  - Queues carry jobId; workers claim/fetch trusted job records.
  - IAM/DB credentials and control plane scoped per task.
  - Audit contention/out-of-scope attempts; negative interleaving tests.

Alternatives:
  A fails across multiple replicas or distinct state points.
  C carries high ops cost; reserve for high-risk data/tenants.

Trade-offs:
  Requires refactoring dependencies/context, cache invalidation,
  adding versioning/transactions, concurrency tests, conflict handling.
  In return reduces cross-tenant leaks and hard-to-reproduce authz bugs.

Acceptance:
  A/B stress/interleaving tests never mix tenants;
  caches never return privileged fields;
  concurrent mutations preserve invariants;
  replays/revocations open no privileges;
  valid workflows continue operating.
```

ADRs must state **architectural limits**. For example, sharing a database retains risk if DB roles or RLS are misconfigured; request-scoped contexts do not defend against full process compromise if that process holds credentials able to read every tenant. Stronger isolation may be required depending on the threat model.

## 32. Roadmap for Hardening Systems with Shared Mutable State

### Step 1 — Inventory Sharing Points

Audit:

- Global/static variables, mutable singletons, shared maps/sets.
- Cache keys, session contexts, connection pools, and token caches.
- DB rows/aggregates with multiple writers.
- Job stores, queues, outboxes, leases, retry counters.
- Temp files, object keys, buckets/prefixes.
- IAM roles, feature flags, policy stores, and CI/CD configs.

You do not need to list **every** local variable. Prioritize state accessed by multiple actors/privilege levels that influences security decisions.

### Step 2 — Assign Owners, Readers, Writers, and Trust Boundaries

For each state item, establish who can modify it and who trusts it. Distinguish **network reachability** from **resource read/write rights**.

### Step 3 — Model Threat Scenarios

Assume user A sends a valid request with B's ID; a user service is compromised; a worker receives forged messages; two requests run concurrently; a policy is revoked; caches/DBs fail. Trace paths to assets/side effects.

### Step 4 — Remove Unneeded Sharing

- Use local immutable values instead of global mutable contexts.
- Never store user/tenant state in singletons.
- Skip caching sensitive data unnecessarily.
- Separate user and admin execution planes where privilege gaps are large.
- Use scoped operations instead of raw updates on sensitive data.

### Step 5 — Establish Sources of Truth and Concurrency Controls

- Designate owning services/modules for mutations.
- Use transactions, conditional updates, and invariant constraints.
- Pick locking/leases/fencing where needed, understanding effective scope.
- Choose request/version/grant models for async jobs.
- Design idempotency and external side-effect reconciliation.

### Step 6 — Narrow Technical Privileges

Separate IAM/DB roles/secrets per workload, tenant, or privilege level where sensible; never let one application bug turn into full read/delete rights across all assets.

### Step 7 — Test Concurrency and Faults

Write negative tests, forced interleaving, concurrent transaction tests, queue replays, and fault injection. Verify real side effects, not just responses.

### Step 8 — Deploy with Controls

Roll out new cache keys/versions carefully, testing invalidation and fallback paths. Never enable `allow all` or indefinite admin tokens to bypass operational errors. Maintain safe rollbacks and exception expirations.

### Step 9 — Monitor and Re-Evaluate Periodically

Track cross-tenant denials, version conflicts, duplicate operations, stale caches, policy drift, and auth-context mismatches. Review newly introduced shared state when adding services, tenants, or features.

## 33. Common Misconceptions

**"JavaScript is single-threaded, so race conditions can't happen."** `await` interleaves concurrent requests; multiple replicas also create concurrency across DBs, caches, and queues.

**"Just add an in-server mutex."** A mutex protects only code sharing that exact lock in that single process; it never replaces transactions or distributed correctness.

**"Using Redis solves synchronization."** Redis provides atomic primitives, yet multi-step read–check–write flows still race without proper atomic commands or transactions.

**"Caches are read-only data, so they aren't a security concern."** Mutable cache entries can store privileged projections or wrong-tenant results.

**"Having `tenantId` in the cache key guarantees safety."** Output can still vary by role, action, resource ACL, field projection, policy version, or revocation; keys must match the full contract.

**"TypeScript `Readonly` guarantees immutability."** `Readonly` acts only at compile time, leaves nested objects unprotected at runtime, and is no proof of authorization.

**"Using transactions prevents all races."** Isolation levels and multi-row invariants still matter; external APIs sit outside DB transactions.

**"Distributed locks are an absolute correctness guarantee."** Lease expiration, stale workers, and side-effect targets break protection without fencing/conditional state.

**"Messages from internal queues are trustworthy."** Producers can fail or be compromised, and messages replay; workers must verify job scope and permissions.

**"If the user was authorized at enqueue time, the worker doesn't need to care."** Choose explicit recheck or bounded durable grant policies; never ignore state/expiry at execution time.

**"Once a session is authenticated, every object is readable."** Principal identity differs from object-level authorization; global role caches easily grant wrong privileges.

**"Using different namespaces or filenames provides isolation."** Actual IAM/DB/volume policies govern real access.

**"Splitting every tenant into a separate cluster is the only option."** Enforced logical isolation can match risk; physical separation carries cost and still requires authorization.

**"If the API returns 403, no side effect happened."** Side effects may occur before denial or inside workers; verify state across all involved systems.

**"All shared state must be deleted."** Real systems need shared DBs/caches/queues; the goal is removing unneeded sharing and enforcing ownership, concurrency, and scope where sharing is necessary.

## 34. Scenario Exercises

### Scenario A — Global Tenant Variable

Two requests from tenants A and B pass through a Node.js service. Middleware sets global `currentTenant`; the handler awaits a DB query and then reads that variable again.

*Prompt:* trace the interleaving that causes the bug, propose request-scoped context, trusted principals, and an interleaving test. Explain why `Readonly` does not prove authorization.

### Scenario B — Role-Dependent Report Cache

An admin views report R with sensitive fields; a normal user requests R afterward. The cache key is only `report:R`.

*Prompt:* design key/scope modeling, invalidation controls, and choose between caching base data vs. per-projection responses; write a negative test.

### Scenario C — Overselling

Stock is 1 item; two concurrent requests both read quantity 1 and confirm purchases.

*Prompt:* design atomic reservation using conditional UPDATE, order states, and idempotency. Describe handling if the payment provider times out.

### Scenario D — Mutated Approval Content

A payment is approved at amount 100; the requester edits amount to 1,000 and the worker executes because `approved=true`.

*Prompt:* bind approval to version/hash, edit permissions, conditional transitions, SoD, and audits. Test concurrent content edits during execution.

### Scenario E — Redis Distributed Lock

Worker A takes a 30-second lock and pauses for 50 seconds. The lock expires and worker B acquires a new lock. A wakes up and keeps writing data.

*Prompt:* explain why the lock fails, propose DB versioning / lease ownership or fencing tokens verified at the write target.

### Scenario F — Shared Partner Credential

Two tenants integrate with the same provider. The service keeps a global `currentPartnerToken`; two requests run concurrently and account A uses B's token.

*Prompt:* design credential mapping, account/audience-scoped token caches, request-local tokens, and concurrency tests.

### Scenario G — Connection Pooling and RLS

A service sets `app.tenant_id` via `SET` on a pooled PostgreSQL connection without resetting before returning it to the pool.

*Prompt:* trace the state leak, compare transaction-local context vs. reset, validate tenant origin and DB roles, and write a multi-tenant pooling test.

### Scenario H — Tenant Exhausting Queue

One tenant submits thousands of heavy jobs, starving critical recovery jobs for another tenant.

*Prompt:* separate job submission permission from resource consumption limits, quotas/backpressure, capacity isolation, and operational alerts.

### Scenario I — Worker Replay After Revocation

User A creates an export job, loses permission while queued, and an admin replays the job from the DLQ a day later.

*Prompt:* compare recheck vs. durable grants, expirations, idempotency, audits, and replay procedures without admin fallbacks.

### Scenario J — Global Security Switch

A debug endpoint lets a tenant admin set `securityConfig.enforceTenantFilter=false`, affecting all requests.

*Prompt:* explain why tenant admin rights must not alter system-wide policies; propose scoped feature flags or eliminating the bypass entirely.

### Scenario K — Colliding Temp Filenames

Two export workers write `/tmp/export.csv`, one for tenant A and one for B.

*Prompt:* design workspace isolation, filesystem permissions, output keys, cleanup, retention, and tests proving no cross-tenant file exposure.

## 35. Pre-Deployment Shared Mutable State Review Checklist

1. Are there global variables, mutable singletons, or caches/sessions/pools holding user, tenant, or permission info?
2. Does every state element have a clear owner, readers, writers, and lifecycle?
3. Do multiple tenants or roles read/write state that influences authorization?
4. Are verified principals/tenants copied into global mutable state after authentication?
5. Are `Readonly`-style types mistaken for runtime security boundaries?
6. Do cache keys cover principal/tenant/action/resource/projection/version per contract?
7. Are sensitive cache hits rechecked for point-in-time authorization?
8. Do caches, sessions, or revoked tokens have appropriate TTL/invalidation?
9. Are tokens/secrets cached per provider/account/audience/scope rather than one global slot?
10. Do connection pools retain session variables or tenant context from prior requests?
11. Are read–check–write operations protected by atomic updates, transactions, or constraints?
12. Are multi-row invariants vulnerable to write skew under the current isolation level?
13. Are optimistic versions/conditional transitions enforced to block stale-state updates?
14. Do locks/mutexes/leases apply across **all involved processes/replicas**?
15. Are fencing tokens or lease-ownership checks needed at target resources?
16. Do workers atomically claim jobs, verify type/scope/expiry, and enforce replay/idempotency?
17. Are requester authority and worker technical privileges clearly separated?
18. Are approvals bound to approved version/fields/amounts rather than a mutable flag?
19. Are temp files, object keys, and buckets/prefixes bounded by owner/tenant/permissions?
20. Are IAM, NetworkPolicy, feature flags, and CI/CD protected from out-of-scope edits by lower-privilege actors?
21. Do shared databases/caches/brokers enforce task-scoped privileges rather than relying solely on namespace names?
22. When policies/caches/DBs fail, do flows avoid "last known allow," admin fallbacks, or default-open permissions?
23. Are there forced-interleaving tests for two tenants, two writers, two workers, or two token refreshes?
24. Are there failure tests at commit/publish/provider-call points, plus replay, revocation, and timeouts?
25. Do negative tests verify **no data leaks and no unauthorized files/jobs/transactions/grants**?
26. Do audits capture actor, tenant, action, version, job/operation ID, and outcome without leaking secrets?
27. Have trade-offs between eliminating sharing, logical isolation, and physical infrastructure separation been evaluated?
28. Does an ADR document retained shared state, protection mechanisms, residual risks, and acceptance evidence?

## Key Takeaways

- **Shared mutable state** is state readable and modifiable by multiple actors/tasks; risk peaks when it affects **permissions, data, business state, or side effects**.
- **Minimized sharing** prefers removing unneeded sharing; where resources must be shared, enforce **ownership, scoping, identities, and concurrency control**.
- **Global tenant/user/token variables, under-scoped cache keys, and uncleaned connection pools** leak cross-tenant data even when every request is properly authenticated.
- **Race conditions / TOCTOU** cannot be solved solely by pre-checks or single-process mutexes; enforce invariants at authoritative state stores.
- **Immutable contexts reduce coding bugs yet do not replace runtime authorization**, and stale snapshots do not authorize new actions.
- **Queues/workers, approvals, tokens, and control planes** are also shared mutable state; guard replay, scope, versions, mutation rights, and side effects.
- **Fail securely and defense in depth:** when state or authority cannot be verified, never open access; use IAM/DB/storage controls and negative tests to bound blast radius.

When reviewing any design with concurrent requests or services, ask: **"Can I alter a shared value that another request or worker trusts to decide permissions or state? If two operations interleave, which invariant still holds and where is it enforced?"** A secure architecture answers with **ownership boundaries, atomic updates or isolation, and test evidence**, never merely assuming requests run in the desired order.
