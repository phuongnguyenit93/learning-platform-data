# Reducing Hidden State

## Learning Objectives

After this lesson, you will be able to:

- Explain **hidden/implicit state** and its connection to **economy of mechanism**: security mechanisms should be simple and clear enough to understand, evaluate, and verify.
- Identify hidden state in global variables, session context, caches, configurations, default permissions, asynchronous workers, and multiple data versions.
- Analyze security flaws caused by misunderstood state: wrong tenant selection, revoked permissions staying active, dropped controls on error, and request-order-dependent outcomes.
- Design authorization and state-change flows with **authoritative data sources**, explicit inputs, clear state transition guards, and fail-safe error handling.
- Write test scenarios that uncover implicit dependencies on execution order, configuration, caches, or retried tasks.

## 1. What Is Hidden State and Why Reduce It?

A system has **state** whenever current processing outcomes depend on previously stored or altered information: logged-in user, document permissions, job progress, feature configuration, policy version, or cache contents. State is necessary in most real applications.

**Hidden state** is state that influences decisions or behavior yet **is not explicitly represented in the processing contract, data flow, or architectural model**. It may be read from global variables, thread-locals, caches, environment variables, singletons, sessions, implicit contexts, or state tables lacking clear update rules. Someone reading a function or reviewing an architecture thinks they see every condition governing a decision, while the outcome still depends on information elsewhere.

For example, a function named `downloadDocument(documentId)` looks as if it only needs a document ID. Internally, however, it implicitly reads `currentUser`, `currentTenant`, `isAdminOverride`, a cached authorization result, and file-scan status from multiple sources. When one source fails or holds stale data, the function can serve a document without permission even though the external call looks normal.

**Economy of mechanism** emphasizes designing mechanisms simple enough to understand, implement, and test accurately. Reducing hidden state applies this principle by making security-relevant factors **explicit, owned, lifecycle-bound, and enforced at clear control points**.

> **Key Point:** The goal is not eliminating all state or forcing every function to take dozens of parameters. The goal is removing **implicit, uncontrolled dependencies**, especially at trust boundaries and access-decision points.

### How Do Explicit State and Hidden State Differ?

| Scenario | Hidden or Hard-to-Verify State | Better-Controlled Representation |
| --- | --- | --- |
| Determining tenant | Service uses a global `CurrentTenant` that can persist across requests | Tenant derived from verified identity and resource metadata, bound in trusted request context |
| Checking permission | `isAllowed` set in middleware and blindly trusted by later layers | Enforcement point receives valid decision bound to principal, action, resource, and policy version |
| Serving files | `scanPassed` flag mutated in multiple places without a state machine | File has authoritative state and is served only after valid state transitions |
| Configuration | `skipAuth` flag toggled dynamically without owner or audit | Config has clear schema, secure defaults, restricted modification rights, and logging |
| Cache | `ALLOW` decisions held indefinitely; cache key omits tenant | Cache has full-context keys, TTL, revocation policy, and version checks |
| Background job | Message carries only `approved: true` | Job references an approval decision with trusted source, scope, and validity |

Not every `context` object or cache is a bug. A context constructed at a trusted boundary, passed explicitly to where it is used, protected from arbitrary mutation, and covered by contract tests is **managed state**. Risk arises when critical security conditions live where nobody knows where they are decided and can change outside controlled flows.

## 2. Common Forms of Hidden State

### 2.1. Global Variables, Singletons, and Thread-Scoped Context

Suppose middleware writes `currentTenant` into a global variable. When two requests execute concurrently, tenant B's request can overwrite the value being used by request A. Depending on the runtime, data can bleed between requests. Thread-local or asynchronous contexts can support isolation when used correctly, yet still risk **missing initialization, missing cleanup, loss across task handoffs, or excessive trust**.

For tenant security, clarify **who creates the context, whether the source was verified, what the context lifetime is, and who may modify it**. Never treat a client-asserted tenant value as proof of permission; it is merely request input that must be matched against identity and resources.

### 2.2. Sessions, Cookies, Tokens, and Inherited Privileges

