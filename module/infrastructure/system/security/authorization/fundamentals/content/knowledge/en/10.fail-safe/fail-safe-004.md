# Handling PDP Timeouts

A document update request may have authenticated the user, found the document in the database, and sent a permission check to the **Policy Decision Point (PDP)**. But what if the PDP does not reply before the deadline? Should the server continue because it "wasn't forbidden," deny as a `403` error, or report an incident so the client can retry?

The safe answer is: **when no trustworthy allow decision exists, the Policy Enforcement Point (PEP) must not execute the protected operation**. This is the **fail-safe / fail closed** principle when the authorization decision component is unavailable. A PDP timeout is an **availability failure of the decision infrastructure**, not proof that the user lacks permission or has been granted access.

This lesson belongs to the **Fail-safe** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Learners have already covered authorization by **subject – action – resource – context**, distinguishing authentication from authorization, RBAC, ABAC, object-level and tenant permissions, auditing, and access-control vulnerability testing. This lesson focuses on preserving those guarantees when PDP calls hang, slow down, hit network errors, or fail to produce a valid decision.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish a **policy DENY**, **no applicable rule**, **evaluation error**, and **PDP timeout**.
- Explain why a timeout must never become `PERMIT`, even when the actor is signed in.
- Design **deadlines**, timeouts, bounded retries, circuit breakers, and trustworthy fallbacks without breaking fail closed.
- Handle server outcomes with appropriate error codes, protect tenants/objects, and avoid leaking policy metadata.
- Analyze risks of stale `ALLOW` caches, backup PDPs, background jobs, and mid-flight requests.
- Write fault-injection tests for latency, disconnections, malformed responses, retry storms, and operations with side effects.

## 2. Where Do PDP, PEP, and Timeouts Sit?

In the authorization model:

| Component | Role during timeout scenarios |
| --- | --- |
| **Client** | Sends business requests such as read, update, delete, export |
| **Authentication** | Verifies identity or login session; does not replace permission decisions |
| **PEP** | Sits on the execution path; queries PDP and **blocks the action** without a valid `PERMIT` |
| **PDP** | Evaluates RBAC/ABAC/ACL policies with subject, action, resource, context |
| **PIP** | May supply roles, tenant membership, owner, status, and attributes needed for evaluation |
| **PAP** | Manages, reviews, publishes, and rolls back policies; does not directly rescue individual timed-out requests |

Example API:

```http
PATCH /api/tenants/tenant-A/documents/doc-42
Authorization: Bearer <access-token>
Content-Type: application/json

{"title": "Updated draft"}
```

The PEP must check that the actor has `document:update` on `doc-42`, belongs to tenant A, has the right owner/grant, and that the document is in an editable state. If the PEP queries the PDP and the PDP hangs indefinitely, **having a valid user session never implies the user has edit permission**.

### Three Moments to Separate

1. **Before the PDP call:** the server authenticates, determines the action, and loads trusted attributes. No grant decision exists yet for the operation.
2. **While waiting for the PDP:** the request must not cause protected side effects simply because the wait drags on.
3. **After the PDP responds:** the PEP proceeds only if the response is verified, `PERMIT` is valid, and all mandatory execution preconditions/obligations are still satisfied.

A timeout occurs when **the PEP's deadline expires before a valid result arrives**, not necessarily because the PDP stopped running. The PDP may continue processing or finish afterward; a late response **must never automatically resume** a blocked request.

## 3. How Timeout Differs from DENY and INDETERMINATE

| State | Origin | Permission conclusion | Safe behavior |
| --- | --- | --- | --- |
| **PERMIT** | PDP returns a valid, allow result | Policy basis exists to allow under evaluated facts | PEP executes **within scope**, enforces obligations, checks state/version |
| **DENY** | PDP actively concludes not allowed | Actor is not permitted to perform action | Deny; audit per policy |
| **NotApplicable / no match** | No matching rule or policy | No basis for Permit | **Deny by default** |
| **Indeterminate** | Policy engine could not evaluate | No trustworthy decision | **Fail closed**, investigate error |
| **PDP timeout / network failure** | PDP call expired or hit network error | **Unknown** what policy would return | **Fail closed**, classify as infrastructure error |
| **Malformed response** | HTTP succeeded but body is invalid | No trustworthy decision | **Fail closed**, report integration error |

Two requests may both be blocked yet carry different operational meanings:

