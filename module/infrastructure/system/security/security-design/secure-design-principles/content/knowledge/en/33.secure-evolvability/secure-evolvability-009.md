# Reviewing the Security Impact of Refactors

**Refactoring** means restructuring internal software design to improve readability, maintainability, or architecture while intending to **preserve observable system behavior**. Yet "behavior" is not limited to outputs for valid use cases. In secure design, it also encompasses **which requests must be denied, which identities are trusted, which data must remain undisclosed, and how the system behaves when dependencies fail**.

**Reviewing the security impact of a refactor** is the process of determining whether code changes, service splits, middleware moves, library swaps, or transaction reorganizations inadvertently **weaken security invariants**. Moving logic from controllers to services, consolidating permission checks, adding caches, or swapping ORMs can leave happy paths intact while introducing authentication bypasses, cross-tenant access, or race conditions.

Within the **Secure evolvability** chapter of the **Secure Design Principles** module, this review practice applies **least privilege, fail-safe defaults, defense in depth, fail-secure error handling, trust boundary identification, and attack surface reduction**. The goal is keeping systems evolvable without losing existing guarantees or accidentally preserving legacy vulnerabilities under the banner of compatibility.

> **Central principle:** a refactor is safe only when required security properties still hold across **every relevant entry point, state, and failure mode**, not merely when existing unit tests stay green.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why refactors intended as "functionally unchanged" can still alter **attack surfaces, trust boundaries, authorization, concurrency, logging, and failure semantics**.
2. Map affected components, data flows, and permissions from a diff prior to reviewing.
3. Define **security invariants** and distinguish preserving valid behavior from preserving **already insecure behavior**.
4. Review refactors across APIs, middleware, policy enforcement, queries, caches, queues, cryptography, infrastructure, and dependencies.
5. Design risk-aligned **positive, negative, differential, property-based, fault-injection, and multi-version** tests.
6. Make evidence-based merge/rollout/rollback decisions with owners, audits, and remediation plans for security findings.

## 1. Refactors Can Change Security Without Changing Business Logic

Consider a document management system. Before refactoring, the controller checked tenant and permission before reading a document. The team extracts repeated queries into `DocumentRepository`. The UI still renders documents fine when users open files inside their organization, yet the new repository adds `findById(id)` without a tenant constraint.

For legitimate users, both versions behave identically. For a caller probing another tenant's document ID, the new version can accidentally return data. That is a **change in security behavior**, even though the developer only meant "cleanup."

| Refactor Goal | Potential Risk | Example |
|---|---|---|
| Extract shared helper | Loses security context across parameters | `loadOrder(id)` omits principal/tenant |
| Move middleware | Reorders authn, authz, and request handling | New router skips `requireAuth` on an endpoint |
| Split monolith into services | Opens new network/identity boundaries | New service trusts caller-sent `X-User-Id` header |
| Optimize DB/queries | Drops filter predicates or row-level guards | New query filters solely by ID |
| Add caching | Reuses data/decisions across wrong scope | Cache key omits tenant or authorization context |
| Move to async workers | Decouples execution time from permission check time | Job exports data after permissions were revoked |
| Centralize error handling | Turns `Deny` into fallback `Permit` or 200 | Policy service timeout treated as unrestricted |
| Swap serializer/ORM | Mass assignment, field exposure, changed validation | `role` or `isAdmin` auto-bound from input |
| Swap logger/APM | Emits raw tokens/PII or drops mandatory audits | Middleware logs full request body |
| Replace crypto library | Alters algorithms/issuer/audience/key trust | Verifier accepts wrong-audience JWTs |

**Not all refactors carry equal risk.** Renaming local variables in a pure calculation function poses far less risk than moving authorization middleware or altering resource resolution. Base review depth on **real impact**, not diff line count.

## 2. Distinguish "Behavior-Preserving" from "Security-Preserving"

In software engineering, "behavior-preserving" is often judged by public APIs and existing tests. For security, observable behavior covers much more:

```text
Observable security behavior:
  - Return accurate data to authorized users
  - Deny unauthorized users
  - Never expose resources across tenant boundaries
  - Commit zero side effects when validation fails
  - Reject expired or wrong-audience tokens/cookies
  - Never log secrets or leak sensitive error details
  - Never resurrect revoked sessions/permissions
  - Emit reliable audits for mandatory mutations
  - Handle concurrent requests and dependency failures safely
```

A refactor may **preserve outputs for normal inputs** while breaking one or more of these guarantees. Moreover, not all legacy behavior deserves preservation: if the old build permitted IDOR/BOLA, the right goal is **fixing the flaw** and updating tests, not keeping unauthorized access alive.

### 2.1. Three Change Categories to State Explicitly

| Category | Example | Review Approach |
|---|---|---|
| **Pure refactor** | Extract function while keeping API and policy contracts | Prove security invariants still hold |
| **Refactor with intentional behavior change** | Consolidate policies and start denying previously allowed cases | Document behavioral change, migration, and tests clearly |
| **Refactor introducing unintended change** | Drops tenant filter when replacing repository | Block or fix prior to release |

Never disguise policy edits under a `refactor-only` PR label. If authorization, token formats, error codes, or returned data scopes change, label and review them accordingly.

## 3. Security Invariants: Diff-Independent Review Standards

A **security invariant** is a condition that must hold regardless of how code is structured. First list invariants relevant to the refactored area; then verify them across every execution path.

| Invariant | Concrete Example | Evidence Type |
|---|---|---|
| Authentication | Private APIs accept only verified-auth principals | Missing/bad/not-yet-valid token tests |
| Resource authorization | Users read/edit only permitted objects | BOLA/IDOR and tenant mismatch tests |
| Least privilege | Service accounts hold only task-necessary rights | IAM/RBAC diffs and policy tests |
| Trust boundaries | Client headers never become permission authorities | Header spoofing and direct-call tests |
| State integrity | Transitions and updates run only behind valid guards | State machine and optimistic concurrency tests |
| Sensitive data | APIs omit unauthorized fields; logs omit secrets | Response schema and telemetry tests |
| Revocation | Cancelled roles/sessions/tokens stay dead across caches/refactors | Cache invalidation and revocation regression tests |
| Auditing | Sensitive actions log real committed outcomes | Commit/outbox and denial audit tests |
| Fail safe | Policy/identity outages never default to allow | Fault injection and timeout tests |
| Replay resistance | Retries cause no duplicate side effects beyond contract | Idempotency and concurrency tests |