An application may rely on `isAdmin` or `teamId` stored in a session at an earlier login. When a user changes roles, loses privileges, or a resource changes owners, stale state no longer accurately represents current authority.

A validly signed token proves claim authenticity **within the token's lifetime and trust model**, without automatically guaranteeing dynamic permissions have not changed. Define validity, revocation, permission versioning, and re-evaluation points for sensitive actions.

### 2.3. Caches and Replicated State

Caches can store authorization decisions, metadata, or object state. While useful for performance, a cache key missing `tenantId` or `resourceId` can easily reuse an `ALLOW` decision for another resource. Unrefreshed caches can also keep granting access after an owner revokes it.

Therefore, specify **what the cache copies, where the authoritative source lives, when stale data is acceptable, and how cache failures behave**. Never use an expired cache as default permission when the policy service fails to respond, unless an explicit policy governs validity and revocation risk.

### 2.4. Configuration, Environment Variables, and Feature Flags

Two deployments of the same codebase can behave differently because of configuration. Flags like `allowAnonymous`, `disableAuthorization`, `debugMode`, or default fallbacks can open unintended access paths if left out of architecture reviews.

Security configurations require **secure defaults**, environment scoping, accountable owners, change workflows, and evidence of effective runtime state. A flag existing in a file does not prove it is enforced. Any temporary exception needs tracking, expiration, and revocation.

### 2.5. Asynchronous Jobs, Queues, and Transitional State

In distributed systems, a job may be created while a user has permission, yet by the time a worker runs, permissions have changed. Messages may be redelivered, processed out of order, or arrive after an object is deleted. If a worker trusts `authorized=true` in a message without verifying origin and validity, an old or forged decision turns into a live action.

Designs must specify job lifecycles, requester, resource, scope, expiration, and **when permissions must be re-evaluated**. Side-effecting actions need idempotency, duplicate controls, and reconciliation when responses are lost.

## 3. Why Hidden State Weakens Secure Design

| Risk | How Hidden State Contributes | Example Consequence |
| --- | --- | --- |
| **Cross-tenant data leak** | `currentTenant` reused from previous request or cache key lacks tenant | User A reads B's metadata |
| **Confused deputy** | Worker/API holds broad machine privileges and trusts unverified `requestedBy` | Service acts beyond requester's authority |
| **TOCTOU** (time-of-check to time-of-use) | Permission or resource state changes between check and execution | Export job runs after access was revoked |
| **Fail open** | `isAuthorized()` errors and falls back to `lastDecision=True` or fallback flag | Timeout becomes unintended access grant |
| **Configuration drift** | Runtime runs a flag different from documentation | Admin endpoint enabled unexpectedly |
| **Race condition** | Two workers update `approved`/`processed` flags without atomic guards | Duplicate execution, skipping required approval states |
| **Hard to detect and investigate** | Decisions depend solely on unrecorded in-memory state | Cannot reconstruct why a request was authorized |

These risks are not solved simply by adding logs or renaming variables. You must **reduce parallel sources of truth**, define control enforcement points, bind context strictly to requests, and verify behavior when state is stale, missing, or invalid.

### Hidden State Increases Audit Cost

If understanding a single permission requires tracing three middlewares, a singleton, a shared cache, and undocumented environment variables, security evaluation becomes difficult. A mechanism with fewer decision paths, states, and exceptions is easier for operators, reviewers, and test suites to verify. **Simplifying security decision flows** is thus both an engineering quality goal and a risk-reduction measure.

## 4. End-to-End Example: Multi-Tenant Document Service

Suppose a SaaS stores documents for multiple organizations. Users log in, the API checks permissions, and files are served from object storage. Files are scanned by a worker before becoming downloadable. Components cache authorization decisions to reduce policy service calls.

### Design Prone to Hidden State

```mermaid
flowchart LR
    U["Client"] --> M["Auth middleware"]
    M -->|"Implicitly sets currentUser/currentTenant"| G["Shared context or global state"]
    M --> A["Download API"]
    A -->|"Reads lastAllow"| C[("Permission cache")]
    A -->|"Trusts isClean flag"| D[("Metadata")]
    A --> S[("Object storage")]
    Q["Queue"] --> W["Scan worker"]
    W -->|"Updates flag"| D
```

