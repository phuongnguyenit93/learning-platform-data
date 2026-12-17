# Checking Authorization on Every Access

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain **complete mediation** and why every security-relevant access operation must pass through a trusted decision-making mechanism.
2. Distinguish **authentication**, **authorization**, gateway checks, **per-resource** checks, and authorization enforcement at the data layer.
3. Identify **BOLA/IDOR** vulnerabilities, check-once-and-reuse-forever patterns, bypassing internal call paths, stale decision caches, and **TOCTOU** bugs.
4. Design authorization check flows for synchronous APIs, list queries, data mutations, asynchronous workers, exported files, and download links.
5. Write test cases demonstrating that **every access path** respects identity, action, resource, context, lifetime, and permission changes.
6. Evaluate trade-offs in latency, availability, and required check depth before deploying an architecture.

## 1. What Is Complete Mediation?

**Complete mediation** is a secure design principle requiring that **every time a subject accesses a resource or performs a protected action, that access must be checked by an authoritative mechanism**. Having been allowed at a previous step, having logged in, or originating from an internal network should not be treated as a guarantee for all subsequent operations.

Consider an invoice management application:

- User **An** belongs to company A and is allowed to read invoice `inv-101`.
- User **Binh** also belongs to company A, but is only allowed to read invoices managed by their team.
- Company B has invoice `inv-202` stored in the shared database.

If the API checks that An has logged in and then permits `GET /invoices/{id}` for any ID, it has **authenticated** the user but **has not enforced complete mediation for authorization on the specific invoice**. An can change the ID and receive Binh's or company B's data.

What must be checked at the access point is at least:

> **Which subject** is requesting **which action** on **which resource**, within **what scope and context**, and **is the decision still valid at the time of use**?

A generalized model:

```text
ALLOW = Policy(subject, action, resource, context) == PERMIT
```

Here `subject` is the verified identity; `resource` is the specific object or set of objects; `action` is the operation such as `read`, `export`, `approve`, `delete`; `context` may include tenant, resource state, lifetime, ownership relationship, session strength, and currently active policies.

**Foundational rule:** if there is insufficient evidence to produce a valid `PERMIT` decision, **do not execute the protected action**. Missing information, authorization system errors, and `DENY` may require different responses, but none may turn into `ALLOW`.

## 2. Not Synonymous with “Calling an Authorization Service on Every Line of Code”

The phrase “every access” must be understood in terms of **security boundaries**, not that reading an in-memory variable requires calling a remote policy server. What matters is that **no execution path grants access or exposes sensitive data while bypassing appropriate controls**.

For example:

- An API can check permissions immediately before every read or modification request on an object.
- Database Row-Level Security (RLS) can enforce policies on data rows at the query layer, provided context and roles are granted properly.
- A capability/token issued after an authorization check can be **verified by the recipient on each use** according to its designed scope, signature, and lifetime.
- A system can cache authorization decisions if the cache is strictly bound to subject, action, resource, and context, with an appropriate freshness/revocation policy.

A permission checked at **login** does not automatically prove permission to read all resources later. Conversely, calling a policy server again every millisecond adds no value if the server always returns `allow` based on an overly broad role.

### Distinguishing Related Concepts

| Control | Question it answers | What it does **not** automatically guarantee |
|---|---|---|
| **Authentication** | Which identity is this? Is the session/token valid? | Does that identity have permission on a specific invoice? |
| **Authorization** | Does this identity have permission to perform the action on this resource? | Is the decision enforced on every access path? |
| **Complete mediation** | Does every protected operation actually undergo appropriate authorization checks? | Permission policies are automatically right if the business model is wrong. |
| **Least privilege** | What minimum permissions is each subject granted? | Does the system reliably enforce those permissions at every entry point? |
| **Defense in depth** | If one layer fails, how much can another layer still stop? | Can API authorization checks be skipped just because the DB has RLS? |
| **Fail secure** | When permissions cannot be checked, how does the system respond? | All actions are checked if the architecture has bypass paths. |

Complete mediation and least privilege **complement each other**: a right policy bypassed at one endpoint still leaks data; complete checking where every account has admin privileges still fails the security goal.

## 3. Reference Points and Trust Boundaries

In security modeling, a **reference monitor** is the mediating mechanism that enforces resource access rules. A good reference monitor needs: a control path that **cannot be bypassed** (*complete mediation*), protection against unauthorized modification (*tamper resistance*), and enough clarity/simplicity to verify correctness.

