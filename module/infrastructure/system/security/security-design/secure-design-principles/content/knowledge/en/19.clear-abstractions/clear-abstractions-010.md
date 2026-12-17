# When Abstractions Hide Security Behavior

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a **clear abstraction** is and why an interface that feels convenient in code can still conceal security behavior.
2. Separate **implementation details that should be hidden** from **the security contract that must be explicit**: identity, permissions, tenant, resource, lifetime, failures, and side effects.
3. Spot risks in middleware, ORMs/repositories, caches, retry wrappers, queues, storage SDKs, KMS, and shared helpers.
4. Design interfaces and use cases expressing **security invariants**, preconditions, postconditions, and failure modes—never trusting `is_admin`, `skip_auth`, or vague fallbacks.
5. Verify designs via unit tests, integration tests, and runtime tests using real identities, inspecting side effects in databases, queues, storage, and audits.
6. Evaluate architectural decisions, trust boundaries, and blast radius before shipping a new abstraction to production.

## 1. Abstractions Can Aid Security or Conceal Risk

**Abstractions** let callers use a capability without knowing every implementation detail. For example, `repository.get(id)` hides SQL, connection pooling, and object mapping; `storage.download(key)` hides cloud SDK details. That makes code concise, maintainable, and easier to swap infrastructure beneath.

In security, however, a simple-looking API can obscure critical decisions:

```python
invoice = repository.get(invoice_id)
```

Someone reading this code cannot tell:

- Does the function always filter by the active user's **tenant**?
- Does it run as an ordinary database user or an **owner capable of bypassing RLS**?
- Does it read fresh data or a stale cache?
- When the backend fails, does it return `None`, raise an error, or switch to a broader-privilege client?
- Does it lazy-load relations containing PII, secrets, or another tenant's data?
- Does it log requests, tokens, full records, or signed URLs?
- Can a worker/CLI call the helper directly while skipping HTTP use-case checks?

**The issue is not that an abstraction must expose every line of SQL.** It must express or guarantee the conditions callers, reviewers, and operators need in order to assess safety.

> **Principle:** Hide implementation mechanics, but never conceal **who holds authority, which resource is acted on, which preconditions protect it, what side effects occur, and how errors are handled**.

This is the goal of this lesson in the **Clear Abstractions** chapter, tied directly to secure defaults, least privilege, trust boundaries, complete mediation, non-bypassability, defense in depth, and fail secure.

## 2. What Does "Security Behavior" Include?

Any action capable of altering permissions, protection state, confidentiality, integrity, or availability is security-relevant behavior.

| Behavior | Question to answer | Ambiguous abstraction |
|---|---|---|
| **Authentication** | Where does identity come from, and what verifies it? | `get_user()` trusts client `X-User` |
| **Authorization** | Which action on which resource may the subject run? | `is_admin()` returns boolean, omits tenant/object |
| **Privilege** | Which runtime permissions does the credential hold? | `save()` uses full-privilege DB owner |
| **Scope** | Which tenant, region, environment, or object? | `list_reports()` silently reads all tenants |
| **Confidentiality** | Which fields are returned, logged, cached, exported? | Serializer auto-exposes `internal_notes` |
| **Integrity** | Are version, provenance, signature, and state verified? | `apply_config()` consumes unsigned files |
| **Availability** | How do retries, timeouts, quotas, and circuit breakers act? | `safe_retry()` submits duplicate payments |
| **Freshness** | How long do cached permissions/configs remain valid? | `can_export()` returns stale `ALLOW` post-revocation |
| **Failure** | How do `DENY`, `UNKNOWN`, and `UNAVAILABLE` differ? | `check_permission()` returns `True` on timeout |
| **Side effects** | Are DB, queue, storage, or audit mutated? | HTTP returns 403 after queue already accepted job |
| **Operations** | Do CLIs/admin tools/scripts obey the same policy? | `force_update()` takes a DB bypass path |

**API clarity is a security property**, not merely code readability. When an interface is easier to misuse than to use properly, developers and reviewers easily overlook critical preconditions.

### 2.1. Do Not Conflate Authentication with Authorization

A valid session proves part of an identity. It does not prove the user may read invoice `inv-42`, bulk-export data, or edit roles. An `@authenticated` decorator cannot replace policies evaluated over **subject, action, resource, tenant, and context**.

### 2.2. Do Not Conflate Code Protections with Runtime Privileges

A repository method signed `find_for_tenant()` can still be implemented over a DB owner account with broad rights. If the adapter skips tenant checks, or another script queries the DB directly, function names and interfaces create no safety boundary.

### 2.3. Do Not Conflate Error States with Missing Records

A nonexistent record, an unauthorized user, and an unreachable policy server are distinct states. External responses may intentionally match to prevent enumeration; **internal semantics must remain distinct**, especially for retries, failovers, and auditing.

## 3. When Does an Abstraction Hide Too Much?

Ask four questions during code reviews:

1. **Does the caller know which permissions are needed?** For instance, which cloud IAM role does `storage.get(key)` exercise?
2. **Does the caller know what actually happened?** For instance, `send_payment()` timed out yet the transaction may already have committed.
3. **Does the caller understand failure modes?** For instance, does a cache miss or PDP timeout become `ALLOW`?
4. **Can another entry point skip the abstraction?** For instance, the API checks permissions cleanly while a cron job calls `admin_db.execute()`.

Distinctions that must stay visible:

