# Reducing Coupling of Security-Sensitive Code

## Learning Objectives

After this lesson, you will be able to:

- Explain **coupling** (the degree of interdependence between components) and why tight coupling creates particular risks for **security-sensitive** code such as authentication, authorization, key management, token issuance, resource state checks, and audit logging.
- Distinguish **coupling required to enforce policy** from accidental coupling caused by shared global state, infrastructure models, internal APIs, or over-privileged utility layers.
- Design module boundaries and dependency directions so business layers use **explicit security contracts** rather than knowing cache, database, HTTP, IAM, or token-provider details.
- Separate **policy decision** and **policy enforcement** responsibilities while ensuring controls cannot be bypassed across different access paths.
- Handle cases where security dependencies return errors, time out, serve stale data, or yield indeterminate outcomes in a **fail-secure** manner, preventing small changes from inadvertently granting access across multiple places.
- Evaluate component replaceability, negative testing, side effects, machine privileges, and architectural change impact before deployment.

## 1. How Does Coupling Affect System Security?

In software engineering, **coupling** describes how much one component must know about, rely on, or change alongside another component. Coupling is not inherently bad: a funds-transfer API **must** depend on valid authentication and authorization decisions. Risk arises when security logic ties deeply into unnecessary details, making it hard to verify, easy to skip, or prone to cascading failures when a component changes.

**Security-sensitive code** is code or configuration that can determine what a subject may do, which assets are protected, or the impact radius when the system fails. Examples include:

- Verifying token signatures, session states, and authentication requirements.
- Authorizing by role, relationship, tenant, object, action, and context.
- Issuing signed URLs, accessing secrets, managing keys, selecting cryptographic algorithms.
- Controlling state transitions such as `PENDING_APPROVAL → APPROVED`.
- Enforcing service account privilege limits, IAM rules, and administrative tasks.
- Checking data before serving files or before permitting workers to execute.
- Recording audit evidence for sensitive decisions.

If permission logic sits inside multiple controllers, queries the database directly, reads global configuration variables, and improvises fallbacks when the policy service times out, a schema change or new route can break controls somewhere no one notices.

> **Design goal:** Create **few unnecessary dependencies**, while keeping **all mandatory security dependencies** as explicit contracts that are easy to analyze and impossible to bypass.

### Short Example

An invoice download API can be implemented in two ways.

**Tightly coupled:** each controller reads `req.user`, queries the `users` table, compares `owner_id`, checks an `isAdmin` cache, and directly accesses storage. PDF download, preview, and ZIP export paths can end up applying different rules.

**Controlled coupling:** access paths share an authorization decision contract with explicit action, principal, resource, and context names; enforcement points sit ahead of sensitive operations; database/cache/policy services are accessed via adapters with defined failure semantics; storage paths still enforce appropriate controls.

Splitting modules alone does not automatically make an API secure. What matters is **contracts and enforcement placement**, not package count or class names.

## 2. Modularity and Layering: Which Boundaries Should Be Clear?

**Modularity** divides a system into blocks with dedicated responsibilities, small interfaces, and independent reasons to change. **Layering** arranges components by abstraction level or role, restricting which part may call which.

A reference model includes:

1. **Transport/entry:** HTTP, gRPC, queue consumers, scheduled tasks.
2. **Application/use case:** executes a specific business operation such as downloading an invoice or granting permissions.
3. **Security contracts:** verified identity, authorization requests, permission decisions, state policies.
4. **Domain:** invariants and action permissions grounded in business objects/context.
5. **Infrastructure adapters:** token verifiers, policy engines, repositories, caches, secret stores, object storage, audit backends.

Depending on design, policy and domain logic may reside in the same domain module or be split into a dedicated service. There is no single mandatory layer order for every system. **Dependency direction must remain stable and reviewable**: business logic should not be forced to know SQL tables, policy provider HTTP statuses, or vendor data formats just to decide permissions.

### Recommended Dependency Diagram

```mermaid
flowchart TD
    H["HTTP / gRPC handler"] --> UC["Use case: DownloadInvoice"]
    Q["Queue consumer"] --> UC
    UC --> AC["Authorization contract"]
    UC --> RC["Repository contract"]
    UC --> SC["Storage contract"]
    UC --> AU["Audit contract"]
    AC -. "implements" .-> PA["Policy adapter"]
    RC -. "implements" .-> RA["Database adapter"]
    SC -. "implements" .-> SA["Object storage adapter"]
    AU -. "implements" .-> AA["Audit backend adapter"]
    PA --> PE["Policy engine / IAM"]
    RA --> DB[("DB")]
    SA --> OS[("Storage")]
    AA --> LOG[("Audit system")]
```

