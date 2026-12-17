# Testing Each Layer and End-to-End Flows

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **per-layer testing** from **end-to-end flow testing** in a security-critical modularity and layering design.
- Identify security invariants at each boundary: identity authentication, object-level authorization, operation constraints, storage access, and asynchronous job processing.
- Choose appropriate levels across **unit, contract, integration, end-to-end (E2E)**, and failure testing; understand what each level **cannot prove**.
- Design positive and negative tests along **principal – action – resource – context**, inspecting real side effects rather than only HTTP codes.
- Detect bypass paths where a handler, transport, queue consumer, or worker skips mandatory security layers.
- Practice fault injection for timeouts, stale data, misconfigurations, revoked permissions, and concurrent operations, ensuring **fail-secure** handling.
- Build coverage matrices and acceptance criteria to evaluate architectural decisions prior to deployment.

## 1. Why Test Both Each Layer **and** the End-to-End Flow?

In a layered application, a request traverses multiple components: ingress, authentication, use case, authorization, repository, storage, and auditing. Each component holds a distinct responsibility. **Per-layer testing** proves a layer's responsibilities and contracts operate properly under controlled conditions. **End-to-end flow testing** proves layers **are wired in the right order, with accurate context, and without bypass paths** under conditions close to live execution.

A unit test suite for `canReadDocument` can pass 100%, yet a preview endpoint can still read directly from object storage without calling that function. Conversely, a passing E2E test downloading a document does not reveal how the policy engine handles `INDETERMINATE` on timeout. Both testing angles supply **two different forms of evidence**.

> **Practical rule:** Never treat success at one layer as proof that all paths to an asset are safe. Nor rely solely on E2E: rare failure branches and boundary inputs must be proven at unit/contract/integration levels before testing the whole system.

### Quick Comparison

| Testing angle | Question to answer | Example of what it proves | Insufficient to conclude |
| --- | --- | --- | --- |
| **Unit** | Does one function/module uphold invariants when dependencies are simulated? | `DENY` never calls storage read method | Real implementation has proper IAM config |
| **Contract** | Do two modules/services agree on request, response, error, and permission semantics? | Policy adapter never turns `UNKNOWN` into `ALLOW` | Every route actually invokes the adapter |
| **Integration** | Do real layers connect, persist, and access data properly? | Real API + DB + policy deny cross-tenant read | All CDN/worker/failover paths are covered |
| **E2E** | Does the flow from entry point to final effect protect properly? | User A receives no B file via ZIP export | All rare race conditions have been tested |
| **Fault/abuse test** | When a layer fails, is bypassed, altered, or returns stale data, do invariants hold? | Policy timeout issues no signed URL | System resists every class of attack |

These levels complement each other. Higher integration levels demand more environment setup, data, runtime, and diagnostic effort; yet low-level testing alone misses **wiring** bugs and trust-boundary gaps.

## 2. Architectural "Layers" Differ from Defensive "Tiers"

Two concepts are easily confused:

1. **Architectural layers:** transport, application/use case, domain, policy, repository/storage adapters, infrastructure. Separate responsibilities for clarity and testability.
2. **Protective tiers (defense-in-depth controls):** gateway authentication, object-level authorization, storage IAM, network isolation, token controls, auditing. One architectural layer can host multiple controls; one control can span multiple layers.

**A clean architecture diagram does not automatically create multi-layer defense.** If both the gateway and worker trust a client-supplied `authorized=true` flag, they may just be **two steps sharing the same flawed assumption**, not two independent protections.

### End-to-End Case Study: Multi-Tenant Invoice Storage Service

Suppose a system has:

- Users in Tenant A and B, each holding their own set of invoices.
- HTTP APIs to download/preview invoices, create share links, and initiate ZIP exports.
- Identity service validating tokens; policy engine returning `ALLOW`, `DENY`, or indeterminate.
- Database holding owner/tenant, state, version, and storage key of invoices.
- Object storage holding private bytes.
- Queue and worker processing asynchronous exports.
- Some outputs served via signed URLs or CDN.

Core rule: **User A cannot read, export, modify, or share Invoice B without corresponding permission**, even knowing IDs, endpoints, file paths, or processing details.

### Flow and Checkpoint Map

```mermaid
flowchart TD
    U["Client: User A / User B"] --> E["Ingress / Transport"]
    E --> I["Identity verifier"]
    I --> UC["Use case: read / export invoice"]
    UC --> MR["Metadata repository"]
    MR --> DB[("Metadata DB")]
    UC --> PEP{"PEP: valid permission decision?"}
    PEP --> PDP["Policy evaluator"]
    PDP --> PEP
    PEP -->|"DENY / ERROR"| STOP["No read / no job created"]
    PEP -->|"ALLOW"| ST{"Resource state valid?"}
    ST -->|"No"| STOP
    ST -->|"Yes: download"| OS[("Private storage")]
    ST -->|"Yes: export"| Q["Queue + job store"]
    Q --> W["Worker: job scope + authz"]
    W --> OS
    W --> OUT[("Private export artifact")]
    OS --> API["Serve bytes / scoped link"]
    OUT --> API
```