- `DENY` due to lacking `document:update`: may return `403 Forbidden` or `404` if hiding resource existence.
- PDP timeout: typically returns a **server/dependency error** like `503 Service Unavailable`; in some gateways, `504 Gateway Timeout` fits. Never automatically treat a timeout as the user lacking permission.

The exact HTTP status depends on architecture and API contract. **The security invariant is never executing the operation without a trustworthy `PERMIT`**, not "return 403 for every failure."

### A Common Pair of Bad Assumptions

```ts
// WRONG: treats permission check failure as "not forbidden."
const allowed = await policyClient.canUpdate(input).catch(() => true);

// WRONG: only checks whether the PDP returned an explicit DENY.
if (decision !== "DENY") {
  await documentRepository.update(documentId, input);
}
```

In both cases, timeouts or indeterminate responses become privilege-escalation paths. With allowlist logic, **only a verified `PERMIT` opens the execution path**.

## 4. Fail Closed vs. Fail Open

**Fail closed** means that when access control cannot confirm permission, the system defaults to **not granting the protected action**. **Fail open** means allowing the operation to proceed when the check result is missing; this may improve short-term availability, but is dangerous for sensitive data and actions.

| Scenario | Fail closed | Fail open (unsafe for sensitive actions) |
| --- | --- | --- |
| PDP timeout when reading HR records | Do not return records, report retryable error | Return records despite unproven permission |
| PDP error during invoice approval | Do not approve; keep current state | Approve request without confirmation |
| PDP unresponsive during data export | Do not generate out-of-scope files/jobs | Let worker export in bulk |
| PDP slow when changing admin role | Do not change role | Proceed to grant administrative rights |

**Fail closed does not mean locking down every public endpoint.** A public route with a clear server-enforced policy that does not depend on the failing PDP can keep serving under that policy. This is not "PDP timed out so fall back to public," but rather **an independently designed and authorized access path**.

### Choosing by Threat Model

Some systems prioritize continuity, such as low-sensitivity read services or critical utilities. Architecture teams may consider a **pre-trusted backup decision mechanism**, such as a local policy engine syncing signed, version-bounded policies. Accuracy, permission freshness, and revocation requirements must be rigorously reviewed. Never call "allow all requests when the PDP breaks" a safe fallback.

For deletions, role changes, fund transfers, approvals, and sensitive data exports, **disallowing without trustworthy evaluation** is the sensible default.

## 5. Safe Request Flow on PDP Timeout

```mermaid
flowchart TD
    A["Client calls API"] --> B{"Authentication valid?"}
    B -- "No" --> U["401, stop"]
    B -- "Yes" --> C["PEP checks tenant, action, resource from trusted sources"]
    C --> D["Set deadline; query PDP"]
    D --> E{"PDP returns valid result before deadline?"}
    E -- "No: timeout, network, malformed body" --> F["Fail closed"]
    F --> G["Audit error, metrics, return suitable 5xx"]
    E -- "Yes" --> H{"Decision?"}
    H -- "DENY or no Permit" --> I["Block; audit Deny"]
    H -- "PERMIT" --> J{"Obligations + scope + state still valid?"}
    J -- "No" --> F
    J -- "Yes" --> K["Conditional execute, commit, audit"]
    K --> L["Return result"]
```

Key points:

1. The PEP **neither emits sensitive data nor commits changes** while waiting for the permission result.
2. When a timeout occurs, the server halts the execution path and prevents late responses from triggering side effects.
3. Retries proceed only while **time remains inside the deadline** and without fabricating an allow result.
4. If a `PERMIT` arrives but mandatory obligations cannot be completed, the success path must still stay closed.
5. When a write is permitted, state/resource/membership may have changed; apply appropriate transactions/locking or re-evaluation.

An application spanning gateway, service, and PDP should **propagate an end-to-end deadline** instead of letting each layer use an independent long timeout.

## 6. Designing Timeouts and Deadlines

### Per-Call Timeouts vs. Request Deadlines

- **PDP call timeout:** maximum time the PEP waits for a single PDP call.
- **Request deadline:** final timestamp by which the entire request must finish, covering authentication, database, PDP, and business logic.
- **Connect timeout:** time limit to establish a connection; distinct from waiting for the response.
- **Read/response timeout:** time limit waiting for data after connecting; configure explicitly per HTTP library.

