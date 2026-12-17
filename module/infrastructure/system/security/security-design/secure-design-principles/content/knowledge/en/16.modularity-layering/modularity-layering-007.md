# Controlling Dependency Direction

## Learning Objectives

After this lesson, you will be able to:

1. Explain **dependency direction** between modules/layers and its role in secure system design.
2. Distinguish **source-code dependencies**, **runtime call flows**, **data flows**, and **trust/authority direction**, avoiding conflating them in architecture diagrams.
3. Apply **dependency inversion**, interfaces/ports, adapters, and a composition root so business logic and security policies do not hard-couple to frameworks, databases, or external tools.
4. Spot dependency cycles, paths bypassing use cases, over-privileged shared modules, and inversions of trust control.
5. Design enforcement of authentication, authorization, validation, transactions, and auditing at appropriate boundaries without creating "shortcuts" across layers.
6. Write architecture tests and security tests to detect misdirected imports, unauthorized data access, policy service failures, race conditions, and risky dependency changes.

## 1. Why Is Dependency Direction a Security Concern?

In any system, components depend on one another: controllers call services, services access repositories, workers call queues, and business libraries use frameworks. The critical question is **which component is permitted to know about and decide on behalf of which component**.

Suppose a payment service enforces "refund only when the transaction is authorized, matches the tenant, and stays within limits." If this logic lives in an HTTP controller and an ops script writes directly to the database, the script **bypasses** the policy. If the business module imports a cloud SDK, reads a `DISABLE_AUTH` environment variable, or accepts a web framework request object, verifying and proving the policy's correctness becomes far harder.

**Controlling dependency direction** establishes the rule: stable modules holding **core business/security rules** should not be forced to know volatile or less-trusted external implementation details. Those outer details depend on **contracts** defined by the inner core.

> **Guiding invariant:** changes to transport, database, cloud provider, or UI **must never silently alter authorization policies or safety conditions** of a business operation.

This complements **least privilege**, **secure defaults**, **defense in depth**, **complete mediation**, **non-bypassability**, and **fail secure**. Still, **correct dependency direction does not automatically make code secure**: runtime privileges, data boundaries, and real checks must still be verified separately.

## 2. Types of "Direction" That Must Be Distinguished

A common mistake during architecture reviews is seeing an arrow "Service → Database" and concluding the business layer must import the database library. In reality, multiple distinct relationships exist:

| Relationship | Meaning | Example | Security question |
|---|---|---|---|
| **Source-code dependency** (*compile/import dependency*) | Which module imports types, functions, or packages from which module? | `infrastructure/postgres.py` imports `InvoiceRepository` protocol | Does swapping the DB force editing core policy? |
| **Runtime call** | Which component invokes behavior at execution time? | `ApproveInvoice` calls `repository.save` via port | Are adapter results treated as absolute authority? |
| **Data flow** | From which source to which destination does data travel? | HTTP → use case → DB/outbox | Where is untrusted data verified? |
| **Trust direction** | Who is trusted to assert identity, conditions, or decisions? | Identity provider/Policy Engine → application | Who has authority to say "allowed"? Can it be spoofed? |
| **Execution authority direction** | Which credential can actually read/write or mutate real state? | Worker role may only write job outputs | Can an adapter holding DB owner rights bypass all conditions? |
| **Deployment/governance direction** | Who can alter modules, policies, runtime configs, and artifacts? | CI/CD deploys code after review | Is there a path to alter policy and deploy unchecked? |

A system can have **source dependencies pointing inward** while **runtime calls go outward** through interfaces. This is not a contradiction; it is the exact purpose of **dependency inversion**.

## 3. Recommended Layers and Dependency Rules

Consider an invoice-processing application with four conceptual layers:

- **Domain/core:** entities, values, invoice invariant rules; pure logic free of HTTP, ORM, or cloud SDK dependencies.
- **Application/use case:** orchestrates actions like `ApproveInvoice`, `ExportInvoice`; receives verified principal, calls permission policies and data ports.
- **Adapters/interfaces:** HTTP controllers, CLIs, queue consumers, GraphQL resolvers; translate protocols and obtain identity from trusted sources.
- **Infrastructure:** PostgreSQL/ORM, Redis, cloud object storage, policy providers, audit/outbox implementations.

One import-direction layout:

```mermaid
flowchart TD
    WEB["HTTP adapter / CLI / Worker consumer"] --> APP["Application use cases"]
    APP --> DOM["Domain invariants / entities"]
    APP --> PORT["Inner ports / interfaces"]
    INF["DB, queue, policy, audit adapters"] --> PORT
    INF --> DOM
    BOOT["Composition root / bootstrap"] --> WEB
    BOOT --> APP
    BOOT --> INF
```

**Arrows in the diagram indicate source-code dependency direction**, not that services transmit data along those exact arrows at runtime. Application calls the `InvoiceRepository` interface; at runtime the executing instance is `PostgresInvoiceRepository`. Yet the use-case file **never imports** `psycopg`, `SQLAlchemy`, or PostgreSQL-specific classes.

### 3.1. The Dependency Rule

A rule widely used in layered/hexagonal architecture is:

> **Source-code dependencies point inward toward core policy or abstractions controlled by inner layers.**

Projects do not all need identical folder names. What must be preserved is **intentional dependency direction** that is easy to test and hard to erode silently.