Modern applications have multiple policy enforcement points: middleware, service layer, database policies, object storage, IAM, and API gateways. There does not need to be only **one** authorization server, but it must be clear where each operation is actually protected.

```mermaid
flowchart LR
    C["Browser / untrusted client"] --> G["Gateway: input authentication"]
    G --> A["Invoice API: action + resource permissions"]
    A --> D[("Database: tenant isolation / DB privileges")]
    A --> Q[("Queue: verified-scope job")]
    Q --> W["Worker: job and identity checks"]
    W --> S[("Object storage: file read control")]
    P["Policy / identity provider"] -. "Authoritative decision" .-> A
    P -. "Workload identity and permissions" .-> W
```

Boundaries to examine:

1. **Client → Gateway:** the client can alter IDs, methods, payloads, tokens, and headers. A client-sent `tenantId` parameter must not be treated as proof of permission.
2. **Gateway → API:** a request passing through the gateway may be authenticated, yet still requires authorization checks by action and resource. If the backend can be called directly, the trust mechanism between gateway and backend must be explicit.
3. **API → Database:** an application DB account may have broader query privileges than an end user; the API must restrict query context, optionally adding RLS to reduce blast radius.
4. **API → Queue → Worker:** a message received minutes later does not mean the user still has permission; the worker must follow the defined point-in-time authorization policy.
5. **Worker → Storage:** a generated export file is a copy of the data. Knowing an object key or job ID should not inherently grant read access if the access model requires identity verification.

**Path-based trust is not permission-based trust.** “The request comes from an internal service” does not prove that service is allowed to access every invoice of every tenant.

## 4. Paths That Commonly Bypass Authorization Checks

| Access path | Common flawed assumption | Required check |
|---|---|---|
| `GET /invoices/{id}` | “Logged in, so any ID can be viewed.” | Read permission on the **specific invoice** and matching tenant. |
| `GET /invoices?tenant=...` | “Tenant filter sent by UI, so it's trusted.” | Derive tenant from trusted identity; query only permitted data. |
| `POST /invoices/{id}/approve` | “Having the `approver` role approves every request.” | Approval permission on resource, state, limits, and SoD. |
| `PATCH /users/{id}` | “Can edit own profile, so can edit any field.” | Check permissions on **each sensitive attribute**, prevent mass assignment. |
| `POST /exports` | “Checked permission in UI when creating job.” | Check at API before enqueue; ensure worker processes only authorized scope. |
| `GET /downloads/{objectKey}` | “Filename is hard to guess, so no check needed.” | Check read permission or verify a signed capability with explicit scope/lifetime. |
| WebSocket / streaming | “Authenticated on connect, good forever.” | Permissions to open channel, subscribe to topic, per-stream data, and handle permission changes. |
| GraphQL / RPC | “Gateway authenticated once.” | Permissions per field/mutation or corresponding resolver/resource. |
| Cron / background worker | “Job runs with a service account, so it can do anything.” | Workload identity, task permissions, tenant, and business policies. |
| Admin or debug endpoint | “Internal use only, so no policy needed.” | Admin permissions, network restrictions, and audit; disable if unused. |

**BOLA/IDOR** (Broken Object Level Authorization / Insecure Direct Object Reference) is a classic flaw: a caller simply swaps an object identifier to access unauthorized data. It is not solved by replacing numeric IDs with UUIDs; UUIDs make guessing harder, **not a substitute for authorization checks**.

### Even “Small” Reads Are Accesses

Not only document content, but also **metadata, result counts, processing status, owner, history, previews, and error messages** can disclose information. An endpoint returning just `exists=true` can help enumerate invoice IDs or user profiles. Sensitivity and disclosure policies for unauthorized callers must be evaluated.

Similarly, `HEAD`, `OPTIONS`, exports, batch APIs, and reads via caches/search indexes must be evaluated for actual disclosure risk; never assume all methods are automatically equivalent.

## 5. Authorization Check Lifecycle for a Request

A processing flow can be described as follows:

```mermaid
flowchart TD
    R["Receive request"] --> I{"Verify identity and context origin?"}
    I -- "No" --> X["Perform no side effects"]
    I -- "Yes" --> O["Identify resource, action, tenant, and state"]
    O --> P{"Valid policy decision?"}
    P -- "DENY" --> X
    P -- "UNKNOWN / UNAVAILABLE" --> X
    P -- "PERMIT" --> C["Execute operation within permitted scope and lifetime"]
    C --> A["Check postconditions, audit, and safe response"]
```