Illustrative example: total API budget is `1,200 ms`; pre-PDP steps take `150 ms`; backup update/audit needs `300 ms`. If the configured PDP max is `350 ms`, the actual wait must be **the smaller of 350 ms and the remaining budget**. These numbers are examples only, not mandatory thresholds for every product.

```text
deadline = requestStart + totalBudget
remaining = deadline - now
pdpWait = min(configuredPdpTimeout, remaining - safetyMargin)

If pdpWait <= 0:
    do not call PDP
    fail closed
```

Never hardcode a 10-second timeout for the PDP if the gateway request only has 200 ms left. Conversely, overly tight timeouts cause false timeouts during peak traffic and unnecessary availability drops.

### No Infinite Retries

A solid retry design needs:

- **Bounded attempts**, with total wait fitting within the deadline.
- **Exponential backoff + jitter** when appropriate to prevent services from retrying in lockstep.
- Retry only **likely transient errors** such as network timeouts or certain `5xx`; never retry a `DENY` decision just to "fish for ALLOW."
- Separate **permission queries** from **business operations with side effects**. Retrying an evaluation call can be designed not to mutate business data; retrying an update/approval POST is unsafe without idempotency.
- Concurrency limits so a slow PDP does not take down the entire API.

If the request exhausts its deadline on the first attempt, **stop and fail closed** instead of continuing to call the PDP in the background and committing from a late result.

### Centralized and Risk-Based Configuration

Not all APIs share the same SLA. Low-sensitivity read-only metadata may tolerate a different deadline than administrative role changes. However, longer wait times **must never disable access control**; they are purely performance/availability choices.

Establish an operational policy:

| Component | Parameters to manage |
| --- | --- |
| API gateway | Total request duration, client cancellation |
| PEP | Remaining deadline, PDP timeout, retry count, error response |
| PDP client | Connect/read timeouts, service auth credentials, TLS |
| Circuit breaker | Failure threshold, open duration, half-open probe count |
| Decision cache | Scope key, TTL, policy version, invalidation |
| Observability | Latency percentiles, timeout rate, DENY rate, fallback rate |

## 7. TypeScript Example: PDP Client with Timeout and Fail Closed

Suppose a Node.js backend uses `fetch` to call a PDP over service-to-service authentication. The policy engine API in this example returns a Boolean `decision` similar to AuthZEN Access Evaluation. The code below focuses on **explicit timeout handling**, never assuming every `200 OK` is `ALLOW`.

```ts
type AuthzRequest = {
  subject: { type: "user"; id: string; properties: Record<string, unknown> };
  action: { name: string };
  resource: { type: string; id: string; properties: Record<string, unknown> };
  context: Record<string, unknown>;
};

type AuthzDecision = { decision: boolean };

class PdpUnavailableError extends Error {}
class PdpTimeoutError extends PdpUnavailableError {}
class InvalidPdpResponseError extends PdpUnavailableError {}

async function evaluateWithDeadline(
  input: AuthzRequest,
  requestDeadlineMs: number,
  serviceToken: string
): Promise<AuthzDecision> {
  // Date.now() is illustrative; deadlines can use a monotonic clock
  // in production infrastructure to avoid clock skew.
  const remaining = requestDeadlineMs - Date.now();
  const timeoutMs = Math.min(350, remaining - 100);
  if (timeoutMs <= 0) throw new PdpTimeoutError("No deadline budget");

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch("https://pdp.internal/access/v1/evaluation", {
      method: "POST",
      signal: controller.signal,
      headers: {
        "content-type": "application/json",
        authorization: "Bearer " + serviceToken
      },
      body: JSON.stringify(input)
    });

    // HTTP 200 with decision=false is a valid DENY.
    // HTTP error or missing decision must never be treated as PERMIT.
    if (!response.ok) {
      throw new PdpUnavailableError("PDP HTTP error: " + response.status);
    }

    const body: unknown = await response.json();
    if (typeof body !== "object" || body === null ||
        !("decision" in body) ||
        typeof body.decision !== "boolean") {
      throw new InvalidPdpResponseError("Missing Boolean decision");
    }

    return { decision: body.decision };
  } catch (error) {
    if (controller.signal.aborted) {
      throw new PdpTimeoutError("PDP deadline exceeded");
    }
    if (error instanceof PdpUnavailableError) throw error;
    // Covers DNS/TLS/network/JSON errors; never infers ALLOW.
    throw new PdpUnavailableError("PDP evaluation unavailable");
  } finally {
    clearTimeout(timer);
  }
}
```

**Points to note:**

