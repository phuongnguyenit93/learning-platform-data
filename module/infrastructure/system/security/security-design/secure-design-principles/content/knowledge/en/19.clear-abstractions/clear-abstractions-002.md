# Interfaces Protecting Security Invariants

## Learning Objectives

After this lesson, you will be able to:

- Explain a **security invariant** and the role of **clear interfaces** in ensuring security conditions are upheld across an operation's entire lifecycle.
- Distinguish an interface built merely for code reuse from an interface with a **security contract**: trusted inputs, preconditions, valid outputs, permitted side effects, and failure behavior.
- Design narrowly scoped APIs that force execution through controls before reading or writing resources, rather than letting callers assemble fragmented steps that are easy to omit.
- Identify boundaries between **authentication, authorization, domain state, persistence, storage, and workers**; recognize where an interface can be bypassed.
- Apply **least privilege, secure defaults, fail secure, complete mediation, and defense in depth** to protect invariants across both synchronous and asynchronous paths.
- Design **unit, contract, integration, and end-to-end tests** for `ALLOW`/`DENY`/`ERROR` conditions, cross-tenant access, state changes, race conditions, and side effects.
- Evaluate trade-offs among interface usability, privilege scope, complexity, and verifiability before implementing an architecture.

## 1. What Does "Interfaces Protecting Security Invariants" Mean?

An **interface** is the communication boundary between components: a function, class, service API, command handler, message schema, or storage interface. An interface describes **what another component may request**, the conditions that must be met, and the outcomes allowed to occur.

A **security invariant** is a statement that must **always hold true at the specified times and scopes**, regardless of whether the system handles a valid request, an unauthorized request, an exception, a retry, or a delayed job. For example:

> For a private document D owned by tenant B, for a user A belonging to tenant A who has not been shared D, **no read path returns D's content or issues a valid capability to read D to A**.

An interface that protects invariants is not merely a function named `checkPermission()`. It structures data flows and operations so that:

1. **Inputs and authoritative sources are explicit:** never use a client-sent `tenantId` or `role` as proof of permission.
2. **Preconditions are explicit:** identity is verified; the resource has trusted metadata; the specific action is authorized.
3. **Enforcement points are non-optional:** sensitive operations cannot occur without a valid authorization decision.
4. **Outputs and postconditions are explicit:** only returns content for the authorized resource/scope; produces no unauthorized side effects.
5. **Errors do not open access:** `DENY`, timeouts, and indeterminate results never turn into `ALLOW`.
6. **Hard to misuse:** callers do not have to remember scattered manual steps or directly invoke an unrestricted privileged adapter.
7. **Backed by test evidence:** the interface can be tested independently, while also being verified end-to-end and across infrastructure boundaries.

This is the spirit of **clear abstractions**: expressing a concrete capability, its responsibilities, and its security limits. Unnecessary details such as SQL structure, bucket paths, or vendor token formats should be hidden behind an appropriate contract, yet **security conditions must never be hidden to the point that reviewers cannot see where they are enforced**.

### Short Example

**Easy-to-misuse design:** controllers manually call `loadInvoice()`, `isOwner()`, and `readObject()`. A new endpoint can forget `isOwner()` while still calling `readObject()`.

**Clearer design:** controllers call `InvoiceApplication.download(principal, invoiceId)`. The use case fetches authoritative metadata, evaluates permission for `invoice:download`, verifies state, and only then asks storage to read the specific object. The storage adapter is also constrained by IAM and scope.

**Key point:** the second interface is better only if bypass paths are controlled. If controllers still have access to a broad `storage.readAnyObject(path)`, the invariant can still be broken.

## 2. Define Invariants Before Drawing Classes and Naming APIs

To design a secure interface, first answer **what must always be protected**, not simply "do we need a new class?"

### 2.1. Common Categories of Invariants

| Category | Verifiable invariant | Asset or impact |
| --- | --- | --- |
| **Identity** | Never perform private operations without a contextually verified identity | Sessions, tokens, workload identities |
| **Object authorization** | User A cannot read/write objects belonging to tenant B without permission | Invoices, documents, metadata |
| **Action separation** | View permission does not automatically grant export, share, delete, or admin | Sensitive operations |
| **Domain state** | Unscanned files or unapproved orders cannot be published or transferred | Workflow state |
| **Delegation** | Delegated permissions never exceed actor, action, resource, tenant, expiry, and scope | Capabilities, jobs, signed URLs |
| **Secret handling** | Callers never receive signing keys, plaintext secrets, or secret-read rights unless truly needed | Keys, credentials |
| **Failure** | Without a valid `ALLOW` decision, no data, jobs, or new URLs are issued | Content and side effects |
| **Consistency** | Metadata and content used remain consistent with the authorization decision per policy | TOCTOU, versions, caches |
| **Isolation** | One worker/job cannot modify or download another job/tenant's artifacts without authorization | Temp files, queues, storage |
| **Audit** | Sensitive actions have appropriate audit evidence without leaking secrets in logs | Monitoring and investigation |

Not every system needs every invariant above. For each chosen invariant, document **its scope and permitted exceptions**. For instance, a system that intentionally issues bearer capabilities for document sharing must state who may issue capabilities and when capability holders may access them, rather than writing an absolute rule forbidding all sessionless access.

### 2.2. Operation Contract Specification Template