### 5.1. Resolve Identity from a Trusted Source

User or workload identity must be derived from a verified session/token/credential. Do not take client-sent `X-User-Id` or `X-Tenant-Id` headers and treat them as the caller. If the gateway forwards authenticated info, the backend needs a strong **trust boundary and service-to-service authentication** so clients cannot spoof headers.

### 5.2. Identify the Exact Action and Resource

`GET /invoices/123` requires permission to read object 123, not permission to read **any arbitrary invoice**. For mutations, identify which attributes are changing; for bulk export, the scope is the **dataset**, not merely the job.

### 5.3. Apply an Authoritative Policy

Decisions can combine:

- **RBAC:** roles like `billing_reader`, `billing_approver`.
- **ABAC:** attributes about tenant, data region, sensitivity classification, time, state.
- **ReBAC:** relationships like “owner” or “member of shared group.”
- **SoD:** creators cannot self-approve risky transactions.

Every policy must be enforced **on the trusted server/data layer**, not merely by hiding buttons in the UI.

### 5.4. Enforce Before Returning Results

Do not return data, enqueue jobs, or send state-changing signals **before** the required `PERMIT` decision is established. If resource state can change during processing, atomic measures/re-checks discussed in the TOCTOU section are needed.

## 6. Python Example: Object- and Tenant-Level Authorization

The following model uses standard Python to focus on the **authorization decision point**. The repository layer only returns objects within the verified tenant; the service still checks the subject's permission on the specific invoice. All identity parameters are assumed to come from server-side authentication, **not client-asserted data**.

```python
from dataclasses import dataclass
from typing import Protocol


class NotAuthenticated(Exception):
    pass


class NotFoundOrForbidden(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    authenticated: bool
    permissions: frozenset[str]


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    tenant_id: str
    owner_id: str
    amount: int


class InvoiceRepository(Protocol):
    def find_for_tenant(
        self, invoice_id: str, tenant_id: str
    ) -> Invoice | None: ...

    def list_for_owner(
        self, tenant_id: str, owner_id: str
    ) -> list[Invoice]: ...


def require_reader(principal: Principal) -> None:
    if not principal.authenticated or not principal.user_id:
        raise NotAuthenticated()
    if not principal.tenant_id or "invoice:read" not in principal.permissions:
        raise NotFoundOrForbidden()


def read_invoice(
    principal: Principal,
    invoice_id: str,
    repository: InvoiceRepository,
) -> Invoice:
    require_reader(principal)
    invoice = repository.find_for_tenant(
        invoice_id, principal.tenant_id
    )
    if invoice is None or invoice.owner_id != principal.user_id:
        # Policy example: users only read invoices they own.
        # Do not confirm existence of out-of-scope invoices.
        raise NotFoundOrForbidden()
    return invoice


def list_invoices(
    principal: Principal, repository: InvoiceRepository
) -> list[Invoice]:
    require_reader(principal)
    # Filter by tenant and owner BEFORE returning data.
    return repository.list_for_owner(
        principal.tenant_id, principal.user_id
    )
```

Essential checks:

1. The `invoice:read` permission is checked for both **reading a single invoice** and **listing invoices**.
2. `tenant_id` used for queries comes from the verified `Principal`, not from a query string.
3. The single-object read API continues to check ownership; an invoice **in the same tenant but owned by someone else** is not automatically allowed.
4. Lists must be filtered **in the query/repository**, not by fetching the entire table and merely hiding results in the UI.
5. An unauthorized resource raises a generic `NotFoundOrForbidden` error in the example, avoiding confirmation of whether an ID exists. Mapping to HTTP `404` or `403` must be consistent with the API contract.

This model is only valid for the hypothetical “owner-only read” policy. In real products, sharing relationships, accounting roles, departmental permissions, and resource states must be modeled if the business requires them. **Do not equate an owner check with full authorization.**

### Negative Test with Multi-Tenant Data