- `response.ok` only confirms HTTP transport success. Check `body.decision === true` to grant access.
- `AbortController` cancels from the client side; cancellation **does not guarantee the remote PDP stopped processing**.
- `serviceToken` is for PEP–PDP communication and must be protected and properly scoped; never log tokens.
- The example intentionally **does not auto-retry** to keep timeout handling clear. You may wrap it with deadline-bounded retries, but never retry unconditionally or fail open.
- If the PDP returns a `context` containing mandatory obligations, the system must validate and enforce them. This sample only accepts Boolean and **is not a complete PEP for every policy engine**.

### Server-Side Handler

```ts
async function getDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req); // 401 if unauthenticated
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  // Role/membership come from server, never from req.body.
  const principal = await memberships.findActive({ actorId: actor.id, tenantId });
  if (!principal) throw new ForbiddenError();

  // Load object only within tenant scope.
  const document = await documents.findOne({ id: documentId, tenantId });
  if (!document) throw new NotFoundError();

  let evaluation: AuthzDecision;
  try {
    evaluation = await evaluateWithDeadline({
      subject: {
        type: "user",
        id: actor.id,
        properties: {
          tenant_id: tenantId,
          roles: principal.roles
        }
      },
      action: { name: "document:read" },
      resource: {
        type: "document",
        id: tenantId + "/" + documentId,
        properties: {
          tenant_id: document.tenantId,
          owner_id: document.ownerId,
          state: document.state,
          version: document.version
        }
      },
      context: { tenant_id: tenantId }
    }, req.authzDeadlineMs, getPdpServiceToken());
  } catch (error) {
    // PDP error logged internally; not converted into DENY for missing role.
    await auditPdpFailure({
      actorId: actor.id, tenantId, documentId, errorKind: classifyPdpError(error)
    });
    throw new ServiceUnavailableError("AUTHORIZATION_TEMPORARILY_UNAVAILABLE");
  }

  if (evaluation.decision !== true) {
    await auditDeny({ actorId: actor.id, tenantId, documentId });
    throw new ForbiddenError();
  }

  // Re-fetch with state/version constraints if policy depends on them.
  // Needs consistent policy for ACL/membership revoked in between.
  const current = await documents.findOne({
    id: documentId, tenantId, version: document.version
  });
  if (!current) throw new ConflictError();

  // Response contains only allowed fields; field-level policies need
  // dedicated serializers and obligations before releasing data.
  return res.json({ id: current.id, title: current.title });
}
```

**Intentional limitations of the example:** this is an illustrative skeleton, omitting field-level authorization, mandatory audit/redaction obligations, consistent transactions for revoked permissions, or streaming flows. In real applications, complete those responsibilities per policy. A PDP response arriving after the deadline **must not trigger further processing** once the handler has thrown.

### Never Use `catch` to Grant Access by Default

```ts
// UNSAFE:
const canRead = await pdp.canRead(subject, resource)
  .catch(() => true);

// SAFE WITH RESPECT TO PERMISSION SEMANTICS:
let canRead: boolean;
try {
  canRead = await pdp.canRead(subject, resource);
} catch {
  throw new ServiceUnavailableError();
}
if (canRead !== true) throw new ForbiddenError();
```

## 8. Retries, Circuit Breakers, and Bulkheads

### Bounded Retries

Retries can overcome a brief network blip. Yet if many services call an overloaded PDP simultaneously, synchronized retries can cause a **retry storm**, preventing recovery.

Orchestration pattern:

```text
remaining = requestDeadline - now
for attempt in 1..maxAttempts:
    if remaining <= reserveForBusinessLogic: fail closed
    try evaluate using min(perCallTimeout, remaining - reserve)
    if valid decision: return decision
    if non-retryable error: fail closed
    wait boundedBackoffWithJitter(attempt) if budget remains
fail closed
```

A valid `DENY` is not a network outage; never retry to "hunt" for a different `PERMIT` decision. If policies change frequently, subsequent requests can re-evaluate normally, but policy changes are no reason to loop calls indefinitely inside one request.

### Circuit Breaker

When the PDP fails repeatedly, a **circuit breaker** pauses futile calls:

| State | Meaning | What should PEP do? |
| --- | --- | --- |
| **Closed** | Allows PDP calls and measures errors | Process requests normally |
| **Open** | Error/timeout rate exceeded threshold | Do not call primary PDP; **fail closed or route to a trustworthy backup evaluator** |
| **Half-open** | Allows limited probes to test recovery | Close only when PDP operates stably; never Allow by default |