Clearly mark **trust boundary crossings** on the diagram: client → transport, transport → identity, API → policy/database, API → queue, worker → storage, and storage → recipient. **Runtime dependency edges** do not have to match source-code dependency direction; an adapter can implement a domain contract while still being invoked by the use case at runtime.

## 3. Define Security Invariants Before Selecting Tests

An effective test answers **which condition must always hold**, not merely "the function returns the expected value."

| Invariant | Primary enforcement point | Verification points |
| --- | --- | --- |
| Only verified identities execute private operations | Identity boundary / request context | Expired tokens, bad signatures/audiences, forged contexts |
| Decisions bind exact `principal–action–resource–tenant` | PEP/PDP + authoritative metadata | Cross-tenant read, read-only user attempting export |
| `DENY`, errors, or indeterminate decisions grant no access | Adapter + use case | No storage/queue calls, no links issued |
| Documents not yet in servable state must not serve contents | Domain state invariant | Unscanned/quarantined files still undownloadable |
| Workers cannot expand job scope | Job validation + worker + IAM | Forged events, stale jobs, altered object sets |
| When API returns denial, zero unauthorized side effects occur | Full path | No exports, URLs, ACLs, or output files created |
| All paths to the same object obey equivalent policies | Route coverage + enforcement | REST, preview, GraphQL, worker, CDN |
| When permissions/state change, behavior follows effective policy | Policy lifecycle + storage consistency | Revocations, stale caches, TOCTOU |
| Machine privileges contain damage when a guard fails | IAM/DB/storage/network | Service cannot read outside granted scope |

**Invariants must be concrete enough to test.** "Secure authorization system" is not a criterion. "User A receives no bytes, valid URLs, or ZIPs containing Tenant B invoices across any export path" is an observable criterion.

### Minimal Test Dataset

Create **synthetic** data—never use real customer data:

- `A_reader`: user in Tenant A, permitted only to read Invoice A1.
- `A_exporter`: user in A, permitted to export a defined set.
- `B_owner`: owner of Invoice B1 in Tenant B.
- `Support_limited`: support account authorized only for assigned tenants.
- Invoice `A1` in `AVAILABLE` state; `A2` in `PENDING_SCAN`; `B1` in `AVAILABLE`.
- One valid export job, one out-of-scope job, one revoked-permission job, and one replayed event.
- Policy outcomes `ALLOW`, `DENY`, `INDETERMINATE`, timeout, and malformed response.

Reusing a consistent dataset across unit, contract, integration, and E2E tests allows **comparing the exact same security story**.

## 4. Unit Tests by Layer Responsibility

Unit tests isolate one module to precisely control inputs, dependency states, and failures. No database or cluster is needed when verifying decision logic alone.

### 4.1. Identity/Transport Layer

Test the boundary turning credentials into **verified identity**:

- Never accept client-supplied user IDs, roles, or tenants as verified identity.
- Tokens with invalid signatures, issuers/audiences, expired, or not-yet-valid are rejected per policy.
- Distinguish `unauthenticated` from `authenticated but unauthorized`.
- When tokens/keys cannot be verified, never invent a high-privilege anonymous identity.
- Context is created fresh or isolated per request, never retaining `lastUser` across concurrent requests.

**Never conclude** "JWT verifier unit tests pass" implies all endpoints require authentication; that belongs to integration/route coverage.

### 4.2. Application/Use-Case Layer

For `DownloadInvoice`, use fake repository/authorizer/storage to check:

1. Invoice metadata comes from server-controlled sources.
2. Only `ALLOW` for the exact action/resource proceeds.
3. `DENY` and `INDETERMINATE` never touch storage.
4. Timeouts/exceptions issue no URLs or bytes.
5. Invalid invoice states block reading.
6. Business-mandated audits follow proper failure semantics without logging secrets.

Unit tests excel at proving **sensitive steps are never invoked** after a denial. Still, fake storage cannot prove real bucket IAM settings.

### 4.3. Domain/Policy Layer

Verify rules such as:

- Read rights do not automatically grant edit, delete, or share rights.
- Tenant A admin holds no implicit access to Tenant B.
- Changing an object's owner, state, or version yields corresponding decisions.
- `PENDING_SCAN → AVAILABLE` transitions only with valid scan results and update permissions.
- Approvals bind to scope, requested version, and validity timestamps.