```python
class FakeRepository:
    def __init__(self, invoices: list[Invoice]):
        self.invoices = invoices

    def find_for_tenant(
        self, invoice_id: str, tenant_id: str
    ) -> Invoice | None:
        return next(
            (item for item in self.invoices
             if item.invoice_id == invoice_id
             and item.tenant_id == tenant_id),
            None,
        )

    def list_for_owner(
        self, tenant_id: str, owner_id: str
    ) -> list[Invoice]:
        return [
            item for item in self.invoices
            if item.tenant_id == tenant_id and item.owner_id == owner_id
        ]


repo = FakeRepository([
    Invoice("inv-a1", "tenant-a", "alice", 100),
    Invoice("inv-a2", "tenant-a", "bob", 200),
    Invoice("inv-b1", "tenant-b", "alice", 300),
])
alice = Principal(
    "alice", "tenant-a", True, frozenset({"invoice:read"})
)

assert read_invoice(alice, "inv-a1", repo).amount == 100
assert [item.invoice_id for item in list_invoices(alice, repo)] == ["inv-a1"]

for forbidden_id in ("inv-a2", "inv-b1"):
    try:
        read_invoice(alice, forbidden_id, repo)
        assert False, "Must not return an invoice outside the user's scope"
    except NotFoundOrForbidden:
        pass
```

The example uses fake data and does not verify transactions, RLS, or actual DB policies. Integration test suites must still run with production-equivalent access privileges to prove no other query path bypasses these conditions.

## 7. Authorization Checks at the Data Layer and Defense in Depth

The API layer might be written correctly while another new endpoint or worker forgets the tenant filter. With PostgreSQL, **Row-Level Security (RLS)** can serve as an additional control layer when properly configured.

A design may specify:

- The application checks permissions **by action and resource** before querying.
- The application's DB role does not have superuser/`BYPASSRLS` privileges.
- DB policies restrict rows by the server-verified tenant.
- Pooled connections set and clear tenant context properly within transaction scope to prevent cross-request leakage.
- Background workers and reports also use DB roles with controlled scope.

Example for *conceptual illustration*, not a complete migration script:

```sql
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_read
ON invoices
FOR SELECT
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);
```

For this model to take effect in practice, the table's `tenant_id` must match the `uuid` type; the executing role must be subject to RLS with required SQL privileges, and the mechanism setting `app.tenant_id` must **not allow callers to pick an arbitrary tenant**. PostgreSQL custom settings do not self-authenticate their origin, so if a user-controlled query can change the setting, tenant boundaries lose effectiveness. With owner/bypass roles or other policies, behavior can also differ. Review the entire DB environment and test with the **real application role**.

In particular, **tenant-based RLS does not replace ownership or departmental permissions**. Users within the same tenant may still not be allowed to read every invoice. Conversely, application-level owner checks do not justify omitting DB restrictions when seeking stronger defense against application bugs.

## 8. TOCTOU: Allowed at Check Time Does Not Guarantee Allowed at Use Time

**Time-of-check to time-of-use (TOCTOU)** arises when a condition is checked and then changes before the operation takes place.

Example:

1. The API checks that invoice `inv-9` is in `DRAFT` state and An has edit permission.
2. While the API prepares to update, another transaction transitions the invoice to `APPROVED` or revokes edit permission.
3. The API still writes data based on the stale check result.

One solution is **binding security and business predicates into the mutation itself** inside a transaction/atomic unit with clear semantics, then checking the count of rows actually modified.

Illustrative SQL example:

```sql
UPDATE invoices
SET description = :new_description,
    version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :trusted_tenant_id
  AND owner_id = :trusted_user_id
  AND status = 'DRAFT'
  AND version = :expected_version
RETURNING invoice_id, version;
```

With this query, the record is modified only if all conditions still hold at update time. `:trusted_tenant_id` and `:trusted_user_id` must be server-verified; all parameters are safely bound rather than concatenated into SQL strings.

This is **not** the entire policy: the API must still check the `invoice:update` permission, editable fields, user status, and additional constraints. If permissions can be revoked in another policy source independent of the DB, revocation timing guarantees and coordination mechanisms must be defined; a single `UPDATE` cannot make two distributed data sources an atomic transaction.

### Other TOCTOU Types to Test

| Scenario | Check-to-use gap | Control to consider |
|---|---|---|
| Request approval | Maker/checker verified, but payload altered after approval | Bind approval to content version/hash, re-verify before execution. |
| Export task | User authorized at enqueue, loses permission before worker runs | Point-in-time authorization policy at execution and download; short-lived scoped delegation if appropriate. |
| File download | Link issued when user had permission, permission later revoked | Short TTL, re-checking proxy, or policy-compliant capability revocation. |
| Concurrent update | Two requests both see `DRAFT` state | Conditional update, version check, transaction, and idempotency. |
| Cache | Permissions changed, but cache still holds `ALLOW` | TTL, context-complete keys, invalidation, and fail closed when evidence is insufficient. |