```text
Operation: downloadInvoice
Caller: authenticated HTTP handler or validly authorized worker
Input:
  verified principal (never taken directly from request body)
  invoice ID (opaque ID, not a filesystem path)
Authoritative metadata:
  invoice.tenant_id, invoice.state, invoice.version, storage key
Preconditions:
  principal is verified
  authorizer returns ALLOW for invoice:download on the specific invoice
  invoice.state == AVAILABLE
Allowed result:
  content of the exact authorized invoice
Forbidden effects:
  never read/return another invoice's content; never issue unauthorized download URLs
Errors:
  DENY -> no access granted
  INDETERMINATE/timeout -> no access granted
Consistency:
  read resource version must match the chosen contract
```

This contract tells reviewers **who may call it, which data is trusted, and which forbidden outcomes must be tested**. Writing merely "returns `bytes` or throws an exception" strips the critical security semantics from the interface.

## 3. Designing Abstractions Around Trust Boundaries

A multi-tenant SaaS system spans multiple boundaries: untrusted clients, authenticated APIs, business logic, policy services, databases, queues, workers, and storage. Placing interfaces at the right points prevents trust evidence from **being forged or swapped** across zones.

```mermaid
flowchart TD
    U["Untrusted client / request"] --> T["Transport + token verifier"]
    T --> V["VerifiedPrincipal"]
    V --> APP["Application interface: downloadInvoice"]
    APP --> META["Repository: authoritative metadata"]
    META --> DB[("Metadata DB")]
    APP --> PEP{"Authorization + state invariant"}
    PEP --> PDP["Policy decision contract"]
    PDP --> PEP
    PEP -->|"DENY / ERROR"| STOP["No data / side effects"]
    PEP -->|"ALLOW and valid state"| S["Scoped storage interface"]
    S --> OBJ[("Private object storage")]
    APP -->|"Authorized export"| J["Job store / queue"]
    J --> W["Worker: verify job + scope"]
    W --> S
```

This diagram is logical; you do not have to create a microservice for every box. Highlight the **actual privilege points**:

- **Transport → VerifiedPrincipal:** tokens or certificates become identities only after verification against a trusted source. Client-asserted bodies/headers cannot construct privileged principals.
- **Application → policy:** the API must query the exact action, resource, and context; an `ALLOW` decision must not be reused for another object.
- **Application → storage:** storage never accepts arbitrary paths from clients; access must be bound to the verified object.
- **API → job store:** asynchronous messages are only signals; scoped jobs live in a trusted store.
- **Worker → storage:** machine identities must hold least privilege and workers must preserve invariants for delayed jobs.

**Common mistake:** building an unrestricted `FileStorage` and letting every module import it directly. Even if the business layer has `AuthorizedDocumentService`, a new preview route or cron job can call `FileStorage.get(path)` and bypass authorization. An interface protects invariants only when **architecture, access permissions, and tests** disallow such dangerous usage.

## 4. "Hard-to-Misuse" Interfaces vs. Ordinary Helpers

Consider a file download flow:

| Fragmented helper, easy to forget | Interface with a security contract |
| --- | --- |
| `getFile(fileId)` returns metadata, then caller reads manually | `downloadAuthorizedFile(principal, fileId)` checks permissions and reads the exact file |
| `isAuthorized(user, file) -> bool` missing action/context | `authorize(principal, action, resource, context) -> Decision` |
| `storage.read(path)` accepts an arbitrary path | `storage.readScoped(objectId, expectedVersion)` using server-managed keys |
| `createSignedUrl(path)` callable by anyone | Issuer creates capabilities only after checking permissions and scope |
| `queue.publish({"path": ..., "approved": true})` | `createExportJob(actor, boundedResourceIds)` persists authoritative scope |
| `updateOrderStatus(newStatus)` with no guard | `approveOrder(verifiedActor, orderId, expectedVersion)` enforces approval conditions |
| Catch exception and return `True` | `ALLOW`, `DENY`, `INDETERMINATE`, and errors have explicit semantics |

**Design principle:** module APIs should express **security-meaningful business actions**, not merely low-level infrastructure operations. This does not require hiding internal repositories/storage completely; it requires knowing **which callers may access them** and what privileges those components hold.

### Four Elements of a Clear Abstraction

1. **Responsibility:** which invariant does this component protect?
2. **Trusted inputs:** which fields may the caller choose, and which must come from an authoritative source?
3. **Postconditions and errors:** on success or failure, what is guaranteed to have happened or not happened?
4. **Bypass boundaries:** is there any path to achieve the same effect without going through this interface?

A nicely named interface taking an arbitrary dictionary `RequestContext` containing an `isAdmin` field modifiable by the caller **is not a clear security abstraction**.

## 5. Distinguishing Permission Checks from Carried Capabilities

Two common approaches protect actions:

- **Authorization check at execution time:** the service receives a verified identity and object ID, queries policy alongside authoritative metadata, and then executes.
- **Issued scoped capability:** after checking, the service mints proof restricted to an object/action/time window; the executor verifies the capability rather than re-querying policy on every call.

Do not assume every object named `AuthorizedHandle` is a safe capability. If callers can instantiate `AuthorizedHandle("tenant-B")` via a struct/dataclass or pass an `approved=true` string, that data type **proves no permission**.

### Capability Evaluation Table