| Overly generic name | Hidden behavior | Clearer design direction |
|---|---|---|
| `load_user(id)` | Actor and disclosable fields | `load_profile_for(principal, user_id)` |
| `save(entity)` | Fields, state, permissions, version | `approve_invoice_if_version(...)` |
| `verify(token)` | Which audience the token targets | `verify_access_token(token, expected_audience)` |
| `retry(action)` | Whether the action is idempotent | Retry only classified operations with deadlines/keys |
| `cache_permission(user)` | Missing action/resource/tenant/policy version | Scoped decision cache with invalidation |
| `share(file)` | Public link vs. bearer capability | `issue_scoped_download_url(...)` |
| `sign(payload)` | Which signing key and purpose | `sign_approved_release_manifest(...)` |
| `run_job(message)` | Who created the job; which resources it may edit | `execute_authorized_job(job_id, assignment)` |

**Renaming alone is insufficient.** Every contract must be enforced at an authoritative boundary and verified across runtime configuration.

## 4. Draw Trust Boundaries Before Swapping Helpers

A multi-tenant SaaS spans an HTTP API, workers, database, object storage, policy service, and queue.

```mermaid
flowchart LR
    U["Untrusted client"] --> HTTP["HTTP / GraphQL adapter"]
    Q[("Incoming queue")] --> WORK["Worker adapter"]
    HTTP --> APP["Application use cases"]
    WORK --> APP
    APP --> POL["Authorization policy port"]
    APP --> REP["Scoped repository port"]
    APP --> AUD["Durable audit / outbox port"]
    APP --> STO["Storage capability port"]
    REP --> DB[("DB with scoped roles and policies")]
    AUD --> EVENTS[("Audit / event store")]
    STO --> CLOUD[("Private object storage")]
    ID["Identity provider"] -. "Verified identity" .-> HTTP
    ID -. "Workload identity" .-> WORK
```

**Security-meaningful boundaries:**

1. **Client → adapter:** headers, query parameters, tenants, and roles from clients can be tampered with. Adapters must authenticate identity.
2. **Adapter → application:** principals come from trusted sources, yet the application must still verify permissions on specific resources.
3. **Application → policy:** never conflate `PERMIT` with `DENY`, `UNKNOWN`, or `UNAVAILABLE`.
4. **Application → repository:** never read/write outside the tenant; adapters never silently switch to DB owner.
5. **Application → queue/worker:** messages are never approval proof by themselves.
6. **Application → storage/KMS:** knowing an object ID or key ID grants no permission to read, decrypt, or sign.
7. **Side effects → audit:** when operations require durable auditing, never report success while dropping audit records.

Systems can also harbor **bypass paths** outside use cases:

```mermaid
flowchart TD
    API["Customer API: authn/authz"] --> UC["Invoice use case"]
    UC --> R["Scoped repository"]
    R --> DB[("Invoice DB")]
    CRON["Maintenance worker"] --> GEN["GenericDatabaseHelper"]
    GEN --> DB
    GEN -. "DB owner credential / skips tenant filter" .-> DB
    X["Unauthorized request/job"] -. "Can trigger helper" .-> CRON
```

The flaw lies in the **actual write capability** of the worker/helper, not how neatly the main API is drawn. Reviews must span HTTP, GraphQL, queues, crons, CLIs, admin consoles, and migrations.

## 5. Authentication Middleware: What It Does Not Guarantee

Middleware that verifies tokens and populates `principal` in context is very helpful. Yet API consumers often over-infer:

- "The route sits behind a gateway, so the backend needs no verification."
- "`X-User` only exists internally, so it must be the real identity."
- "`@authenticated` means reading any object is allowed."
- "If user is missing, default to `system-user` so workers keep running."

### Anti-Pattern

```python
# ANTI-PATTERN: client self-asserts identity and role.
def current_user(request):
    return {
        "id": request.headers.get("X-User"),
        "role": request.headers.get("X-Role", "user"),
        "tenant": request.headers.get("X-Tenant"),
    }


def admin_report(request):
    caller = current_user(request)
    if caller["role"] == "admin":
        return load_all_reports()
```

### Better Design

- Authentication adapters verify issuer, signature, audience, expiry, session/credential, and header provenance.
- `Principal` is built backend-side from verified sources; never deserialize `authenticated: true` straight from JSON.
- Backend/use cases check **action and resource** permissions.
- Workers authenticate via **workload identity** and job assignments, never impersonating admin users.
- Admin/step-up access has separate conditions and lifetimes.
- Direct backend paths must never skip authorization because traffic bypassed the gateway.

**An `AuthenticatedPrincipal` type is only a coding aid.** If any caller can build that type from untrusted input, the boundary remains unguarded.

## 6. Policy Helpers: Booleans Can Erase Failure Semantics

```python
# ANTI-PATTERN: policy timeout turns into granted permission.
def can_access(principal, resource, policy_client):
    try:
        return policy_client.check(principal, resource)
    except TimeoutError:
        return True
```

Beyond failing open, this function omits action, tenant, timestamp, and resource provenance.

A **security contract** for authorization should state:

| Property | What must be specified |
|---|---|
| Input | Verified principal, action, authoritative resource, tenant, and context |
| Output | `PERMIT`, `DENY`, `UNKNOWN`, and `UNAVAILABLE` with clear semantics |
| Policy authority | Rules, grants, ownership, membership, and trusted data sources |
| Freshness | TTL, policy version, revocation SLA, cache invalidation |
| Side effects | Evaluation itself never mutates business data |
| Failure | Only a valid `PERMIT` opens sensitive actions |
| Audit | Actor, action, resource, policy version, outcome; never log secrets |

An internal API returning a boolean **can be acceptable** if `True` is reachable only after a valid `PERMIT` and all errors fail securely. However, if a boolean hides operational failures leaving callers to guess, the abstraction lacks clarity.

### Authentication Never Grants Object Permissions