## 9. Decision Caching and Authorization System Availability

Checking permissions on every access **does not force every request over the network to a policy service**, but caching mechanisms must meet scope and freshness requirements.

### 9.1. When Can a Decision Cache Be Used?

An `ALLOW` cache entry must be bound at minimum to:

- The true identity of the **subject**, plus session/credential if that affects permissions.
- **Tenant** or security domain.
- Specific **action**, e.g., `invoice:read` differs from `invoice:export`.
- **Resource** or resource set and permission-determining attributes.
- **Policy version / permission state** and validity lifetime per the model.
- Relevant context such as authentication level, object state, delegation scope.

For example, caching solely by `userId` is too broad: an `ALLOW` decision to read invoice A could be misused to read invoice B. Caching solely by `tenantId` also fails to protect per-object ownership.

### 9.2. When Does Permission Revocation Take Effect?

A security requirement should state the **maximum time from revocation until the permission can no longer be used**. If policy requires near-instant revocation, long-lived `ALLOW` caches are unsuitable unless backed by a reliable invalidation mechanism meeting the requirement. For lower-sensitivity permissions, bounded revocation lag may be acceptable when evaluated and explicitly documented.

Every design must account for lost cache invalidation messages or policy service failures. Never turn loss of connectivity into “use `ALLOW` regardless of expiration.”

### 9.3. Do Not Conflate `DENY`, `UNKNOWN`, and `UNAVAILABLE`

| Policy result | Meaning | Sensitive operation behavior |
|---|---|---|
| Valid `PERMIT` | Permission verified within proper scope and lifetime | Can execute **only** the permitted action. |
| `DENY` | Policy confirms not allowed | Do not execute. |
| `UNKNOWN` | Missing data or malformed result format | Do not execute; log error for remediation. |
| `UNAVAILABLE` | Timeout/network error/authorization system down | Do not auto-allow; return temporary error or follow approved failure mode. |

Returning `403` for `DENY` and `503` for `UNAVAILABLE` may make sense, yet **neither may produce unauthorized side effects**. If using pre-issued authorization proof such as a short-lived token, specify exactly who verifies it and its revocation policy.

## 10. Asynchronous Paths: What Must Workers Check?

Synchronous flows may end right after an API accepts a request. However, processing often continues elsewhere:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Export API
    participant P as Policy
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    U->>A: POST /exports (tenant A)
    A->>P: Permitted to export this dataset?
    P-->>A: PERMIT (defined scope)
    A->>Q: Job with scope, requester, safe ID
    Q->>W: Deliver job (may duplicate/delay)
    W->>P: Verify delegation still valid per policy
    P-->>W: PERMIT or DENY / UNAVAILABLE
    alt PERMIT
        W->>S: Write private file within scope
    else DENY or UNAVAILABLE
        W-->>Q: Do not publish unauthorized file
    end