| Property | Question |
| --- | --- |
| **Issuer** | Can only an authoritative component mint it, or can callers forge it? |
| **Scope** | Does it bind the exact action, object, tenant, audience, and resource version? |
| **Lifetime** | Does it have an appropriate expiry and revocation policy? |
| **Integrity** | Can the executor detect tampering or forgery of the capability? |
| **Transferability** | Is this a bearer capability or bound to a specific recipient? Is that documented clearly? |
| **Replay protection** | When an action may only run once, are there proper nonces/state/idempotency controls? |
| **Executor enforcement** | Does storage/worker actually verify the scope rather than trusting an "authorized" label? |

Within the **same trust boundary/process**, an internal handle with a restricted constructor and encapsulated logic helps avoid API misuse. However, it **does not defend against malicious code running inside the same process with equivalent privileges**. Across process/network/queue boundaries, authentication, integrity verification, or authoritative state lookup is required depending on the model.

## 6. Anti-Pattern Example: An Interface Exposing Excess Privileges

Suppose a SaaS has endpoints to download and export invoices. An implementation like this is easy to misuse:

```python
# ANTI-PATTERN — DO NOT use in production.
def download_unsafe(request, db, storage):
    # Client self-asserts tenant and path.
    tenant = request.json["tenantId"]
    path = request.json["storagePath"]

    invoice = db.get_by_tenant_and_path(tenant, path)

    # Function only checks if user is logged in, not permission on the invoice.
    if request.user.is_authenticated and invoice:
        return storage.read_any(path)  # Service account has full-bucket access.
    raise Forbidden()


def export_unsafe(request, queue):
    # Worker is asked to trust the approved flag in the message.
    queue.publish({
        "actorId": request.user.id,
        "paths": request.json["paths"],
        "approved": True,
    })
    return {"accepted": True}
```

The flaws in this design **do not sit in a single `if` line**:

- Callers choose physical paths and tenants instead of relying on authoritative server metadata.
- `is_authenticated` is confused with **object-level authorization**.
- `read_any` provides broad capability unbound to action or scope.
- Jobs accept arbitrary path lists; the worker can exercise machine privileges on behalf of an unauthorized requester.
- The API may enqueue work before checking permissions.
- No clear specification for `DENY`, timeouts, resource state, revoked access, or versions.
- No boundary to test that **sensitive actions definitely do not occur after denial**.

Renaming `read_any` to `read_secure` is not a fix. Names do not create controls; contracts and real privileges must change.

## 7. Design Pattern: An Invoice Download Use Case Protecting Invariants

### 7.1. Defining Inputs and Small Contracts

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
class InvoiceMetadata:
    id: str
    tenant_id: str
    state: str
    version: int
    storage_key: str


class InvoiceRepository(Protocol):
    def get_authoritative(self, invoice_id: str) -> InvoiceMetadata | None:
        ...


class Authorizer(Protocol):
    def decide(
        self, principal: VerifiedPrincipal, action: str, invoice: InvoiceMetadata
    ) -> Decision:
        ...


class ScopedStorage(Protocol):
    def read_versioned(
        self, tenant_id: str, object_key: str, expected_version: int
    ) -> bytes:
        ...
```

**Important note:** `VerifiedPrincipal` is an immutable data model **post-authentication**, not a cryptographic guarantee; in Python, a caller running in the same process can instantiate this dataclass directly. Principal construction is meaningful only at a **controlled boundary**, and services must never trust objects received over a network merely because their shape matches. Likewise, `ScopedStorage` is a contract name; the implementation must **genuinely** enforce scope, version, and IAM.

### 7.2. Writing the Use Case with an Explicit Authorization Decision Point

```python
def download_invoice(principal, invoice_id, repo, authorizer, storage):
    if principal is None:
        raise Unauthorized()

    invoice = repo.get_authoritative(invoice_id)
    if invoice is None:
        raise NotFoundOrForbidden()

    try:
        decision = authorizer.decide(
            principal, action="invoice:download", invoice=invoice
        )
    except AuthorizationDependencyError as exc:
        raise SecurityServiceUnavailable() from exc

    # Only a single case permits continuing.
    if decision is Decision.DENY:
        raise NotFoundOrForbidden()
    if decision is not Decision.ALLOW:
        raise SecurityServiceUnavailable()

    if invoice.state != "AVAILABLE":
        raise InvoiceUnavailable()

    # Constrained by server-managed object key/tenant/version.
    # The storage adapter must enforce actual IAM and consistency.
    return storage.read_versioned(
        tenant_id=invoice.tenant_id,
        object_key=invoice.storage_key,
        expected_version=invoice.version,
    )
```

This example illustrates only an application contract. `AuthorizationDependencyError` and the other exceptions are hypothetical types. Production systems must also handle unexpected errors, resource-existence disclosure policies, metadata-content consistency, safe logging, and transactions/consistency appropriate to sensitivity.

**The security formula made explicit:**

```text
verify principal
  -> load authoritative resource
  -> authorize principal + action + resource + context
  -> validate state/version
  -> perform strictly scoped storage operation
  -> return only authorized content

DENY / unknown / dependency error
  -> no content
  -> no signed URL
  -> no export job