Questions to challenge:

1. Does `currentTenant` genuinely belong to the current request, or is it left over from another task?
2. Which user, resource, action, and policy version produced `lastAllow`?
3. Who may change `isClean`? On worker timeout, does the flag stay in a safe state?
4. Does `storage` grant read access across all tenants under one machine identity?
5. If a middleware fails to run, does the endpoint treat the request as already authenticated or authorized?

A bug at any of these points can turn a request that should be denied into successful access. In this design, component count is not the sole issue; the problem is that **conditions governing file reads are scattered and implicit**.

### Redesign: Explicit Trusted Context and Clear Decision Points

```mermaid
flowchart TD
    U["Client requests document X"] --> A["API authenticates identity"]
    A --> B["Fetch document X metadata from trusted source"]
    B --> C["Evaluate permission: principal + action + resource + tenant"]
    C --> D{"Valid ALLOW decision?"}
    D -->|"No / error"| N["Return no content or URL"]
    D -->|"Yes"| E{"File state allows serving?"}
    E -->|"No / unknown"| N
    E -->|"Yes"| F["Read object within granted scope"]
    F --> G["Return data and emit proper audit"]
```

Key changes:

- Identity is verified at the request boundary; **client-asserted principals or tenants are never accepted** as grounds for authorization.
- Resource and tenant come from authoritative metadata, then checked against identity and policy.
- The decision point proceeds only on a **trusted ALLOW**; timeouts or indeterminate results never turn into permission.
- File states are explicitly defined; all download, preview, and export paths obey the same business rules.
- Storage restricts machine-identity privileges to limit blast radius if the API or worker is compromised; audits support decision tracing.

This **does not mean removing all caching**. Caching can sit behind a clear authorization evaluation interface, provided cache validity and scope policies are defined, tested, and bounded by risk.

## 5. Representing State with a Controlled State Machine

One way to eliminate hidden state is replacing scattered Boolean flags with **explicit business states and valid transitions**. For example, a file with three flags—`uploaded`, `scanned`, `public`—yields 8 possible combinations, many meaningless or unsafe. Without guards, `scanned=false, public=true` can appear when a job fails.

Instead, model a transparent lifecycle:

```mermaid
stateDiagram-v2
    [*] --> PENDING_SCAN: File received
    PENDING_SCAN --> AVAILABLE: Scan passed and state approved
    PENDING_SCAN --> QUARANTINED: Risk detected
    PENDING_SCAN --> SCAN_FAILED: Error or timeout
    SCAN_FAILED --> PENDING_SCAN: Controlled retry
    AVAILABLE --> QUARANTINED: Issue detected later
    AVAILABLE --> DELETED: Authorized deletion
    QUARANTINED --> DELETED: Authorized deletion
    SCAN_FAILED --> DELETED: Authorized deletion
    DELETED --> [*]
```

**Security invariant:** a file may be served via download paths only if its authoritative state is `AVAILABLE` **and** the caller holds read permission on that exact object. Transitioning to `AVAILABLE` must be done only by an appropriately privileged component after valid inspection. Timeouts never become scan passes; retries must not erase why a file was previously quarantined.

### State Requires Lifecycle Rules

| Property | Question to Answer | Example |
| --- | --- | --- |
| **Source of truth** | Who holds authority over the final state? | Authoritative state record in DB |
| **Operation owner** | Who may perform state transitions? | Scan worker updates only scan results for assigned jobs |
| **Transition conditions** | What prior state and evidence must be verified? | `PENDING_SCAN → AVAILABLE` requires a valid scan result |
| **Atomicity and concurrency** | How are competing updates resolved? | Conditional update checking version/status |
| **Validity and failures** | How long do transient states live; how do timeouts behave? | Deadline exceeded → `SCAN_FAILED`, never auto-serve |
| **Observability** | During investigations, can you tell why state changed? | Audit logs request/job ID, actor, state transition, and timestamp |

A state machine works only when **all execution paths obey it**. If an API still allows directly setting `state='AVAILABLE'` without permission and condition checks, a clean diagram will not close the vulnerability.