A circuit breaker **is not a permission decider**. "Open" does not mean "let traffic through to keep the system running"; it only regulates network traffic and load on the PDP.

### Bulkheads and Load Shedding

The PEP can bound in-flight PDP calls, queue length, and connection pools so a slow PDP does not exhaust threads/connections across the whole API. When limits are hit, return an appropriate availability error and block the operation; never skip authorization for remaining requests.

For batch evaluations, bound batch size and maximum duration. One `PERMIT` for element A does not grant permission for element B when the PDP times out or returns partial results.

## 9. Caching Decisions During PDP Timeouts: Proceed with Extreme Caution

Caching `PERMIT` reduces latency, but can become a privilege-escalation path when roles, tenant memberships, ACLs, owners, or resource states change.

Unsafe example:

```text
09:00 Lan has permission to update doc-42 in tenant-A, state=DRAFT.
09:01 PEP caches PERMIT with key "user-17:document:update".
09:02 Lan's editor permission is revoked; doc-42 moves to IN_REVIEW.
09:03 PDP times out.
09:03 PEP reads stale PERMIT from cache => out-of-policy update.
```

A decision cache must account for **every attribute that can alter the outcome**:

| Data dimension | Example |
| --- | --- |
| Actor | `issuer`, `subjectId`, principal type |
| Tenant | Target tenant, membership/version |
| Action | `document:read` differs from `document:update` |
| Resource | ID, tenant, owner/ACL version, classification |
| Context | State, time, auth strength, purpose |
| Policy | Policy version, publication time, revocation epoch |

There is no "single safe cache key for every application." If policy depends on dynamic attributes whose changes the cache cannot observe, it is safer **not to reuse `PERMIT` on high-risk paths**.

### When Is Cache Use Permitted?

You may use a **fresh, scoped, validated decision** under a reviewed contract with a short TTL, invalidation on permission changes, and complete preconditions. If a design allows using cache during PDP timeouts, it must be an **explicit, security-reviewed resilience policy**, never an unconditional `catch(() => cachedAllow)`.

Distinguish:

- **Cache hit still valid per policy:** PEP may use it as an approved decision source if all preconditions hold.
- **Stale `ALLOW` past TTL or missing context:** must not be used to open access.
- **Stale `DENY`:** does not leak data, though it may cause false denials; manage user experience and availability.

When permission revocation requires immediate effect, using cached `ALLOW` is suitable only if invalidation/fencing guarantees revocation enforcement. Otherwise, **fail closed when decisions cannot be refreshed**.

## 10. Failover and Backup PDPs

A system can deploy multiple PDP instances, backup regions, or local policy evaluators. However, **backup is safe only when evaluating the same valid policy and attributes**.

Conditions to verify:

1. **Same policy version or approved compatible ruleset.** A backup PDP must not use stale rules that still grant revoked permissions.
2. **Trustworthy and sufficiently fresh attributes.** Tenant membership, ACL, and resource state must come from permitted data sources.
3. **PEP–PDP authentication** and TLS; never fail over to an untrusted URL.
4. **Unchanged tenant and ID scope.** Never use principal identifiers lacking issuer or scope.
5. **Obligations preserved.** `PERMIT` from a backup must still be fully enforced by the PEP.
6. **Overall deadline respected.** Fail over only if budget remains, avoiding hung requests.
7. **Audited and observable** which PDP and policy version were used.

Health checks can guide endpoint selection before handling requests. If the primary PDP times out, failing over to a trusted backup instance makes sense **when the consistency contract is clear**; never fail over to "allow by default."

### Break-Glass Is Not Automatic Fail-Open

Some sensitive systems need emergency access workflows (**break-glass**). This must be a **pre-defined permission and procedure**: strong authentication, short duration, mandatory justification, approval/oversight, and auditing. It does not mean every user gets in when the PDP times out. If the emergency mechanism cannot verify minimum conditions, it must still deny.

## 11. Timeouts in Write Operations and the TOCTOU Problem

**Time-of-check to time-of-use (TOCTOU)** is the risk that data changes between checking permission and executing. A slow PDP widens this time window.

Example:

```text
t1: PEP loads doc-42, state=DRAFT, owner=Lan.
t2: PEP queries PDP.
t3: Admin revokes Lan's editor role; reviewer submits document.
t4: PDP returns PERMIT based on stale attributes.
t5: PEP runs UPDATE documents SET body=... WHERE id=doc-42.
=> Out-of-policy write unless re-checked.
```