A user holding `invoice:read` may not necessarily read `inv-42` in another tenant. Verify principal, action, actual invoice, state, tenant, ownership, and context. For list/export APIs, permissions must apply across **the entire dataset and returned fields**, not just a single sample ID.

## 7. Generic Repositories and ORMs Hiding Tenant Isolation

### 7.1. Querying by ID Is Insufficient

```python
# ANTI-PATTERN: omits tenant or object-level permission filter.
def get_invoice(db, invoice_id):
    return db.query(Invoice).filter(
        Invoice.id == invoice_id
    ).one_or_none()
```

The name `get_invoice` hides who the actor is, which DB role runs, and which data returns. Any API knowing an invoice ID can read across tenants if checks are missed.

A clearer contract:

```python
def find_for_tenant(repository, *, trusted_tenant_id, invoice_id):
    """Look up only invoices inside the verified tenant;
    never fall back to admin DB on missing data or backend failure.
    """
    return repository.find_for_tenant(
        trusted_tenant_id, invoice_id
    )
```

Having `trusted_tenant_id` in the parameter name **does not make the value trustworthy**. The tenant must be derived from server-verified identity and resource/route policy.

### 7.2. Global Filters and RLS Have Limits

An ORM "global tenant filter" curbs coding mistakes yet still requires checking:

- Do raw SQL, bulk updates, migrations, crons, and aggregate reports pass through the filter?
- Do `ignoreFilters()` or `withoutGlobalScope()` APIs exist, and who can call them?
- Can lazy/eager loading fetch out-of-tenant relations?
- Does the DB role hold `BYPASSRLS`, owner privileges, or rights to change tenant context?
- Is tenant context reset when connection pools reuse connections?
- Do admin/maintenance scripts use separate paths bypassing app policy completely?

**PostgreSQL RLS** provides defense in depth when configured properly, yet requires verifying actual connection roles and owner/role exceptions. Tenant-level RLS alone also does not prove per-invoice or per-action permission.

### 7.3. Mass Assignment via Generic Save

```python
# ANTI-PATTERN: client can inject sensitive fields.
for key, value in request.json.items():
    setattr(invoice, key, value)
repository.save(invoice)
```

If the model contains `tenant_id`, `status`, `approved_by`, `internal_notes`, or `is_admin`, a helper persisting all fields opens out-of-workflow state tampering.

Accept explicitly allowlisted DTOs for user-editable fields and expose dedicated operations (`submit_invoice`, `approve_if_version`, `update_contact_details`). Never let a generic `save()` blindly accept every field in a request.

### 7.4. Serializers Can Fetch Additional Data

During serialization, an ORM object can **lazy-load** customer profiles, payment methods, audit notes, or linked records. An innocent-looking `to_json(invoice)` call both triggers extra queries and leaks sensitive fields.

Check projections, field-level permissions, nested relations, response schemas, query counts, and audits. Never serialize entire ORM entities to clients simply because "the framework serializer handles it".

## 8. Cache Abstractions: Permission Decisions Have Lifetimes

Example:

```python
# ANTI-PATTERN: lacks tenant/action/policy version.
@cache(ttl_seconds=3600)
def is_allowed(user_id, document_id):
    return policy.check(user_id, document_id)
```

An hour later, the user's role is revoked, yet the cache still returns `ALLOW`. If the helper is shared across apps/tenants without full context in the key, A's decision applies to B.

| Cache component | Contract items to document |
|---|---|
| Key | Subject, tenant, action, resource, context, policy version when needed |
| Value | Decision, policy source, issue time, expiry |
| TTL | Maximum staleness matching risk and revocation demands |
| Invalidation | Permission changes, revocations, deletions/transfers, policy edits, account locks |
| Backend failure | May stale results be used? For which actions and until when? |
| Data leakage | Could entries contain tokens, PII, signed URLs, or other tenants' data? |
| Isolation | Are IAM, prefixes, quotas, and namespaces enforced? |

A Redis key prefix is a naming convention, **not an ACL boundary**. A credential able to read/write every key renders logical keyspaces meaningless.

### Data Caching Differs from Permission Caching

A cached copy of an invoice may match the right tenant even after the user lost permission. An unexpired signed URL stays usable after role revocation. **Clearing the policy cache does not revoke already-issued capabilities**; design lifetimes and revocation mechanisms accordingly.

## 9. Retry Wrappers: Availability Must Not Trade Away Correctness

A `@retry` decorator is convenient yet can cause duplicate side effects:

1. Client sends `create_payment`.
2. Server writes the ledger and dispatches the payment request.
3. The response is lost on the network.
4. The wrapper sees a timeout and resends the command.
5. Without idempotency and reconciliation, two payments may be created.

```mermaid
sequenceDiagram
    participant C as Caller
    participant R as Generic retry wrapper
    participant P as Payment service
    participant L as Ledger / external system
    C->>R: create_payment
    R->>P: Attempt 1
    P->>L: Record transaction succeeded
    P--xR: Response timed out
    R->>P: Attempt 2 without idempotency
    P->>L: May record a second time
    P-->>R: Success
    R-->>C: Success yet effect may be duplicated
```

**Retries do not equal idempotency.** For operations with side effects, require:

- Idempotency keys bound to actor, tenant, action type, and command content per policy.
- Server-side atomic storage of key outcomes with suitable retention.
- Classifying post-write timeouts as **outcome unknown** when proof is missing.
- Query/reconciliation mechanisms checking state before retrying.
- Bounded attempts, deadlines, backoff, and retry-storm controls.
- Never dropping validation/authorization during retry recovery.

### Circuit Breakers and Fallbacks

A policy wrapper might silently switch to `AllowAllPolicy` when the PDP fails. That is failing open and can be worse than an outage.