## 6. Code Illustration: Make Context Explicit Before Authorizing

### Anti-Pattern: Decisions Based on Shared State

The snippet below illustrates a **design flaw**, not a pattern to implement:

```python
# ANTI-PATTERN: shared_context can be overwritten by another request.
shared_context = {"current_tenant": None, "last_allow": False}

def download_unsafe(document_id, repository):
    doc = repository.get(document_id)

    # Decision uses tenant and permission from state unbound to the request.
    if doc.tenant_id == shared_context["current_tenant"]:
        shared_context["last_allow"] = True

    if shared_context["last_allow"]:
        return repository.read_content(doc.storage_key)

    raise Forbidden()
```

If `last_allow=True` from a previous request, a subsequent request can be served even though current permission conditions no longer hold. This intentionally simplified example highlights implicit dependencies and context leakage.

### Design with Explicit Inputs and Decisions

```python
from enum import Enum


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


def download_document(identity, document_id, repository, authorizer):
    if identity is None or not identity.verified:
        raise Unauthorized()

    # Server-managed metadata; never use client-asserted owner/tenant.
    doc = repository.get_metadata(document_id)
    if doc is None:
        raise NotFound()

    try:
        decision = authorizer.evaluate(
            principal=identity.user_id,
            action="document:download",
            resource=doc.id,
            tenant=doc.tenant_id,
        )
    except AuthorizationServiceError:
        raise ServiceUnavailable()  # Never grant access on error.

    if decision is Decision.DENY:
        raise Forbidden()
    if decision is not Decision.ALLOW:
        raise ServiceUnavailable()

    if doc.state != "AVAILABLE":
        raise DocumentUnavailable()

    # Ensure metadata/state and content stay consistent per system needs;
    # never ignore permission changes in race conditions.
    return repository.read_content(doc.storage_key)
```

This is **pseudocode** illustrating decision boundaries, not a full production API. Other exceptions must be handled without leaking unauthorized content, error responses must consider whether to disclose document existence, and consistency across **permission check – state check – file read** must be maintained. For sensitive objects, atomic operations, version checks, narrow capabilities, or re-verification at time of use may be warranted.

**Improvement:** the function never guesses `currentTenant` or permissions from an uncontrolled external state. Continuation conditions are explicit, enabling negative tests for every branch.

## 7. Reducing Hidden State in Caches and Configuration

### 7.1. Cache Is an Optimization, Not an Unbounded Grant Source

When caching authorization decisions, attributes tied to the decision must align with the policy model. An example cache key might include:

```text
authorization_cache_key = (
    principal_id,
    action,
    tenant_id,
    resource_id,
    policy_version,
    relevant_context_digest
)
```

Actual fields depend on policy; if policy evaluates document state, time, or dynamic relationships, mechanisms must prevent serving stale decisions. Adding `policy_version` to the key alone does not solve revocation: **principal permissions and resource attributes can also change**. You need TTLs, invalidation, data versions, or fresh verification aligned with sensitivity and revocation SLAs.

Design questions include: Who writes the cache? Who reads it? Across how many requests, processes, and tenants does it live? When the cache disconnects, expires, or mismatches, how does the system proceed? A cache miss must lead to evaluation against an authoritative source, **never a default ALLOW**.

### 7.2. Security Configuration Must Be Observable and Verifiable

An `auth_bypass=true` flag in staging can leak into production via inherited configuration. Reducing hidden state here means having a **configuration schema**, default-deny values, startup validation, restricted change permissions, and post-deployment effective state checks.

Illustrative config example:

```yaml
# Illustrative policy representation, not a product configuration.
security:
  authorization_required: true
  missing_policy_behavior: deny
  policy_error_behavior: deny
  anonymous_access_enabled: false

document:
  initial_state: PENDING_SCAN
  serve_only_when_state: AVAILABLE

operations:
  debug_api_enabled: false
  privileged_override_requires_explicit_approval: true
```

These config entries do not replace authorization inside the API. Furthermore, "deny when policy errors" is a **business decision not to grant access**, while HTTP layers can return a dependency error rather than pretending policy issued a valid `DENY`.