Mitigations:

- Query resources with `tenantId` constraints from the start.
- Enforce `state`, `version`, and object predicates directly in `UPDATE ... WHERE` or within a transaction.
- Have a consistency strategy for concurrently revoked membership/ACL; row locks or transaction isolation depending on database and business rules.
- For state transitions, enforce source → target transitions; never let clients send an arbitrary final state and write unchecked.
- If the PDP deadline expires while the request is uncommitted, **never commit the unauthorized action**.

SQL example:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND owner_id = :actor_id
  AND state = 'DRAFT'
  AND version = :expected_version
RETURNING id, version;
```

This statement illustrates invariant enforcement by state/owner/version at write time. It **does not by itself guarantee** membership/role validity when permissions change concurrently; the application needs policies and transactions matching revocation requirements.

### Once Committed, You Cannot "Cancel Because PDP Timed Out"

If the system writes data **before** receiving the PDP decision and the PDP later times out, returning `503` to the client does not undo side effects. That is an execution-ordering bug. Ensure the PEP checks permission before the point of no return, or place the entire flow inside a transaction/authorization design that never commits before Permit.

External side effects such as sending emails, emitting events, or calling payment APIs require transactional/outbox/idempotency contracts. Do not start sensitive background jobs hoping a late PDP result can fix every side effect.

## 12. Timeouts During Exports, Streams, and Background Jobs

### Batch Data Exports

An export API can:

1. Check `document:export` permission before **creating the job**.
2. Have the worker re-check permission, tenant, and object/field scope at **execution time**.
3. Check appropriate permission when **issuing or downloading the artifact**.

If the PDP times out at any mandatory checkpoint, never let it through just because the job is queued or the worker is an internal service. Never generate public download files before guaranteeing data scope and mandatory obligations.

### Streaming Responses

Once an HTTP response emits its first byte, the server cannot "recall" sent content. Therefore, decisions and constraints **mandatory for streamed data** must be verified before sending bytes; for long streams, policy must define whether to re-check per chunk or time interval. If the permission check is slow or times out upfront, never open a sensitive data stream to wait.

### Signed Download URLs

A still-valid signed URL can be used even if the user's session is revoked after link issuance. When policy requires point-in-time download control, use short URL TTLs, narrow scope, checks upon issuance, and consider revocation mechanisms. A PDP timeout when requesting a new link must never result in issuing an unchecked URL.

### Partially Processed Jobs

A worker may have created a private temporary file and then timed out while checking publish permissions. Never mark `COMPLETED` or expose a public link; keep the artifact quarantined with cleanup, controlled retries, and auditing. Idempotency keys prevent duplicate files/events on queue redelivery.

## 13. Error Codes, Messaging, and Auditing

| Scenario | Suggested application response | Notes |
| --- | --- | --- |
| Unauthenticated on login-required API | `401 Unauthorized` | Authentication has not succeeded |
| PDP returns valid `DENY` | `403 Forbidden` or suitable `404` | Do not disclose object if actor lacks right to know |
| PDP timeout / unreachable | `503 Service Unavailable` or suitable 5xx | Do not conflate with DENY; may suggest retry |
| Gateway expires waiting on upstream PDP | `504 Gateway Timeout` if architecture uses it | Avoid assuming this code proves a permission failure |
| PDP returns malformed body or misses required field | Suitable 5xx | Integration/evaluation error, fail closed |
| Resource changed after `PERMIT` | `409 Conflict` or `412 Precondition Failed` with ETag | After protecting resource info |

External messages should stay neutral, e.g.:

```json
{
  "error": "AUTHORIZATION_TEMPORARILY_UNAVAILABLE",
  "message": "Unable to verify access permissions right now. Please try again.",
  "requestId": "req-7f2"
}
```

Never put tokens, secret rule names, full PIP attributes, other tenants, or unauthorized document states in responses. Clients may display the error and suggest retrying later, never altering policy or hiding the permission check layer.

### Auditing Separates Policy Decisions from Infrastructure Errors

Illustrative operational event:

```json
{
  "eventType": "authorization_evaluation_failed",
  "requestId": "req-7f2",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-42",
  "outcome": "NOT_EXECUTED",
  "reasonCode": "PDP_TIMEOUT",
  "policyDecision": "UNAVAILABLE",
  "durationMs": 350
}
```

`policyDecision: UNAVAILABLE` here is an **application-defined internal code**, not a standard PDP `DENY` decision. Distinguish:

- **Policy denial:** valid deny decision returned.
- **Infrastructure failure:** no trustworthy decision due to timeout.
- **Enforcement result:** whether the operation executed, was blocked, or hit a data conflict.

If audit recording is a mandatory obligation before releasing data, audit write failures themselves must fail closed per contract. Never log full request bodies containing sensitive data just to diagnose timeouts.

## 14. Metrics and Alerts

Useful metrics:

| Metric | Detects |
| --- | --- |
| `pdp_request_duration_seconds` | Latency distribution, P95/P99 spikes |
| `pdp_requests_total{result="timeout"}` | Timeout rate |
| `pdp_requests_total{result="deny"}` | Valid denials; never merge with timeouts |
| `pdp_requests_total{result="invalid"}` | Malformed schemas or misconfiguration |
| `authz_enforcement_total{outcome="blocked_dependency"}` | Requests blocked due to PDP unavailability |
| `pdp_circuit_breaker_state` | Circuit open/closed state |
| `pdp_failover_total` | Count of switches to backup PDP |
| `pdp_cache_decision_total` | Cache hit/miss by group and policy version |

Metric names are **suggestions**, not mandatory standards. Never put `userId`, `resourceId`, tokens, or personal data in high-cardinality labels. Use trace/correlation IDs and access-controlled logs for detailed investigations.

### Operational Signals

- Timeouts rising alongside PIP/database latency → PDP may be waiting on attributes.
- Timeouts spiking after a new policy release → policy evaluation may be expensive or missing an index.
- Retries and connection counts climbing while successful decisions drop → risk of a retry storm.
- `DENY` rate flat while `5xx` errors rise → availability outage, not users suddenly losing permissions.

Alert on error rates, latency, and business impact; avoid "mitigating outages" with a `defaultAllow=true` flag.

## 15. Testing PDP Timeout Handling

Prepare a test environment:

- Lan is `editor` in tenant A, permitted to edit `doc-A-1` in `DRAFT`.
- Minh is `viewer` in tenant A, lacking `document:update`.
- Tenant B has `doc-B-1`; Lan has no tenant B membership.
- A simulated PDP capable of returning `PERMIT`, `DENY`, timeouts, HTTP errors, malformed bodies, or late results.
- A database and audit/test doubles to verify **side effects**.

| Test case | Simulation | Expected result |
| --- | --- | --- |
| Timely `PERMIT` | PDP allows Lan to edit A1 before deadline | PEP proceeds while state/permissions remain valid |
| Timely `DENY` | Minh requests editing A1 | `403`/`404` per policy; no updates |
| Timeout | PDP does not reply within threshold | Fail closed, suitable 5xx error, DB unchanged |
| Late response | PDP returns `PERMIT` after deadline expires | Stale request does not commit and does not re-trigger |
| Network disconnect | DNS/TLS/connection reset | No permission granted; error classified |
| HTTP error | PDP returns `500` or `503` | Not treated as `PERMIT` |
| Malformed body | HTTP `200` but `decision` missing/non-Boolean | Fail closed |
| Boolean false | HTTP `200` with `decision:false` | Valid DENY, not confused with timeout |
| Exhausted deadline | Insufficient request budget before calling PDP | Do not make futile long call, block |
| Bounded retry | Attempt 1 times out, attempt 2 replies in budget | Result used only if within deadline/contract |
| Retry storm | Concurrent requests during PDP outage | Load bounded, permissions stay closed |
| Circuit open | Breaker opens on consecutive timeouts | Does not call primary PDP; blocks or uses trusted backup |
| Backup policy version mismatch | Secondary PDP holds stale policy | Does not grant under out-of-contract stale rules |
| Stale `ALLOW` cache | Lan's role revoked, PDP times out | Does not use out-of-scope stale Permit |
| Cross-tenant cache key bug | Tenant A Permit exists, request for tenant B | Does not reuse A's result |
| State changed mid-wait | A1 moves `DRAFT -> IN_REVIEW` | Does not update against state even if PDP returned Permit |
| Cross-tenant object | Lan requests B's doc, PDP times out | Does not load/return B's data |
| Export job | PDP times out when worker releases file | Does not publish out-of-scope artifact/link |
| Streaming response | PDP times out before first byte | Does not emit sensitive data |
| Mandatory obligation | Mandatory audit/redaction fails | Does not release data against policy |
| Auditing | Timeout and DENY across two requests | Records accurate reason codes; does not collapse infra error into DENY |

### Race Condition Test

1. Lan's request A begins checking permission to edit `doc-A-1`.
2. PDP is delayed; meanwhile request B transitions `state` from `DRAFT` to `IN_REVIEW` or revokes Lan's role.
3. PDP returns `PERMIT` right before or right after the deadline.
4. **Expected:** if after the deadline, A stops without writing; if before the deadline but data/permissions are no longer valid, A still cannot update against policy.

Tests must assert **HTTP response, database, queues, temporary files, signed URLs, and audit**, not merely that an exception was thrown. Run fault injection in a controlled environment with simulated services, without disrupting production PDPs.

### Property / Invariant Testing

A strong invariant:

```text
For any request requiring PDP authorization
that does not receive a valid PERMIT within the deadline:
    protectedSideEffects == 0
    protectedDataReleased == 0