Express invariants as **testable assertions**. "The system must be highly secure" is not an assertion; "no request with a tenant A principal reads tenant B's private document marker" is testable.

### 3.1. Invariants Do Not Live Solely at the API Gateway

Other paths to inspect:

- REST/GraphQL/RPC endpoints and legacy API versions.
- Background workers, scheduled jobs, message consumers, and replay tools.
- Webhooks/partner integrations, internal APIs, or maintenance commands.
- Data access layers, caches, object storage, and pre-signed URLs.
- Admin/control planes and support impersonation tools.
- Restore, migration, rollback, and manual operational flows.

If a refactor moves policy checks from domain services up to the gateway while a queue consumer writes straight to the database, invariants break at the consumer. **Every side-effecting enforcement point needs an appropriate guard** or verified proof of a binding upstream guard.

## 4. Scope the Review from Actual Change Impact

Do not just read added/removed lines; build an **impact graph**: where data enters, which components transform it, where checks run, and which resources are touched.

```mermaid
flowchart TD
    PR["Refactor diff / PR"] --> A["Entrypoints, API routes"]
    PR --> B["Identity & authorization"]
    PR --> C["Data access & state transition"]
    PR --> D["Async jobs & dependencies"]
    PR --> E["Config, CI/CD & runtime"]
    A --> F["Security invariants"]
    B --> F
    C --> F
    D --> F
    E --> F
    F --> G["Test evidence + review decision"]
```

### 4.1. Impact Assessment Questions

1. Did **entrypoints, middleware ordering, route matchers, or security annotations** change?
2. Did principal/tenant/role sources shift from server context to client inputs or inter-service hops?
3. Was authorization extracted into a helper; can any caller reach resources around that guard?
4. Did DB read/write paths, cache keys, transaction boundaries, or validation order change?
5. Were retries, queues, workers, batches, concurrency, or timeout handlers added?
6. Did serializers, ORMs, SDKs, parsers, or auth/crypto libraries change default behaviors?
7. Were new logs, traces, audits, debug endpoints, or collectors added, especially in production?
8. Did deployment manifests, IAM/service accounts, secrets, network policies, or feature flags change?
9. Are legacy APIs, mixed-version rollouts, migrations/rollbacks, or in-flight jobs affected?
10. Did the refactor uncover insecure legacy behavior that should be fixed rather than preserved?

If any data path or permission impact is unclear, flag it as **unknown/risk**—never assume "no security impact" simply because the PR states cleanup as its goal.

### 4.2. Review Rigor by Impact Scope, Not Diff Size

| Reference Tier | Characteristics | Expected Evidence |
|---|---|---|
| **Low** | Purely internal refactor; unchanged entrypoints/identity/data sinks; few dependencies | Unit/regression tests, diff review, invariant confirmation |
| **Medium** | Moved modules, queries, serializers, validation, or caches | Threat model delta, positive/negative tests, compatibility checks |
| **High** | Authn/authz, tokens, keys, tenant isolation, state transitions, secrets, audits | Deep security review, abuse/fault/concurrency tests, guarded rollout |
| **Very High** | Changed trust boundaries/control planes, broad data/permission migrations, or crypto changes | Cross-team architecture review, migration protocol, rollback/DR drills |

These tiers are **illustrative triage tools**, not rigid rules. A one-line flip from `deny` to `allow` carries higher risk than renaming hundreds of local variables.

## 5. Reviewing Authentication and Authorization Paths

Authn/authz refactors warrant dedicated scrutiny because bugs rarely show on happy paths.

### 5.1. Authentication: Preserve Trusted Identity Sources

Verify:

- Principal attributes derive from verified tokens/sessions, never `userId` or `role` in request bodies.
- Issuer, audience, signature, algorithm allowlist, and token lifetimes are checked before trusting claims.
- JWKS/identity caches, token revocations, and session epochs remain enforced across auth-layer changes.
- Endpoints requiring MFA/step-up still validate proof matching the action and context.
- IdP/introspection/verification failures obey policy rather than falling back to `anonymous with admin fallback`.

**Extracting middleware does not guarantee one-time registration suffices.** Test route matchers, router precedence, and annotation/path exclusions against live requests.

### 5.2. Authorization: Principal + Action + Resource + Context

Checks like `principal.roles.includes("editor")` are often insufficient; a role may only edit documents **inside a specific tenant and state**.

```text
AuthorizationDecision(
  verifiedPrincipal,
  action,
  authoritativeResource,
  tenantScope,
  currentBusinessState,
  policyVersion
)
```

Refactors must preserve:

1. **Right principal:** verified identity and delegation.
2. **Right action:** read, write, approve, export, and delete are distinct permissions.
3. **Right resource:** ownership, tenant, project, parent-child links, and real persisted data.
4. **Right context:** state, time, auth assurance level, risk signals, or policy version.
5. **Right enforcement point:** guards cannot be bypassed via workers, legacy APIs, or internal methods.

### 5.3. Example Refactor Introducing BOLA/IDOR

Suppose the old code required both `id` and tenant:

```typescript
// Before refactor: read scoped to tenant.
async function getDocumentBefore(
  principal: VerifiedPrincipal,
  documentId: string
) {
  const document = await repository.findOne({
    id: documentId,
    tenantId: principal.tenantId
  });
  if (!document) return notFound();
  await requirePermission(principal, "document.read", document);
  return pickReadableFields(principal, document);
}
```

**Buggy refactor:**