### 7.3. Overrides Must Be Explicit Exceptions

If a system needs emergency access (*break-glass*), never scatter `if isEmergency` checks across services. Procedures must specify **who may activate it, for which resources, for how long, who monitors it, and when it is revoked**. Auditing and post-review are required; it must never auto-enable when the policy service times out.

## 8. Concurrency and Asynchrony: State Must Not Depend on Luck

### Case 1: Time-of-Check to Time-of-Use (TOCTOU)

An employee is allowed to approve a request at 10:00, yet loses permission at 10:01 before the worker runs. If the job carries only `approved=True` and the machine identity holds permissions to apply any change, the worker can execute an action no longer authorized.

The system needs a clear **approval validity** policy: approvals bound to request version, scope, and expiration; highly sensitive actions may require re-checking right before execution. Rules may differ by domain, yet must be decided explicitly and tested.

### Case 2: Two Workers Updating the Same State

Worker A scans a file successfully; worker B reprocesses a stale message and writes `PENDING_SCAN` or `AVAILABLE` out of order. If updates unconditionally "overwrite flags," the final state depends on execution order.

The solution is **conditional state transitions** following a state machine and version. The SQL pseudocode below illustrates *compare-and-set*:

```sql
-- Illustrative example; adapt schema, isolation, and privileges for real DBs.
UPDATE documents
SET state = 'AVAILABLE', version = version + 1
WHERE id = :document_id
  AND state = 'PENDING_SCAN'
  AND version = :expected_version;

-- Treat as successful only when exactly one row is updated.
-- Worker permissions and valid scan results must be verified beforehand.
```

Conditional updates alone **do not replace** worker authentication or scan-result verification. They prevent invalid state transitions under concurrency or stale messages.

### Case 3: Client Timeout After a Write Operation

A request succeeds yet the response drops. The client retries with the same intent. Without idempotency keys and durable task state, the action can execute repeatedly. For permission grants, data exports, payments, or webhook delivery, duplicate execution causes real harm.

Maintain **request/job IDs**, clear processing states (`RECEIVED`, `RUNNING`, `SUCCEEDED`, `FAILED`), and idempotency keys bound to caller, action type, resource, and request payload. Persisting data alongside emitting events may require a transactional outbox or equivalent to prevent state divergence between DB and queue.

### Case 4: Inconsistent Read Replicas

A read replica may lag behind a permission change on the primary. If the API evaluates permissions against a stale replica and then reads fresh data, decisions can violate revocation policies. Determine **the consistency level required for each security decision**, when eventual consistency is acceptable, and how to behave when the latest permissions cannot be proven. You cannot infer safety merely because every component returned a "valid" result at separate moments.

## 9. Architecture Review Process to Reduce Hidden State

A practical workflow usable right before implementation:

1. **Pick sensitive decisions.** Examples: downloading private files, granting roles, bulk deletion, or allowing workers to export data.
2. **Map data paths and trust boundaries.** Include APIs, middlewares, policy services, caches, queues, workers, storage, and admin paths.
3. **List every state influencing the decision.** Identity, tenant, resource state, permission relationships, policy version, configuration, cached entries, and job state.
4. **Classify provenance and lifecycle.** For each state: who creates it, who can alter it, where is the source of truth, how long does it live, and to which request/tenant is it bound?
5. **Find implicit dependencies and duplicate truths.** Are there global mutable states, default flags, uncontrolled copied permissions, or out-of-workflow write paths?
6. **Simplify contracts and enforcement points.** Pass verified context in proper scope, define state machines, narrow privileges, and use a clear policy decision point where appropriate.
7. **Test failures and concurrency.** Reorder requests, run two tenants in parallel, force timeouts, replay messages, revoke permissions, and toggle configs.
8. **Document residual risks.** Where caching, eventual consistency, or overrides remain necessary, state validity conditions, owners, evidence, and review dates.

### Sample Review Table