| Component | Allowed to depend on by design | What to avoid |
|---|---|---|
| Domain | Necessary pure libraries, value objects, domain contracts | HTTP requests, controllers, ORM entities, DB sessions, cloud SDKs, secret managers |
| Application | Domain, policy abstractions, repository/outbox ports | Controllers, framework responses, PostgreSQL sessions, Redis clients, global "admin override" functions |
| HTTP/CLI/queue adapter | Application DTOs/use cases, needed protocol libraries | Re-implementing approval rules, updating tables directly outside use cases |
| Infrastructure adapter | Port/application contracts and infrastructure libraries | Self-granting business permissions or creating unpolicied workflows |
| Composition root | Concrete modules for wiring | Becoming a runtime decision point driven by user input |

**Note:** a domain layer can hold pure business policies, whereas checking external IAM/PDPs usually requires application orchestration through a port. Never turn "domain does not import HTTP" into "domain performs all authentication, network policy, and auditing."

### 3.2. Which Side Owns the Interface?

Place the interface in the module **needing the capability**, not necessarily the module providing the implementation. For example, `ApproveInvoice` needs `find_approval_target` and `approve_if_unchanged`, so application defines `InvoiceRepository` as a port. The PostgreSQL adapter imports and implements this port.

If application must import `PostgresRepository` just to call a method, the adapter has dragged infrastructure details into orchestration. As a result, security tests might need a live database or web framework merely to verify an authorization rule.

## 4. Distinguishing Import Direction from Actual Call Paths

```mermaid
sequenceDiagram
    participant C as HTTP / Worker adapter
    participant U as Application use case
    participant P as Authorization port
    participant R as Repository port
    participant DB as PostgreSQL adapter / DB
    C->>U: ApproveInvoice(principal, invoice_id)
    U->>R: load_target(tenant, id)
    R->>DB: Runtime dispatch to implementation
    DB-->>U: Target snapshot
    U->>P: can_approve(principal, target)?
    P-->>U: PERMIT / DENY / error
    alt PERMIT and invariants hold
        U->>R: approve_if_unchanged(version)
        R->>DB: Conditional update in transaction
        DB-->>U: Updated / conflict
    else DENY or check failed
        U-->>C: Produce no side effects
    end
```

Runtime calls can travel from core outward to infrastructure **through abstractions**. Conversely, an infrastructure adapter can invoke callbacks/use cases within contract bounds without creating an import cycle. What needs control is **who defines the contract** and **where permissions are decided**, rather than forbidding all bidirectional runtime calls.

Note: this sequence diagram illustrates interfaces. In real code, a repository port is typically implemented directly by an adapter, so the arrow `Repository port → PostgreSQL adapter` is **in-process dispatch to the injected implementation**, not a mandatory network call to a separate "port" service.

## 5. Dependency Direction and Trust Boundaries

Clean import rules do not automatically verify data sources. Completely independent trust boundaries still exist:

| Boundary | What may arrive from untrusted side | Responsible component |
|---|---|---|
| Browser/API | `tenant_id`, `role`, `is_admin`, `resource_id`, update fields | Adapter verifies token/identity source; use case checks permission against real resource |
| Gateway → backend | Forged identity headers or requests bypassing gateway | Backend authenticates trusted context rather than accepting arbitrary client headers |
| Queue → worker | Job ID, `approved=true`, sender-chosen tenant | Worker adapter and use case verify authoritative job record |
| Application → DB | Query parameters or schema mutations | Repository scopes queries from trusted sources; DB role/RLS enforces policy |
| Application → policy provider | `PERMIT`, `DENY`, timeouts, missing attributes | Application proceeds only on valid permit; failures never become allow |
| CI/CD → runtime | Artifacts and configs altering auth/policy | Protected deployments, permission reviews, admission/audit, and post-deploy tests |

**Never import an arbitrary `UserContext` from a controller and trust its `role` field.** Inner layers should receive a `Principal` type created by an authentication adapter from server-side proof, with an explicit provenance contract. Even so, type hints cannot enforce runtime provenance: protect and test how that object is constructed at runtime.

## 6. Anti-Patterns: Inverted Dependencies and Security Shortcuts

### 6.1. Domain Importing a Web Framework

```python
# ANTI-PATTERN: not a recommended architecture.
from flask import request

def approve_invoice(invoice):
    if request.headers.get("X-Admin") == "true":
        invoice.status = "APPROVED"
```

The flaw here is not just importing Flask inside the domain; the logic also treats a caller-controlled header as authorization. When CLI or queue consumers are added, another path may omit the header and behave inconsistently. The more the domain depends on web frameworks, the harder it becomes to prove use cases work securely across all entry points.

### 6.2. Controller Directly Calling Database and Bypassing Use Case

```python
# ANTI-PATTERN: operational endpoint bypasses business policy.
def admin_force_approve(db, invoice_id):
    db.execute(
        "UPDATE invoices SET status = 'APPROVED' WHERE id = :id",
        {"id": invoice_id},
    )
```

A properly authorized use case cannot protect this path. **HTTP, worker, CLI, admin console, and scheduled job** paths producing the same effect should share common policies/invariants or use a dedicated, explicitly designed exception process rather than ad-hoc "force" branches.

### 6.3. Service Locator and Hidden Dependencies

```python
# ANTI-PATTERN: core pulls privileged services at runtime.
def export_invoice(invoice_id):
    db = GlobalContainer.get("admin_db")
    return db.fetch_all(invoice_id)
```