```

### 7.3. Why "One Function" Is Not Enough to Prevent Bypass

Suppose `download_invoice` is called from REST, while a GraphQL resolver calls `storage.read_versioned` directly. Because the adapter can read content using a broad service identity, GraphQL becomes a bypass path.

You can reduce this risk by:

- Allowing entry points to call only the guarded **application use case**, without injecting privileged storage adapters into arbitrary handlers.
- Placing authorization at a **resource boundary** covering multiple paths, or designing **APIs that require verified scoped grants** for sensitive operations.
- Assigning restricted service accounts/IAM so that even if a handler is misused, impact remains bounded.
- Writing integration/E2E tests for REST, GraphQL, preview, export, workers, and relevant direct read paths.
- Reviewing dependencies and actual permissions: code reviews, DI configurations, manifests, infrastructure policies, and API/queue paths.

An interface is **part of an architecture**, not an automatic security boundary against callers sharing the same runtime privileges.

## 8. Designing State Transitions So Invariants Cannot Be Bypassed

Reads are not the only operations needing clear contracts. **State transitions** are often more sensitive because they cause permanent side effects.

Example invoice state machine:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit with valid permission
    SUBMITTED --> APPROVED: approve with valid role and conditions
    SUBMITTED --> REJECTED: reject with valid role
    APPROVED --> PAID: markPaid after payment confirmation
    REJECTED --> DRAFT: revise per policy
```

**Proposed invariant:** no invoice transitions from `DRAFT` to `PAID` by directly setting `status="PAID"` or calling an unchecked repository update. Transitions are permitted only through domain business actions with explicit preconditions.

### Anti-Pattern: Arbitrary State Setters

```python
# ANTI-PATTERN: interface allows bypassing invariants.
def update_invoice(invoice_id, fields, repository):
    repository.update_fields(invoice_id, fields)
    # Caller can send {"status": "PAID"} even without approval.
```

### Action-Oriented Design

```text
approveInvoice(verifiedApprover, invoiceId, expectedVersion)
markInvoicePaid(verifiedPaymentProcessor, invoiceId, paymentEvidence)
rejectInvoice(verifiedApprover, invoiceId, reason)
```

These operations need **permission checks and state guards** at the write boundary, plus conditional updates/transactions to prevent race conditions rather than reading `status` first and writing unconditionally. Meaningful function names prompt reviewers to ask: *who may approve, in what state, with what evidence, and after an error could approval already have happened?*

### Invariants and Atomicity

If two requests concurrently run `approve` and `reject`, both may observe `SUBMITTED` at read time. An interface that looks "right" at the application tier can still violate invariants if database updates lack **optimistic concurrency control**, locking, or appropriate transactional consistency.

A useful contract states additionally:

```text
approveInvoice:
  preconditions:
    - actor has invoice:approve permission
    - current_state == SUBMITTED
    - current_version == expectedVersion
  atomic effect:
    - at most one state transition succeeds
    - version increments in a controlled manner
  failure:
    - conflict/denied/error never produces unauthorized PAID or APPROVED state
```

This is also how **interface design** connects to **TOCTOU** and transaction boundaries.

## 9. Interfaces for Queues/Workers: Protecting Invariants Asynchronously

An asynchronous flow spans multiple points in time: the request is verified at creation, the job sits in the queue, the worker executes later, the artifact is written, and the download URL is issued. Between steps, **permissions or resources may change**.

### Common Mistake

An API lets clients craft messages:

```json
{
  "actorId": "user-A",
  "tenantId": "tenant-A",
  "resourcePaths": ["/storage/tenant-B/invoice.pdf"],
  "authorized": true
}
```

If the worker trusts `authorized` and `resourcePaths`, an untrusted message can trick the worker into using its own credentials to read tenant B's invoice. This is a **confused deputy** and breaks the cross-tenant invariant.

### Scoped Job Contract

An interface `createInvoiceExport(verifiedPrincipal, invoiceIds)` should:

1. Bound the input set, deduplicate items, and validate size limits.
2. Fetch authoritative metadata and authorize **each individual object** for the `invoice:export` action.
3. Define semantics when one item is unauthorized: e.g., **all-or-nothing** or explicitly returning only valid items; never include forbidden items.
4. Persist the job with `actor`, `action`, `resource IDs`, `scope`, `state`, and `version/expiry` in a trusted store.
5. Publish a message containing only `jobId` and appropriate source authentication info, never trusting client-asserted paths/flags.
6. Have the worker verify the job is valid and **check effective permissions at execution time per the published policy**.
7. Have the worker use least-privilege storage/IAM and write private artifacts bound to owner/scope.
8. Issue result download URLs only after permissions on the artifact are verified.

```mermaid
sequenceDiagram
    actor U as User A
    participant API as Export interface
    participant P as Policy
    participant J as Job store
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    U->>API: createExport([A1, B1])
    API->>P: Check export on each resource
    P-->>API: A1 ALLOW, B1 DENY
    API-->>U: Reject; no authorized job
    Note over J,S: No artifact contains B1
    U->>API: createExport([A1])
    API->>P: Check A1
    P-->>API: ALLOW
    API->>J: Store actor + A1 scope
    API->>Q: Publish trusted job reference
    Q->>W: jobId
    W->>J: Load authoritative job
    W->>P: Check effective permission per policy
    P-->>W: ALLOW / DENY / ERROR
    alt Valid ALLOW
        W->>S: Read only scoped A1
        W->>J: Save private result state
    else DENY / ERROR
        W->>J: Fail job without leaking data
    end
```

### Timing and Revocation Controls