```

**Architectural decision point:** must permissions be re-checked at worker execution time, or can they be pre-delegated via a short-lived, object-bound, time-bounded capability? There is no single answer for every business domain. However, never simply treat `job.tenantId` or `job.approved=true` carried by a message as proof of authority if message provenance is unauthenticated and scope is uncontrolled.

To be safe, a worker must:

1. Have its own **workload identity** and read only required queues/data.
2. Verify message origin and validity per architecture; do not trust client-supplied fields.
3. Resolve the **requester, tenant, action, data, and lifetime** of the job from an authoritative source.
4. Check permissions at the side-effect step or verify a properly scoped capability.
5. Prevent duplicates, replays, and tenant changes on retries; bind idempotency keys to exact subject/tenant/task.
6. Never make files public before completing authorization checks and storage protection conditions.

**A secure queue does not replace business authorization.** Restricting which services may write to a queue is one defense layer; the worker remains responsible for not doing anything the identity/job is unauthorized to perform.

## 11. Access Permissions for Files and Signed URLs

A common bug is an API checking permissions when generating a report while the **file download endpoint** only checks whether the URL exists. That is an independent access path that must be modeled.

Two typical design options:

| Model | How complete mediation is enforced | Trade-offs |
|---|---|---|
| **Download through API** | Every download request authenticates and checks permissions on report/tenant before serving data. | Increases API load and latency; easy to enforce recent permission revocations. |
| **Signed URL/short-lived capability** | Storage verifies signature, scope, resource, and expiry on each request. API issues URL only after verifying permissions. | Offloads API, but bearer URL must be protected like a credential; revocation may lag until URL expires or require a separate revocation mechanism. |

**A signed URL is not “skipping authorization” if it is a properly managed capability**: policy decides access at issuance; the receiving end verifies the capability on each use. However, if business requirements mandate immediate effect when permissions change, a still-valid URL may fall short without additional revocation controls.

Do not log full URLs containing credentials, do not grant public bucket access just because object keys are hard to guess, and test scenarios where a wrong-tenant user already knows the URL.

## 12. Preventing Paths That Bypass Defense Layers

Complete mediation can still fail even if an application has shared authorization middleware, if **alternate execution paths** exist:

- The main API checks permissions, but a new GraphQL resolver queries the same table directly.
- An admin export or batch endpoint reads all data and filters only in the UI.
- A worker uses an all-powerful service account and ignores the job's tenant.
- A `download` flow pulls from a public bucket instead of going through the API.
- WebSocket authenticates at connection time, then subscribes to any data room without checking permissions.
- Internal calls hit the service directly via Pod IP, bypassing the gateway with auth middleware.
- A cache/search index returns data not filtered like the source DB.
- Legacy endpoints or older API versions remain open after deploying new policies.

### Responsibility Allocation Matrix

| Enforcement point | Permissions to check | Verification evidence |
|---|---|---|
| Gateway | Request origin, input auth, rate limits, and public routes | Route/ingress config, invalid tokens rejected, spoofed headers stripped. |
| API/service | Action and object permissions, tenant, sensitive fields | BOLA/IDOR tests, unauthorized updates, direct backend calls. |
| Database | Connection roles, data/tenant scope per policy | Tests with real app account, RLS/queries, and connection pool. |
| Queue/worker | Workload identity, job scope, execution-time permissions, retries | Forged messages, wrong tenant, delay/replay/revocation. |
| Object storage | Bucket/object permissions, signatures/capabilities or authenticated download path | Unauthorized download, expired URL, non-public bucket. |
| IAM/secret manager | Which workloads may use which secrets and permissions | Attempting out-of-scope actions using workload identity. |
| Monitoring/audit | Access/permission-change events and integrity per policy | Events carry sufficient context without leaking secrets; audit failure handling. |

Check points do not have to be the same library or the same policy server; **what must be proven is that no protected operation traverses a path lacking authoritative control**.

## 13. Testing Complete Mediation by Access Path

### 13.1. Build a Subject × Action × Resource Matrix

For an invoice service, one can define:

| Subject | Read own invoice | Read colleague's invoice in same tenant | Read another tenant | Export entire tenant |
|---|---|---|---|---|
| Owner with `invoice:read` | Allow | Deny if not shared | Deny | Deny if lacking export permission |
| Authorized accountant | Allow within scope | Per specific team/department permission | Deny | Per separate `invoice:export` policy |
| User in another tenant | Deny | Deny | Deny | Deny |
| Service worker | No implicit end-user permissions | Only job scope and issued credentials | Deny outside scope | Only with valid task delegation |

Each cell can become a test or group of tests. In particular, tests must include **same-tenant objects outside the caller's permission**; testing only cross-tenant access misses many BOLA flaws.

### 13.2. Priority Test Case Suite

| ID | Scenario | Observed outcome required |
|---|---|---|
| M01 | Unauthenticated user reads an invoice | No sensitive data/metadata disclosed; no side effects created. |
| M02 | User with `invoice:read` reads owned object | Permitted with exact data and permissions. |
| M03 | Valid user swaps ID to colleague's invoice in same tenant | Denied if policy does not share it. |
| M04 | Tenant A user swaps ID to tenant B object | Denied, no data/metadata leakage. |
| M05 | User with read permission attempts to modify or delete invoice | `read` permission cannot substitute for `update/delete`. |
| M06 | User alters `role`, `owner_id`, or `tenant_id` in payload | Mass assignment blocked; privileged attributes unchanged. |
| M07 | List/search/count/export APIs | Processes/computes only permitted data; no out-of-scope records. |
| M08 | Direct backend call or legacy API version endpoint | Still authenticates/authorizes at enforcement point or blocked at network. |
| M09 | Policy service timeout, malformed response, or missing context | Does not auto-`PERMIT`; creates no jobs or data changes. |
| M10 | Cache holds `ALLOW` per user, different resource or tenant | Does not reuse decision outside its key/context. |
| M11 | Permission revoked while token/cache/job still exists | Adheres to designed revocation window; no stale result reused. |
| M12 | Edit request races with state-change operation | Conditional update/transaction prevents invalid execution. |
| M13 | Worker receives forged message or lacks scope | Does not export data; does not trust `approved=true` from message. |
| M14 | Worker retries same job or job with altered tenant | No duplicate/cross-tenant effects; idempotency and scope checked. |
| M15 | User knowing old object key/URL tries to download report | Storage/API denies if lacking valid permission/capability. |
| M16 | GraphQL resolver/WebSocket subscribe bypasses main middleware | Permissions still enforced on object and data stream. |
| M17 | RLS or network policy at one layer disabled in isolated staging | Remaining layers hold invariants within design scope or operation halts safely. |
| M18 | Mandatory audit mechanism fails | Applies explicit failure policy; neither silently skips nor logs secrets. |

Not every system has GraphQL, WebSocket, or RLS. Select the rows fitting the actual architecture and **never omit a path just because it does not serve the main UI**.

### 13.3. Verify Both Response and Side Effects

For every negative test, check:

1. **Response:** status code and body do not disclose data or internal details.
2. **Side effects:** was the DB updated, did the queue receive a job, did storage create a file/link?
3. **Other data:** do caches, search indexes, metrics, logs, and audits expose sensitive out-of-scope attributes?
4. **Post-error state:** do retries, expirations, and recoveries revive unauthorized privileges or tasks?

`HTTP 403` **is not enough** if the API already enqueued a job before checking permissions. A passing test must prove unauthorized effects **did not occur**.

## 14. Hands-On Exercise: Fixing an IDOR Bug in an HR Records System

A SaaS stores employee records for multiple companies. The team adds a “quick profile view” feature using:

```text
GET /employees/{employeeId}
```

Current code (anti-example):

```python
# INSECURE: only checks login then loads any profile.
def get_employee(current_user, employee_id, repo):
    if not current_user.is_authenticated:
        raise PermissionError("login required")
    return repo.get_by_id(employee_id)