A global registry obscures which privileges a module actually receives; a config tweak can silently route normal processing onto an admin database. **Constructor injection** and narrow interfaces make dependencies reviewable, though the identity and privilege scope of injected instances must still be checked.

### 6.4. Dependency Cycles

```text
web -> application -> infrastructure -> web
```

When infrastructure imports the controller to check "who is admin", and the controller imports infrastructure to hit the DB, policy couples to web configuration and bypass paths appear easily. Cycles make it hard to isolate changes in tests, deployments, and reviews.

### 6.5. Shared Utilities Containing Privileges

A widely used `common-utils` package housing `get_admin_db()`, `skip_auth_for_internal()`, `sign_any_token()`, or shared cloud credentials acts as a **broad privilege-sharing mechanism**. Splitting modules helps nothing if every module can import special capabilities. Control **dependencies and privileges**, not just package names.

## 7. Redesigning with Ports and Adapters

End-to-end example: a multi-tenant SaaS allowing invoice approval. Invariants:

- Only authenticated identities may execute operations.
- Users must hold `invoice:approve` on **the specific invoice**.
- No cross-tenant approvals, and no self-approval of invoices one created when policy requires separation of duties.
- Only invoices in `SUBMITTED` state may be approved.
- Two concurrent requests cannot both approve the same version.
- When an authorization decision cannot be obtained, produce zero side effects.

### 7.1. Application-Layer Contracts

Interfaces express only **permitted capability requests**, never exposing raw SQL or HTTP clients.

```python
# secureapp/application/approve_invoice.py — conceptual example.
from dataclasses import dataclass
from typing import Protocol


class PermissionDenied(Exception):
    pass


class AuthorizationUnavailable(Exception):
    pass


class ApprovalConflict(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    authenticated: bool


@dataclass(frozen=True)
class ApprovalTarget:
    invoice_id: str
    tenant_id: str
    created_by: str
    status: str
    version: int


class InvoiceRepository(Protocol):
    def find_target(
        self, tenant_id: str, invoice_id: str
    ) -> ApprovalTarget | None: ...

    def approve_if_unchanged(
        self, *, tenant_id: str, invoice_id: str,
        expected_version: int, actor_id: str
    ) -> bool: ...


class ApprovalPolicy(Protocol):
    def may_approve(
        self, principal: Principal, target: ApprovalTarget
    ) -> bool: ...


class ApproveInvoice:
    def __init__(
        self, repository: InvoiceRepository, policy: ApprovalPolicy
    ):
        self._repository = repository
        self._policy = policy

    def execute(self, principal: Principal, invoice_id: str) -> None:
        if not principal.authenticated or not principal.user_id:
            raise PermissionDenied()
        if not principal.tenant_id or not invoice_id:
            raise PermissionDenied()

        # Query minimal metadata within verified tenant.
        target = self._repository.find_target(
            principal.tenant_id, invoice_id
        )
        if target is None or target.tenant_id != principal.tenant_id:
            raise PermissionDenied()

        # Business invariants cannot be skipped in CLI/worker.
        if target.created_by == principal.user_id:
            raise PermissionDenied()
        if target.status != "SUBMITTED":
            raise PermissionDenied()

        # False/None/indeterminate != permit.
        permitted = self._policy.may_approve(principal, target)
        if permitted is not True:
            raise PermissionDenied()

        # Repository executes conditional UPDATE with tenant/version.
        updated = self._repository.approve_if_unchanged(
            tenant_id=principal.tenant_id,
            invoice_id=target.invoice_id,
            expected_version=target.version,
            actor_id=principal.user_id,
        )
        if not updated:
            raise ApprovalConflict()
```

Here `ApproveInvoice` knows only **ports**, never importing PostgreSQL, API gateway, or HTTP layers. `Principal` must be produced by an authentication adapter; **never pass `authenticated=True` from client JSON**.

**Important:** this example is intentionally concise to illustrate dependency direction. Production requires transactions, durable auditing, granular data policies, anti-race protections when external permissions revoke, monetary rules, idempotency, and adapter error handling; do not treat this snippet as complete production code.

### 7.2. Infrastructure Adapters Implement Ports Without Holding Business Authority

The PostgreSQL adapter can implement the update via a conditional query:

```sql
UPDATE invoices
SET status = 'APPROVED',
    approved_by = :trusted_actor_id,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'SUBMITTED'
  AND version = :expected_version
  AND created_by <> :trusted_actor_id
RETURNING id;
```

Placeholders are safely bound. The adapter must guarantee callers cannot arbitrarily supply `:trusted_actor_id` and `:trusted_tenant_id` outside the verified principal flow. If zero rows update, the use case raises a conflict; **never retry with a less restrictive query** "to make it succeed."

The database layer can add role limits, Row-Level Security where suitable, and audit/outbox records. Yet the adapter must not decide `is_admin` from a client parameter and drop tenant checks. Final authorization authority must have a clear owner.

### 7.3. Policy Providers Are Also Adapters

An `ApprovalPolicy` may be implemented by a local policy library or an authoritative PDP service. If the policy service times out, the adapter can raise `AuthorizationUnavailable`. The use case must not catch that exception and flip it to `True`.

Policies may depend on action, target, approver, group membership, expiration, and state. Defining a clear **policy port API** allows swapping implementations without altering `PERMIT`/`DENY` semantics.

### 7.4. Composition Root Wires Adapters and Use Cases