Dashed lines from contracts to adapters represent **interface implementation**. In **source-code dependencies**, adapters typically depend on contracts while use cases depend on contracts; the startup composition wires the corresponding implementations. At runtime, calls flow from use cases into adapters. Distinguish **compile-time dependencies** from **runtime calls** to avoid misreading layering.

A crucial condition: both handlers and queue consumers **must** go through the use case or equivalent enforcement. If an "optimized" endpoint calls `StorageAdapter.read` directly using broad machine privileges, the architecture diagram no longer reflects real security.

## 3. Forms of Coupling to Spot During Reviews

| Coupling form | Manifestation in security-sensitive code | Risk |
| --- | --- | --- |
| **Implementation coupling** | Business logic imports a specific policy/IAM/token vendor SDK | Switching vendors or APIs easily breaks permission semantics |
| **Data/schema coupling** | Controllers query permission tables directly, relying on `is_admin` column | Schema changes or stale data skew decisions |
| **Control-flow coupling** | Security works only if middlewares execute in a strict order | A route/gRPC/worker skipping middleware bypasses controls |
| **Temporal coupling** | Check permissions once and keep forever; jobs execute much later | Revocations, TTLs, and TOCTOU are missed |
| **Shared-state coupling** | `currentUser` singletons, `lastAllow` caches, global flags | Permissions leak across requests/tenants |
| **Infrastructure coupling** | Domain code knows bucket paths, Redis keys, SQL, vendor HTTP statuses | Hard to test error branches and hard to change environments |
| **Deployment coupling** | Changing policy config requires updating multiple services simultaneously | Version drift and fail-open windows |
| **Privilege coupling** | Multiple modules share a service account reading all resources | Compromise of one module impacts the entire system |
| **Failure coupling** | Authentication/authorization mixed with optional telemetry | Failure of a secondary service skips checks or breaks availability improperly |

**Not all coupling should be eliminated.** An invoice download use case must depend on a valid authorization decision before serving data. The goal is making that dependency **mandatory, properly scoped, and easy to test**, while removing dependencies on call ordering, hidden caches, or provider internals.

## 4. Anti-Pattern: Security Code Tightly Coupled to Controllers and Infrastructure

Suppose multiple controllers handle the same document type, each running a block like:

```python
# ANTI-PATTERN: illustrates an unsafe design.
def download_invoice_unsafe(request, database, redis, storage):
    invoice = database.query(
        "SELECT * FROM invoices WHERE id = ?", request.path["invoice_id"]
    )

    # Permissions scattered in controller; cache keyed only by user_id.
    admin = redis.get("admin:" + request.user.id)
    if invoice.owner_id == request.user.id or admin == "true":
        return storage.get(invoice.storage_path)

    # Avoid disruption when cache fails?
    if redis.unavailable:
        return storage.get(invoice.storage_path)  # FAIL OPEN

    raise Forbidden()
```

Design flaws include:

1. **Policy inside controllers:** new preview or export endpoints must copy the logic and easily drop a condition.
2. **Schema dependency:** controller knows `owner_id` and writes SQL directly.
3. **Context-missing cache key:** `admin:<user>` may not distinguish tenant, scope, or permission version.
4. **Dangerous fallback:** cache outages turn into permission to read invoices.
5. **Excessive storage privilege:** `storage.get` can read all invoices via a shared service account.
6. **No failure contract:** timeouts, indeterminate states, non-existence, or denials are handled by ad-hoc branches per handler.
7. **Hard to test:** testing authz requires standing up real database/Redis/storage or mocking many details simultaneously.

An insufficient fix is "move the whole function into `utils/security.py`." That may merely **relocate coupling**, keeping broad dependencies and leaving it vulnerable to misuse. Explicitly define **who decides** and **who enforces**.

## 5. Separating Permission Decisions from Infrastructure Details

A clean boundary is an `authorize` contract with stable semantics:

```text
authorize(
    verified_principal,
    action,
    authoritative_resource_attributes,
    relevant_context
) -> ALLOW | DENY | INDETERMINATE
```

Required specifications:

- **Principal** must come from a trusted identity source, not a client-declared `user_id`.
- **Action** is a business-meaningful permission name like `invoice:download` or `invoice:share`, not merely an HTTP route string.
- **Resource** includes ID and authoritative attributes (tenant/owner/state), never unverified metadata from requests.
- **Context** contains only decision-relevant facts: tenant scope, relationship type, policy version, expiration, workflow state.
- **Decision** lets execution proceed only on `ALLOW`; `DENY` and `INDETERMINATE` grant no access.
- **Failure semantics** for timeouts, unavailable providers, and malformed responses must be explicit.
- **Validity** defines TTLs, caching, revocations, and when re-evaluation is mandatory during job execution.

An adapter backed by OPA, a cloud IAM vendor, a database, or an internal engine can implement this contract, **but must never silently convert a provider failure into `ALLOW`**. A stable contract shields business logic from unrelated changes and lets the same test suite validate swapped providers.

### What Not to Bundle Into One Interface

Avoid a `SecurityManager` interface with dozens of methods like `verifyJwt`, `fetchInvoice`, `sendEmail`, `audit`, `flushCache`, `setRole`. That creates a **god object** tying modules together and blurring permissions.

Prefer small, single-responsibility interfaces: `IdentityVerifier`, `Authorizer`, `InvoiceRepository`, `ScopedStorage`, `AuditRecorder`. Yet do not over-fragment to the point where one simple action traverses ten meaningless wrappers: **economy of mechanism** requires designs simple enough to review.

## 6. Code Example: Use Case Receiving Dependencies via Contracts

### Step 1 — Define Minimal Objects and Decisions

```python
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class VerifiedPrincipal:
    user_id: str
    tenant_id: str


@dataclass(frozen=True)
class ResourceAttributes:
    id: str
    tenant_id: str
    owner_id: str
    state: str
    version: int


class Authorizer(Protocol):
    def evaluate(
        self,
        principal: VerifiedPrincipal,
        action: str,
        resource: ResourceAttributes,
    ) -> Decision:
        ...


class InvoiceRepository(Protocol):
    def get_attributes(self, invoice_id: str) -> ResourceAttributes | None:
        ...


class ScopedStorage(Protocol):
    def read_invoice(self, invoice_id: str, expected_version: int) -> bytes:
        ...
```

These interfaces are illustrative. `VerifiedPrincipal` **must be constructed by a trusted authentication layer**, never built directly from incoming JSON. `ResourceAttributes` reflect server-protected metadata. Real code must clarify version types, validity windows, and supported actions.

### Step 2 — Execute Use Case with Explicit Enforcement

```python
def download_invoice(
    principal: VerifiedPrincipal,
    invoice_id: str,
    repo: InvoiceRepository,
    authorizer: Authorizer,
    storage: ScopedStorage,
) -> bytes:
    if principal is None:
        raise Unauthorized()

    resource = repo.get_attributes(invoice_id)
    if resource is None:
        raise NotFoundOrForbidden()

    try:
        decision = authorizer.evaluate(
            principal=principal,
            action="invoice:download",
            resource=resource,
        )
    except Exception as exc:
        # Illustrates the principle only: never turn errors into ALLOW.
        # Production needs error classification, safe logging, and mapping.
        raise AuthorizationUnavailable() from exc

    if decision is Decision.DENY:
        raise NotFoundOrForbidden()
    if decision is not Decision.ALLOW:
        raise AuthorizationUnavailable()

    if resource.state != "AVAILABLE":
        raise InvoiceUnavailable()

    # Storage must enforce scope, never trusting arbitrary object keys.
    # Consistency between check and read is needed if permissions/resources change.
    return storage.read_invoice(resource.id, resource.version)
```

Here the use case **does not know** whether the policy engine uses HTTP or a local library, whether the database is PostgreSQL or a document store, or whether storage is a filesystem or object storage. Yet it **still depends** on `Authorizer` and always checks before returning bytes.

**What the pseudocode leaves unsolved:** TOCTOU, permission changes after check, storage service account permissions, storage errors, repo/storage consistency, invoice existence hiding, size limits, and auditing. Those concerns must be implemented and tested matching sensitivity; separating layers does not solve them automatically.