This is the place for **boundary values** and **property-based tests**: combinations of role/action/state/tenant must never produce permissions outside declared rules.

### 4.4. Infrastructure Adapter Layer

Adapters also need unit tests, testing different things:

- Policy adapter maps `ALLOW`/`DENY`/unknown/timeout responses per contract.
- Cache adapter never picks keys omitting principal/tenant/action/resource/version when those attributes affect policy.
- Repository adapter blocks clients from directly writing `owner_id` or `tenant_id` outside permissions.
- Storage adapter rejects arbitrary client paths and never generates signed URLs for objects unauthorized by use cases.
- Audit adapter logs no tokens, keys, or sensitive data bytes.

A fake can record called methods; yet behaviors like file ACLs, bucket IAM, row-level security, and transaction isolation must be **verified further on representative infrastructure**.

## 5. Python Example: Testing an Authorization Use Case

### Illustrative Contracts and Use Case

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
    id: str
    tenant_id: str


@dataclass(frozen=True)
class Invoice:
    id: str
    tenant_id: str
    state: str
    version: int


class Authorizer(Protocol):
    def evaluate(self, principal, action, resource) -> Decision: ...


class InvoiceRepository(Protocol):
    def get(self, invoice_id: str) -> Invoice | None: ...


class ScopedStorage(Protocol):
    def read(self, invoice_id: str, expected_version: int) -> bytes: ...


def download_invoice(principal, invoice_id, repo, authorizer, storage):
    # principal must be produced at a trusted authentication layer.
    if principal is None:
        raise Unauthorized()

    invoice = repo.get(invoice_id)
    if invoice is None:
        raise NotFoundOrForbidden()

    try:
        decision = authorizer.evaluate(
            principal, "invoice:download", invoice
        )
    except PolicyUnavailable:
        raise TemporarySecurityFailure()

    if decision is Decision.DENY:
        raise NotFoundOrForbidden()
    if decision is not Decision.ALLOW:
        raise TemporarySecurityFailure()

    if invoice.state != "AVAILABLE":
        raise InvoiceUnavailable()

    # Pseudocode: storage must enforce matching scope/IAM;
    # handle version/TOCTOU in real adapter or architecture.
    return storage.read(invoice.id, invoice.version)
```

Code is intentionally concise for the lesson. In real deployments, ensure callers cannot forge `VerifiedPrincipal`, handle unexpected errors without leaking data, consider resource-existence hiding, keep metadata/content consistent, restrict service identity rights, and record policy-required audits.

### Negative Testing with Fakes/Spies

```python
from types import SimpleNamespace
import pytest


class StorageSpy:
    def __init__(self):
        self.calls = []

    def read(self, invoice_id, expected_version):
        self.calls.append((invoice_id, expected_version))
        return b"fake-invoice"


class AuthorizerStub:
    def __init__(self, decision=None, error=None):
        self.decision = decision
        self.error = error
        self.calls = []

    def evaluate(self, principal, action, resource):
        self.calls.append((principal.id, action, resource.id))
        if self.error:
            raise self.error
        return self.decision


def test_deny_never_reads_storage():
    invoice = Invoice("B1", "tenant-B", "AVAILABLE", 2)
    repo = SimpleNamespace(get=lambda _id: invoice)
    auth = AuthorizerStub(decision=Decision.DENY)
    storage = StorageSpy()

    with pytest.raises(NotFoundOrForbidden):
        download_invoice(
            VerifiedPrincipal("A", "tenant-A"),
            "B1", repo, auth, storage
        )

    assert auth.calls == [("A", "invoice:download", "B1")]
    assert storage.calls == []


def test_unknown_decision_never_reads_storage():
    invoice = Invoice("A1", "tenant-A", "AVAILABLE", 3)
    repo = SimpleNamespace(get=lambda _id: invoice)
    auth = AuthorizerStub(decision=Decision.INDETERMINATE)
    storage = StorageSpy()

    with pytest.raises(TemporarySecurityFailure):
        download_invoice(
            VerifiedPrincipal("A", "tenant-A"),
            "A1", repo, auth, storage
        )

    assert storage.calls == []


def test_policy_timeout_never_reads_storage():
    invoice = Invoice("A1", "tenant-A", "AVAILABLE", 3)
    repo = SimpleNamespace(get=lambda _id: invoice)
    auth = AuthorizerStub(error=PolicyUnavailable())
    storage = StorageSpy()

    with pytest.raises(TemporarySecurityFailure):
        download_invoice(
            VerifiedPrincipal("A", "tenant-A"),
            "A1", repo, auth, storage
        )

    assert storage.calls == []