```python
# secureapp/bootstrap.py — illustrates binding implementations to ports.
# PostgresInvoiceRepository, RemoteApprovalPolicy, and HttpController belong
# to outer modules and are named here only for illustration.
repository = PostgresInvoiceRepository(db_connection)
policy = RemoteApprovalPolicy(policy_client)
use_case = ApproveInvoice(repository, policy)
controller = HttpController(use_case, verified_identity_provider)
```

The **composition root** is allowed to know both inner and outer layers. It must be protected from user input and must not allow arbitrary special privilege wiring:

```python
# ANTI-PATTERN: never let clients control security wiring.
policy = AllowAllPolicy() if request.args.get("debug") else RealPolicy()
```

In real systems, runtime configurations affecting policies, service accounts, or dependencies must be governed and reviewed. Dependency inversion **does not automatically stop an operator from injecting `AllowAllPolicy`**.

## 8. Testing Use Cases Without Real Infrastructure

Depending on ports allows verifying **security invariants** using lightweight fakes without needing Redis/DB/containers.

```python
class FakeRepository:
    def __init__(self, target: ApprovalTarget | None):
        self.target = target
        self.writes = 0

    def find_target(
        self, tenant_id: str, invoice_id: str
    ) -> ApprovalTarget | None:
        if (
            self.target is None
            or self.target.tenant_id != tenant_id
            or self.target.invoice_id != invoice_id
        ):
            return None
        return self.target

    def approve_if_unchanged(
        self, *, tenant_id: str, invoice_id: str,
        expected_version: int, actor_id: str
    ) -> bool:
        t = self.target
        if (
            t is None or t.tenant_id != tenant_id
            or t.invoice_id != invoice_id
            or t.version != expected_version
            or t.status != "SUBMITTED"
            or t.created_by == actor_id
        ):
            return False
        self.writes += 1
        self.target = ApprovalTarget(
            t.invoice_id, t.tenant_id, t.created_by,
            "APPROVED", t.version + 1
        )
        return True


class FakePolicy:
    def __init__(self, allowed: bool, unavailable: bool = False):
        self.allowed = allowed
        self.unavailable = unavailable

    def may_approve(
        self, principal: Principal, target: ApprovalTarget
    ) -> bool:
        if self.unavailable:
            raise AuthorizationUnavailable()
        return self.allowed


def test_authorized_approval_updates_once():
    repo = FakeRepository(
        ApprovalTarget("inv-1", "tenant-a", "maker", "SUBMITTED", 3)
    )
    use_case = ApproveInvoice(repo, FakePolicy(True))
    use_case.execute(Principal("approver", "tenant-a", True), "inv-1")
    assert repo.writes == 1
    assert repo.target is not None and repo.target.status == "APPROVED"


def test_denied_or_unavailable_policy_never_writes():
    for policy in (FakePolicy(False), FakePolicy(True, unavailable=True)):
        repo = FakeRepository(
            ApprovalTarget("inv-1", "tenant-a", "maker", "SUBMITTED", 3)
        )
        try:
            ApproveInvoice(repo, policy).execute(
                Principal("approver", "tenant-a", True), "inv-1"
            )
            assert False, "Must reject denied/unavailable authorization"
        except (PermissionDenied, AuthorizationUnavailable):
            pass
        assert repo.writes == 0


def test_cross_tenant_and_self_approval_are_blocked():
    for target, actor in (
        (
            ApprovalTarget("inv-1", "tenant-b", "maker", "SUBMITTED", 3),
            Principal("approver", "tenant-a", True),
        ),
        (
            ApprovalTarget("inv-1", "tenant-a", "maker", "SUBMITTED", 3),
            Principal("maker", "tenant-a", True),
        ),
    ):
        repo = FakeRepository(target)
        try:
            ApproveInvoice(repo, FakePolicy(True)).execute(actor, "inv-1")
            assert False, "Must not approve outside authorization boundary"
        except PermissionDenied:
            pass
        assert repo.writes == 0
```

Unit tests make policy review easier, yet **do not prove** HTTP/queue adapters always construct principals from trusted sources, real repositories keep all filters, database roles are bounded, or every entry point invokes the use case. Add integration tests and architecture checks.

## 9. Dependency Direction Must Not Create Bypass Paths

A system can have clean code layering while retaining overly broad runtime privileges. Examples:

- `HttpController` calls the use case properly, yet `AdminController` runs `db.execute` directly.
- `ReportWorker` calls APIs via standard ports, yet keeps a separate `root_db` connection for debugging.
- The data adapter implements the right interface, yet its DB account holds unnecessary `BYPASSRLS`.
- Policy adapter returns `True` on timeout to avoid disruption.
- `bootstrap.py` reads uncontrolled request settings or `SKIP_SECURITY` variables.

To prevent this, define **the single approved path** to each side effect; invoke use cases and policies on normal paths, while constraining direct writes via IAM/DB permissions. Genuine emergency operations needing elevated access require **dedicated policies, subjects, scope, expiration, auditing, and post-review**—not a secret import or flag.

### 9.1. Complete Mediation at the Right Layer

Do not put all authorization in UI, gateway, or controllers. Those places can perform early checks to save resources, yet **application use cases still need action- and object-level checks**. For sensitive data, database policies or storage capabilities provide an extra layer of protection.

### 9.2. Fail Secure When Adapters Fail