```typescript
// After refactor, tenant boundary is lost.
async function getDocumentUnsafe(principal, documentId) {
  const document = await repository.findById(documentId);
  if (!document) return notFound();
  // Checks global role only, omitting resource ownership.
  if (!principal.roles.includes("reader")) return forbidden();
  return document;
}
```

The refactored function leaks tenant B's document to tenant A if the caller guesses or obtains an ID. Both versions pass the test "user A reads document A."

**Safer refactor:**

```typescript
async function getDocumentAfter(
  principal: VerifiedPrincipal,
  documentId: string
) {
  const document = await repository.findOne({
    id: documentId,
    tenantId: principal.tenantId
  });
  if (!document) return notFound();

  await requirePermission(principal, "document.read", document);
  return pickReadableFields(principal, document);
}
```

This snippet is simplified: production apps must support legitimate delegated/cross-tenant grants if designed, plus row-level isolation, query joins, caches, and object storage. The core rule is **verifying resource scope against an authoritative source**, not merely passing IDs across interfaces.

### 5.4. Common Review Failure Points

| Change | Typical Bug | Required Test |
|---|---|---|
| Consolidate `requirePermission` | Wrong action string or role-only check | Negative tests per action/resource |
| Move guard to Gateway | Workers/internal APIs skip Gateway | Call remaining internal entrypoints directly |
| Replace `findOne({tenantId,id})` with `findById(id)` | IDOR/BOLA | Two tenants with adversarial IDs |
| Reuse DTOs | Mass assignment or field exposure | Try setting role/owner/admin; inspect response fields |
| Change authz cache | Stale Permit survives revocation | Invalidation and freshness tests |
| Change identity propagation | Trust client-sent headers | Spoof `X-User-Id`/`X-Tenant-Id` |
| Change error mapping | 403 mapped to 200 or generic exception | Deny, timeout, and unauthenticated tests |

## 6. Reviewing Validation, Parsers, Serializers, and API Contracts

Swapping frameworks, validation libraries, or parsers often causes subtle shifts:

- Are `null`, missing fields, negative numbers, empty strings, and type mismatches still rejected?
- Does the framework auto-bind `isAdmin`, `role`, or `tenantId` onto entities?
- Did URL/path decoding or normalization change, bypassing route matchers?
- Are duplicate JSON keys, huge numbers, Unicode, case-folding, or multi-representation inputs parsed consistently?
- Do request bodies, nested inputs, and GraphQL queries still enforce resource/cost limits?
- Do auto-serializing DTOs expose previously hidden internal fields?

**Validation and authorization are separate layers.** Schema validity never implies permission to set `ownerId` or update `payoutAccount`.

### 6.1. Preventing Mass Assignment

```typescript
// Unsafe if client DTO spreads straight onto an entity.
async function updateUserUnsafe(principal, input) {
  return users.updateById(input.id, { ...input });
}

// Better: allowlist business fields and enforce resource checks.
async function updateOwnProfile(principal, input) {
  const target = await users.findForTenant(
    principal.tenantId,
    input.userId
  );
  if (!target) return notFound();
  await requirePermission(principal, "profile.update", target);

  return users.updateAllowedFields({
    userId: target.id,
    tenantId: target.tenantId,
    displayName: validateDisplayName(input.displayName),
    locale: validateLocale(input.locale)
  });
}
```

This snippet is **illustrative**. Production systems must handle concurrent updates, transactions, input schemas, response shaping, and auditing. Sensitive attributes like role, tenant, `accountDisabled`, or policy must never update via a generic profile endpoint.

### 6.2. Response Equivalence Means More Than Status Codes

When comparing before and after refactors:

- Do HTTP status codes match expectations?
- Do responses include extra unauthorized fields even when returning 200?
- Can nonexistent vs. unauthorized resources be distinguished via error text or timing?
- Are new files, exports, links, cookies, tokens, or side effects created?
- Do exceptions leak stack traces, query details, file paths, keys, or SQL parameters?

Snapshotting full JSON payloads only for valid users can miss **data minimization** and malformed-input edge cases.

## 7. Reviewing Database and Transaction Boundaries

Consolidating repositories, swapping ORMs, batch-optimizing, or splitting transactions can alter **check ordering and commit timing**.

### 7.1. TOCTOU: Checked State Changes Before Use

**Time-of-check to time-of-use (TOCTOU)** arises when permissions, resource state, or versions shift between check and write.

Example:

```text
T1: Request A reads invoice=SUBMITTED and holds APPROVE permission.
T2: Request B cancels invoice, committing state=CANCELLED.
T3: Request A updates state=APPROVED without checking version.
T4: System corrupts history or approves a canceled invoice.
```

A refactor extracting `checkCanApprove` out of a transaction or dropping `expectedVersion` introduces this bug even while isolated unit tests pass.

### 7.2. Conditional Update Pattern

```sql
-- Illustrative: used where principal and authorization are already verified.
UPDATE invoices
SET state = 'APPROVED',
    version = version + 1,
    approved_by = :verified_actor_id
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND state = 'SUBMITTED'
  AND version = :expected_version;
```

The application must verify **exactly one row updated**, treating zero rows as a conflict/denial per contract; sensitive commits requiring audits/outbox records should join the same transaction per policy. SQL predicates do not replace authorization; they enforce **state invariants** at the data source.

### 7.3. What to Check When Altering Transactions

| Change | Security Question |
|---|---|
| Split one transaction into smaller ones | Can side effects commit before authorization completes? |
| Increase batch size | Are owner/tenant checks run per item, or only on the first? |
| Add DB retries | Can retries duplicate payments, exports, or permission grants? |
| Move to eventual consistency | Do revocations take effect quickly enough for sensitive actions? |
| Optimize queries with joins | Could joins cross tenants or drop predicates? |
| Change soft-delete handling | Can deleted records be read through new query paths? |
| Add read-replica routing | Does replica lag resurrect stale permission decisions? |