| Decision | Current Hidden State | Clarification Approach | Required Evidence |
| --- | --- | --- | --- |
| May A read B's document? | `currentTenant` in singleton | Verified request context + resource metadata; object-level authorization | Parallel calls from two tenants never cross-read |
| Is the file allowed to be served? | `scanPassed` flag written from multiple places | State machine and conditional transitions | Scan timeout never makes file `AVAILABLE` |
| May admin role be granted? | `lastApproval` in session | Approval bound to request ID, version, scope, approver, and expiry | Changing payload after approval blocks old approval execution |
| Is cached permission still valid? | `ALLOW` without validity metadata | Full-context key, TTL, invalidation/re-evaluation | Permission revocation takes effect within policy bounds |
| Is product configuration safe? | Multiple env vars with differing defaults | Schema, owned config, secure defaults, deploy-time checks | Clean environment never enables debug or drops authorization |

## 10. Threat Modeling: Scenarios to Test Proactively

Reducing hidden state is not merely clean code. Threat modeling asks: **who can manipulate execution order or state values** to cross a security boundary?

| Threat Scenario | Condition to Inspect | Design Control | Verification |
| --- | --- | --- | --- |
| User A interleaves requests with B to mix tenants | Unisolated global context | Explicit request-scoped context lifecycle; no global mutable tenant | Concurrent A/B stress test verifying returned objects |
| Revoked user still reads via cache | Cached `ALLOW` remains valid | Invalidation/TTL and version binding per policy | Revoke then re-read across all endpoints and replicas |
| Regular user sets `isAdmin` in payload | Server trusts client-sent state | Server-side authorization; sensitive fields non-writable via normal APIs | Send self-escalation payload; verify zero side effects |
| Policy service times out; API uses `lastAllow` | Prior state used as fallback | Only valid in-scope `ALLOW` proceeds | Force timeout after an ALLOW, then send unauthorized request |
| Worker processes stale event overwriting new state | No version/state transition guard | Compare-and-set, event source verification, idempotency | Replay stale message; confirm state stays safe |
| Staging debug flag appears in production | Uncontrolled config inheritance | Secure defaults, config validation, deploy privilege limits | Spin up clean environment; confirm debug endpoints closed |
| Approval for old revision applied to new payload | Approval state unbound to content | Bind approval to version/scope and verify at execution | Alter scope after approval, run job, confirm blocked |

A control **only on paper** is insufficient. Measure behavior across public APIs, internal endpoints, background jobs, and infrastructure—especially where a component holds a machine identity stronger than the requester.

## 11. Reproducibility Testing and Behavior Verification

**Hidden state often surfaces when identical inputs yield different outputs due to processing history.** Test suites should vary ordering, concurrency, and dependency states instead of running only one happy path.

### Minimum Test Matrix

| Test Case | Expected Outcome |
| --- | --- |
| User A reads an authorized document, then B requests A's document | B is denied; never inherits prior ALLOW |
| Two tenants send concurrent requests to the same instance | No mixing of identity, tenant, or access results |
| Permission cache empty, expired, or unreadable | Never serves sensitive data without a valid permission decision |
| Permission revoked while job is queued | Job enforces defined validity/re-check policy; never grants unintended access |
| Worker processes the same message twice | Never creates duplicate grants, exports, or invalid states |
| Worker processes a stale event after a newer event | Does not overwrite newer state against rules |
| File scan times out or returns corrupted output | File never becomes `AVAILABLE` on error |
| Policy engine times out right after an ALLOWED request | Subsequent requests never inherit permission from the stale decision |
| Production starts missing required security config var | Sensitive operations do not run fail-open |
| Client sends `tenantId`, `role`, or `state` conflicting with trusted metadata | Does not alter permission scope or protected state |

### Behavioral Test Scenarios Example

```text
Given: A has read permission on tenant A's document D1.
When: A downloads D1 successfully, then B requests D1 on the same API instance.
Then: B receives neither D1 content nor a valid URL.
And: No ALLOW result is reused across wrong principal/tenant.

Given: A file is in PENDING_SCAN at version 4.
When: A newer worker moves it to AVAILABLE at version 5.
And: A stale message tries writing state from version 4.
Then: The record never regresses against the state machine.

Given: Permission request R was approved for scope X.
When: R's scope changes to Y before the IAM job runs.
Then: The old approval never grants scope Y.
And: No IAM changes occur outside the approved scope.
```