### Step 3 — Adapters Must Interpret Failures Safely

```python
class RemotePolicyAuthorizer:
    def __init__(self, policy_client):
        self._policy_client = policy_client

    def evaluate(self, principal, action, resource):
        try:
            result = self._policy_client.decide(
                subject=principal.user_id,
                subject_tenant=principal.tenant_id,
                action=action,
                object_id=resource.id,
                object_tenant=resource.tenant_id,
                object_version=resource.version,
            )
        except (TimeoutError, ConnectionError):
            return Decision.INDETERMINATE

        if result == "ALLOW":
            return Decision.ALLOW
        if result == "DENY":
            return Decision.DENY
        return Decision.INDETERMINATE
```

This is a hypothetical communication model, not a real vendor SDK. The adapter must verify the result came from a trusted source, correlate request and response, validate format/version, and refuse `ALLOW` if required conditions are missing. Mapping two plain strings is insufficient for production evaluation.

Crucially, **both the use case and adapter share a fail-secure contract**. If an adapter is swapped, contract tests catch any case converting `UNKNOWN` into `ALLOW`.

## 7. Policy Decision and Policy Enforcement Are Not the Same Job

Distinguish:

- **Policy Decision Point (PDP):** computes a decision from principal, action, resource, and context.
- **Policy Enforcement Point (PEP):** halts or permits sensitive actions based on a valid decision.
- **Policy Information Point (PIP):** provides attributes needed by policies, such as owner, tenant, and resource state.
- **Policy Administration Point (PAP):** where policies are authored, approved, and governed.

These are **logical roles**, not necessarily four microservices.

```mermaid
flowchart TD
    C["Client / queue consumer"] --> PEP["PEP at use case / resource boundary"]
    PEP --> PIP["PIP: authoritative metadata"]
    PEP --> PDP["PDP: permission decision"]
    PDP --> PIP
    PDP -->|"ALLOW / DENY / INDETERMINATE"| PEP
    PEP -->|"Valid ALLOW only"| R["Sensitive operation"]
    PEP -->|"DENY / error / indeterminate"| N["Do not grant access"]
    PAP["PAP: policy governance"] --> PDP
```

**Reducing coupling** can hide PDP details from the use case, yet **must never allow skipping the PEP**. A worker or legacy API reading storage directly bypasses controls even when classes are neatly organized. Non-bypassability and complete mediation are design invariants that must hold.

### Security Contracts Stronger Than Optional Helpers

Do not leave enforcement optional for controllers:

```python
# Anti-pattern:
if feature_enabled:
    check_permission()  # Can be skipped when feature flag breaks.
return storage.read(invoice_id)
```

A safer approach designs sensitive operations to **execute only through guarded use cases/ports**, backed by lower-level IAM/database policies to contain harm if a caller misbehaves. Still, public methods or bypass imports may remain; integration tests and actual dependency reviews are required rather than trusting naming conventions.

## 8. Isolating Security-Sensitive Code from Untrusted State and Details

### 8.1. Do Not Read Ambient Context Deep Inside Business Code

Global variables like `currentTenant`, `lastAllow`, `isSupportMode`, or uncontrolled thread-locals make permission outcomes depend on request ordering. In asynchronous systems, context can also vanish across task switches or bleed over from a prior job.

Prefer **explicit request/job-scoped verified contexts** passed across contracted boundaries. There is no need to pass dozens of loose arguments; a small immutable context value is far easier to verify.

### 8.2. Do Not Couple Domain Logic Directly to Permission Caches

Caching is an optimization, not an unlimited source of authority. When the use case knows only `Authorizer.evaluate`, the adapter controls TTLs, keys, and invalidation consistently. For dynamic permissions, cache keys must incorporate all relevant attributes such as principal, action, resource, tenant, and policy/permission version; **adding policy version alone does not prove revocations are handled**.

When cache is unavailable, missing, or stale, never fall back to another request's `lastAllow`. Behavior must follow an explicit validity policy, especially for sensitive operations.

### 8.3. Do Not Let Business Logic Directly Touch Secrets or Token-Signing SDKs

Controllers do not need to know where private keys live or how to call an HSM to sign tokens. A narrow contract like `TokenIssuer.issue(subject, audience, scope, expiry)` or `TokenVerifier.verify(...)` reduces secret exposure and lets vetted implementations be used. Still, **token signing** and **business authorization** differ: a valid token does not automatically authorize reading every resource.