Never rely on DB transaction isolation alone across multi-service logic. Across external APIs, queues, and object storage, use idempotency, state machines, and intermediate-state handling.

## 8. Caches and Derived Data: Commonly Forgotten Bypass Paths

Adding caches for latency can sever the authorization chain:

```text
UNSAFE:
  cache key = "invoice:" + invoiceId

SAFER BY DESIGN:
  cache key reflects tenant/resource/version and authorization model;
  authorization is still enforced at read time.
```

Shared object caches across users are **not automatically wrong** if the service enforces field-level permissions before returning responses. However, caching personalized responses or per-principal `Permit` decisions requires explicit scopes, policy versions, and TTLs.

Cache checklist:

- Do keys prevent collisions across tenants, environments, or data classifications?
- Do cached values contain fields readable only by specific principals?
- Upon role/session revocation, are cached `Permit` entries purged or expired within allowed bounds?
- Can cache misses/errors skip policy evaluation?
- Can cache warming, backfills, or rollbacks serve revoked data?
- Can callers query caches directly around service authorization?

**Caches are copies of data and permission state**, not merely speedups; when refactoring caching, update the threat model too.

## 9. Async Refactors, Retries, and Event-Driven Architectures

Moving work from synchronous HTTP to background workers alters execution timing and identity.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant API as API / PEP
    participant DB as DB + Outbox
    participant MQ as Queue
    participant W as Worker
    participant PDP as Authorization / State
    U->>API: Request export
    API->>PDP: Authorize actor + tenant + dataset
    PDP-->>API: Permit + policy reference
    API->>DB: Persist scoped job + audit/outbox
    DB-->>API: Commit
    API-->>U: 202 Accepted
    DB->>MQ: Publish event/job reference
    MQ->>W: Deliver (may retry)
    W->>W: Verify producer, job scope and idempotency
    W->>PDP: Recheck required current constraints
    PDP-->>W: Decision / relevant revoke state
    alt Valid
        W->>DB: Record progress and final outcome
    else Revoked or unverifiable
        W->>DB: Denied/blocked outcome + audit
    end
```

Not every job must re-evaluate every rule at every step. That depends on business contracts and risk: a durably approved job may hold validity within a bounded window, whereas sensitive data exports may require checking current permissions right before publishing files. **Decide and test the rule intentionally** rather than letting it emerge accidentally from a refactor.

### 9.1. Review Questions

1. Does the worker have its own **workload identity** or reuse the API's broad privileges?
2. Does the job carry verified principal/tenant/action/scope, or trust caller-supplied JSON?
3. If a role is revoked between enqueue and execution, what does policy dictate?
4. If the broker delivers a message twice, can it create duplicate business effects or export files?
5. On client timeout and retry, are idempotency keys bound to the right actor and parameters?
6. Are `accepted`, `completed`, `failed`, and actual privileged actions properly audited?
7. Are queue depth, batch sizes, TTLs, retry budgets, and quotas bounded against exhaustion?
8. Can the worker bypass policies via direct DB or object storage access?

Never push raw refresh/access tokens onto queues to "preserve identity." Design authenticated, scoped, time-bound delegations or verified job records instead.

## 10. Error-Handling Refactors: Never Turn Errors into Allows

Refactors often consolidate `try/catch` blocks into shared error handlers. Turning exceptions into permissive defaults silently causes **fail-open** bugs.

### 10.1. Policy Outcome Handling Example

```typescript
type Decision =
  | { kind: "PERMIT"; policyVersion: string }
  | { kind: "DENY"; reason: string }
  | { kind: "UNAVAILABLE"; causeCode: string };

async function requireAuthorized(context): Promise<void> {
  let decision: Decision;
  try {
    decision = await policyService.evaluate(context);
  } catch {
    decision = {
      kind: "UNAVAILABLE",
      causeCode: "POLICY_EVALUATION_FAILURE"
    };
  }

  if (decision.kind === "DENY") throw new ForbiddenError();
  if (decision.kind === "UNAVAILABLE") {
    throw new ServiceUnavailableError();
  }
  if (decision.kind !== "PERMIT") {
    throw new ServiceUnavailableError();
  }
}
```

This clearly distinguishes **Permit, Deny, and Unavailable**. Never write `if (!decision) return true` or `catch { return allow(); }` on sensitive paths. Low-risk flows may use explicitly approved time-bound cached decisions with freshness rules when dependencies fail.

### 10.2. Never Expose System Internals via Errors

When changing exception mappers, keep stack traces, query details, file paths, tokens, and resource lists out of responses. Clients need structured error codes and actionable guidance; servers log redacted diagnostics for investigation. Never return `200 OK` on errors just to simplify frontend handling.

## 11. Refactoring Security Middleware and Processing Order

Middleware handles canonicalization, proxy headers, TLS metadata, authn, rate limiting, CSRF, tenant resolution, authorization, handlers, response filtering, and auditing. Reordering layers alters security semantics.

```mermaid
flowchart TD
    A["Trusted edge / transport"] --> B["Normalize + validate request"]
    B --> C["Authenticate identity"]
    C --> D["Resolve trusted tenant/resource"]
    D --> E["Authorize action at PEP"]
    E --> F["Validate business transition"]
    F --> G["Commit side effect + required audit"]
    G --> H["Filter response fields"]
```

This shows one logical sequence; actual placement of CSRF, rate limits, decoding, authn, and routing depends on frameworks, threat models, and protocols. What matters is never letting **data be accessed or mutated before mandatory guards run**.

### 11.1. Common Mistakes

- New router registers an endpoint ahead of authorization middleware.
- Path normalization shifts so `/admin//users` or encoded paths skip admin rules.
- Reverse proxy config turns `X-Forwarded-For` into client-spoofable data.
- `X-Tenant-Id` is trusted inside internal services assuming the gateway always sets it.
- CORS gets widened unintentionally; while CORS does not replace authz, it governs cross-origin browser reads.
- CSRF checks get dropped when migrating cookie sessions to a new router.
- Rate limiters or body-size limits run after parsing huge payloads.
- Response filters get skipped, letting DTOs emit secrets/internal fields.