Adapters may return `DENY`, `UNKNOWN`, `UNAVAILABLE`. Application proceeds with sensitive operations only upon receiving a valid `PERMIT`. Never reuse expired policy decisions or turn timeouts into `allow`.

### 9.3. Transactions and TOCTOU

Authorization may be valid when a request starts, yet permissions or resource state change before the write occurs. Repositories should use **conditional updates** and transactions matching required invariants across version, state, and tenant; when permissions come from an independent store, define timing semantics for revocation.

### 9.4. Auditing and Transactions

Never emit an "approved" event before updating the DB, or update the DB while mandatory audit evidence can be lost silently. When durability between database and events is required, consider a **transactional outbox** or equivalent mechanism. Execution must assign clear responsibility for audit and postconditions; interfaces are contracts, not transaction substitutes.

## 10. Detecting and Eliminating Dependency Cycles

In a directed module graph, a cycle exists when a path leads from a module back to itself, e.g.:

```mermaid
flowchart LR
    A["web"] --> B["application"]
    B --> C["infrastructure"]
    C --> A
```

Common consequences:

- Cannot test use cases without starting infrastructure.
- Editing policy forces router/ORM edits, easily breaking controls across entry points.
- A "shared module" accumulates infrastructure access and granting power.
- Inverted dependencies mask that the core is trusting data from less-trusted sources.
- Deploying an adapter swap unpredictably breaks business logic.

**A cycle does not automatically equal a vulnerability**, yet it is an architectural warning sign needing resolution. When cycles involve authentication, authorization, secrets, account/admin, or database modules, review priority is higher.

### 10.1. Breaking Cycles Intentionally

1. Identify the **exact capability** needed by the inner module—for example `load_invoice`, not the entire `SqlSession`.
2. Define a small port in the consuming module or a stable contracts module.
3. Move implementation details to an outer adapter.
4. Move wiring to the composition root; never let the domain look up global services.
5. Trim data coupling with pure DTOs/value objects instead of passing framework requests or ORM entities across every layer.
6. Re-verify execution privileges: a small interface backed by an adapter with full-admin credentials is still insufficient.

### 10.2. Should You Create a `shared` Package?

Place in `shared` only **stable, low-privilege** concepts, such as common value types with clear contracts. Avoid a shared package containing:

- Session/cookie parsers tied to a specific framework imported by every module.
- `isAdmin` rules unaware of tenant and resource.
- Full-privilege database clients, secret manager root tokens.
- `retry_without_auth` helpers or default `allow` configurations.

A package shared widely creates **a common mechanism with a huge blast radius**. This is where modularity/layering meets **least common mechanism**.

## 11. Enforcing Dependency Rules via Static Tests

Architecture rules should be **automated**, not left on slides:

```text
domain         -> cannot import application/interfaces/infrastructure
application    -> cannot import interfaces/infrastructure
interfaces     -> may import application and domain
infrastructure -> may import application ports and domain
bootstrap      -> may import both inner and outer layers for wiring
```

### 11.1. Python Import Checking Example

The illustrative script below uses `ast` to detect policy-violating **direct imports** for a package named `secureapp`. Run in the target repository after adjusting to actual structure; do not treat it as a universal multi-language solution.

```python
# tests/architecture/test_dependency_direction.py
import ast
from pathlib import Path

ROOT = Path("secureapp")
FORBIDDEN = {
    "domain": ("application", "interfaces", "infrastructure"),
    "application": ("interfaces", "infrastructure"),
}


def imported_modules(path: Path):
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    # Example: secureapp/application/invoice.py has package secureapp.application.
    package = ["secureapp", *path.relative_to(ROOT).parts[:-1]]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                # level=1: current package; level=2: parent package.
                keep = max(0, len(package) - (node.level - 1))
                base = package[:keep]
            else:
                base = []
            if node.module:
                base.extend(node.module.split("."))
            if base:
                yield ".".join(base)
                for alias in node.names:
                    if alias.name != "*":
                        yield ".".join([*base, alias.name])


def test_source_dependencies_point_inward():
    violations = []
    for layer, blocked_layers in FORBIDDEN.items():
        for path in (ROOT / layer).rglob("*.py"):
            for imported in imported_modules(path):
                for forbidden in blocked_layers:
                    name = f"secureapp.{forbidden}"
                    if imported == name or imported.startswith(name + "."):
                        violations.append(
                            f"{path}: {layer} imports {imported}"
                        )
    assert not violations, "\n".join(violations)
```

Limitations of this check:

- Inspects only `import`/`from ... import ...` visible to AST; misses dynamic imports, reflection, monkey-patching, or configuration-driven injection.
- May require special handling for `__init__.py`, aliases/re-exports, generated code, namespace packages, and transitive dependencies.
- Does not verify runtime permissions, policy bugs, IAM, or direct DB access paths that omit forbidden module imports.
- Rules should run on **real code** in CI with explicit exception reviews; never cite this example as an executed command or passing result.

Other ecosystems can use import-graph analyzers, project references, or package dependency rules. The principle remains identical: **source structure checks and runtime behavior verification are two distinct layers of evidence**.

### 11.2. Checking Cycles and Central Components

Beyond import direction, construct a module/package-level dependency graph and look for:

- **Strongly connected components** containing more than one module (cycles).
- Inner modules importing disallowed frameworks/ORMs/SDKs.
- A `common` package with massive fan-in, especially holding secrets, DB clients, or policy helpers.
- New adapters calling DB/queue/storage with high privileges without use cases.
- New config/deployment permissions altering trust boundaries.