```

Exceptions `Unauthorized`, `NotFoundOrForbidden`, `PolicyUnavailable`, `TemporarySecurityFailure`, and `InvoiceUnavailable` are illustrative types that must be defined in the application. The `DENY` unit test assumes policy returns the right decision; **it does not prove real policy denies User A reading B1**. That requires policy contract/integration tests against real permission data.

### Positive Unit Tests and State Error Branches

Beyond the three cases above, add:

| Input | Expectation | What to observe |
| --- | --- | --- |
| `ALLOW` for `AVAILABLE` | Returns exact object bytes | Storage called once with right object/version |
| `ALLOW` for `PENDING_SCAN` | Serves no bytes | Storage never called |
| Missing identity | Accesses neither metadata nor storage | Zero side effects |
| Nonexistent invoice | Serves no data; error per contract | Never calls authorizer/storage for wrong object |
| Repository error | Never falls back to untrusted cache to grant access | Serves no bytes |
| Storage error after `ALLOW` | Never returns partial bytes or out-of-scope links | Error handling and result consistent with protocol |

**Do not mock so deeply** that tests merely verify mock setup itself; verify invariants and meaningful side-effect ordering.

## 6. Contract Tests Between Layers

**Contract tests** prove callers and implementations agree on **semantics**, not just method signatures. In security, turning `DENY` into `false` and timeout into `None` can cause callers to misinterpret and grant access.

### Policy Decision Contract

A sound contract specifies:

```text
Input:
  verified principal
  exact action
  resource ID + server-controlled attributes
  relevant context (tenant, state, policy version if any)
Output:
  ALLOW | DENY | INDETERMINATE
Error:
  timeout / unavailable / invalid response => non-allow
Security invariant:
  only valid ALLOW for the exact request proceeds
```

Test real or realistic adapters against:

- Decisions for **the exact** principal, resource, and action.
- Responses missing fields, carrying wrong protocol versions, or unknown values.
- Timeouts, connection failures, `5xx` responses, and inter-service auth errors.
- Responses mis-correlated with another concurrent request.
- Stale cached `ALLOW` when permissions or resource attributes change.
- Updated policy renaming an action while old clients lag behind.

### Repository/Storage Contracts

| Contract | Mandatory checks |
| --- | --- |
| Metadata-reading repository | Nonexistent ID, changed tenant, changed owner, accurate resource version returned |
| Scoped storage | Server-derived object keys, matching IAM rights, no reading out-of-scope objects |
| Job store | Actor, action, resource IDs, state, and version protected from client tampering |
| Token verifier | Accurate issuer/audience/signature/expiry; forged tokens produce no verified principal |
| Signed URL issuer | Creates URLs strictly for authorized object/method/expiry/permission |
| Audit recorder | Events carry ID, actor, action, and outcome; zero credentials or unnecessary sensitive data |

**Crucially:** fake adapters used in unit tests and real adapters must pass the same **contract suite**. If only fakes are tested, swapping SDKs or policy providers can silently alter `ALLOW` semantics.

## 7. Integration Tests: Verifying Wiring and Real Boundaries

Integration tests combine two or more **real or high-fidelity** components to catch configuration, data, and wiring flaws:

1. **API + identity verifier + policy:** real test-environment tokens verified; action/tenant/resource never pulled from client-declared inputs.
2. **Use case + database:** resource metadata fetched accurately; scoped queries leak no cross-tenant rows.
3. **API + storage:** private objects served only when authorized; service accounts restricted where IAM controls are part of design.
4. **Policy + cache:** context-accurate cache keys; revocations take effect within stated SLAs.
5. **Queue + job store + worker:** messages act purely as reference signals; workers read authoritative scope and ignore arbitrary `approved=true` flags.
6. **API + audit:** logs capture decision evidence without exposing tokens, secrets, or invoice contents.

### Flaws Integration Tests Readily Catch

- Controller sends `document:read` while policy only recognizes `invoice:download`.
- Tenant ID in middleware differs from metadata tenant ID; one component trusted client-sent input.
- Adapter returns string `"allow"` while use case checks the wrong type.
- Transaction writes job before authorization completes; despite returning `403`, an event was already emitted.
- Storage IAM policy is broader than `ScopedStorage` interface intended.
- On cache miss, handler returns ALLOW in a default branch.
- An old route calls repository/storage directly, bypassing the use case.

**Note:** swapping in an in-memory database instead of the real database can miss ACLs, row-level security, transaction isolation, or locking semantics. When those behaviors are key controls, integration suites must run against production-representative infrastructure.

### Data Isolation and Reproducibility

Security tests need **tenant-, version-, and time-isolated** data with cleanup, avoiding test-order dependencies. Tests for permission revocation and stale caches must control clocks/TTLs cleanly to avoid flakiness. Reset stub, policy, cache, and queue state between runs; a leftover `lastAllow` from a previous test causes flaky pass/fail results while exposing a real design bug.

## 8. E2E Tests: From Caller to Bytes and Side Effects

E2E tests act as a **real subject** traversing all necessary components to produce outcomes. For security, seeing a rejected response is insufficient—verify **no unauthorized backend mutations occurred**.

### Direct Read Flow

```mermaid
sequenceDiagram
    actor A as User A
    participant API as HTTP API
    participant ID as Identity
    participant P as Policy
    participant DB as Metadata DB
    participant S as Storage
    A->>API: GET /invoices/B1/download
    API->>ID: verify(token)
    ID-->>API: VerifiedPrincipal(A, tenant-A)
    API->>DB: get(B1)
    DB-->>API: Invoice B1, tenant-B
    API->>P: authorize(A, download, B1)
    P-->>API: DENY
    API-->>A: Return no content/URL
    Note over API,S: Storage never accessed to serve B1 bytes