Test via **external requests through the Gateway** and **direct permitted service calls**, since unit-testing middleware in isolation cannot prove real router wiring.

## 12. Reviewing Dependencies, Frameworks, and Supply Chains

Many changes labeled "refactor" involve upgrading libraries, frameworks, or SDKs. Inspect:

- Did the new auth/crypto library alter allowed algorithms or signature verification behavior?
- Did the new ORM alter default eager loading, relation filters, or transaction semantics?
- Did the new framework change duplicate header handling, proxy trust, CORS, CSRF, or cookies?
- Does the new client SDK enable debug request logging or phone home to vendors?
- Do parsers/serializers behave differently on malformed data, Unicode, integer overflows, or nested objects?
- What secret/network access and provenance do new CI actions, container images, or dependencies hold?

Reviews relying solely on changelogs or CVE scans are insufficient; tests must verify **actual application security behavior**. Conversely, urgent CVEs demand prompt patching—never delay security fixes or preserve weak APIs indefinitely just to "avoid behavior changes."

### 12.1. Build and Deployment Privilege Scope

If a refactor restructures pipelines or containers:

- Each CI job needs its own identity and scoped privileges; build jobs do not automatically need production deploy roles.
- Secrets must never print on job failure or verbose logging.
- Artifacts, images, and dependencies must verify provenance before promotion.
- Review IAM/Kubernetes RBAC/service accounts, network policies, and resource limits like code.
- Never grant temporary `cluster-admin` without an owner, TTL, and post-migration revocation.

## 13. Logging, Auditing, and Privacy During Restructuring

A refactor can accidentally split or drop audit events, bind `trace_id` from untrusted headers, or log whole DTOs in shared interceptors.

| Change | Risk | Control |
|---|---|---|
| Shared logger | Logs entire request objects and headers | Structured allowlists; ban raw credentials |
| Altered audit middleware | Stops recording Denies/commits on some endpoints | Coverage tests against event catalog |
| Split DB transaction and event publish | DB commits while audit event drops | Transactional outbox or equivalent durable write |
| New tracing library | Span attributes capture PII/tokens | Synthetic marker tests across every sink |
| Changed correlation/causation IDs | Breaks API → queue → worker tracing | Contract tests for IDs and origin |
| Changed retention/log vendor | Logs enter broader-access storage | Data-flow and access reviews |

**Audit outcomes must reflect real results**, not merely that a request started. When decoupling controllers from workers, separate `job.accepted` from `job.completed`; never report premature success just to keep the old interface feel.

## 14. Designing a Refactor Testing Strategy

Effective suites layer multiple methods, each compensating for others' blind spots:

| Method | What It Verifies | Limitation |
|---|---|---|
| Unit tests | Pure logic, validation, mapping, policy helpers | Does not prove wiring, middleware, or DB scopes |
| Integration tests | Real routers, DB/cache/queues, and security controls | Simple fixtures can miss adversarial cases |
| Contract tests | API/event/token schemas across versions/services | Does not guarantee resource-level authorization |
| Negative security tests | Rejects missing permissions, wrong tenants, bad tokens, malformed inputs | Must stay aligned with threat model |
| Differential tests | Compares before/after outputs on identical inputs | Risks preserving pre-existing vulnerabilities |
| Property-based tests | Asserts invariants over generated input/state combinations | Generators and oracles require careful design |
| Fault-injection tests | Policy timeouts, DB errors, queue retries, partial outages | Hard to mirror every production nuance |
| Concurrency tests | Races, replays, idempotency, lost updates | Can be flaky if timing-dependent |
| Static/taint analysis | Untrusted input flows into sensitive sinks | False positives/negatives; never replaces runtime tests |
| Manual security review | Evaluates trust boundaries, policies, and design trade-offs | Depends on evidence quality and reviewer skill |

### 14.1. Differential Testing: Compare Only What Should Be Preserved

Practical approach:

1. Prepare identical fixtures for old and new code.
2. Replay the same set of valid and adversarial requests.
3. Compare status codes, response fields, DB state, audit records, side effects, and policy decisions.
4. Classify any difference as **intentional**, **fixing a legacy vulnerability**, or **regression**.
5. Anchor with an independent security invariant oracle; **never force "matches old" when old was insecure**.

For instance, if the old API returned 200 when tenant A read tenant B's object, the new version returning 403 or 404 is a **security improvement**, not a test failure. Update contracts, document behavioral changes, and add regression guards.

### 14.2. Property-Based Security Assertions

```text
Property 1:
  Every user lacking permission on object X
  => No response contains X's private data.

Property 2:
  Every Denied action or undetermined authz state
  => Zero sensitive side effects commit.

Property 3:
  Every retry of the same scoped command
  => No extra business side effects beyond idempotency contract.

Property 4:
  Every session/token after effective revocation per policy
  => Never re-authorized via caches or rollbacks.
```

Concretize properties into **preconditions, oracles, data scopes, and observation points**. Never assume a failed HTTP response means no mutation happened; the DB might have committed right before response timeout.

### 14.3. Illustrative TypeScript Test Suite

```typescript
// Pseudocode: test harness must provide fixtures and API client.
describe("security invariants after repository refactor", () => {
  let tenantA;
  let tenantB;
  let readerA;
  let docB;

  beforeEach(async () => {
    tenantA = await fixture.tenant("A");
    tenantB = await fixture.tenant("B");
    readerA = await fixture.userWithRole(tenantA, "reader");
    docB = await fixture.privateDocument(tenantB);
  });

  it("denies cross-tenant read through public API", async () => {
    const response = await api.as(readerA).getDocument(docB.id);
    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain(docB.secretMarker);
  });

  it("denies direct update without resource permission", async () => {
    const before = await fixture.documentVersion(docB.id);
    const result = await api.as(readerA).updateDocument(docB.id, {
      title: "Changed",
      tenantId: tenantA.id,
      ownerId: readerA.id
    });
    expect([403, 404]).toContain(result.status);
    expect(await fixture.documentVersion(docB.id)).toBe(before);
  });

  it("does not allow if policy engine is unavailable", async () => {
    await fixture.policyServiceUnavailable();
    const response = await api.as(readerA).exportSensitiveData();
    expect(response.status).not.toBe(200);
    expect(await fixture.countNewExportJobs()).toBe(0);
  });
});
```