Catching cycles with build tools does not prove policies are right, but prevents architectural assumptions from **eroding over repeated code edits**.

## 12. Runtime Security: Proper Dependency Direction Can Still Have Wrong Permissions

Suppose `ApproveInvoice` depends only on the `InvoiceRepository` port, yet the adapter implements:

```python
# ANTI-PATTERN: adapter violates scope contract.
def find_target(self, tenant_id, invoice_id):
    return self.admin_db.find_invoice_by_id(invoice_id)
```

If repository code drops the tenant filter and its underlying method can read all invoices, the application may receive an out-of-scope target. Having the application check `target.tenant_id` acts as one defense layer, yet the design must also verify:

- Per-service-account DB permissions, avoiding routine owner/superuser accounts.
- Queries mandating tenant and resource filters; PostgreSQL RLS where appropriate and tested with the real app role.
- Data access paths for workers, CLIs, and legacy endpoints.
- Bulk/export operations verifying permissions across **the full resource set**, not just one sample ID.
- Metadata fields and search results that could leak info.

**An abstraction is not an IAM barrier.** It preserves structure and testability; execution privileges remain governed by tokens, networks, databases, policies, and runtime code.

### 12.1. Direct Backend Access

The gateway may block unauthenticated users, yet if workers or internal pods call the backend directly, gateway authorization logic is skipped. Backends/use cases must verify identity and permissions per inter-service trust agreements rather than trusting all internal traffic.

### 12.2. Workers and Queues

A queue consumer is **another inbound adapter**. It must turn verified job records into use-case inputs rather than treating `approved=true` in a message as the final decision. Workers have distinct identities and permissions; they lack permission to edit policy tables or modify out-of-scope jobs.

### 12.3. Databases and Stored Procedures

Stored procedures can encapsulate atomic conditions, yet a `force_approve(id)` procedure running under owner rights with `EXECUTE` granted to everyone becomes a bypass path. Audit `EXECUTE` grants, `SECURITY DEFINER` semantics, inputs, DB policies, and monitoring.

### 12.4. Dependencies on External Services

When applications depend on external authentication libraries, policy providers, or key services, define **failure modes** and trust contracts. Swapping providers must never turn `timeout` into `PERMIT`, skip signature verification, or accept default credentials.

## 13. Trade-Offs in Layered Design

| Choice | Benefits | Risks/conditions |
|---|---|---|
| Layered monolith, clear ports | Easy import control, low network overhead, independent tests | Prone to direct imports or overly shared DB credentials without guardrails |
| Bounded-context microservices | Separates deployment, identity, and data by domain when well designed | Adds network/APIs, service-to-service identity, distributed failure modes |
| Dependency inversion + DI | Swappable adapters, fake-based policy tests, source-direction control | Mis-wiring or injecting fake `allow-all` in production creates risk |
| Centralized gateway authz | Easy to apply common ingress controls | Direct backend calls can bypass; insufficient for object permissions |
| DB RLS and application policy | Defense in depth for tenants/objects when policies are right | RLS bypass by owner/roles, untrusted tenant context, operational complexity |
| Central policy service | Consistent decision governance, clear audit | Latency, availability, stale cache, and dependency failures |
| Shared generic repository | Less boilerplate, convenient CRUD | Easily exposes full-privilege queries, mass assignment, missing resource filters |

**Layers are not the end goal.** The goal is policies independent enough to test, dangerous operations without bypasses, and technology changes that cannot silently alter system permissions.

### 13.1. Are More Layers Always Safer?

No. Empty abstractions obscure call paths without improving protection. A small codebase with clear domain/use-case/adapter boundaries and sound IAM can be safer than a multi-service system where every service shares a cloud admin credential.

A layer is meaningful only when it **closes a specific responsibility or security boundary**: validating client input, deciding permissions, upholding invariants, providing transactions, or controlling side effects.

### 13.2. When Is "Skipping" a Layer Permitted?

Read-only public data paths, health checks, or metrics may not need to pass through every business use case. However, whenever touching sensitive data, configuration, business state, or permissions, **an appropriate policy** must govern it; never call something a "valid shortcut" merely because it runs on the internal network.

Migrations and recovery sometimes require special DB privileges. Those are **controlled dedicated operational paths**, not excuses to hand `admin_db` to every module.

## 14. Architecture and Security Test Matrix