No single option fits every product. Some systems require **rechecking permissions when the worker runs**, while others allow an issued grant to complete within a defined window and scope. The interface must state **the validity contract** and test it; never let an `approved` flag live indefinitely.

Once a job starts running, it also needs mechanisms for **idempotency, preventing duplicate processing, preventing scope tampering, and safe cleanup**. Returning `403` at the API is not enough if an unauthorized artifact was already produced by the worker.

## 10. Failure Semantics Are Part of the Interface, Not Arbitrary Exceptions

Many security flaws start with a function returning `bool` where callers interpret "no result" as permission.

An authorization decision contract should distinguish at minimum:

| Result | Meaning | Sensitive action |
| --- | --- | --- |
| `ALLOW` | Policy permits the **exact request** within verified scope | May proceed after remaining guards |
| `DENY` | Policy determines permission is absent | Do not execute |
| `INDETERMINATE` | Insufficient evidence or unable to decide | Do not execute |
| Timeout/unavailable | Dependency cannot verify | Do not execute; return appropriate error |
| Malformed response | Result cannot be trusted or parsed | Do not execute; record error safely |

"Do not execute" means **returning no data and causing no unauthorized side effects**, not necessarily a single HTTP status code. When the policy service is temporarily failing, returning `503` instead of `403` may be appropriate; the critical rule is never turning errors into permissions.

### Pre- and Post-Decision Side Effect Contracts

A dangerous ordering:

```text
1. createSignedUrl(object)
2. authorize(user, object)
3. if DENY then return 403
```

Even if step 3 returns an error, **a valid URL was already minted in step 1**. A well-secured interface constrains capability issuance and prevents callers from obtaining links before a valid authorization decision exists. Likewise, enqueueing a job before authorizing can cause side effects after the endpoint rejects the request.

When operations span multiple steps across DB and queue, design durable state, transactions/outbox, or compensation/artifact-withholding mechanisms. Never assume an atomic transaction spans all services simply because the use case is a single function.

## 11. Risks That Type Systems and Abstractions Do Not Solve Automatically

**Type safety aids security, but does not itself guarantee runtime authorization.** Key distinctions:

1. **Immutable does not mean authentic.** A `VerifiedPrincipal` dataclass can be immutable yet forged by a caller in the same process. A real authentication boundary is required.
2. **Opaque ID does not mean authorized.** Hard-to-guess UUIDs do not replace object-level auth.
3. **Private methods do not stop privileged callers.** If the process is compromised and holds full-storage credentials, language-level private visibility provides no OS isolation.
4. **Interfaces do not automatically protect network paths.** An internal endpoint hitting the DB/worker directly can bypass the PEP.
5. **Scoped names do not prove narrow IAM.** `readScoped` might be implemented using `readAny` with a weak string-prefix check.
6. **Checking a path once does not prevent TOCTOU.** Symlinks, object versions, or permissions changing between check and read require consistent enforcement.
7. **Layer diagrams do not replace deployment policies.** Services sharing an admin role, shared mounts, or broad network access can break intended isolation.
8. **Mocked tests do not replace integration tests.** A mock `Authorizer` returning `DENY` does not prove production policy interprets `tenant`/`action` correctly.
9. **No abstraction is "permanently secure".** Whenever new routes, workers, storage providers, or capabilities are added, invariants and enforcement points must be re-reviewed.

### When Should Advanced Types Be Used?

Some languages support **newtypes, phantom types, sealed constructors, or refinement types** to distinguish states like `UnverifiedToken` vs. `VerifiedIdentity`, or `RawInvoiceId` vs. `AuthorizedInvoice`. These techniques reduce programming mistakes from mixing up types, yet reviewers must verify **who can construct the type**, where data originates, and what happens at serialization/network boundaries.

If a type is deserialized from JSON without verifying provenance, merely naming it `AuthorizedInvoice` creates no real authorization.

## 12. Reducing Coupling Without Losing Where Invariants Are Protected

Good modularity maintains **high cohesion** within security-responsible modules and **low coupling** to unrelated details.

| Decision | Benefit | What to verify |
| --- | --- | --- |
| Use case depends on `Authorizer` interface | Avoids vendor lock-in; easy to test `DENY/ERROR` | Callers cannot bypass `Authorizer` |
| Repository provides only authoritative metadata | Prevents controllers from inferring tenant from requests | Are query scope, cache, and version handled accurately? |
| Storage port constrained by object/action | Reduces caller privilege surface | Adapter enforces scope/IAM rather than just naming |
| Token verification isolated at a boundary | Prevents controllers from parsing unverified claims | Is construction of verified principals protected? |
| Dedicated job store with authoritative state | Workers do not trust arbitrary messages | Event provenance, idempotency, revocation, and scope |
| Separate policy decision from enforcement | Allows swapping providers and consistent review | Do E2E tests prove every entry point passes through PEP? |
| Action-specific domain API operations | Hard to create workflow-bypassing states | DB transactions/optimistic locking truly protect invariants |
| Dedicated audit contract | Traceability while limiting sensitive data in logs | Mandatory audit failures handled per policy |

**Do not over-abstract:** creating too many wrappers without clear responsibilities obscures authorization decision points, complicates error branches, and inflates call paths. "Clear" means **easy to use correctly and hard to misuse**, not "the more layers, the better."

### Shared Logic and Enforcement Points