Fallbacks are acceptable only when **preserving or reducing privileges** per explicit policy: e.g., serving verified public resources, or using an unexpired last-known-good config for low-risk operations. Never treat dependency outages as justification to widen access.

## 10. Storage Abstractions: Signed URLs Are Access Capabilities

A `storage.share(file)` method can mean very different behaviors:

- Flipping the object to public.
- Returning a multi-day bearer signed URL.
- Sharing an unredacted original containing PII instead of a redacted copy.
- Using an IAM role able to read every bucket/tenant.
- Logging the full URL to logs or analytics.

Illustrative contract template:

```text
issue_download_capability(
    actor=verified_principal,
    object_ref=authorized_object,
    method="GET",
    audience="customer-portal",
    expires_in=short_lifetime
) -> scoped_capability
```

Applications must verify permission on **the exact object** before issuing capabilities, bound lifetime/HTTP method to need, and treat URLs like credentials. Anyone holding the URL can use it while the signature remains valid; marking an object "private" does not render an issued capability harmless.

## 11. Crypto/KMS Wrappers: Keys and Purposes Belong in the Security Contract

Names like `encrypt(data)`, `decrypt(blob)`, and `sign(payload)` hide:

- Which tenant, environment, and purpose the key belongs to?
- Does the caller hold `Decrypt`, `Sign`, or `GenerateDataKey` rights on that key?
- Are algorithm, nonce/IV, AAD, and key version used properly?
- Do signed bytes bind purpose, audience, resource, and context?
- Is there a fallback to a default key when KMS errors?
- Can plaintext DEKs or tokens enter logs/caches?

**Encryption does not replace authorization.** Successful decryption does not prove the user may view the resource. An HSM that never exports private keys can still have its **signing capability abused** if a worker is allowed to call `Sign` arbitrarily.

Abstractions should express purpose, such as `sign_approved_release_manifest(...)` or `decrypt_invoice_for_authorized_job(...)`, backed by IAM/KMS policies instead of granting system-wide `sign_anything(bytes)`.

### Never Roll Your Own Cryptography Wrappers

Use vetted libraries/SDKs with properly designed policies and configs. A custom wrapper must never disable certificate validation, omit authentication tags, misuse nonces, or accept algorithms from untrusted inputs without explicit policy.

## 12. Queue/Worker Abstractions: Messages Are Not Approvals

```python
# ANTI-PATTERN: job self-asserts permission via payload data.
def handle_job(message, db):
    if message.get("approved"):
        db.mark_paid(message["invoice_id"])
```

Messages can be replayed, modified, forged by producers, or sent from other workloads. "Sitting in an internal queue" is not a `PERMIT` decision.

Better design:

1. API verifies actor, tenant, action, and resource before creating an **authoritative job record**.
2. Message carries job ID and minimal routing metadata, never admin credentials.
3. Worker verifies workload identity, assignment, TTL, state, and scope from the record.
4. Data service/DB/storage **still enforces worker privileges** at the point of impact.
5. Retries and races are handled via leases/conditional updates/idempotency/outbox.
6. Audits distinguish originating actor, executing workload, and modified resource.

A generic `JobRunner.execute(message)` lacking those checks easily becomes an **out-of-policy maintenance path**.

## 13. Error Abstractions: Do Not Lose the Signals Needed to Fail Securely

A wrapper collapsing all failures into `ResourceNotFound` is easy to write yet erases critical states:

| Internal error | Meaning | Expected behavior |
|---|---|---|
| `DENY` | Policy explicitly forbids | Do not execute |
| `NOT_FOUND` | Object does not exist | Do not execute |
| `UNKNOWN` | Missing context or invalid decision | Grant no permission |
| `UNAVAILABLE` | Policy/identity service unreachable | Never turn into `PERMIT` |
| `CONFLICT` | State/version changed | Never drop preconditions to force success |
| `OUTCOME_UNKNOWN` | Timeout after an operation that may have committed | Reconcile/idempotency before retrying |
| `INTEGRITY_FAILURE` | Invalid signature/tag | Never consume forged data |
| `AUDIT_UNAVAILABLE` | Mandatory audit obligation unmet | Halt or use approved durable fallback |

**Client messages can be merged**, such as returning 404 for both unauthorized and missing resources to curb enumeration. However, audits/monitoring must separate internal causes for safe operations without leaking secrets.

## 14. Security Contract Template for Reviewing Abstractions

Before approving a high-privilege or sensitive-data abstraction, document:

| Contract item | What must be stated clearly |
|---|---|
| Purpose | Exact business or technical operation |
| Identity/caller | Who may call it; principal provenance; runtime role |
| Input trust | Which fields come from client, DB, IdP, or control plane |
| Preconditions | AuthN, AuthZ, tenant/resource, state, step-up |
| Side effects | DB, queues, object storage, secret reads, logging, audits |
| Postconditions | Returned data/fields, state changes, atomicity |
| Failure semantics | Deny, not found, unavailable, conflict, timeout |
| Freshness | TTL, policy version, revocation SLA, cache invalidation |
| Privilege | IAM, DB roles, KMS keys, network, trust domains |
| Audit | Actor, resource, outcome; fields requiring redaction |
| Versioning | Does upgrading SDK/library change defaults, retries, grants, or fields? |

### Illustrative Contract

```text
Operation: read_invoice_for_actor
Precondition:
  - principal authenticated by trusted adapter
  - requested invoice belongs to principal's authorized tenant
  - policy grants (principal, invoice:read, invoice)
  - audit dependency available when required by risk policy
Postcondition:
  - only approved fields returned as InvoiceView
  - no DB/queue/storage write side effect
Failure:
  - no valid PERMIT -> no sensitive payload
  - policy unavailable -> fail secure
  - wrong tenant/missing invoice -> no resource enumeration
```