| ID | Scenario | Expectation |
|---|---|---|
| D01 | Domain imports web framework/ORM | Build/architecture test catches misdirected dependency |
| D02 | Application directly imports `PostgresRepository` | Architecture test blocks; uses inner-layer port |
| D03 | Infrastructure reverse-imports controller creating a cycle | Import graph detects cycle; refactor via interface/composition root |
| D04 | Generic `common.admin_db()` added and used by domain | Review catches shared privileged capability |
| D05 | HTTP controller receives request missing session | API denies; does not execute unauthorized use case |
| D06 | HTTP request injects `X-Admin=true` or `tenant_id` | Header/payload never becomes privileged principal |
| D07 | Tenant A user sends Tenant B ID | No Tenant B data read/written; verify side effects |
| D08 | Approver tries self-approving invoice they created | Blocked by invariant in use case/domain |
| D09 | Logged in but lacks `invoice:approve` | Policy returns DENY, no update |
| D10 | Policy service timeout/UNKNOWN | Never converts to PERMIT; zero side effects |
| D11 | Approval task hits changed state/version | Conditional update fails safely |
| D12 | Worker invokes use case with self-declared `approved=true` job | Flag ignored; verifies authoritative job and identity |
| D13 | CLI/admin bypasses use case to hit DB directly | Permissions/contract block it or dedicated ops policy governs it |
| D14 | Service DB role has overly broad privileges | IAM/DB test detects and restricts; never rely on abstractions alone |
| D15 | Query has tenant filter but RLS misconfigured | Tested under runtime role with cross-tenant tests |
| D16 | Audit adapter fails mid-transaction | Explicit failure/outbox policy; never succeeds untraced on mandatory audit |
| D17 | New endpoint created without object-level checks | Integration tests and coverage review catch it |
| D18 | Composition root injects `AllowAllPolicy` via unintended config | Release gate/config check blocks production |
| D19 | Policy provider or SDK swapped | Contract tests preserve PERMIT/DENY/UNAVAILABLE semantics |
| D20 | Internal module calls backend bypassing gateway | Backend still verifies permissions or network blocks |
| D21 | Refactoring `shared` package adds secret manager root client | Dependency review and IAM tests catch expanded scope |
| D22 | Rollback after adapter/migration change | Leaves no broad credentials/rules or corrupted permission records |

### Categorizing Verification Evidence

- **Static tests:** import direction, cycles, dependency/module rules, anomalous packages.
- **Unit tests:** business invariants and fail-secure behavior when policy returns `DENY`/`UNAVAILABLE`.
- **Integration tests:** routes/workers, DB queries and RLS, policy providers, outbox, and transactions.
- **Runtime security tests:** real identities, direct backends, low-privilege accounts, cross-tenant, dependency faults, concurrency.
- **Deployment checks:** wiring config, feature flags, IAM permissions, namespace/network, artifact/policy drift.

Never conclude safety merely because fake-policy unit tests PASS or linters find no bad imports. Collect evidence of **actual events and impacts** when an access path is denied.

### Evidence Record Template

```text
TEST_ID: D12
ENVIRONMENT: isolated staging, synthetic tenant data
ENTRY_POINT: queue consumer -> ApproveInvoice
ACTOR: real worker identity
INPUT: job containing approved=true without valid grant
EXPECTED: no update called, no approval event emitted
OBSERVED: <fill after run>
DB_SIDE_EFFECT: <verify version/status>
QUEUE_OUTBOX: <verify events and retries>
POLICY_EVIDENCE: <decision from trusted source>
RESULT: <PASS/FAIL>
OWNER: <tester>
```

Never record `PASS` before executing. DB/queue/network permission tests and fault injection must be executed only within authorized scope, using non-sensitive data and recovery plans.

## 15. Practical Scenario: Multi-Tenant Invoice Architecture

A SaaS is migrating from an "all-in-one" controller to a layered architecture. Current state:

1. `billing_controller.py` authenticates users and directly calls `db.update_invoice()`.
2. `invoice_domain.py` imports `request.headers` to check if the user is an admin.
3. `billing_worker.py` reads jobs from a queue and updates invoice status directly.
4. `policy_client.py` depends on `billing_controller.py` to grab the current request.
5. `shared/utils.py` creates a shared `root_db_connection()` used everywhere.
6. When the policy provider times out, the controller checks `if internal: allow`.
7. Approved invoices can be updated twice by concurrent requests.

### 15.1. Current Dependency Graph

```mermaid
flowchart TD
    W["Billing Controller"] --> DB["SQL client / database"]
    W --> P["Policy Client"]
    P --> W
    DOM["Invoice Domain"] --> W
    WORK["Billing Worker"] --> DB
    SH["Shared Utils: root DB"] --> DB
    WORK --> SH
```

The cycle `Controller ↔ Policy Client` and the `Domain → Controller` dependency make policy hard to test independently. `Worker → database` creates **a state-writing path outside use cases**. Shared Utils concentrates overly broad DB privileges and spreads them across modules.

### 15.2. Proposed Step-by-Step Refactor

| Step | Action | Success evidence |
|---|---|---|
| 1 | Define invoice-approval invariants, trusted principal source, and action types | Tests for DENY, SoD, tenant, and state |
| 2 | Extract `ApproveInvoice` use case out of controller | HTTP/worker both invoke one control point |
| 3 | Define narrow `InvoiceRepository`, `ApprovalPolicy`, `AuditSink`/outbox ports | Application imports no DB/framework |
| 4 | Move SQL/policy HTTP to adapters; wire at composition root | No cycles, architecture tests PASS |
| 5 | Remove root DB privileges from routine worker/API | Runtime principals cannot edit out-of-scope tables/tenants |
| 6 | Add transactions/conditional updates and handle zero-row updates | Concurrent requests cannot double-approve |
| 7 | Add policy-failure checks and dedicated policied admin path if genuinely needed | Timeouts create zero side effects |
| 8 | Expand integration tests to CLI, worker, legacy endpoints, audit, and storage | No remaining bypass write paths |
| 9 | Inspect attack-surface and IAM changes during rollout | No extra listeners/broad credentials introduced |

A refactor that merely moves code from controller into `service.py` while keeping imports of `request` and `root_db` **does not fix dependency direction**. Contracts, authority sources, and wiring must change.

### 15.3. Advanced Questions