A shared `isAllowed` library reduces duplication, yet it **does not force every endpoint to use it**. To achieve complete mediation, inspect **actual execution paths**: application facades, resource services, database permissions, capability verifiers, or equivalent controls. Multiple layers limit damage when one path is missed.

## 13. Threat Modeling Interface Security Invariants

Ask: **If an untrusted caller or a buggy module interacts with it, what can it do that the interface should never allow?**

| Scenario | Threatened invariant | Interface root cause | Mitigation and test |
| --- | --- | --- | --- |
| Client self-asserts `tenantId=B` | No cross-tenant access | Trusting request data as metadata | Server-side metadata; test A reading B |
| Preview endpoint calls `storage.readAny` | Every read path must authorize | Low-level API exposed to handlers | Restrict adapter; test alternate route |
| Policy returns unknown or times out | Errors never grant permission | Misinterpreted bool/nullable results | Enum and fault injection |
| `lastAllow` cache shared across requests | Permission matches principal/action/resource | Shared mutable state with insufficient key | Request isolation; interleaved A/B test |
| Job uses `approved=true` | Workers only run validly scoped jobs | Trusting unauthoritative queue data | Signed/verified jobs or job store; negative tests |
| Export includes unauthorized item B | Export only permitted objects | Authorizing only endpoint invocation | Per-ID check; inspect ZIP |
| Writing `status=PAID` via generic update | Controlled state transitions | Overly generic setter | Operation-specific command + transaction |
| Permission revoked between check and read | Consistency/revocation per contract | Temporal gap between check and use | Version binding/recheck/transaction; race tests |
| Capability lives too long | Time/scope-bounded permissions | Unbounded token-issuing API | Bind object/method/expiry; usage/revocation tests |
| Service identity reads entire bucket | Bounded blast radius | Storage facade does not reflect IAM | Least-privilege IAM + staging test |
| Primary service fails and falls back | No fail-open | Error branch skips guard | Fail-secure contract and fallback tests |
| Adapter returns loggable URLs | No bearer capability leaks | Result/interface lacks confidentiality rules | Redaction and log/analytics inspection |

Building a threat model table before implementation pinpoints **where a dedicated interface is needed** versus **where infrastructure privilege bounds suffice**, avoiding wrapper layers that address no real threat.

## 14. Testing Invariants at Unit, Contract, Integration, and End-to-End Levels

### 14.1. Use Case Unit Tests

Test every authorization decision outcome and state. Prove that **storage is never called** on denial/error paths, rather than only asserting an exception is thrown.

```python
# Pytest pseudocode: exceptions/fixtures are defined in the application.
import pytest


class StorageSpy:
    def __init__(self):
        self.calls = []

    def read_versioned(self, tenant_id, object_key, expected_version):
        self.calls.append((tenant_id, object_key, expected_version))
        return b"fake-invoice"


class AuthorizerStub:
    def __init__(self, decision=None, exc=None):
        self.decision = decision
        self.exc = exc

    def decide(self, principal, action, invoice):
        if self.exc:
            raise self.exc
        return self.decision


def test_denied_invoice_never_reads_storage(
    principal_a, repo_with_invoice_b
):
    storage = StorageSpy()
    with pytest.raises(NotFoundOrForbidden):
        download_invoice(
            principal_a, "B1", repo_with_invoice_b,
            AuthorizerStub(Decision.DENY), storage
        )
    assert storage.calls == []


def test_unknown_decision_never_reads_storage(
    principal_a, repo_with_invoice_a
):
    storage = StorageSpy()
    with pytest.raises(SecurityServiceUnavailable):
        download_invoice(
            principal_a, "A1", repo_with_invoice_a,
            AuthorizerStub(Decision.INDETERMINATE), storage
        )
    assert storage.calls == []


def test_policy_timeout_never_reads_storage(
    principal_a, repo_with_invoice_a
):
    storage = StorageSpy()
    with pytest.raises(SecurityServiceUnavailable):
        download_invoice(
            principal_a, "A1", repo_with_invoice_a,
            AuthorizerStub(exc=AuthorizationDependencyError()), storage
        )
    assert storage.calls == []
```

This snippet is illustrative and cannot run as-is without project fixtures and exceptions. Add positive tests for valid principal/object pairs and verify storage is read only with the exact `tenant/key/version`.

### 14.2. Adapter Contract Tests

| Contract | Test cases |
| --- | --- |
| Identity verifier | Valid issuer/audience/expiry tokens; forged/wrong-scope tokens produce no verified principal |
| Authorizer | `ALLOW`, `DENY`, `INDETERMINATE`, timeout, malformed response; only valid `ALLOW` permits |
| Repository | Nonexistent ID, changed tenant, resource version, client-asserted data never trusted |
| Scoped storage | Reads exact object/version; IAM denies out-of-scope access; no `readAny` exposed outside design |
| Job store | Server-managed scope/actor/state; messages cannot alter approved jobs |
| Capability issuer | Binds action/object/expiry/audience; issues no links before authorization decision |
| Audit | Logs accurate actor/action/result; never logs secrets or active URLs unnecessarily |

Fake adapters and real implementations must satisfy **the same contract**. A fake `AuthorizerStub` returning `DENY` does not test whether production policy inspects `tenant_id` properly; integration tests are needed for that.

### 14.3. Integration/E2E: Prevent Bypass Paths from Breaking Invariants

Test from client and worker through to real data in a test environment:

- User A reads tenant B's invoice via REST/GraphQL/preview: receives no bytes or signed URLs.
- User A requests an export containing A1 and B1: no B1 appears in the artifact; API semantics are clear.
- Forged worker message or replayed stale job: creates or reads no out-of-scope resources.
- Policy unavailable: mints no new signed URLs, enqueues no job treated as approved.
- Read-only user attempts update/delete/share: causes no permission or state changes.
- Permission revoked while job is queued: outcome matches the validity contract; never silently relies on a stale `ALLOW` flag.
- Two concurrent requests transition state: only one valid update commits per transaction/version.
- Worker or API holds overly broad credentials: infrastructure tests detect privileges beyond need.

For negative tests, inspect **HTTP responses, database state, queues, artifacts, caches, signed URLs, storage access, and IAM** as applicable. An endpoint returning `403` after already producing an unauthorized export still violates the invariant.

## 15. Interface Acceptance Matrix

| ID | Interface/path | Invariant | Negative condition | Passing evidence |
| --- | --- | --- | --- | --- |
| I01 | `downloadInvoice` | Reads only granted object | A downloads B1 | No B1 bytes/URL |
| I02 | `downloadInvoice` | Errors grant no access | PDP timeout | Storage never called |
| I03 | `downloadInvoice` | Resource state | A1 not yet `AVAILABLE` | No content returned |
| I04 | `VerifiedPrincipal` boundary | Trusted identity | Self-asserted admin header | No admin principal created |
| I05 | `Authorizer` adapter | Only valid `ALLOW` | Unknown/malformed response | Operation does not proceed |
| I06 | `ScopedStorage` | Data scoping | Tenant B object key with A's identity | Denied by storage/IAM |
| I07 | REST/GraphQL/preview | Non-bypassability | Same B1 via alternate route | All routes deny |
| I08 | `createInvoiceExport` | Per-item authorization | Input contains A1 and B1 | No artifact contains B1 |
| I09 | Worker job | Scope and provenance | Forged message/swapped job ID | No read/write outside job |
| I10 | `approveInvoice` | State machine | `DRAFT` straight to `PAID` | No unauthorized transition |
| I11 | `approveInvoice` | Atomic update | Two operations racing on version | One valid outcome, no invalid state |
| I12 | Signed URL | Properly scoped/TTL capability | A requests URL for B1; expired URL | No unauthorized capability |
| I13 | Cache/replica | Accurate permission version | Access after revocation | Follows revocation contract; no wrong scope |
| I14 | Failover | Fail secure | Dependency lost, secondary backend used | Guards stay closed |
| I15 | Logging/audit | No secret leaks | Denied request | Logs carry right evidence without credentials |

Outcomes can be `PASS`, `FAIL`, or `UNKNOWN`. **`UNKNOWN` is not `PASS`**: without evidence on storage IAM, do not conclude the interface protects the system merely because application-tier unit tests pass.

### Tracking Invariant Coverage

You can track:

\[
\text{Verified coverage} =
\frac{\text{Number of critical cases with valid passing evidence}}
{\text{Total critical cases in the catalog}}
\times 100\%
\]

For instance, if a catalog has 20 cases and 15 have been tested with side effects verified, coverage **within that catalog** is 75%. That figure is not the probability of stopping 75% of attacks. A single unverified direct storage path can outweigh many passing minor tests.

## 16. Review Process for a Security-Sensitive Interface

1. **Identify assets and actions.** Reading, writing, granting permissions, exporting data, transitioning state, or issuing tokens?
2. **Write testable invariants.** Who must not do what on which resource, under what conditions?
3. **Define inputs.** Separate client-asserted data from authoritative metadata, identity, and decisions.
4. **Narrow the API surface.** Pick explicit business actions rather than exposing an unbounded generic function.
5. **Design postconditions and errors.** `ALLOW`/`DENY`/`ERROR`, durable state, side effects, and retry behavior.
6. **Map enforcement points.** Which APIs, workers, and storage layers enforce them, and can alternate routes bypass?
7. **Reduce effective privileges.** Inspect IAM, DB roles, UIDs, filesystems, networks, and capabilities; do not stop at types/interfaces.
8. **Analyze concurrency and timing.** TOCTOU, versions, TTLs, revocation, delayed jobs, stale caches, replays.
9. **Write multi-layer tests.** Unit, contract, integration, E2E, fault injection, and side-effect checks.
10. **Document decisions and owners.** Why this abstraction exists, trade-offs, residual risks, and re-review triggers.

### Sample ADR

```yaml
# Illustrative decision record, not runnable configuration.
decision_id: ADR-SEC-INTERFACE-002
title: protect-private-invoice-invariants-at-use-case-boundary
status: proposed
assets:
  - private-invoice-content
  - export-artifacts
invariants:
  - no-cross-tenant-read
  - no-publish-before-authorization
  - no-allow-on-authorization-error
entrypoints:
  - rest-download
  - graphql-preview
  - export-worker
decision:
  - require-verified-principal-and-object-id
  - fetch-authoritative-metadata
  - authorize-explicit-action-and-resource
  - use-scoped-storage-contract
  - keep-job-scope-in-authoritative-store
  - verify-revocation-semantics-at-execution
alternatives:
  - raw-storage-from-each-controller
  - optional-security-helper
verification:
  - unit-contract-tests
  - negative-tests-across-all-entrypoints
  - storage-iam-scope-tests
  - policy-timeout-and-concurrency-tests
residual_risks:
  - policy-misconfiguration
  - consistency-between-check-and-read
owner: billing-platform-team
```