Never roll your own cryptography just to "reduce dependencies." Keeping vetted libraries while restricting **key access per component** is much safer.

### 8.4. Do Not Let Optional Telemetry Control Permission Decisions

If recording a metric fails, it must never skip authz or force a fallback into `ALLOW`. Mandatory auditing may carry different semantics than metrics depending on business policy: if legally required evidence cannot be written, policy may require halting the operation. Separate **mandatory auditing** from **best-effort telemetry** via explicit contracts rather than arbitrary coupling.

## 9. Boundaries and Privileges in Distributed Systems

In-process layering clarifies code but does not automatically create **trust boundaries**. When use cases call remote services, machine identities, networks, timeouts, retries, serialization, and replay risks enter the picture. A module in another process can still share an overly broad service account or storage access.

| Design choice | Benefits | Risks/conditions to handle |
| --- | --- | --- |
| In-process modules | Fewer network calls, simpler deployment | Process compromise affects all modules; shared OS rights |
| Central policy service | Consistent policies, easier updates and auditing | Availability dependency; callers must fail secure when unreachable |
| Sidecar or shared authz library | Enforces near workload, lower latency | Version drift, config divergence, sidecar bypasses |
| DB/storage adapters | Reduces provider lock-in, easier testing | Adapters must enforce scope/IAM, avoiding "read anything" APIs |
| Workers split by job type | Smaller blast radius and machine privileges | Queue must verify origin/scope; durable job state needed |
| Shared API gateway | Traffic filtering, edge identification | Endpoints/workers/storage bypassing gateway need separate guards |

### Designing Scoped Jobs Instead of Arbitrary Storage Calls

Indirect paths are often subtle coupling points:

```mermaid
sequenceDiagram
    actor U as User
    participant API as API
    participant PDP as Policy
    participant DB as Job store
    participant W as Worker
    participant S as Storage
    U->>API: Request export invoice X
    API->>PDP: authorize(user, export, X)
    PDP-->>API: ALLOW / DENY / ERROR
    alt Valid ALLOW
        API->>DB: Save job, actor, scope, version
        DB-->>W: Worker picks up authoritative job
        W->>DB: Verify origin and state
        W->>PDP: Evaluate validity per policy
        PDP-->>W: ALLOW / DENY / ERROR
        alt ALLOW
            W->>S: Read only objects within scope
            W->>DB: Write result conditionally
        else DENY / ERROR
            W->>DB: Halt job, do not export document
        end
    else DENY / ERROR
        API-->>U: Do not create unauthorized export
    end
```

Re-evaluating at worker execution is a security choice that must align with **revocation and approval validity** commitments. If business rules allow an issued grant to continue until a deadline, the grant must bind scope/version/expiry and be verified by the worker. Never let `authorized: true` in a message be the sole reason a worker uses its service account to read the entire bucket.

## 10. When to Split Modules and When Not To

Splitting security-sensitive code into smaller pieces is not always better. Guards shattered into too many pieces become hard to trace and can **increase orchestration and state coupling**.

### Decision Criteria

1. **Are responsibilities distinct?** Token verification, object authorization, and storage reads serve different goals with separate reasons to change.
2. **Are contracts small and stable?** Can inputs/outputs/error semantics be expressed without naming a specific vendor?
3. **Do sensitivity levels differ?** Key management or IAM administration requires higher identity, logging, and privilege isolation than standard APIs.
4. **Do call paths and bypass risks shrink or grow?** Splitting services must not expose new direct endpoints to every caller.
5. **Does testability improve?** Can fake adapters be swapped in to test errors/policies without launching the whole stack?
6. **Are latency and operations acceptable?** Remote policy calls on every operation can hurt latency/availability; properly scoped caches or vetted local policies may be needed.
7. **Do exposure and blast radius actually drop?** Separate services sharing one admin role and full storage mounts may be purely cosmetic separation.

### Signs of Over-Abstraction

- Every `if` statement is wrapped across multiple classes, yet all share one mutable `SecurityContext`.
- Contracts return a `bool` without distinguishing `DENY` from `ERROR`.
- One helper parses tokens, authorizes, queries DB, sends emails, and issues signed URLs.
- Each service invents different permission names for the same action.
- Every module can call privileged adapters directly "to make testing easier."
- A tiny policy tweak forces edits across dozens of mocks and transport models.