1. **May Domain import a pure validation library?** Yes, provided it does not pull in unwanted framework/infrastructure boundaries and complies with project dependency policy.
2. **Why does the use case call the database at runtime without Application importing Postgres?** Because calls go through an injected repository port, while the adapter depends inward on the contract.
3. **If API and worker both call the use case, is non-bypassability guaranteed?** Not yet: other DB/queue paths must be prevented from writing directly, and runtime identities must be verified.
4. **If the policy port returns boolean `True` on timeout, can import direction save it?** No. That is a security semantics flaw in the adapter and how the use case handles failures.
5. **If the controller checks tenant yet the repository uses a DB owner service account, what is the risk?** A controller/adapter bug or direct call path can cross tenants; least-privilege DB rights and complementary controls are needed.
6. **Is a multi-layer monolith guaranteed safer than microservices?** No. Pick the model fitting needs, then prove enforcement mechanisms, boundaries, and change controls.

## 16. Architecture Decision Record (ADR)

> **ADR-SEC-MOD-007 — Controlling Dependency Direction Between Business Policy and Infrastructure**
>
> **Context:** Controllers, workers, and scripts query/write the DB along multiple paths; domain depends on web frameworks; policy client has import cycles; hard to guarantee every execution path enforces permission checks.
>
> **Goal:** Business logic and security invariants must not depend on transport/DB/cloud details. Swapping adapters or adding entry points must preserve authorization, tenant isolation, SoD, and safe error handling.
>
> **Options:** (A) Keep controller-centric design with shared helpers; (B) Layered/hexagonal with application/domain ports and adapters; (C) Split microservices by function while keeping direct DB connections.
>
> **Decision:** Select B. Domain and application never import outer adapters; entry points must call matching use cases; adapters hold only necessary data privileges. Composition root manages reviewed wiring.
>
> **Boundaries:** Principals established by authentication adapter; use cases decide permissions by action/resource; repositories scope tenant, transactions, and state; workers use dedicated workload identities; DB/IAM serve as complementary layers.
>
> **Failure modes:** DENY/UNKNOWN/UNAVAILABLE produce no sensitive impacts; no `AllowAllPolicy` or `skip-auth` in production. Timeouts never escalate privileges.
>
> **Trade-offs:** More interfaces/adapters, packaging overhead, and tests. In return, policies become easy to test, cycles disappear, infrastructure swaps cleanly, and bypass risk drops as the system grows.
>
> **Evidence:** CI import rules, acyclic dependency graph apart from reviewed exceptions, invariant unit tests and integration tests D01–D22, live IAM/DB credentials, worker/admin path tests, and fault injection.
>
> **Residual risks:** Non-compliant adapters, mis-wired composition root, dynamic imports/reflection, overly broad IAM, distributed TOCTOU, out-of-use-case ops paths, and deployment config drift. Assigned owners and review cadence.

## 17. Pre-Deployment Dependency Direction Checklist

- [ ] Modules/domain/use cases, entry points, infrastructure adapters, and composition root are inventoried.
- [ ] A dependency graph explicitly captures **import direction**, distinct from runtime sequences and data flows.
- [ ] Domain imports no controllers, HTTP requests, ORMs, database clients, Redis/cloud SDKs, or secret managers outside reviewed needs.
- [ ] Application depends on domain and inner ports/contracts without importing concrete adapters.
- [ ] Infrastructure and transport adapters implement explicit interfaces and never invent ad-hoc business policies.
- [ ] HTTP, worker, CLI, cron, and admin entry points affecting the same resources follow use cases/policies or controlled exception processes.
- [ ] Principals, tenants, and permissions come from authoritative sources rather than trusting client/message headers or `is_admin` / `approved=true` flags.
- [ ] **Action- and resource-level** authorization is enforced server-side, not solely in UI/gateway.
- [ ] Queries/transactions enforce tenant, state, and version; cross-tenant and TOCTOU tests exist.
- [ ] Policy adapters return explicit decisions; DENY/UNKNOWN/UNAVAILABLE never turn into PERMIT.
- [ ] No global service locator or shared package grants DB owner, root secrets, or security bypasses to every module.
- [ ] Composition root and wiring configs are controlled; production cannot inject `AllowAllPolicy` or toggle off auth via easy flags.
- [ ] No unjustified dependency cycles exist; CI runs static tests with exception reviews.
- [ ] Negative tests cover direct backend, fake worker jobs, legacy endpoints, admin scripts, and paths sharing the same side effect.
- [ ] Unit tests with fakes protect invariants; integration tests verify real adapters and DB/IAM roles do not exceed scope.
- [ ] Failure handling, transactions, outbox/audit, and idempotency protect operations producing non-ignorable side effects.
- [ ] Replacing databases, policy SDKs, or cloud adapters runs contract tests, failure-mode reviews, and post-change privilege checks.
- [ ] Security dependency and attack-surface reviews run when adding libraries/packages, shared utils, or entry points.
- [ ] Tests inspect data/DB/queue/storage/audit after rejected requests, not only HTTP statuses.
- [ ] ADR, architectural owners, runtime evidence, accepted limits, and rollback plans exist.

**Takeaway:** Controlling dependency direction is not folder decoration. Its goal is **putting business rules and security invariants inside verifiable contracts**, so controllers, queues, databases, and clouds remain mere details serving them. Combined with enforcement-point checks, trusted identities, least privilege, boundary isolation, and fail-secure behavior, dependency inversion lets systems evolve cleanly without silently creating policy detours.