## 17. Exercise: Fixing the Interface of an Invoice Export Service

**Context:** A multi-tenant SaaS platform calls `StorageClient.read(path)` and `StorageClient.createSignedUrl(path)` from multiple controllers. A helper `canRead(userId, fileId)` returns `True/False`; controllers may optionally call the helper or skip it. `POST /exports` sends `{"paths": [...], "approved": true}` to a worker. The worker uses credentials able to read the entire bucket. Under policy service timeouts, `canRead` returns `True` to "avoid hurting user experience."

### Tasks

1. **Define at least six invariants** covering reading, exporting, sharing, state, errors, delegation, and machine privileges.
2. **List bypass paths** across REST, GraphQL/preview, signed URLs, queue/worker, and storage; distinguish missing guards from overly broad IAM.
3. **Redesign the interfaces** including `VerifiedPrincipal`, `InvoiceRepository`, `Authorizer`, `ScopedStorage`, `createExportJob`, and `downloadAuthorizedInvoice`. State who creates principals and metadata.
4. **Identify operations that should not exist on the public interface**, such as `readAny(path)`, `setStatus(any)`, and `approveJob(clientFlag)`.
5. **Define error semantics** for `DENY`, `INDETERMINATE`, timeout, unavailable, malformed response, and storage failure; ensure no unauthorized side effects occur.
6. **Redraw the direct download and export flows** with PEPs, a job store, and least-privilege machine identities. Identify where permissions are rechecked at job runtime.
7. **Design at least eight tests:** A reading B, wrong-audience token, read-only user attempting export, PDP timeout, mis-scoped signed URL, forged job, revocation while job is pending, state/version race, and worker IAM.
8. **Draft an ADR** explaining why this abstraction is better than fragmented helpers, along with limitations: in-process code calling privileged adapters, data consistency, and policy misconfiguration.

### Solution Hints

- Clients provide only **object IDs**; never accept physical storage paths as proof of permission.
- The auth layer creates `VerifiedPrincipal` from verified credentials; the metadata layer fetches server-side owner/tenant/version.
- The use case calls `Authorizer` with an explicit action; **only `ALLOW`** proceeds; state guards and scoped storage must also be enforced.
- The export API checks each object before persisting the job, using an authoritative job store; messages never carry unverified `approved=true` decisions.
- The worker verifies provenance, scope, and validity per policy; service identity holds only required privileges. ZIP/output remains private until download authorization succeeds.
- Unit tests verify storage is never called on `DENY`/`ERROR`; E2E tests confirm no unauthorized **bytes, URLs, jobs, artifacts, or permission updates** occur.
- Residual risks (policy misconfiguration, TOCTOU, compromised credentials) require defense in depth, monitoring, and infrastructure testing.

## 18. Checklist: Interfaces Protecting Security Invariants

- [ ] Explicit invariants written for principal, action, resource, context, and forbidden side effects.
- [ ] All authoritative data (identity, tenant, owner, state, storage key) has a defined trusted source.
- [ ] Public APIs expose no arbitrary paths/secrets/roles or unguarded status update commands.
- [ ] Interfaces express business-meaningful actions, clear responsibilities, and narrow scope.
- [ ] Authorization is a **mandatory precondition before sensitive actions**, not an optional helper.
- [ ] `ALLOW`, `DENY`, `INDETERMINATE`, and errors have unambiguous semantics; no fail-open behavior.
- [ ] Do not assume a `VerifiedPrincipal` dataclass or a `readScoped` method name creates a runtime security boundary.
- [ ] Storage/IAM/DB enforce privilege scopes matching the contract, limiting impact if upper layers fail.
- [ ] REST, GraphQL, preview, batch, workers, signed URLs, and relevant admin paths do not bypass enforcement.
- [ ] Issued capabilities have proper authority, scope, action, resource, expiry, and verification mechanisms.
- [ ] Jobs/queues have clear authoritative provenance, actor, scope, state, version, and revocation semantics.
- [ ] State transitions are controlled by guards and necessary conditional updates/transactions.
- [ ] Stale caches, TOCTOU, races, retries, replays, replica lag, and revoked permissions have been evaluated.
- [ ] Error branches never emit unauthorized URLs, exports, content, or data mutations even when returning a denial response.
- [ ] Unit, contract, integration, and E2E tests exist, including positive tests, negative tests, and fault injection.
- [ ] Negative tests check bytes, DB, queues, storage, caches, IAM, and audits where relevant, not just HTTP status codes.
- [ ] Unverified paths are marked `UNKNOWN` with an owner and acceptance criteria.
- [ ] Every change to interfaces, actions, storage providers, policies, or workflows triggers an invariant re-review.

## Conclusion

**Interfaces protecting security invariants** are a practical application of **clear abstractions**: allowing other components to request actions cleanly while preventing them from accidentally or intentionally bypassing mandatory security conditions within the protected boundary. Design should begin from invariants, authoritative data sources, preconditions/postconditions, and failure branches—only then choosing interfaces, types, adapters, or services. When combined with **least privilege, secure defaults, fail secure, complete mediation, non-bypassability, isolation, and defense in depth**, clear abstractions reduce coupling, shrink the attack surface, and provide testable evidence of architectural decisions before implementation.