You do not need lengthy docs for string-formatting helpers. Operations touching secrets, money, bulk exports, IAM, or account privileges require detailed contracts.

## 15. Python Example: A Use Case Exposing Explicit Read Preconditions

The following example covers a multi-tenant invoice app. HTTP/worker adapters must verify identity before constructing `Principal`. The use case returns only a projection of approved fields instead of the full ORM entity containing `internal_notes`.

```python
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class AccessRejected(Exception):
    """Unauthorized or out-of-scope resource."""


class SecurityDependencyUnavailable(Exception):
    """Unable to prove permission or mandatory audit failed."""


class Decision(Enum):
    PERMIT = "permit"
    DENY = "deny"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    authenticated: bool


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    tenant_id: str
    owner_id: str
    amount_minor: int
    customer_email: str
    internal_notes: str


@dataclass(frozen=True)
class InvoiceView:
    invoice_id: str
    amount_minor: int
    customer_email: str


class InvoiceRepository(Protocol):
    def get_for_tenant(
        self, *, tenant_id: str, invoice_id: str
    ) -> Invoice | None: ...


class ReadPolicy(Protocol):
    def decide(
        self, principal: Principal, invoice: Invoice
    ) -> Decision: ...


class AuditSink(Protocol):
    def record_read(
        self, *, user_id: str, tenant_id: str, invoice_id: str
    ) -> None: ...


class ReadInvoice:
    def __init__(
        self, repository: InvoiceRepository,
        policy: ReadPolicy,
        audit: AuditSink,
    ):
        self.repository = repository
        self.policy = policy
        self.audit = audit

    def execute(
        self, principal: Principal, invoice_id: str
    ) -> InvoiceView:
        if (
            not principal.authenticated
            or not principal.user_id
            or not principal.tenant_id
            or not invoice_id
        ):
            raise AccessRejected()

        # Scoped lookup, no fallback to admin DB.
        try:
            invoice = self.repository.get_for_tenant(
                tenant_id=principal.tenant_id,
                invoice_id=invoice_id,
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        # Extra defense in case the repository is misimplemented.
        if invoice is None or invoice.tenant_id != principal.tenant_id:
            raise AccessRejected()

        try:
            verdict = self.policy.decide(principal, invoice)
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        if verdict is not Decision.PERMIT:
            raise AccessRejected()

        # Assumes auditing is mandatory for this read.
        try:
            self.audit.record_read(
                user_id=principal.user_id,
                tenant_id=principal.tenant_id,
                invoice_id=invoice.invoice_id,
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        return InvoiceView(
            invoice_id=invoice.invoice_id,
            amount_minor=invoice.amount_minor,
            customer_email=invoice.customer_email,
        )
```

### 15.1. Security Contract Surfaced More Clearly

- `Principal` cannot be constructed from client JSON claiming `authenticated=True`; adapters must verify identity provenance.
- Repository receives a **verified** tenant and runs with scoped roles; the use case rechecks tenant.
- Policy evaluates **principal + specific invoice**, not generic roles.
- `DENY`, `UNKNOWN`, and dependency errors never turn into `PERMIT`.
- DTO exposes only permitted fields; never accidentally serializes `internal_notes`.
- Audit is mandatory here; code returns no data if auditing fails.
- Code-level ports **do not replace IAM/RLS**; DB identities and runtime tests remain necessary.

**Important limitations:** the snippet still loads invoice metadata before policy decides; for highly sensitive records, limit selected columns, DB roles, and scoping logic. This code also does not address distributed transactions, durable audit guarantees, revocation timing, timing side channels, or audit sink integrity. Each requires dedicated implementation design.

### 15.2. Negative Unit Tests for Scope, Policy, and Audit

```python
class FakeRepository:
    def __init__(self, invoice):
        self.invoice = invoice
        self.lookups = 0

    def get_for_tenant(self, *, tenant_id, invoice_id):
        self.lookups += 1
        # Intentionally skips tenant filtering to test defense in depth.
        return self.invoice


class FakePolicy:
    def __init__(self, decision, unavailable=False):
        self.decision = decision
        self.unavailable = unavailable
        self.calls = 0

    def decide(self, principal, invoice):
        self.calls += 1
        if self.unavailable:
            raise TimeoutError("policy unavailable")
        return self.decision


class MemoryAudit:
    def __init__(self, unavailable=False):
        self.events = []
        self.unavailable = unavailable

    def record_read(self, *, user_id, tenant_id, invoice_id):
        if self.unavailable:
            raise OSError("audit unavailable")
        self.events.append((user_id, tenant_id, invoice_id))


def fixture():
    invoice = Invoice(
        "inv-42", "tenant-a", "alice", 125000,
        "customer@example.test", "internal-only",
    )
    actor = Principal("alice", "tenant-a", True)
    return invoice, actor


def test_allowed_read_only_returns_approved_fields():
    invoice, actor = fixture()
    audit = MemoryAudit()
    result = ReadInvoice(
        FakeRepository(invoice),
        FakePolicy(Decision.PERMIT), audit
    ).execute(actor, "inv-42")
    assert result.invoice_id == "inv-42"
    assert result.amount_minor == 125000
    assert not hasattr(result, "internal_notes")
    assert audit.events == [("alice", "tenant-a", "inv-42")]


def test_cross_tenant_never_returns_data():
    invoice, _ = fixture()
    policy = FakePolicy(Decision.PERMIT)
    audit = MemoryAudit()
    actor = Principal("bob", "tenant-b", True)
    try:
        ReadInvoice(FakeRepository(invoice), policy, audit).execute(
            actor, "inv-42"
        )
        assert False, "Cross-tenant access should be rejected"
    except AccessRejected:
        pass
    assert policy.calls == 0
    assert audit.events == []


def test_denied_unknown_and_unavailable_never_return_data():
    invoice, actor = fixture()
    for decision, unavailable in (
        (Decision.DENY, False),
        (Decision.UNKNOWN, False),
        (Decision.PERMIT, True),
    ):
        audit = MemoryAudit()
        try:
            ReadInvoice(
                FakeRepository(invoice),
                FakePolicy(decision, unavailable),
                audit,
            ).execute(actor, "inv-42")
            assert False, "A valid PERMIT was not established"
        except (AccessRejected, SecurityDependencyUnavailable):
            pass
        assert audit.events == []


def test_audit_failure_prevents_result():
    invoice, actor = fixture()
    try:
        ReadInvoice(
            FakeRepository(invoice),
            FakePolicy(Decision.PERMIT),
            MemoryAudit(unavailable=True),
        ).execute(actor, "inv-42")
        assert False, "Audit is mandatory for this example"
    except SecurityDependencyUnavailable:
        pass
```