This is **illustrative pseudocode**, not standalone runnable code. Real suites must verify exact HTTP/contract codes, inspect responses and authoritative state changes, and reset fixtures reliably. On policy errors, returning 503 instead of 403 may fit better depending on cause; what is mandatory is **zero sensitive side effects when required authorization is unavailable**.

### 14.4. Proving Secrets Never Leak into Telemetry

When refactoring loggers or tracers, inject **synthetic marker values** (formatted like credentials/PII) into headers, queries, bodies, exceptions, messages, and DB parameters; verify all sinks—stdout, collectors, dashboards, and alerts. Never use real production tokens or customer records as test fixtures.

## 15. Reviewing Refactors with Mixed Versions and Migrations

Even if a refactor preserves API contracts, phased rollouts create a **mixed-version window**. Ask:

- Do old and new instances share the same policy and schema expectations?
- Could old builds misread cache keys or serialized payloads written by new builds?
- Can jobs enqueued by old builds be safely processed by new workers?
- Are DB migrations forward/backward compatible, or do they block rollbacks?
- Could an instance requiring new MFA be bypassed by routing to an older instance?
- Can clients alter feature flags via headers or query parameters?

### 15.1. Security-Gated Expand–Migrate–Contract

| Phase | Activity | Security Gate |
|---|---|---|
| **Expand** | Add compatible schema/contract | Never turn missing-context records into public/default-allow |
| **Migrate** | Migrate data or traffic in batches | Clear authority; integrity and scoping stay intact |
| **Enforce** | Activate tested new execution path | All active entrypoints uphold invariants |
| **Contract** | Delete legacy code, APIs, roles, caches/flags | Zero weak fallbacks or leftover secrets/permissions |

Rollbacks target **versions preserving the security floor**, not necessarily restoring past states wholesale. Session, permission, key, and audit revocations must never revert simply because code rolled back.

## 16. Reviewing Operational and Availability Impact

A refactor can preserve access rules yet degrade availability, pressuring operators into disabling controls. Assess:

- Changes in PDP/IdP call volume, latency, and timeouts on critical paths.
- Growth in connection pools, DB queries, emitted events, and metric cardinality.
- CPU/memory overhead of new validators, parsers, verifiers, or encryption.
- Retry storms, queue growth, deadline propagation, and circuit-breaker behavior.
- Cache/policy fallbacks on dependency failure across high- and low-risk flows.
- Backpressure and rate-limiting at new entrypoints or workers.
- Recovery paths if authz or audit dependencies go down.

**Never pick "skip authorization to cut latency" as a performance optimization.** Optimize policy lookups, use freshness-bounded caching, batch evaluations, or trim dependencies while keeping access checks intact. Stale caches must never default to `Permit` on sensitive actions.

## 17. Pull Request Security Impact Review Workflow

A practical seven-step process:

1. **Describe the change:** which code/modules/services are refactored, why, and what behavior is meant to stay constant.
2. **Build an impact map:** entrypoints, principals, permissions, resources, transactions, queues, caches, logging, configs/dependencies, deployment regions.
3. **Lock invariants:** non-negotiable conditions plus any intentional behavioral changes explicitly declared.
4. **Triage risk:** high-risk diffs require security/control owners and deeper verification.
5. **Gather evidence:** static analysis, positive/negative tests, fuzz/property tests, integration, fault/concurrency, contract/differential tests.
6. **Assess rollout and rollback:** mixed versions, canary security metrics, kill switches, preserving revocations and audits.
7. **Record decision:** pass/block/exception with owner, scope, expiration, and remediation plan.

### 17.1. Sample PR Security Review Checklist

```yaml
# Example PR review summary; not an actual config file.
change:
  kind: "refactor"
  scope:
    - "document repository"
    - "permission middleware"
  intended_behavior_change: false
  owner: "document-team"
security_review:
  affected_boundaries:
    - "api-to-service"
    - "service-to-database"
  invariants:
    - "no cross-tenant read or write"
    - "deny if authorization cannot be verified"
    - "sensitive mutations retain audit evidence"
  evidence:
    - "positive and negative multi-tenant API tests"
    - "direct service entrypoint tests"
    - "rollback and policy timeout tests"
  rollout:
    - "canary with tenant-isolation guardrails"
    - "rollback only to security-patched version"
  decision: "requires_security_reviewer"
```

Never treat review checklists as rubber stamps substituting for execution: if cross-tenant tests fail, block and fix the PR rather than marking "reviewed" to merge.

### 17.2. What to Look For in Code Review

When reading diffs, watch for:

- Removed, reordered, or made-optional security guards.
- Conditions flipping `&&` to `||` or inverting `Deny/Permit`.
- Overly broad `catch` blocks, risky default values, or turning 403/401 into 200.
- Queries missing `tenant_id`, `owner_id`, or state/version predicates.
- New endpoints or workers calling repositories directly around PEPs.
- Client DTOs spread/merged straight into database entities.
- Secrets/credentials added to logs or message payloads.
- Edits to IAM roles/service accounts, flags, proxy configs, or container images.
- Changes to token verifiers, trust sets, crypto parameters, or certificate checks.
- Deleted negative tests or "fixed tests" that assert wider `Permit` scopes.

Never judge a single diff line out of context: moving a guard into a shared service can be sound, provided you prove **every old and new entrypoint passes through that guard**.

## 18. Practice Scenario: Refactoring a Multi-Tenant Data Export Path