```

Exercise combinations of actor × tenant × resource × action under timeouts, network errors, corrupted payloads, and open circuit breakers to ensure no default-Allow path exists in controllers, workers, or secondary middleware.

## 16. Common Design Mistakes

**1. `catch(() => true)` on PDP failure.** Turns any connection error into access.

**2. Treating timeouts as a normal `DENY` in telemetry.** Hides infrastructure outages and impedes investigation, even though the action still must be blocked.

**3. Checking only HTTP 200.** The PDP can return `200` with `decision:false`; HTTP errors or corrupted bodies never constitute Permit.

**4. Unbounded deadlines.** Requests hang, exhaust resources, and worsen outages.

**5. Infinite retries.** Triggers retry storms, spikes latency, and pushes the PDP into overload.

**6. Open circuit breaker turning into "allow all through."** Disguised fail open.

**7. Reusing expired cached Permits.** Roles, ACLs, tenants, or states have changed while stale permissions linger.

**8. Backup PDP using overly stale policies/attributes.** Network failover succeeds, but decisions violate active policy.

**9. Committing before checking permissions.** PDP times out after sending email, deleting documents, or creating exports; returning an error cannot undo side effects.

**10. Skipping authorization in internal workers.** HTTP requests are protected, yet background jobs still execute when the PDP is unavailable.

**11. Leaking metadata in timeout errors.** Clients receive policy IDs, other tenants/owners, or service tokens.

**12. Confusing authentication with authorization.** A logged-in user is not automatically permitted when the PDP does not answer.

## 17. Implementation Checklist

- Does the PEP **proceed only upon receiving a valid Permit**? Do all timeout/parse/network errors block?
- Are policy `DENY` outcomes separated from timeouts/`Indeterminate` in logs and HTTP responses?
- Is the PDP timeout bounded within the request deadline, with connect/read timeouts and request cancellation?
- Do retries have a max attempt cap, jitter, and stop when budget runs out? Do business writes avoid duplicate-effect retries?
- Do circuit breakers, bulkheads, and backup PDPs preserve fail closed?
- Do decision caches include subject, action, tenant, resource, context, policy version, and revocation policies in their keys?
- Does the PEP guarantee roles, memberships, ACLs, owners, and states come from trusted sources?
- Do database updates constrain tenant, owner/ACL, state, and version to prevent TOCTOU?
- Do exports, streams, background jobs, and signed URLs block data release without trustworthy permission?
- Are mandatory obligations like audit/redaction completed before release?
- Do metrics separate timeouts, network errors, invalid responses, `DENY` decisions, and actual side effects?
- Does the test suite simulate slow PDPs, late responses, open circuits, stale caches, failovers, race conditions, and cross-tenant attempts?

## Summary

**Handling PDP timeouts** is more than setting milliseconds on an HTTP client. It is part of **fail-safe authorization** design: authentication may succeed, yet if the PEP does not receive a **trustworthy, timely, and still-applicable `PERMIT`**, the sensitive operation **must not execute**. Timeouts must be distinguished from `DENY` and managed via deadlines, bounded retries, circuit breakers, controlled backups, safe caching, and operational observability. Combining these mechanisms with **subject – action – resource – context** checks, RBAC/ABAC, tenant isolation, object permissions, anti-TOCTOU transactions, and side-effect fault testing keeps **deny by default** intact while proactively improving availability.