These are **logic unit tests**. They do not verify runtime DB account privileges, test worker/CLI paths, run real policies, or prove durable auditing. The fake repository intentionally omits filtering to verify the use case's defense-in-depth check—not to suggest skipping tenant filters in production.

## 16. Transactions and TOCTOU: Generic `save` Drops Atomic Preconditions

An `approve_invoice()` helper must never:

- Read `SUBMITTED` state and later call `save()` without checking version.
- Emit success events before DB commit and still return 200 on DB rollback.
- Retry on response timeouts without knowing whether the transaction committed.
- Drop tenant/status filters when zero rows update.

In SQL, once permissions are verified, updates can enforce preconditions atomically:

```sql
UPDATE invoices
SET status = 'APPROVED',
    approved_by = :verified_actor_id,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'SUBMITTED'
  AND version = :expected_version
  AND created_by <> :verified_actor_id
RETURNING id, version;
```

- Zero updated rows: treat as changed state/out of scope or conflict; never drop filters to force success.
- `verified_actor_id` and `verified_tenant_id` must come from verified sources, never arbitrary requests.
- To emit events, use **transactional outbox** or equivalent durability.
- When permissions can be revoked between check and commit, define fitting revocation semantics: at admission or at commit time.

**Interfaces do not replace transactions.** An `AuditSink.record()` call can fail after DB mutation; when auditing is mandatory, architecture must pick ordering, transactions, or durable queues guaranteeing that obligation.

## 17. Verifying Abstractions Across Source, Deployment, and Runtime

### 17.1. Source Review

- Are there helpers like `get_all`, `with_admin`, `ignore_scope`, `force`, `skip_auth`, or `return_true_on_error`?
- Do business modules import `admin_db`, root secrets, or unrestricted cloud SDKs?
- Do interfaces express actor/action/resource, version, timeouts, freshness, and error semantics?
- Can serializers lazy-load relations or expose new fields after SDK upgrades?
- Are retries scoped by operation type rather than applied blindly to everything including payments?
- Are there direct data writes from migrations/workers outside use cases?

### 17.2. Deployment Review

- What are the actual workload identities, DB roles, RLS rules, IAM/KMS policies, and secret mounts?
- Do allow policies accumulate into a broader effective scope than intended?
- Does any service hold `BYPASSRLS`, owner, account-wide `kms:Decrypt`, or `Sign` on every key?
- Is an `AUTH_DISABLED` config flag or `AllowAllPolicy` injected on error?
- Do backups, logs, metrics, caches, or diagnostic dumps hold secrets/PII?
- Do network boundaries permit calling backends directly while skipping the gateway?

### 17.3. Runtime Security Tests

- Use production-equivalent identities for low-privilege actors, tenant B, workers, and support.
- Test policy timeouts, DB failures, audit failures, KMS outages, races, and duplicate retries in isolated staging.
- Inspect side effects: DB rows/versions, queue events, signed URLs, storage objects, IAM state, and audits.
- Probe direct backend/worker/CLI paths instead of testing browsers alone.
- Measure privilege validity windows after revocation, policy updates, and cache invalidation.
- Diff artifacts/configs before and after deploys to catch default changes in abstractions.

### Code vs. Runtime Drift

```text
Source contract: get_for_tenant("tenant-a", "inv-42")
Expected DB identity: tenant-scoped invoice_reader
Observed in a hypothetical test: db_owner with BYPASSRLS
Other path: maintenance worker writes with direct SQL
Conclusion: source-level abstraction alone is insufficient
Action: reduce DB privilege, secure maintenance path, verify side effects
```

This is a **hypothetical scenario**, not test results from an existing system.

## 18. Test Matrix A01–A28