For authorization tests, observe **actual side effects** alongside HTTP codes: database rows, object storage, queue messages, IAM permissions, and issued signed URLs. An endpoint can return an error after already creating a job or granting a permission before detecting invalid state.

### Observability Must Not Create New Attack Surface

Logs and traces need request IDs, appropriately protected principals/identifiers, tenant, action, policy version, state transition, and result type (`ALLOW`, `DENY`, `INDETERMINATE`) for investigation. **Never log tokens, secrets, document content, or unnecessary personal data.** Access to view or edit logs must also be restricted; observability systems can become concentrated targets of sensitive data.

## 12. Hands-On Exercise: Removing Implicit State from Document Sharing

**Context:** A SaaS application exposes `POST /documents/{id}/share` and `GET /documents/{id}/download`. Developers optimized by storing `lastTenant` and `lastAuthorizedUser` in a singleton. Middleware sets these when creating a share link; the download endpoint may fall back to them if the policy service fails to respond. Each file also has two flags—`scanned` and `visible`—which workers can update independently.

Complete five tasks:

1. **List all hidden state** and state who can modify each value, across how many requests it persists, and which trust boundaries are involved.
2. **Write three threat scenarios:** one tenant mix-up, one authorization timeout, and one file served when scanning fails.
3. **Redesign the decision point:** specify inputs requiring verification for `share` and `download`, which values must come from trusted sources, and when share URLs may be generated.
4. **Propose a state machine** replacing `scanned`/`visible`; define initial state, transition conditions, timeout handling, and who may change states.
5. **Write at least four negative tests**, including interleaved two-tenant requests, timeout right after an ALLOW, replaying an old job, and a user tampering with `tenantId` in the payload.

**Solution Hints:** Never use a singleton to hold per-request permissions; verify identity and tenant separately on each request, look up resources from metadata, and share or return files only with valid object-level permission. Policy timeouts must lead to **not granting access**. New files start in `PENDING_SCAN` and move to `AVAILABLE` only after valid checks; timeouts leave files unservable. State transitions should use versioning/atomic conditions. Permissions granted via links must bind to document, scope, and expiration; if instant revocation is required, design corresponding validity checks. Tests must verify **zero unauthorized data or side effects**, not just response status.

## 13. Pre-Deployment Hidden-State Reduction Checklist

- [ ] Every sensitive decision states explicit principal, action, resource, tenant, and required conditions.
- [ ] No global variables or uncontrolled shared state hold per-request permissions or context.
- [ ] Identity, tenant, owner, and policy values come from trusted sources; client assertions never grant permissions.
- [ ] Caches and replicas have owners, full-context keys, validity bounds, revocation mechanisms, and cache-miss/error behavior.
- [ ] Critical business state has an explicit state machine or transition rules; no invalid flag combinations exist.
- [ ] Concurrent operations or duplicate messages cannot overwrite newer state with stale data or trigger duplicate side effects.
- [ ] Approval decisions bind to request ID, version, scope, and expiration; background jobs verify origin, validity, and current permissions.
- [ ] Policy timeouts, missing configurations, or indeterminate decisions never default to granting access.
- [ ] Environment configs and security overrides have secure defaults, owners, change controls, auditing, and post-deploy checks.
- [ ] Service accounts, storage, queues, and APIs carry least privilege, limiting impact if one guard is bypassed.
- [ ] Tested request ordering, concurrent multi-tenant load, permission revocation, timeouts, stale events, and fresh environment deploys.
- [ ] Logs/traces aid decision investigation without exposing tokens, secrets, or sensitive data payloads.

## Conclusion

**Reducing hidden state** is a practical application of **economy of mechanism**: making security mechanisms easier to understand, reason about, and verify by clarifying **sources of truth, lifetimes, decision conditions, and state transitions**. State remains essential, yet state affecting access permissions must never hide in global variables, unbounded caches, implicit flags, or contextless jobs. Designing trusted inputs, state machines, default deny, fail-secure error handling, least privilege, and concurrency tests cuts both complexity and hard-to-spot attack paths before deployment.