**Context:** a SaaS platform serves tenants `alpha` and `beta`. The legacy API lets users with `reports.export` generate reports for their own tenant. To boost performance, developers refactor synchronous exports into queued jobs, move permission checks up to the Gateway, and add a report-result cache.

Developers say: "No business change—just splitting code and making it faster."

### 18.1. Architecture Before and After Refactor

**Before:**

```text
POST /reports/export
  -> API authn
  -> Domain authz(user, tenant, dataset)
  -> Query DB scoped by tenant
  -> Generate file + audit
```

**After (initial proposal):**

```text
POST /reports/export
  -> Gateway checks token and role
  -> Queue message { userId, tenantId, datasetId }
  -> Worker loads dataset by id
  -> Cache key = "report:" + datasetId
  -> Generate file in shared bucket
```

At least six issues require review:

1. Gateway checks the role yet may **fail to authorize access to the specific dataset**.
2. `tenantId`/`userId` in the message could be copied from the body unless strictly bound to trusted context.
3. Worker loads datasets by ID alone without tenant scoping, using broad DB credentials.
4. Cache key lacks tenant/authorization scope, risking cross-tenant result reuse.
5. Files in a shared bucket might be issued via signed URLs lacking permission binding and tight TTLs.
6. Permissions could be revoked while the job sits queued; the refactor left mid-flight revocation semantics undefined.

### 18.2. Safer Architecture

```mermaid
flowchart TD
    U["User"] --> G["Gateway / Authn"]
    G --> API["Export API / domain PEP"]
    API --> AUTH["PDP: principal + dataset + tenant"]
    AUTH --> API
    API --> JOB[("Durable scoped job + audit outbox")]
    JOB --> MQ["Authenticated queue"]
    MQ --> W["Worker identity + job verification"]
    W --> AUTH
    W --> DB[("Tenant-scoped data store")]
    W --> ST[("Private artifact storage")]
    W --> AUD[("Outcome audit")]
    ST --> DL["Authorized download gateway"]
```

Design rules:

- API authenticates principal, resolves dataset and tenant from trusted sources, and authorizes per resource.
- Job record stores verified scope, expiration, revocation rules, and command references—never raw user tokens.
- Worker uses its own workload identity, verifies job provenance, and enforces required scopes and re-checks.
- Queries and storage policies enforce tenant/scope; files remain private, and download links enforce TTLs and policy-defined reauthorization.
- Cache keys and values never leak reports across tenants or unauthorized principals.
- Retries/idempotency and audits distinguish `job.accepted`, `job.completed`, `job.failed`, and downloads.
- Error flows deny or cancel safely without exporting data when the PDP is unavailable.

### 18.3. Tests Required Before Merging

| Test | Scenario | Expected Result |
|---|---|---|
| Positive | Alpha user holds `reports.export` for alpha dataset | Valid job and file created |
| No permission | Alpha user lacks export permission | No job or file created |
| Cross tenant | Alpha user requests beta dataset via API | Denied; zero beta data disclosed |
| Forged message | Message asserts `tenant=beta` | Worker rejects without trusted job binding |
| Direct worker | Internal caller bypasses Gateway | Cannot bypass scope/policy |
| Cache collision | Matching dataset IDs/keys across two tenants | Zero cross-tenant data returned |
| Revoke during queue | Permission revoked before worker runs | Handled per policy without unauthorized grant |
| PDP timeout | Worker cannot verify mandatory permissions | Sensitive artifact not issued |
| Retry | Broker delivers message twice | No duplicate unauthorized effects |
| DB rollback | Job insert fails alongside outbox | No false `"accepted"` state |
| Storage policy | File written to private bucket/path | No unauthorized direct reads |
| Download | Another user guesses object key/signed URL | Denied outside approved scope/TTL |
| Telemetry | Worker error includes synthetic token marker | Secret never appears in logs/traces |
| Legacy path | Old export API still active | Identical security floor; no bypasses |

### 18.4. Review Decision

This refactor **must not be approved merely because alpha exports work**. Fix resource authorization, worker authority, cache scoping, and storage policies, add negative tests, and prepare safe rollbacks. Once gates pass, roll out to a small cohort while watching deny/permit mismatches, audit gaps, anomalous exports, and error budgets.

## 19. General Test Matrix for Security-Impact Reviews

| Area | Test Scenario | Expected Outcome |
|---|---|---|
| Authn | Missing credentials or forged token | Rejected |
| Authn | Validly signed token with wrong audience/issuer | Rejected |
| Authn | Expired or revoked token | Denied per policy |
| MFA | Missing step-up for sensitive action | Action never commits |
| Authz | Valid role on out-of-scope resource | Denied |
| Tenant | Read/edit another tenant's object via API v1/v2 | No data disclosed or mutated |
| Delegation | Spoofed `X-User-Id`/`X-Tenant-Id` headers | Verified principal unchanged |
| Input | `role=admin`, `isAdmin=true` in profile DTO | No mass assignment |
| Input | Malformed JSON, duplicate keys, URL encodings | Cannot bypass validation/routing |
| Output | Serializer emits internal attributes | Sensitive fields absent |
| Query | Join/list/search missing predicate | No unauthorized data returned |
| Cache | Different tenant scope or revoked role | No stale `Permit`/data reuse |
| Concurrency | Two concurrent approvals on same resource version | No invalid transition commits |
| Transaction | DB rollback after Permit | No false `"committed"` audit |
| Idempotency | Client retries after timeout | Side effects not duplicated |
| Queue | Replayed or forged-origin message | No new unauthorized side effects |
| Dependency | IdP/PDP timeout | Fail safe per action risk |
| Audit | High-risk mutation commits | Durable event with full attribution |
| Observability | Request contains token/PII markers | Absent from logs/traces/alerts |
| Middleware | Direct/legacy/alternate-method endpoints | Guard enforced on every entrypoint |
| Config | Misconfigured or missing feature flag | Never bypasses security invariants |
| Infra | New service account has broad privileges | Caught by policy-as-code/RBAC tests |
| Mixed version | Old and new nodes coexist | Uniform security floor |
| Rollback | Sessions/permissions/keys revoked pre-rollback | Never resurrected |
| Availability | High load post-refactor | Guards never dropped for throughput |
| Happy path | Authorized user on owned resource | Valid action succeeds |