Good design aims for **high cohesion, low unnecessary coupling**: code making authorization decisions stays cohesive under clear ownership, without forcing everything else to learn provider internals.

## 11. Threat Modeling Coupling and Boundaries

A review session should ask: **If component X changes, fails, or is compromised, which security components are affected?**

| Scenario | Source of coupling | Potential consequence | Control |
| --- | --- | --- | --- |
| Authz cache changes schema | Controllers read cache keys directly | Some paths return ALLOW in wrong context | Centralized decision interface, cache adapter, contract tests |
| Policy vendor adds new outcome | Business logic parses raw vendor responses | Unknown value treated as grant | Strict parsing; `INDETERMINATE` grants no access |
| Queue message tampered | Worker trusts scope from external payload | Worker reads out-of-scope data | Authoritative job store, verified job origin, narrow IAM |
| New API calls storage directly | PEP treated as optional | Bypasses object-level authorization | Entry-to-use-case guards, storage scope, negative tests |
| Policy engine times out | Controllers implement ad-hoc fallbacks | Some endpoints fail open | Contract/enforcement error rules, fault injection tests |
| Two tenants share mutable context | Security helper reads global state | Wrong request's permissions/tenant reused | Immutable verified context, request/job isolation |
| Signing key shared across modules | Multiple modules share KMS service account | One compromised module signs broad tokens | Dedicated signer, least-privilege role/key policy |
| Role/permission model changes | Multiple services duplicate policy | Drift permits inconsistent actions | Semantic contract and unified action matrix |
| Audit outage | Audit and authz share failure path | Causes fail-open or unintended full outage | Classify mandatory audits, explicit failure policy |
| Policy service spoofed | Remote adapter lacks origin verification | Forged ALLOW | Workload authentication, transport security, result verification |

### Connection to the Four Secure Design Principles

- **Least privilege:** adapters and workers receive task-specific machine rights; splitting interfaces does not equal splitting real privileges.
- **Defense in depth:** use-case enforcement complemented by IAM, DB row policies, or storage scoping; avoid single-point-of-failure security.
- **Secure defaults:** missing policy implementations or configs must never default to `AllowAllAuthorizer`.
- **Fail secure:** adapter failures map to non-permissive outcomes; never fall back to stale caches or telemetry.

In addition, **complete mediation** and **non-bypassability** ensure other modules cannot pick a more convenient call path to skip guards.

## 12. Testing Coupling and Dependency Replaceability

### 12.1. Pure Use-Case Logic Tests

With a stub `Authorizer` returning each decision type:

- `ALLOW` for matching principal/resource permits valid actions.
- `DENY` never invokes storage.
- `INDETERMINATE` never invokes storage.
- Exceptions/timeouts produce no output, URLs, or unauthorized jobs.
- Resource metadata is server-controlled rather than trusting client-declared `tenant`.
- A principal with a valid token but lacking permission on another object is blocked.

### 12.2. Adapter Contract Tests

Test cases where the provider returns:

- Valid decision for the right action/object/tenant.
- Response missing required fields or carrying an unsupported version.
- Timeouts, `5xx`, inter-service auth failures, unparseable bodies.
- `ALLOW` decision whose constraints mismatch the request.
- Cache misses and newly revoked permissions per validity policy.

Every swappable adapter must satisfy **the same contract**; passing tests against a fake authorizer does not prove the real adapter is properly configured.

### 12.3. Anti-Bypass Integration Tests

Test every path to the same asset: REST, GraphQL, preview, export, worker, admin, and signed URLs if any. Inspect **DB, storage, queue, artifact, and IAM state** after negative requests. If an API returns `403` yet enqueued an export job beforehand, the control fails.

### Sample Test Matrix