| ID | Scenario | Expected evidence |
|---|---|---|
| A01 | Auth helper trusts client-sent `X-User` | Never establishes verified principal |
| A02 | Direct backend call bypassing gateway | Backend/use case still verifies identity and permissions |
| A03 | Active session lacking `invoice:read` | Leaks no info or side effects |
| A04 | Tenant A knows tenant B's invoice ID | Reads/writes zero B data, including from cache |
| A05 | Repository runs as DB owner/`BYPASSRLS` | Flags overly broad runtime grants or verifies compensating controls |
| A06 | ORM raw SQL/bulk update skips global filter | Tests/DB policies prevent out-of-scope access |
| A07 | Serializer lazy-loads PII fields | Response/audit leaks no unauthorized fields |
| A08 | Generic `save` receives `tenant_id` or `is_admin` | No mass assignment of protected fields |
| A09 | Policy provider returns `DENY` | Action does not execute |
| A10 | Policy timeout/`UNKNOWN` | Never fails open; zero side effects |
| A11 | Cached `ALLOW` used post-revocation | Never exceeds designed revocation SLA |
| A12 | Cache key lacks action/tenant/resource | Never reuses decisions across scopes |
| A13 | DB commits yet response times out | Retries never duplicate side effects |
| A14 | KMS/circuit breaker fails | Never falls back to broad keys or privileges |
| A15 | Storage helper issues out-of-scope signed URL | Capabilities issued only for exact object, method, TTL |
| A16 | KMS Decrypt targets another tenant's key | IAM/key and data policies deny |
| A17 | Queue message has forged `approved=true` | Job record/assignment verified before execution |
| A18 | HTTP returns 403 after enqueueing | Side-effect test catches ordering bug |
| A19 | Mandatory audit unavailable | Never reports success when audit obligation fails |
| A20 | Two writers target one resource version | Conditional update prevents invalid state |
| A21 | Maintenance script calls generic DB outside use case | Privileged path has separate policy, identity, and audit |
| A22 | SDK upgrade changes retry/timeout/defaults | Contract tests catch semantic shifts |
| A23 | Serializer upgrade exposes extra fields | Field-level projection tests catch leaks |
| A24 | Deployment rollback after policy/IAM edits | Leaves no bypass flags, leaked credentials, or corrupt data |
| A25 | User allowed to view invoice cannot bulk-export | Export path enforces distinct action and scope |
| A26 | Job changes tenant/scope mid-execution | Assignment/lease and data permissions remain valid |
| A27 | Exception logs contain tokens, keys, or signed URLs | Redaction and leak-handling workflows hold |
| A28 | Only mocked repositories tested, skipping real DB grants | Integration tests run with runtime-equivalent identities |

### 18.1. Negative Tests Must Inspect Consequences

An HTTP `403` response can still be a FAIL if:

- The DB already updated out-of-tenant rows.
- The queue already received a payment command before policy returned `DENY`.
- A signed URL was generated and written to logs.
- Secrets were copied into an unprotected cache.
- Auditing was skipped while the operation succeeded.

Every test case must compare **before/after state**, effective privileges, failure timing, and downstream systems.

### 18.2. Evidence Recording Template

```text
TEST_ID: A13
ENVIRONMENT: isolated staging, synthetic transaction data
ACTOR: production-equivalent application service identity
COMMAND: create_payment with issued idempotency key
FAULT: response timeout after server records transaction
EXPECTED: retry creates no second transaction; reconcilable
OBSERVED: <fill in after running>
SIDE_EFFECT: <ledger rows, queue events, external test API calls>
POLICY_EVIDENCE: <verified actor/tenant/action>
RESULT: <PASS/FAIL>
OWNER: <assigned owner>
```

Record PASS only with actual evidence. Use official mocks/sandboxes for such tests—never trigger real transactions outside authorized bounds.

## 19. Practice Scenario: The SaaS `common-kit` Package

A team publishes a shared package for Customer, Support, Billing, Admin, and workers:

```text
get_current_user()           # missing token -> system-user
get_entity(type, id)         # no tenant filter
save_any_entity(data)        # persists every JSON field
check_permission(...)        # timeout -> True
with_cache(func, ttl=3600)   # keyed by user_id
retry(func, attempts=5)      # retries even write operations
share_object(key)            # 7-day signed URL
get_admin_db()               # connection with BYPASSRLS
```

Dashboards track only HTTP status codes without inspecting queues/DB on denied requests. Multiple teams assume this package was "security-reviewed once" and auto-upgrade versions.

### Analyzing Each Abstraction

| Abstraction | Hidden behavior | Fix |
|---|---|---|
| `get_current_user` | High-privilege default user when unauthenticated | Reject when unauthenticated; separate workload identities |
| `get_entity` | Reads wrong tenant/fields; broad DB role | Scoped repositories + object authorization + IAM/DB |
| `save_any_entity` | Mass assignment; bypasses workflow | Field allowlist DTOs and action-specific use cases |
| `check_permission` | Timeout becomes `PERMIT` | Fail secure; typed results/failures |
| `with_cache` | Omits action/resource/tenant and revocation | Full cache keys; TTL/invalidation per policy |
| `retry` | Duplicated side effects | Operation-classified retries, idempotency, reconciliation |
| `share_object` | Overly long-lived bearer capability | Scoped signed URLs with controlled expiry |
| `get_admin_db` | Bypasses all application layers | Remove from normal services; dedicated ops workflow |

### Architecture Remediation Plan

1. **Cut off dangerous privileges first:** remove `system-user` fallbacks, allow-on-timeout, and shared admin DBs; rotate/revoke credentials per procedure.
2. **Inventory entry points and side effects:** API, GraphQL, CLI, cron, queues, migrations, support/admin.
3. **Define security contracts** for each business use case.
4. **Refactor into ports/adapters:** verified principals, scoped repositories, explicit policies, and durable audit/outbox.
5. **Harden runtime:** DB roles, RLS where appropriate, IAM/KMS scopes, secrets, and network policies.
6. **Add negative tests:** cross-tenant, policy/cache failures, duplicate retries, direct backend paths, serializer leaks.
7. **Roll out observably:** behavior diffing, canaries, monitoring, rollbacks, and side-effect checks.
8. **Govern package versions:** review changes to defaults, failure semantics, response fields, and privileges; run contract tests in CI.

### Self-Check Questions