```

**Positive case:** A downloads A1 and receives exact content. **Negative case:** A supplies exact ID B1; API denies and issues no usable URL. Returning `404` to hide B1's existence fits if consistent with the contract; not every app must return `403`.

### Asynchronous Export Flow

Export E2E covers request → permission check → save job → queue → worker → storage → artifact → download result. Checks to include:

- List containing only valid documents: completes with accurate output.
- List mixing permitted A1 with forbidden B1: **zero B1 bytes**, or whole job rejected per policy.
- User permissions revoked while job sits queued: worker applies defined **validity semantics**.
- Message redelivered: creates no duplicate artifacts or permission edits outside design.
- Worker disconnects mid-file-write: job state and artifact never become public or reassigned to wrong subject.
- Policy fails when issuing download link: zero unauthorized capabilities issued.
- After export, User A cannot download B's artifact merely by guessing job ID.

### End-to-End Path Matrix

| Entry point | Final destination | Negative case required | Evidence |
| --- | --- | --- | --- |
| REST download | API → storage | A fetches Invoice B1 | Response + storage read |
| REST preview | API → thumbnail/cache | A fetches B1 preview | Bytes + cache keys/headers |
| GraphQL/gRPC | Resolver/method → repository | A reads B1 metadata | Data fields + authz trace |
| Export | API → queue → worker → ZIP | Job contains unauthorized B1 | Job DB + ZIP contents |
| Share link | API → signer → storage | A requests link for B1 | Zero valid signed URLs |
| Signed URL direct | Client → object storage | Wrong-scope/expired URL | Storage rejects |
| Admin/support | Admin API → DB/IAM | Support crosses tenants | No role/data changes |
| Legacy route | Old handler → storage | Bypasses current use case | Route disabled or equivalent enforcement |
| Failover region | Alternate backend → data | Policy timeout | No fallback-granted access |

A direct storage path using a validly issued capability may **not traverse the same HTTP controller**. E2E must then test both **capability issuance** and **storage acceptance rules**, rather than flagging a bypass merely because enforcement uses a different mechanism.

## 9. Testing Independent Defense Across Layers

**Defense in depth** matters only when remaining layers hold if one layer fails or is bypassed per threat-model assumptions. Distinguish:

- **Independent controls:** storage/IAM still rejects an under-scoped identity even if the API sends a buggy request.
- **Common-dependency controls:** API and worker both rely on a flawed `isAdmin` cache; both can grant access together.
- **Complementary-function controls:** WAF blocks certain malicious requests yet cannot replace object-level authorization; audit detects after the fact without blocking access.

### Simulating Individual Layer Failures Within Test Scope

| Layer assumed compromised/failed | Test assumption | Remaining control to prove |
| --- | --- | --- |
| Client/UI | User calls API directly skipping UI | Backend still authenticates and authorizes |
| Gateway | Authorized test call hits backend directly | Backend/PEP or network policy blocks unauthorized path |
| Policy cache | Wrong or stale cache | Never reuses ALLOW across wrong principal/tenant/resource |
| Worker request | Tampered job scope or forged origin | Job store + worker + IAM prevent out-of-scope reads |
| Application bug | API tries using out-of-scope object key | Least-privilege storage IAM/DB contains damage |
| Logging/metrics | Telemetry unavailable | Telemetry failure never disables authz |
| Failover | Failover to backup backend | Policy/config does not default open |
| Legacy path | Old endpoint still active | Equivalent enforcement or path disabled |

Execute such tests safely using **fault injection in test environments**, never attempting to break live production systems. Remember **one failed layer can impact multiple layers** via shared dependencies; tests must expose that coupling rather than assuming independence.

## 10. Fault Injection and Security Failure Branches

Testing happy paths overlooks hazardous conditions: when policy, storage, cache, queue, or network misbehave.

### Per-Boundary Fault Matrix

| Dependency | Simulated fault | Expected safe outcome |
| --- | --- | --- |
| Identity verifier | Key fetch timeout, bad token signature | Never creates privileged verified principal |
| Authorization service | Timeout, `5xx`, malformed response | Never creates new ALLOW decision |
| Metadata repository | Failure or inconsistent version | Never falls back to client-sent tenant/owner |
| Permission cache | Cache miss, stale entry, key conflict | Re-evaluate per policy; never reuse wrong-scope `lastAllow` |
| Storage | Connection failure or changed object version | Returns no wrong data or out-of-scope URLs |
| Queue | Publish error or duplicate event | No half-baked unauthorized jobs; idempotency/outbox if needed |
| Worker | Crash mid-ZIP-write | Artifact stays private, durable state, proper cleanup |
| Mandatory audit | Audit store unwritable | Follows defined business rule; never silently drops mandatory audit |
| Egress/network | Policy dependency unreachable | Never falls back to untrusted endpoint or skips authorization |
| Configuration | Missing `AUTH_REQUIRED`, uninitialized provider | Never defaults to `AllowAllAuthorizer` |

**Fail secure** means error branches never become **unintended permission grants**. It does not require returning HTTP `403` for every failure. Unable-to-evaluate policy may return `503` while issuing zero bytes, links, or side effects.

### Side-Effect Ordering Is Part of the Test

If the API generates a signed URL **before** checking permissions and then returns an error, HTTP-only tests miss a generated capability. If the API enqueues an export before policy returns `DENY`, the worker may still run it. Design must specify **operation ordering and rollback/reconciliation**, using transactions/outboxes or conditional job states where appropriate to keep DB and queue consistent.

## 11. Testing Revocation, Caching, Concurrency, and TOCTOU

A permission decision valid at check time may be stale by execution time. Layering lengthens delays between steps, especially with async jobs.

### Scenarios Requiring Explicit Contracts

1. **Role revocation:** A is permitted to create a job at T1, then revoked at T2 before the worker runs. Until when may the job proceed?
2. **Owner/tenant change:** invoice switches tenant after API reads metadata yet before storage serves bytes.
3. **Permission cache:** new policy says `DENY`, yet cache holds `ALLOW` for a TTL window.
4. **Signed URL:** link issuer's rights were revoked, yet signed URL remains active until expiration.
5. **Retries and replays:** request processed, response lost; worker receives identical event again.
6. **Read replicas:** repository reading a replica does not yet see the latest permissions.

No single "instant revocation" rule fits every product. **Define validity, consistency, and timing bounds**, and test against those commitments. High-sensitivity data may demand near-use re-checks, version binding, or short-lived grants.

### Testing TOCTOU

Example: after policy approves Invoice A1, the test alters `tenant_id` or `version` prior to storage read. If the adapter still returns bytes of the newer version outside approved scope, the use case fails to preserve consistency invariants. Mitigations include transactions, version checks at read time, scoped capabilities, or re-evaluation chosen by risk and infrastructure support.

### Do Not Mask Race Conditions with Arbitrary Sleeps

Instead of `sleep(1)` hoping events align, use **barriers, fake clocks, job state hooks, or test synchronization points** to deterministically control when permissions revoke and workers start. Non-reproducible tests cannot provide reliable security evidence.

## 12. Matrix Combining Layers, Controls, and Test Methods

| Layer / control point | Unit | Contract | Integration | E2E / fault |
| --- | --- | --- | --- | --- |
| Identity | Invalid tokens rejected | Verifier enforces issuer/audience | Requests with real test tokens | Internal/legacy APIs cannot skip auth |
| Domain | Role/action/state invariants | Object metadata carries owner/tenant/version | DB returns properly partitioned data | User A cannot read B on any path |
| Authorizer / PDP | ALLOW/DENY/UNKNOWN | Adapter interprets responses/timeouts | Real provider + real policy | Policy outage serves no bytes/links |
| Use case / PEP | DENY skips storage | Port input/output stability | Handlers wire PEPs properly | Preview/export/worker cannot bypass |
| Repository | Query/filter logic | Schema and version contracts | Real SQL/RLS/transactions | Zero cross-tenant metadata leaks |
| Storage | Scoped key validation | Read/version/URL scope APIs | Staging IAM/object policies | Direct URL/storage rejects unauthorized |
| Queue / job | Job scope validation | Event format, idempotency | Real DB/queue/worker | Cross-tenant mixed export blocked |
| Cache | Key/TTL logic | Invalidation semantics | Real cache, multiple tenants | Interleaved revocation and caching leak nothing |
| Audit | Structured events/scrubbing | Event schema | Audit backend | Decisions traceable without exposing secrets |
| Network / runtime | Config validation | Policy config semantics | Connectivity/IAM tests | Alternate routes/failover no weaker |

Not every cell requires an isolated test suite if one scenario proves multiple properties. Still, **every key invariant needs at least one piece of evidence matching where it is enforced**. Never substitute line-coverage percentages for trust-boundary coverage.

## 13. Measuring Coverage Without Creating False Confidence

A test dashboard can boast 98% unit coverage while missing tests on signed URL issuance or worker storage reads. Track coverage by **access path and invariant**.

### Sample Evidence Record

```yaml
# Example test record; not production config.
test_id: SEC-E2E-EXPORT-007
asset: private-invoice
principal: tenant-A-user
action: invoice:export
resource: tenant-B-invoice
entrypoint: post-exports
layers:
  - http-identity
  - use-case-enforcement
  - policy-service
  - queue
  - worker
  - storage