| ID | Condition | Expected outcome | Evidence |
| --- | --- | --- | --- |
| C01 | User A downloads permitted invoice | Returns A's exact content | API + storage |
| C02 | User A requests Tenant B invoice | Denied; no bytes/URL issued | API + storage |
| C03 | PDP returns `DENY` | Read adapter never called | Mock call + integration result |
| C04 | PDP timeout | No permission granted or artifact created | API + queue + storage |
| C05 | Adapter returns unknown value | Does not default to ALLOW | Contract test |
| C06 | Preview endpoint bypasses use case | Test detects it or equivalent enforcement blocks it | Route coverage |
| C07 | Worker receives out-of-scope job | Does not use machine privileges to read wrong object | Job + storage |
| C08 | Permissions change after job creation | Outcome matches revocation/validity contract | Policy + job state |
| C09 | Policy adapter swapped with another implementation | `ALLOW/DENY/ERROR` rules remain intact | Shared contract suite |
| C10 | Storage adapter configured with broad role | Out-of-scope privileges detected | IAM/policy and authorized tests |
| C11 | Valid auth token with wrong audience | Does not produce verified principal | Verification integration |
| C12 | DB schema or cache changes | Does not unintentionally alter permission semantics | Migration/contract regression |

### Fault-Injection Testing Pseudocode

```python
# Illustrates testing technique only; fixtures must be implemented.
def test_authorization_failure_never_reads_storage(
    principal_a, invoice_a, repo, auth_stub, storage_spy
):
    auth_stub.raise_timeout()
    try:
        download_invoice(principal_a, invoice_a.id, repo, auth_stub, storage_spy)
    except AuthorizationUnavailable:
        pass
    else:
        raise AssertionError("Expected authorization failure")

    assert storage_spy.read_count == 0


def test_cross_tenant_invoice_is_denied(
    principal_a, invoice_b, repo, auth_stub, storage_spy
):
    auth_stub.return_decision(Decision.DENY)
    try:
        download_invoice(principal_a, invoice_b.id, repo, auth_stub, storage_spy)
    except NotFoundOrForbidden:
        pass
    else:
        raise AssertionError("Expected denial")

    assert storage_spy.read_count == 0
```

Unit tests verify only **the pseudocode flow**. Proving production safety requires testing real implementations, storage permissions, non-use-case paths, caches, and network configs. Never equate unit-test count with coverage of every trust boundary.

## 13. Managing Change Without Policy Drift

Once security modules sit behind contracts, teams must guard **contract semantics** throughout development and deployment:

1. **Maintain a unified catalog of actions and resources.** `invoice:read`, `invoice:export`, `invoice:share` are distinct permissions.
2. **Preserve compatibility.** With new policy APIs/versions, contract tests must verify callers interpret `ALLOW/DENY/ERROR` consistently.
3. **No unsafe fallbacks.** If an adapter fails to initialize, the service must never silently swap to an allow-all authorizer.
4. **Assign ownership for policy changes.** New permission rules and scopes must be reviewed as sensitive architectural changes.
5. **Include enforcement points in regression suites.** New routes, queue consumers, and data export paths need the same negative test cases.
6. **Document architectural decisions.** ADRs capture why modules were split, what remains shared, operational limits, and residual risks.

### Condensed ADR Template

```yaml
# Illustrates decision documentation, not executable configuration.
decision_id: ADR-SEC-COUPLING-006
title: separate-invoice-authorization-contract
status: proposed
goal:
  - remove-controller-dependency-on-policy-vendor
  - keep-object-authorization-mandatory
context:
  - rest-and-export-worker-access-same-sensitive-invoices
  - policy-engine-and-storage-adapters-may-change
decision:
  - use-explicit-verified-principal-and-resource-context
  - require-authorizer-decision-before-sensitive-use-case
  - map-unknown-and-timeout-to-non-allow
  - enforce-storage-scope-with-least-privilege-identity
alternatives:
  - duplicate-permission-checks-in-each-controller
  - gateway-only-authorization
security_invariants:
  - cross-tenant-invoice-read-is-denied
  - no-output-on-authorization-error
verification:
  - authorization-contract-tests
  - negative-tests-across-rest-preview-export-worker
  - iam-scope-validation
residual_risks:
  - authorization-and-storage-consistency-needs-design
owner: invoice-platform-team
```

## 14. Practical Exercise: Reducing Coupling in a Report Export Service

**Context:** A multi-tenant reporting system has three paths: REST `GET /reports/{id}`, ZIP creation API `POST /exports`, and a queue-driven worker. Each path checks permissions itself by querying the `roles` table and an `is_admin` Redis cache. The worker accepts `report_path` alongside `approved=true` from the message; its service account reads all shared storage. When Redis times out, REST denies, yet the worker keeps running "to avoid disruption," and export returns a link before checks finish.