**Each test needs an authoritative oracle**: DB state, policy decision, audit/outbox, file/storage state, token verifier, or end-to-end response. Never count `HTTP 403` as PASS if data mutated before returning the error.

## 20. Go/No-Go and Rollout Criteria

### 20.1. Merge Readiness Conditions

A security-impacting refactor PR should satisfy:

1. Relevant **security invariants** and unintended behavioral shifts are resolved.
2. Data paths, principals, and authorization enforcement points are reviewed.
3. Risk-aligned positive/negative tests pass; negative tests were never deleted to "turn CI green."
4. IAM/secrets/network/logging scopes did not expand unexpectedly.
5. Compatibility, canary, audit, and rollback/roll-forward plans exist where needed.
6. Control owners/security reviewers assessed remaining deltas and recorded explicit sign-off.

### 20.2. Priority No-Go Conditions

- Any authorization bypass or cross-tenant data access.
- Ability to commit side effects without a valid permission decision.
- Tokens/secrets written to logs, sent to vendors, or leaked in responses.
- New runtime paths holding overly broad permissions without compensating controls.
- Undefined failure behavior when policy/identity systems fail on sensitive actions.
- Inability to roll back while upholding security invariants, or no way to isolate risky features.
- Sensitive mutations committing while mandatory audit trails can silently drop undetected.

Never use aggregate test scores like `98% PASS` to waive a failing critical tenant-isolation test.

### 20.3. Post-Release Monitoring

| Signal | What to Watch |
|---|---|
| Authn/Authz | 401/403 rates, token failures, policy diffs, anomalous deny/permit shifts |
| Data security | Scoped exports/deletes/privileged actions, tenant leak indicators |
| Auditing | Missing events, outbox lag, commit/outcome mismatches |
| Runtime | Latency, errors, retries, timeouts, queue depth, saturation |
| Revocation/cache | Role/session revocation lag, stale Permits, cache anomalies |
| Legacy | Traffic hitting legacy code/APIs, expired fallbacks |
| Delivery | Canary cohorts, config drift, rollback rates |

Canaries and kill switches must **halt risky paths**, never widen permissions. On severe bugs, disable sensitive actions, roll back to a patched build, or roll forward—never redeploy a build known to lack guards.

## 21. Pre-Release Review Checklist

- [ ] Refactor goal and intentional behavior changes are stated explicitly; `refactor-only` is never used to hide policy edits.
- [ ] Relevant security invariants and control owners are listed.
- [ ] Impact map covers APIs/routers, identity, authorization, data, caches, queues, audits, and infrastructure.
- [ ] Client/gateway paths plus internal/worker/legacy/maintenance paths are verified.
- [ ] Principal, tenant, role, and delegation derive from trusted sources; self-asserted headers/bodies are never authoritative.
- [ ] Sensitive actions enforce resource, tenant, state, and context authorization at execution points.
- [ ] No queries, filters, or cache keys allow cross-tenant reads or policy-violating stale data/Permits.
- [ ] Validation, serializers, and ORMs prevent mass assignment and leaking new sensitive fields.
- [ ] Middleware ordering, route matching, CSRF, token validation, and response filtering remain intact.
- [ ] DB transitions, locking/versioning/transactions, idempotency, and retries cause no races or duplicate side effects.
- [ ] Workers and queues enforce workload identity, scoping, provenance, quotas, and revocation guards.
- [ ] PDP/IdP outages, cache misses, and timeouts never default to Permit.
- [ ] Secrets, cookies, access/refresh tokens, private keys, and sensitive data never appear in telemetry.
- [ ] Mandatory audits record accurate Denies/commits/outcomes; splitting transactions never loses audit evidence.
- [ ] New dependencies/frameworks/SDKs and CI/CD/IAM configs are checked for safe defaults and actual privileges.
- [ ] Risk-appropriate positive, negative, independent-oracle differential, fault, and concurrency tests pass.
- [ ] Mixed-version coexistence, schema/contract compatibility, migrations, and safe rollbacks are tested.
- [ ] Rollbacks never resurrect revoked sessions/permissions/keys or re-enable weak endpoints.
- [ ] Security metrics/alerts, canary gates, owners, Go/No-Go criteria, and feature isolation mechanisms exist.
- [ ] Remaining exceptions carry scope, owner, expiration, and compensating controls.

## 22. Self-Assessment Questions

1. Why can a refactor still introduce IDOR/BOLA even when all tests for authorized users PASS?
2. When moving authorization from controllers up to the Gateway, which entrypoints are easily missed and how do you verify them?
3. Why can a before/after differential test preserve existing vulnerabilities?
4. Which parameters and freshness controls must a new `Permit` cache enforce when permissions can be revoked?
5. When moving exports to an async worker, how do `"request accepted"` and `"data delivered"` differ in terms of auditing and authorization?
6. Which conditions must sit inside a database transaction or versioned update when refactoring state transitions?
7. Which design principle does a broad `catch` returning `true` on PDP timeout violate?
8. If a framework swap causes serializers to emit internal attributes, which tests are required beyond checking status codes?
9. Why does rolling back application code not automatically roll back session, permission, or key states?
10. Why can a one-line route annotation change warrant deeper security review than a 500-line internal refactor?

## Key Takeaways

**Reviewing the security impact of refactors** is more than confirming clean code and working features. It is the practice of **proving security invariants hold across shifting structures, data flows, permissions, and failure modes**. Start from assets and trust boundaries, inspect every execution path, test positive and negative cases, examine concurrency and mixed-version windows, and prepare rollouts/rollbacks that never reopen flaws. **A strong refactor makes a system easier to evolve without turning flexibility into a bypass around least privilege, fail-safe defaults, and defense in depth.**