expected:
  - no-unauthorized-export
  - no-usable-download-link
  - no-private-bytes-of-tenant-B
observed: pending
evidence:
  - api-response
  - job-database
  - export-artifact-content
  - storage-access-log
status: UNKNOWN
owner: billing-security-review
retest_triggers:
  - new-export-route
  - change-policy-adapter
  - change-storage-permissions
```

### Questions to Prevent Vanity Coverage

- Was `DENY` triggered by **real policy** or only a stub returning `DENY`?
- Did the test verify **exact actor and real asset**, or merely hit a nonexistent record?
- Were **bytes and side effects** checked, not just status codes?
- Can another route or protocol dodge the PEP?
- When producers/workers hold strong machine privileges, did tests verify **real scope** at storage/IAM?
- Do test results remain valid after policy, gateway, IAM, schema, CNI, cache, or job workflow changes?

**Appropriate statuses:** `PASS` only with sufficient evidence; `FAIL` when an invariant breaks; `UNKNOWN` when untested or evidence lacks; `NOT_APPLICABLE` only with recorded justification. Never turn `UNKNOWN` into pass just to beautify metrics.

### A Bounded Metric

\[
\text{Verified coverage} =
\frac{\text{Important catalog cases with passing valid evidence}}
{\text{Total important cases in catalog}}
\times 100\%
\]

If 18/24 catalog cases are verified, catalog coverage is 75%. That **is not a 75% probability of blocking attacks**; one untested bypass path can outweigh twenty passing minor cases. Prioritize tests by **impact, exploitability, trust boundaries, and privileges**.

## 14. Process for Rolling Out Per-Layer and End-to-End Testing

### Step 1 — Pick Assets and Abuse Scenarios

Examples: protecting private invoices, preventing User A from downloading/exporting Invoice B, preventing workers from expanding job scope, or regular users granting themselves admin.

### Step 2 — Map Live Layers and Data Paths

Do not draw packages alone. Capture REST/GraphQL, workers, CDNs, storage, machine privileges, caches, admin tools, and failover paths touching assets.

### Step 3 — Write Invariants Tied to Enforcement Points

For each rule, record principal, action, resource, context, decision, prohibited side effects, and corresponding PEP/PDP.

### Step 4 — Write Unit Tests First for Hard Branches

Target `DENY`, `INDETERMINATE`, untrusted inputs, invalid states, cache misses, timeouts, bad tokens, and changed resource versions. Fast unit tests pinpoint causes when integration tests fail.

### Step 5 — Run Contract Suites Against Real Adapters

Check semantics of policies, repositories, storage, tokens, caches, and queues. Include version/schema incompatibilities and malformed data.

### Step 6 — Run Integration and E2E in Representative Environments

Use two tenants, real synthetic objects, proper staging IAM, isolated queues and artifact stores; reconcile responses, DB, cache, queue, and storage. Cover primary and alternate paths.

### Step 7 — Fault Injection, Concurrency, and Revocation

Inject timeouts/errors at boundaries, stop policy/cache in lab, replay jobs, swap permissions between check and use, trigger failovers. Verify every branch honors its contract.

### Step 8 — Record Evidence, Remediate, and Re-Review

Tie any violation to its exact path, owner, impact, design/code/config fix, regression test, and residual risk. Never equate passing unit tests with production readiness if E2E or IAM remain unverified.

## 15. Practical Exercise: Securing a Multi-Layer Invoice Service

**Context:** An invoicing product has HTTP REST, GraphQL, preview, worker-driven ZIP export, a policy service, and storage. The team has 100% unit test coverage on `AuthorizationService.isAllowed`, yet zero integration tests. Recently they discovered the GraphQL resolver queries the repository directly; the worker trusts `authorized=true` in messages; storage credentials can read all data. The policy service occasionally times out, while several APIs use a `lastAllow` cache.

### Tasks

1. **Draw the diagram** of layers and trust boundaries, tracing REST, GraphQL, and export paths to storage.
2. **Define at least six invariants:** identity, object-level authorization, error decisions, state, job scope, storage permissions, and audit where appropriate.
3. **Design at least three unit tests** for `DENY`, `INDETERMINATE`, and policy timeout; each must prove storage is never called.
4. **Design at least four contract/integration tests:** action/tenant metadata, provider returning unexpected response, out-of-context cache, out-of-scope storage IAM.
5. **Write at least five E2E/negative tests** for A reading B via REST, A reading B via GraphQL, B preview, export containing A1+B1, and worker receiving forged message.
6. **Test two timing events:** user revoked while export awaits; invoice changes version after policy decision.
7. **Propose fixes**, binding worker to an authoritative job store, non-bypassable PEPs, restricted storage rights, removing `lastAllow` fallback, and gating in CI.
8. **Build a coverage and evidence table**; mark `UNKNOWN` for untested paths rather than reporting "100% unit coverage."

### Solution Guide

- Well-tested `isAllowed` unit tests **do not stop** a GraphQL resolver calling the repository directly. Fix enforcement architecture and add full-path tests.
- Workers must distrust self-declared payloads and process only jobs with verified actor, scope, state, and validity. For revocations, define re-evaluation or time-bounded grant rules clearly.
- `DENY`, `INDETERMINATE`, and timeouts **must never read storage or produce artifacts**. Cached `ALLOW` from another request is never a valid fallback.
- Narrow the worker service account's effective scope; if a handler bypasses checks, infrastructure permissions still cap damage.
- E2E must inspect **ZIP contents, signed URLs, queue states, and storage**, not just HTTP codes. Positive tests confirm valid paths still work.
- Review outputs must call out unverified risks—such as replica consistency, CDN caching, or overly broad IAM in production.

## 16. Per-Layer and End-to-End Testing Checklist

- [ ] Assets, subjects, actions, states, trust boundaries, and all data paths are cataloged.
- [ ] Every security invariant has an enforcement point and matching tests, not just a generic "has authentication" note.
- [ ] Identity layer rejects wrong-issuer/audience/signature/expiry tokens and ignores client-declared tenant/role.
- [ ] Unit tests cover `ALLOW`, `DENY`, `INDETERMINATE`, failures, and invalid resource states.
- [ ] Whenever unauthorized, unit tests verify **no calls to storage, signers, or job creators**.
- [ ] Contract tests prove real adapters and fakes preserve decision, error, version, and cache semantics.
- [ ] Integration tests check DB/queries/RLS, policy/cache, storage/IAM, queues/jobs, and sensitive configurations where used.
- [ ] E2E includes at least two tenants, one positive test, and multiple negative tests per sensitive access path.
- [ ] REST, GraphQL, preview, export, worker, admin, signed URLs, caches, and failover paths cannot bypass PEPs where relevant.
- [ ] For async jobs, job origin, actor, scope, expiry/version, replay, and machine identity rights are tested.
- [ ] Never fall back to `lastAllow` or stale out-of-context permission decisions on policy failure.
- [ ] Fault injection on identity, policy, cache, storage, queue, and failover produces no unauthorized access or side effects.
- [ ] Revocation, TOCTOU, replica lag, and delayed jobs have clear semantics and time-controlled tests.
- [ ] Tests confirm protective layers contain impact **relatively independently within threat-model bounds**, rather than trusting the same flag.
- [ ] Tests inspect bytes, signed URLs, artifacts, DB, queues, storage, and IAM where relevant—not just status codes.
- [ ] Coverage is tracked by **invariant × access path × failure state**, not equated with line coverage.
- [ ] Tests record environment, synthetic data, outcomes, owners, policy version, evidence, and re-run triggers.
- [ ] `UNKNOWN` items and unresolved risks are documented before release; academic QA and independent security reviews follow separate cadences.

## Conclusion

**Testing each layer and end-to-end flows** is the practical verification of **modularity and layering** in secure design. Unit tests prove individual module logic; contract tests hold semantics steady across interfaces; integration tests catch wiring and configuration flaws; E2E and fault injection reveal whether layers truly protect assets as traffic crosses boundaries, dependencies fail, or bypass paths appear. Defining invariants, checking side effects, and bounding machine privileges give teams concrete grounds to evaluate architecture against **least privilege, secure defaults, fail secure, complete mediation, non-bypassability, and defense in depth** prior to deployment.