### Tasks

1. **Draw the current dependency graph:** controllers, worker, Redis, role table, storage, queue, auth provider; mark coupling of logic, state, and privileges.
2. **Identify at least six risks:** duplicated authorization, mis-scoped cache keys, fail-open behavior, worker trusting messages, overly broad service account, premature URL issuance, TOCTOU, or client-sent tenant info.
3. **Design new contracts** for verified principal, authorization request/decision, report metadata, storage, and audit. Define `ALLOW`, `DENY`, `INDETERMINATE`.
4. **Propose enforcement points** across REST, export, and worker. Show how queue/worker paths avoid bypassing guards via machine identity.
5. **Analyze options:** keep policy as an in-process module or a remote service? Compare availability, machine privileges, caching, and operational complexity.
6. **Write at least eight tests** covering cross-tenant, Redis timeout, unexpected policy response, export containing unauthorized item, fake worker job, permission revoked before run, overly broad storage IAM, and policy-adapter swap regression.
7. **State two residual risks** not solved by separating interfaces alone.

### Reference Guide

- Never let controllers or workers independently read `roles`/Redis to decide; use **one permission contract with explicit semantics** and an adapter connected to authoritative policy sources.
- REST and export must verify exact resource/action. Worker verifies job origin, scope, version/expiry, and effective permission per policy rather than trusting `approved=true` from payloads.
- Isolate `ScopedStorage`, narrow real IAM permissions, and prevent export URLs/results from being issued before checks complete.
- Policy timeouts or indeterminate data must never produce `ALLOW`; optional dependencies like metrics can fail-soft per policy, while mandatory guards are never bypassed.
- Residual risks may include **TOCTOU between check and read** and **misconfiguration or compromise of the policy service**; address via consistency testing, storage-layer permissions, and defense in depth.

## 15. Checklist for Reducing Coupling in Security-Sensitive Code

- [ ] Places deciding identity, permissions, sensitive state, token/signed URL issuance, and secret access are inventoried.
- [ ] Implementation, data, control-flow, temporal, shared-state, deployment, and privilege coupling are identified.
- [ ] Security contracts state verified principal, action, resource, context, outcomes, and error semantics.
- [ ] Business use cases do not directly read cache keys, vendor tokens, or IAM schemas to infer permissions.
- [ ] `DENY`, `INDETERMINATE`, exceptions, and timeouts produce no unauthorized permissions or side effects.
- [ ] All API/worker/preview/export/admin paths enforce mandatory checks or verified equivalent mechanisms.
- [ ] Guards are not placed in optional helpers callers can skip when optimizing or adding routes.
- [ ] Infrastructure adapter dependencies use small, single-responsibility interfaces rather than a `SecurityManager` god object.
- [ ] Verified context has a trusted source and clear lifecycle, avoiding global mutable `currentTenant` or `lastAllow`.
- [ ] Permission caches use keys/scope/TTL/invalidation aligned with revocation policy rather than stale out-of-context ALLOWs.
- [ ] Adapters validate policy responses and never treat missing/unknown values as permissions.
- [ ] IAM, storage, key/secret, and machine identity permissions are actually reduced to task needs, not merely split across packages.
- [ ] Concurrency, TOCTOU, delayed jobs, idempotency, and mid-execution permission changes are accounted for.
- [ ] Unit, contract, integration, and fault-injection tests cover negative paths and side effects.
- [ ] Swapping policy vendors/caches/storage runs a shared test suite proving security semantics remain intact.
- [ ] Metrics, auditing, and operational support paths cannot become bypass fallbacks.
- [ ] ADR, ownership, and re-review triggers exist for adding APIs, workers, policies, new data, or changing machine privileges.

## Conclusion

**Reducing coupling of security-sensitive code** is not about making security a "pretty" yet optional module. It is about making **decisions and enforcement controls explicit, mandatory, backed by stable contracts, and minimally dependent on infrastructure or hidden state**. By separating responsibilities, controlling dependency directions, narrowing machine identities, handling errors fail-securely, and testing every path to assets, modularity/layering reduces cascading-change risk, shrinks the attack surface, and upholds **complete mediation, non-bypassability, least privilege, defense in depth, and fail secure** prior to deployment.