```

A user in tenant A can try different employee IDs, including records in tenant B. The frontend UI only displays tenant A's list, but the API still allows direct calls.

### Redesign Requirements

1. Do not trust tenant sent in query string or client payload.
2. Check the `employee:read` permission and permissions by **specific department/resource**.
3. List queries, detail queries, exports, and admin endpoints must follow equivalent policies at appropriate scopes.
4. Profile export workers must check task context and protect stored files.
5. When an authorization decision cannot be obtained, the API must not return records or enqueue jobs.
6. Evidence includes unit tests, integration tests with two-tenant data, internal-path tests, and service account privilege checks.

### Solution Hints

| Flaw | Change | Acceptance criteria |
|---|---|---|
| API reads by `employeeId` without resource checks | Look up permissions by identity, tenant, department, and ID from server | IDs from other departments/tenants are denied. |
| UI list filtered, but detail API unfiltered | Use shared server-side service/policy, do not rely on UI | Calling endpoint directly cannot escalate privileges. |
| Exporter uses overly broad worker privileges | Separate identity, bind job scope, and enforce least-privilege DB/storage rights | Forged/wrong-scope job creates no unauthorized CSV. |
| Decision cache keyed only by user | Include action, resource, tenant, and permission state | Permission to read one record does not carry over to another. |
| Permission revoked while download URL persists | Choose download/TTL/revocation mechanism fitting requirements | Verify behavior after permission revocation via tests. |
| Policy service failure | Fail secure, return safe operational error | No records leaked and no side effects. |

### Review Questions

- If UUIDs replace numeric IDs, do you still need per-record authorization checks? **Yes.** Hard-to-guess IDs only reduce guessability; they do not replace authorization.
- If a user is permitted to read a profile, are they automatically allowed to view attached photos and salary history? **Not necessarily.** Each data category/attribute may have its own policy.
- If tenant-level RLS already blocks tenant B, can department-level permission checks in the API be skipped? **No**, unless data-layer policies actually cover that permission too and have been proven.
- If a user loses permission after clicking “Export,” can the worker still run? **Must be defined in policy** across creation, execution, and download times; then test permission-change scenarios.

## 15. Architectural Decisions and Operational Trade-Offs

Applying complete mediation can increase permission check counts, query cost, latency, and dependency on the policy service. Do not **skip checks on critical paths** because of this. Instead, optimize execution:

| Approach | Benefit | Risks/controls needed |
|---|---|---|
| In-process policy library | Low latency, no network call per request | Syncing policy versions, attribute sources, and update failures. |
| Centralized policy service | Unified rule governance, easy auditing | Network/availability dependency; timeouts must fail secure; caches need clear freshness. |
| DB RLS or data privileges | Reduces risk from app queries omitting filters | Bypass roles, tenant context, connection pools, per-object policies. |
| Bounded decision cache | Reduces policy service load | Key bugs, stale data, permission revocation, overly long cache lifetimes. |
| Short-lived capability/token | Delegates clear actions/resources, reduces central checks on use | Protect like credentials, limit lifetime/scope, revocation process. |
| Set-based authorization in queries | More efficient than row-by-row checks after loading | Ensure policies are pushed into queries accurately without leaking counts/metadata. |

### Short ADR Sample

> **ADR-SEC-CM-002 — Enforce Authorization Checks Across All Invoice Access Paths**
>
> **Context:** The API currently checks login and generic permissions, but some detail endpoints, exports, and workers do not bind permissions per resource.
>
> **Decision:** `read/update/export` permissions are verified by principal, tenant, action, and resource at appropriate enforcement points; data queries are scoped; RLS serves as an additional layer. Background tasks use separate identities and follow the published point-in-time authorization policy.
>
> **Failure mode:** `DENY`, `UNKNOWN`, or `UNAVAILABLE` must produce no side effects; expired cache entries are never used.
>
> **Trade-offs:** Increases check logic and some latency; in return, protects direct, batch, and async paths. Conditional caching is used only when meeting freshness and revocation requirements.
>
> **Evidence:** Matrix M01–M18 across real paths, same-tenant/cross-tenant tests, DB/queue/storage checks, fault injection, and tests changing permissions while tasks are running.
>
> **Residual risks:** Policy bugs, stale permission attributes, overly broad service privileges, and new access paths not yet added to the matrix. Owners are responsible for updating the inventory and tests on every change.

## 16. Pre-Release Review Checklist

- [ ] Inventoried all protected entry points: APIs, methods, RPC, GraphQL, WebSocket, workers, jobs, DBs, caches, object storage, and admin.
- [ ] Identified **subject, action, resource, and context** for each access type.
- [ ] Identity/tenant come from authenticated sources; client headers or parameters are not treated as proof of permission.
- [ ] “Logged in” is never substituted for action- and object-level authorization.
- [ ] BOLA/IDOR tests cover cross-tenant **and** same-tenant-but-unauthorized cases.
- [ ] Lists, searches, counts, exports, batches, and metadata do not disclose out-of-scope resources.
- [ ] Sensitive attributes are checked, preventing mass assignment from altering roles, owners, or tenants unlawfully.
- [ ] Permissions are enforced before side effects and re-checked/atomically guarded when state can change (TOCTOU).
- [ ] Direct backend paths, legacy API versions, workers, and integrations cannot bypass authorization controls.
- [ ] `ALLOW` caches have properly scoped keys, TTLs, and verified revocation/freshness policies.
- [ ] `DENY`, missing data, timeouts, and policy engine errors never turn into `PERMIT`.
- [ ] Workers have distinct workload identities, verify job scope, point-in-time permissions, and handle retries/idempotency.
- [ ] File download permissions are checked by an API or capability/storage with explicit scope and lifetime.
- [ ] Application authorization and DB/IAM privileges are complementary defense layers, not relying on a single network boundary.
- [ ] Tests verify responses **and** DB, queue, cache, storage, and audit after unauthorized requests.
- [ ] Observability, auditing, policy-service failure runbooks, and authorization latency tracking are in place.
- [ ] An ADR or approved rules exist covering permission freshness, revocation, performance, and residual risks.
- [ ] Whenever new endpoints, workers, or data are added, the access matrix and test suite are updated before rollout.

**Key takeaway:** Complete mediation is not about performing superficial login checks repeatedly. It is the guarantee that **no protected access slips through without an authorization decision matching the subject, action, resource, and context at the required moment**. Combined with least privilege, default deny, clear trust boundaries, and independent defense layers, this principle protects systems against ID manipulation, internal call paths, delayed tasks, and runtime permission changes.