**1. Is an `@requires_auth` wrapper enough for `GET /invoice/{id}`?** No. Object, tenant, and action authorization plus bypass controls are still required.

**2. Cache is tenant-scoped yet lacks invalidation when permissions are revoked?** Unsafe. Revocation SLAs, TTLs, and versioning are still needed.

**3. Are retries on `GET` always safe?** Not automatically. Misdesigned routes can cause side effects, backend overload, or quota exhaustion; check true semantics.

**4. Can ORM global filters replace least-privilege DB roles?** No. Raw SQL, bulk ops, migrations, and owner rights can render filters ineffective.

**5. If an HSM never exports private keys, is a `sign()` helper guaranteed safe?** No. Callers allowed to sign can still sign unintended payloads without appropriate policies.

**6. Is renaming a method to `get_for_tenant` enough?** No. Verify trusted tenant provenance, query conditions, DB policies, and runtime tests.

## 20. Architecture Decision Record (ADR)

> **ADR-SEC-ABS-010 — Exposing Security Behavior in Abstractions**
>
> **Context:** Multiple teams share wrappers for identity, repositories, caches, retries, storage, and policies. Several wrappers have hidden fallbacks, stale caches, or overly broad credentials, leaving bypass paths invisible at the use-case layer.
>
> **Objective:** API consumers and reviewers must clearly see preconditions, identity, scope, freshness, side effects, and failure semantics; no abstraction may silently widen access or mutate state unexpectedly.
>
> **Options:** (A) Keep generic helpers and tribal documentation; (B) Define explicit security contracts and resource/permission-bound operations; (C) Isolate full infrastructure/services per use case.
>
> **Decision:** Choose B; consider C when threat models demand strict isolation. Remove `allow-on-timeout`, full-privilege `admin_db`, and `save_any_entity` from sensitive paths.
>
> **Design:** Authentication adapters construct verified principals; application use cases verify action/resource; repositories enforce tenant/version bounds; DB IAM/RLS provide defense in depth; retry/cache/storage/KMS carry explicit scope, TTL, error, and side-effect contracts.
>
> **Failure modes:** Without a valid `PERMIT`, trigger zero sensitive effects. If mandatory audit fails, never return success. Post-write timeouts classify as outcome unknown; never blindly retry.
>
> **Trade-offs:** More interfaces/tests and less generic-helper convenience; gained explicit safe behavior, easier reviews, and fewer regressions across SDK/infrastructure upgrades.
>
> **Evidence:** Tests A01–A28, runtime IAM/DB checks, direct-path probing, policy/cache/audit/queue fault injection, idempotency and field-projection tests.
>
> **Residual risks:** Miswiring, overly broad credentials, out-of-sync policy caches, library default shifts, collusion, and uninventoried maintenance paths. Assigned owners and change-triggered review schedule.

## 21. Pre-Implementation Checklist

- [ ] Inventoried all abstractions touching authentication, authorization, data, secrets, queues, transactions, caches, and retries.
- [ ] Every operation specifies caller, identity, action, resource, tenant, environment, and required permissions.
- [ ] Separated client-asserted data from authoritative principals/policies.
- [ ] Eliminated default `system-user`, `skip_auth` flags, or client-supplied `is_admin` escalations.
- [ ] Gateway authentication never substitutes for backend object authorization.
- [ ] Repositories/ORMs checked for tenant scoping across reads, bulk updates, lazy-loading, and raw SQL.
- [ ] DB roles, RLS, IAM, KMS key policies, and secret mounts verified under real runtime identities.
- [ ] Disallowed generic `save` mass-assigning admin fields or skipping workflow states.
- [ ] Response DTOs/serializers return only approved fields; logs/traces omit tokens, keys, and signed URLs.
- [ ] Policy wrappers distinguish `PERMIT`, `DENY`, `UNKNOWN`, and `UNAVAILABLE`; never fail open.
- [ ] Cache keys include security context; TTL, versioning, and invalidation satisfy revocation requirements.
- [ ] Retries evaluate idempotency, deadlines, backoff, timeouts, and side effects; no blanket rule across all actions.
- [ ] Storage capabilities bind object/method/scope/TTL; revocation supported where needed.
- [ ] Crypto/KMS wrappers grant no broad signing/decryption rights and use no default fallback secrets.
- [ ] Workers/queues verify authoritative job records and assignments instead of trusting self-asserted `approved=true`.
- [ ] Error handling preserves internal semantics while keeping external errors non-enumerating.
- [ ] Data updates enforce state/version/tenant preconditions, transactions, TOCTOU, and idempotency.
- [ ] Mandatory audits persist durably per requirements; failure prevents untracked success.
- [ ] HTTP, workers, GraphQL, CLI, admin paths, and crons share equivalent policy tests or approved exception flows.
- [ ] Negative tests check DB/queue/storage/cache/IAM side effects, not just HTTP status codes.
- [ ] Contract tests catch behavioral shifts when upgrading SDKs, serializers, ORMs, policy providers, or cache/retry libraries.
- [ ] Deployment diffs inspect feature flags, credentials, networks, secret mounts, and new bypass paths.
- [ ] Tests use authorized environments, synthetic data, and real evidence—never self-asserted PASS.
- [ ] ADR documents owner, failure modes, rollback plan, and review triggers on abstraction changes.

**Remember:** Good abstractions do not have to expose every SQL query or cloud API call. They must clarify **what determines safety**: who may do what on which resource, with which privileges, producing which side effects, and what happens when failures occur. Whenever security behavior hides behind generic helpers, implicit caches, automatic retries, or overly broad runtime credentials, architectures easily open policy bypass paths. Design clear contracts, enforce at authoritative boundaries, and verify real behavior prior to implementation.
