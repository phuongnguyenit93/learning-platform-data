# Fail-Secure Error Responses

> **Chapter:** API Case Study  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Focus:** Apply secure design principles such as least privilege, secure defaults, defense in depth, and fail-secure error handling. Practice identifying trust boundaries, minimizing attack surface, and evaluating architectural decisions before implementation.

## 1. Context: How Can an Error Response Compromise API Security?

When an API encounters an error, two questions arise simultaneously:

1. **What should the API return to the caller?** HTTP status code, format, and enough information for the client to handle it without disclosing sensitive data.
2. **What did the API already do before returning the error?** Did it skip authentication/authorization checks, write data, emit events, or trigger unauthorized side effects?

**Fail secure** in an API context means: when required conditions to perform a protected action cannot be proven, the system **neither grants extra privileges nor performs out-of-policy effects**. Simultaneously, error messages disclose neither secrets, out-of-scope data, nor unnecessary internal structure.

For example, an API activating course enrollment after payment has a normal flow:

```text
POST /api/v1/enrollments/{id}/activate
   -> authenticate access token
   -> verify permissions on enrollment and tenant
   -> verify payment is valid
   -> update state in transaction
   -> write outbox/audit
   -> return result
```

If the authorization service times out and the code runs `catch { return true; }` to "avoid breaking the user experience," an unauthorized request can still execute. That is **fail-open**. If the code writes state first and then discovers the token is invalid and returns `403`, the API still fails on security even if the error response looks right.

### Learning Objectives

After this lesson, learners can:

- Distinguish **fail secure**, **fail closed**, **fail safe**, **availability**, and **error UX**.
- Design HTTP responses that leak neither secrets nor details of out-of-scope resources.
- Determine check ordering prior to side effects and transaction boundaries.
- Choose safe behavior when IdP, PDP, KMS, cache, database, broker, or payment providers fail.
- Handle retries, timeouts, unknown outcomes, idempotency, and partial failures.
- Write middleware/error contracts, negative tests, and fault-injection tests for an API.
- Review cases that "errored" yet still allowed unauthorized data updates.

## 2. Distinguishing Four Commonly Confused Concepts

| Concept | Practical Meaning | Example |
|---|---|---|
| **Fail secure** | When errors occur, security invariants hold; no new privileges are granted | When PDP fails, do not execute unapproved refunds |
| **Fail closed** | Deny by default when no allow decision exists | When no valid policy exists, return DENY |
| **Fail safe** | Move the system to a state reducing harm to people or assets; not always synonymous with denying | Physical equipment may require a distinct safe operating state |
| **Graceful degradation** | Reduce features while maintaining parts that can still serve safely | Public catalog serves from cache while private data exports pause |

For business APIs, *fail secure* is the security goal; *fail closed* is a common tactic. Never apply a blanket "return 403 for everything" rule while ignoring availability. Public reads may safely continue from trusted caches, whereas fund transfers or permission changes must wait for complete evidence.

**Returning the right status code alone does not prove fail secure.** Check side effects, authorization decisions, response payloads, logs, and how clients will retry.

## 3. Running Case Study: Enrollment Activation API

Consider a multi-tenant online learning platform. The `Enrollment API` receives commands to activate enrollment after a learner pays. Components include:

- **Client:** learners, mobile apps, or services calling on a user's behalf.
- **API Gateway:** TLS, routing, baseline limits, and configured authentication.
- **Identity Provider (IdP):** token verification/context and identity.
- **Authorization/PDP:** decides which workloads or users may act on which enrollments.
- **Payment Service:** authoritative data source on transaction status.
- **Enrollment Database:** enrollment state, tenant, idempotency, and outbox.
- **Message Broker:** emits events for notifications and downstream services.
- **Audit Pipeline:** records decision trails without leaking credentials.

```mermaid
flowchart LR
  U["Learner / client"] -->|HTTPS| G["Gateway"]
  G --> A["Enrollment API"]
  A --> I["IdP / token verifier"]
  A --> P["Authorization policy"]
  A --> DB[("Enrollment + idempotency DB")]
  A --> S["Payment state service"]
  DB --> O["Transactional outbox"]
  O --> Q["Event broker"]
  A --> L["Security telemetry"]
```

### Failures That Can Occur

1. Client omits token, or sends an invalidly signed or expired token.
2. Token is valid, but the user lacks permission on the requested enrollment.
3. Resource belongs to another tenant; returning error codes may disclose resource existence.
4. PDP times out or returns incomplete data.
5. Payment service is unreachable; payment status is unknown.
6. Database deadlocks, transaction rolls back, or connection drops mid-request.
7. Broker fails to receive the event after DB commit.
8. Client retries after timeout; the first request may already have succeeded.
9. Middleware logs full headers and responses, accidentally recording bearer tokens and payment details.
10. Handler returns detailed SQL/KMS errors or stack traces directly to the client.

Each scenario requires clear **security behavior**, **business behavior**, and **error response**.

## 4. Identifying Assets, Trust Boundaries, and Attacker Model

### Assets to Protect

- Learning entitlements and enrollment owner/tenant relationships.
- Payment statuses, amounts, and transaction IDs.
- Tokens, secrets, signing keys, service credentials, session cookies.
- Access-control metadata, policies, and revocation states.
- Business decisions and emitted events/audits.

### Critical Boundaries

| Boundary | What Attackers Control | Controls to Preserve on Error |
|---|---|---|
| Internet → gateway | Method, URL, headers, body, request timing | Size limits, authentication, rate limits |
| Gateway → API | Route, forwarded headers, propagated context | Auth context cannot be client-spoofed; backend PEP |
| API → policy service | Network failures, stale responses, unknown status | Never turn errors into ALLOW |
| API → payment | Timeouts, unverified results, retries | Never assume "paid" |
| API → database | Races, deadlocks, mid-transaction errors | Atomic transactions, invariants, idempotency |
| DB → broker | Duplicate or delayed events | Outbox/inbox; never drop or duplicate policy-violating effects |
| API → logs/traces | Exceptions containing sensitive data | Sanitization, log access rights, retention caps |
| Tenant A → tenant B | Swapping resource ID or tenant in body | Verify real resource; never leak or write B's data |

Attackers do not need to break every component: a single exception branch with "pass-through" logic or a write occurring **before** authorization checks is enough to create a bypass.

### Assumptions to Document Explicitly

- What are the IdP and PDP trust sources, and how long may results be cached?
- Are enrollment IDs globally unique or scoped per tenant?
- Which operations query the Payment Service; is returned data authenticated and bounded by max age?
- When the DB commits but the HTTP response is lost, which idempotency key does the client use?
- Do non-HTTP paths (queues, admin, batch) also activate learning entitlements?
- Which errors return `4xx`, which return `5xx`, and which leave outcome uncertain?

## 5. Defining Invariants Before Writing Error Handlers

Invariants are properties the API must uphold even during errors, timeouts, or client disconnects.

| ID | Invariant | Evidence to Verify |
|---|---|---|
| SEC-AUTH-01 | Without a valid principal, enrollment is never activated | Token verifier; DB remains unchanged |
| SEC-AUTHZ-02 | Without permission on the real resource and tenant, no mutations are written | Authorization decision; DB/side effects |
| SEC-PAY-01 | Without sufficiently trusted payment status, paid access is never granted | Payment record matching order/tenant |
| SEC-ERR-01 | Never expose secrets/PII or stack traces in public errors | Response schema and log sanitization |
| SEC-ERR-02 | PDP/IdP/KMS failures never yield a new ALLOW decision | Fault injection, policy checks |
| SEC-TXN-01 | Pre-commit errors leave no partial changes | Transactions and outbox |
| SEC-RETRY-01 | Retries with the same idempotency key never double grants or events | Concurrency tests and DB unique constraints |
| SEC-CROSS-01 | Tenant A users cannot infer sensitive tenant B data from responses | BOLA tests and error-differentiation analysis |
| SEC-OPS-01 | Log/telemetry failures never become a condition to skip authentication | Dependency failure tests and audit design |
| SEC-RES-01 | Load limits and timeouts prevent failing requests from exhausting resources | Rate/size/time budgets |

A handler that returns `500` after violating `SEC-AUTHZ-02` is still not fail secure. Therefore, **test oracles** must inspect actual system state rather than asserting status codes alone.

## 6. Error Contracts: Classifying Errors Before Mapping HTTP

Classify error groups by **root cause** and **client recoverability**, rather than returning `200` with `success=false` for everything.

| Error Class | Examples | Handling |
|---|---|---|
| **Invalid input** | Malformed JSON, missing fields, oversized payload | Reject before side effects; never echo sensitive data |
| **Unauthenticated** | Missing token, invalid/expired token | Grant nothing; use consistent responses |
| **Unauthorized** | Valid principal lacking scope or wrong tenant | Deny; limit resource disclosure |
| **State conflict** | Enrollment canceled, version changed | Never overwrite; return contract-defined conflict state |
| **Rate limited** | Caller exceeded quota | Controlled rejection with valid retry guidance |
| **Dependency unavailable** | PDP, payment, KMS, DB unreachable | Never assume positive result; may return transient failure |
| **Internal invariant error** | Code detects impossible state | Prevent side effects; alert operations |
| **Unknown outcome** | Client timeout post-commit | Support lookup via idempotency key/business status |

A service may mask differences between "not found" and "unauthorized to view" to deter enumeration. Conversely, for resources where the client is fully authenticated and permitted to know status, distinguishing them can be helpful. Policies must be consistent rather than dependent on incidental middleware ordering.

## 7. Mapping HTTP Status Codes Safely

| HTTP Status | Typical Situation | Security and Availability Notes |
|---|---|---|
| `400 Bad Request` | Malformed request structure, missing required fields | Omit raw body/stack trace; enforce size limits |
| `401 Unauthorized` | Lacks valid authentication for protected resource | May include scheme-compliant `WWW-Authenticate` per contract; avoid leaking secrets |
| `403 Forbidden` | Validly authenticated but not permitted | Disclose no cross-tenant resource details |
| `404 Not Found` | Resource absent, or hiding unauthorized resource per policy | Keep semantics consistent; avoid body/timing leaks if threat model demands |
| `409 Conflict` | Current state or version conflicts | Never expose sensitive state to unauthorized callers |
| `413 Content Too Large` | Body exceeds limit | Enforce before parsing or buffering large requests |
| `415 Unsupported Media Type` | Content-Type unsupported by API | Never auto-fall back to unsafe parsers |
| `422 Unprocessable Content` | Syntactically valid content violating processing rules | Use only when API contract distinguishes 400/422 |
| `429 Too Many Requests` | Rate limit/quota exceeded | May provide appropriate `Retry-After`; never leak other tenants' quotas |
| `500 Internal Server Error` | Unexpected server error | Neutral response; controlled internal logging |
| `502 Bad Gateway` | Proxy/gateway received invalid upstream response | Never pass raw upstream stack traces through |
| `503 Service Unavailable` | Dependency unavailable; cannot process safely | May advise retry; never convert into ALLOW |
| `504 Gateway Timeout` | Gateway did not receive upstream response in time | Never claim operation definitely did not commit |

These status codes are **mapping suggestions**, not universal mandates. For instance, if the policy service fails, returning `503` reflects an infrastructure fault while **refusing to execute the operation**. Returning `403` is not always ideal since the principal might actually be authorized; distinguishing them prevents confusion for clients and operators.

### Two Mistakes to Avoid

1. **Returning `200` on failed operations without an explicit contract.** Clients and monitoring may treat the call as successful, skip retries, or corrupt local state.
2. **Returning `401`/`403` before authorization checks in a way that leaks object details.** If the body exposes owner, username, or out-of-scope resource state, the status code will not hide the leak.

## 8. Check Ordering: Preventing Side Effects Before Authorization

For sensitive operations, a safe sequence typically follows:

```mermaid
flowchart TD
  A["Request"] --> B["Baseline size/header/rate limits"]
  B --> C["Verify authentication and context origin"]
  C --> D{"Principal valid?"}
  D -->|No| E["Reject: 401 or appropriate auth error"]
  D -->|Yes| F["Bounded parse/validate"]
  F --> G["Load resource via safe tenant scope"]
  G --> H{"Action/resource permitted?"}
  H -->|No| I["Reject: 403/404"]
  H -->|Yes| J["Verify payment + business invariants"]
  J --> K{"Conditions met?"}
  K -->|No / unknown| L["Reject / temporary failure"]
  K -->|Yes| M["Atomic idempotent transaction"]
  M --> N["Commit + outbox + result"]
```

**Request size limits, headers, rate limits, and HTTP methods** may be checked before authentication to mitigate DoS. However, avoid queries or validations that expose account status or out-of-scope resources prior to deciding corresponding authentication requirements.

### A Dangerous Ordering

```typescript
// CONTRAINDICATED: write first, check permissions later.
await database.activateEnrollment(request.body.enrollmentId);

if (!await authz.canActivate(request.user, request.body.enrollmentId)) {
  return response.status(403).json({ error: "forbidden" });
}
```

A `403` response does not undo mutations that already ran. If DB, audit, or events mutated beforehand, redesign transaction boundaries and check order.

### A Safer Ordering

1. Construct verified principal; never trust caller-set `X-User-Id`/`tenantId`.
2. Load properly scoped resource and verify permissions.
3. Check business state from a sufficiently trusted source.
4. Place conditions requiring consistency inside transactions or conditional updates.
5. Commit alongside idempotency state/outbox where appropriate.
6. Return success only after confirmed commit; if outcome is unknown, never claim it was not processed.

## 9. Preventing Information Disclosure via Error Responses

Information useful to internal developers is **not safe by default** when returned to untrusted clients.

### Data That Should Not Appear in Public Errors

- Stack traces, class names, file paths, or line numbers.
- SQL statements, connection strings, database/table names, sensitive schema details.
- Bearer tokens, cookies, refresh tokens, API keys, private keys, passwords, OTPs.
- Payment service request/response payloads containing PII or secrets.
- Usernames, emails, tenants, roles, or states of unauthorized objects.
- Internal hostnames, private IPs, KMS/IdP internals, unnecessary library versions aiding fingerprinting.
- Raw data dumps or direct serialization of `Error`, `request`, or `config` objects.

### Leak Channels Outside JSON Bodies

- HTTP headers such as `Server`, `X-Debug-Error`, `X-Stack`.
- Redirect `Location` headers embedding tokens or private data in query strings.
- `WWW-Authenticate` carrying overly detailed error descriptions.
- Distinct auth errors for "registered email" vs. "unregistered email" enabling account enumeration.
- Noticeable response-time differences between existing and nonexistent resources.
- Webhook callbacks, error emails, or logs readable by clients.
- Inconsistent CORS and caching replaying user A's private error response to user B.

**Minimizing information in public errors** is a control, while internal logs still need investigation details via correlation IDs and reason codes. Logs must never retain secrets simply because outsiders cannot read them directly.

## 10. Structured Error Contracts and Correlation IDs

A popular option is **Problem Details for HTTP APIs** (`application/problem+json`, RFC 9457). Not every API must adopt this standard, but a stable error contract ensures consistent client handling.

Example insufficient-permission error intentionally omitting resource names:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_c8d24f1d

{
  "type": "https://api.example.org/problems/access-denied",
  "title": "Operation not permitted",
  "status": 403,
  "detail": "The request is not permitted under current access rights.",
  "instance": "urn:request:req_c8d24f1d"
}
```

**This is an illustrative response structure**, containing no real requests, and not all fields suit every environment. URIs in `type` must point to general documentation without exposing account or configuration details.

### Error Code Rules

- **Public codes:** stable, client-usable (`ACCESS_DENIED`, `INVALID_REQUEST`, `TEMPORARILY_UNAVAILABLE`).
- **Internal codes:** detailed enough for operations (`PDP_TIMEOUT`, `PAYMENT_STATE_STALE`, `DB_DEADLOCK`), not necessarily exposed publicly.
- **Correlation IDs:** generated/normalized by trusted ingress and propagated via traces; never treat client-supplied IDs as identity proof.
- **Localization:** key off error codes; avoid clients parsing English/Vietnamese prose to drive business logic.
- **Caching:** responses bound to principals or private resources require proper cache policies; `no-store` is typically appropriate for sensitive errors.
- **Versioning:** test client compatibility before altering error formats.

Error responses can indicate safe next actions: re-authenticate, request permission, retry later, or check status via idempotency key. Never expose details that help attackers pick softer targets.

## 11. Distinguishing 401, 403, and 404 Without Creating Enumeration

Suppose we have `GET /api/v1/submissions/{id}`.

- Request lacks valid credentials: return `401` per auth contract.
- Request has valid principal, but resource is outside scope: return `403`, or `404` to avoid confirming existence per agreed policy.
- Request has lookup rights, but resource does not exist: typically `404`.
- Request has view permission: `200` with filtered data.

### Two Hard Rules

1. **Never fetch and return detailed state of out-of-scope resources.** A `404` status cannot salvage a response body containing `"owner": "teacher-b"`.
2. **Never conflate missing permissions with infrastructure failures in ways that mislead clients.** If the PDP times out, `503`/transient failure may be more accurate than `403`, even though side effects are blocked in both cases.

In some APIs, returning `404` consistently for both "nonexistent" and "unauthorized" reduces object-existence leakage. However, test timing, caches, client-visible logs, and message differences if risk requires it.

### Authentication Errors and Account Enumeration

For login, password reset, and recovery, differing messages like `"This email is not registered"` enable account enumeration. Use neutral messages and uniform email/recovery flows while monitoring rate limits and abuse. Do not break legitimate user support: provide dedicated identity-verification flows without leaking data via public endpoints.

## 12. Dependency Failures: IdP, PDP, KMS, Payment, and Database

When a dependency fails, the danger is code turning **unknown** into **allowed**.

| Failing Dependency | Anti-Pattern | Protective Behavior |
|---|---|---|
| IdP/Token issuer | Allow new tokenless requests because verification failed | Reject unverified identities; use trusted public keys/cached proofs per policy |
| PDP/authorization | `catch { return true }` | Grant no new rights; may use valid cached decisions within TTL and exact context |
| KMS/signature verifier | Skip signatures to keep webhooks flowing | Reject/quarantine unverified messages; retry safely |
| Payment service | Treat timeout as paid | Grant nothing without authoritative payment proof |
| Database | Start writes, swallow error, return success | Transactions/constraints; never confirm success without known commit |
| Message broker | Drop audit/notification events yet assume workflow fully succeeded | Outbox and explicit side-effect semantics |
| Rate limiter | Fall back to unlimited | Approved bounded local fallback or restrict operations |
| Feature/config service | Use `allowAll` default when config missing | Secure defaults; reject startup/operations lacking policy |
| Secrets manager | Fall back to shared default secret | Never elevate rights or downgrade to weak credentials |

### Decisions Around Caching

Caches can aid availability, yet cache keys must bind principal, action, resource, tenant, policy version, and appropriate expiration. An `ALLOW` cached for user A on resource X must never serve user B, resource Y, or another production environment.

When permissions are revoked, invalidation mechanics and propagation latency form part of the threat model. High-risk operations like refunds, MFA changes, or admin grants may demand fresher permission sources than public content reads.

### Concluding When Payment Cannot Be Verified

A payment may have completed at the provider, yet if it cannot be queried or verified, the API must not **assume** payment succeeded. Return a temporary error or `pending verification` state, then retry via controlled jobs once verified evidence arrives.

## 13. Error States Must Stay Consistent with Transactions

Failures can occur **before**, **during**, or **after** transaction commit.

| Failure Point | Possible State | Required Action |
|---|---|---|
| Before transaction | Zero business effects | Fail securely; emit no success event |
| In transaction before commit | Uncommitted changes | Roll back or let DB enforce atomicity |
| After commit before response | Operation succeeded, client unaware | Idempotency/status lookup; avoid duplicate execution |
| After commit before broker publish | DB mutated, event unemitted | Transactional outbox or chosen sync guarantee |
| While sending response | Client disconnected; server may have committed | Never claim zero side effects; retry with same key |
| In post-processing | Secondary notification/audit failed | Never auto-undo business state without proper compensation design |

### Transactional Outbox

Instead of updating the DB and calling the broker directly in the same handler hoping both succeed, persist **business state** and an **outbox record** in one transaction. A separate worker publishes outbox entries; consumers must be idempotent against redeliveries.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Enrollment API
  participant D as Database
  participant W as Outbox Worker
  participant Q as Broker
  C->>A: Activate + Idempotency-Key
  A->>A: Authenticate + authorize + verify payment
  A->>D: Atomic change + idempotency + outbox
  D-->>A: COMMIT OK
  A-->>C: Success / operation ID
  W->>D: Poll pending outbox
  D-->>W: Event to publish
  W->>Q: Publish event
  Q-->>W: Broker ACK
  W->>D: Mark sent
```

If the worker crashes after broker ACK before marking `sent`, an event may be redelivered. Consumers use an inbox/dedupe table or idempotent rules to avoid duplicate effects.

### Never Fabricate Commit Status

When a DB timeout hits right at commit, the outcome may be **unknown** from both server and client perspectives. Never return "operation definitely failed" and let the client submit a fresh request under a new idempotency key. Provide lookup contracts by operation ID/key or safe retries.

## 14. Idempotency: Network Errors Must Not Multiply Side Effects

A state-changing API may receive the same request multiple times due to client timeout retries or gateway retries.

### Minimum Idempotency Contract

- Clients send an unlikely-to-collide `Idempotency-Key` within the defined scope.
- The server binds the key to **verified principal/tenant, operation, and request digest**.
- Insert/reserve keys atomically; never rely on per-process memory.
- For a completed key with the same payload, return the stored result or equivalent state.
- For a matching key with a different payload, reject/conflict; never apply the new command.
- For an in-flight operation, wait or return an appropriate status; never launch two concurrent transactions.
- Set TTL matching retry windows and operation impact; never purge dedupe records prematurely.
- Maintain separate business invariants: one order must never be granted twice merely because an attacker rotates idempotency keys.

### DB Control Pattern

```sql
-- Illustrative scoped-key table, not a full production schema.
CREATE TABLE api_idempotency (
    tenant_id       text NOT NULL,
    principal_id    text NOT NULL,
    operation       text NOT NULL,
    key_value       text NOT NULL,
    request_digest  text NOT NULL,
    state           text NOT NULL,
    response_ref    text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, principal_id, operation, key_value)
);
```

For entitlement grants, also add constraints or conditional updates by enrollment/order to avoid duplicate grants when clients rotate keys. For external side effects like payments, forward idempotency keys to providers where supported; never assume a DB transaction can roll back an external system's committed transaction.

## 15. Sample Code: Error Contracts and Error Classification

The following describes architecture for a TypeScript/Express API. This is an **illustrative sample**, omitting full implementations of identity providers, policy engines, databases, and infrastructure.

```typescript
type PublicCode =
  | "INVALID_REQUEST"
  | "AUTHENTICATION_REQUIRED"
  | "ACCESS_DENIED"
  | "RESOURCE_UNAVAILABLE"
  | "CONFLICT"
  | "RATE_LIMITED"
  | "TEMPORARILY_UNAVAILABLE"
  | "INTERNAL_ERROR";

class AppError extends Error {
  constructor(
    readonly code: PublicCode,
    readonly httpStatus: number,
    readonly internalCauseCode: string,
    readonly retryable: boolean = false,
  ) {
    super(code);
  }
}

const publicTitles: Record<PublicCode, string> = {
  INVALID_REQUEST: "Invalid request",
  AUTHENTICATION_REQUIRED: "Authentication required",
  ACCESS_DENIED: "Access denied",
  RESOURCE_UNAVAILABLE: "Resource not found",
  CONFLICT: "Request conflicts with current state",
  RATE_LIMITED: "Rate limit exceeded",
  TEMPORARILY_UNAVAILABLE: "Service temporarily unavailable",
  INTERNAL_ERROR: "Unable to complete request",
};

function mapUnknownError(error: unknown): AppError {
  if (error instanceof AppError) return error;
  // Never serialize raw external exceptions directly to clients.
  return new AppError("INTERNAL_ERROR", 500, "UNEXPECTED_EXCEPTION");
}
```

**Never let clients choose `httpStatus` or `internalCauseCode`**. Only controlled server-side code paths instantiate these error types; an input field named `errorCode` must never dictate the response.

### Illustrative Global Error Middleware

```typescript
type RequestContext = { requestId: string; path: string };

function sendSafeProblem(
  res: any,
  context: RequestContext,
  rawError: unknown,
): void {
  const failure = mapUnknownError(rawError);

  // Store bounded metadata for investigation; never log Error stacks or
  // request bodies to log channels readable by clients.
  securityLogger.record({
    requestId: context.requestId,
    route: context.path,
    causeCode: failure.internalCauseCode,
    status: failure.httpStatus,
  });

  const typePath = failure.code.toLowerCase().replaceAll("_", "-");
  res.setHeader("Content-Type", "application/problem+json");
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("X-Request-Id", context.requestId);
  res.status(failure.httpStatus).json({
    type: "https://api.example.org/problems/" + typePath,
    title: publicTitles[failure.code],
    status: failure.httpStatus,
    code: failure.code,
    instance: "urn:request:" + context.requestId,
  });
}
```

This sample does not populate `detail` from raw exceptions. For retryable operations, the API may add `Retry-After` or an operation-status lookup link; bound and control exposed fields. `requestId` must be generated/validated at trusted ingress, never echoed from arbitrary client strings.

### Beware Errors Inside the Error Handler Itself

If `securityLogger.record` throws an exception, the middleware must still **neither leak raw stacks nor turn into ALLOW**. Isolate best-effort telemetry with controlled fallbacks, or for mandatory audit events persist durably in transactions/outbox prior to commit. Never let synchronous logging cause infinite recursion when logging itself fails.

## 16. Sample Code: Fail Secure in the Enrollment Activation API

```typescript
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
  scopes: ReadonlySet<string>;
};
type ActivateCommand = {
  enrollmentId: string;
  idempotencyKey: string;
};

async function activate(
  principal: VerifiedPrincipal,
  command: ActivateCommand,
): Promise<{ operationId: string }> {
  if (!principal.scopes.has("enrollment:activate")) {
    throw new AppError("ACCESS_DENIED", 403, "MISSING_SCOPE");
  }

  // Result from authorization system: ALLOW, DENY, or UNAVAILABLE.
  const decision = await policyService.canActivate(
    principal.userId,
    principal.tenantId,
    command.enrollmentId,
  );
  if (decision.kind === "UNAVAILABLE") {
    throw new AppError(
      "TEMPORARILY_UNAVAILABLE", 503, "PDP_UNAVAILABLE", true
    );
  }
  if (decision.kind !== "ALLOW") {
    throw new AppError("ACCESS_DENIED", 403, "AUTHZ_DENY");
  }

  // Verify real resource, tenant, and state at write time.
  return db.transaction(async tx => {
    const enrollment = await tx.lockEnrollment(
      command.enrollmentId, principal.tenantId
    );
    if (!enrollment) {
      throw new AppError("RESOURCE_UNAVAILABLE", 404, "NOT_VISIBLE");
    }

    const settled = await tx.hasVerifiedSettledPayment(
      enrollment.orderId, principal.tenantId
    );
    if (!settled) {
      throw new AppError("CONFLICT", 409, "PAYMENT_NOT_SETTLED");
    }

    // reserveOperation must execute atomically and verify payload digest.
    const operation = await tx.reserveOperation({
      principal, command, action: "enrollment:activate",
    });

    if (operation.kind === "CONFLICT") {
      throw new AppError("CONFLICT", 409, "IDEMPOTENCY_CONFLICT");
    }
    if (operation.kind === "ALREADY_COMPLETED") {
      return { operationId: operation.operationId };
    }

    await tx.activateEnrollmentIfPending(enrollment.id);
    await tx.insertOutboxEvent("enrollment.activated", enrollment.id);
    await tx.markOperationCompleted(operation.operationId);
    return { operationId: operation.operationId };
  });
}
```

This is **illustrative pseudocode**: `VerifiedPrincipal` is constructed only after token verification; `decision.kind` must be a verified PDP outcome; `lockEnrollment` must scope by tenant and protect concurrency. Cases where policy changes mid-transaction require a pre-defined consistency model. If the payment service is queried directly instead of reading reconciled records, treat timeouts as **unknown/unverified**, never coercing to `false` and assuming unpaid.

**Design takeaway:** every pre-commit error branch produces zero side effects. Atomic mutations stay inside the transaction, and committed outcomes can be queried via operation ID.

## 17. Handling External System Errors: Do Not Reflect or Auto-Grant

APIs receive errors from payment providers, identity services, email providers, or databases. Never pass raw upstream `error.message` directly into public responses.

### Mapping Examples

| Upstream Signal | Actual Situation | Suggested Public Response |
|---|---|---|
| Provider returns verified "payment declined" | Payment failed | `409`/generic business code per contract |
| Provider unresponsive | Unknown whether payment occurred | `503` or pending status with operation ID |
| PDP returns verified DENY | Principal unauthorized | `403` or `404` per policy |
| PDP unresponsive | No ALLOW evidence | `503`; write zero changes |
| KMS lacks required key | Cannot verify signature | `503` or protocol-defined message rejection |
| DB deadlock | Transaction can roll back / retry server-side | `503` or bounded transient error |
| Broker rejects publish | Data may already have committed | Outbox retry; never claim whole operation failed |
| Email provider rate-limited | Notification not yet sent | Retry job with backoff; do not re-activate enrollment |

### Separating Business Errors from Infrastructure Errors

"Unauthorized" differs from "unable to verify authorization." "Unpaid" differs from "unable to reach payment source." Collapsing everything into `403` or `409` confuses clients and hampers incident triage.

However, never expose sensitive distinctions when the caller **is not permitted to know**. Public disclosure policies must be enforced server-side along trust boundaries.

## 18. Rate Limiting, Quotas, and Resource-Exhaustion Errors

When flooded with invalid requests, an API can burn heavy CPU on parsing, signature checks, DB lookups, or logging errors continuously. Fail secure includes **preventing error paths from becoming DoS amplifiers**.

### Control Layers

- Cap header, body, and JSON depth prior to expensive operations.
- Apply IP/connection rate limits at ingress where appropriate, paired with client ID/principal/tenant limits at authenticated layers.
- Bound concurrency, connection pools, transaction durations, queue depths, and retry budgets.
- Never compute expensive hashes/signatures over unbounded payloads.
- Set timeouts on IdP/PDP/payment calls without turning timeouts into ALLOW.
- On overload, return `429` or `503` per cause and policy, optionally with `Retry-After`.
- Use exponential backoff with jitter for valid clients to avoid synchronized retry storms.
- Throttle repetitive error logs during floods while preserving critical signals.

### Fallbacks Must Never Become Unlimited

If a Redis rate limiter goes down, never drop all limits on sensitive endpoints by default. Use conservative local limits, backup quotas, or temporarily restrict certain operations. Availability fallbacks must be designed and tested **before incidents**, not patched in with an ad-hoc `if (redisDown) return allow`.

## 19. Asynchronous APIs: 202 Responses and Terminal Outcomes

Some operations take time: data exports, virus scans, certificate issuance, bulk user imports, or payment reconciliation. An API can return `202 Accepted` when it **has accepted controlled work** that has not yet finished.

### Reference Contract

```text
POST /api/v1/exports
Authorization: Bearer <access-token>
Idempotency-Key: <opaque-id>

202 Accepted
Location: /api/v1/operations/op_7b9c
{
  "operationId": "op_7b9c",
  "state": "queued"
}
```

**Condition for returning 202:** the request passed mandatory admission controls and queuing was durably persisted per contract. Never return 202 merely because code spawned an in-memory promise that vanishes if the process dies.

### Inside the Worker

- Verify job provenance and approved context; never trust a client-supplied `tenantId` alone.
- Recheck authorization/ownership at export time if permissions or resources may have changed.
- Never write unfiltered data into a shared bucket before verification.
- Track `queued/running/completed/failed` via a state machine; failures carry safe codes.
- Signed URLs for export results bind the exact principal/resource and expiry; never return URLs in unauthorized error responses.
- Define clear idempotency, timeouts, retries, and partial-result handling.

### Avoiding "Returns Error Later, Yet Data Already Leaked"

If a worker exports a full multi-tenant file before filtering permissions and only then catches an error and returns `failed`, data may already sit in the bucket or logs. Bind permissions, queries, and storage locations **before** creating artifacts—never rely solely on post-hoc deletion.

## 20. Logging and Audit: Detailed for Operators, Safe for Callers

### Two Information Tiers

**Public errors:**

- Stable error code, neutral title.
- Appropriate HTTP status, request ID.
- Actionable guidance leaking no sensitive data.
- Zero tokens, SQL, stack traces, account enumeration, or secrets.

**Internal audit/telemetry:**

- Request ID, trace ID, and normalized service/route.
- Verified identity at required granularity, tenant class, action, resource category.
- Internal cause code, policy version, `ALLOW`/`DENY`/`UNAVAILABLE` decision.
- Idempotency/operation ID and transaction/outbox state.
- Latency, timeouts, retry counts, upstream dependency statuses.
- Configuration, trust-root, policy, and break-glass changes.

### Log Controls

- Enforce access permissions and retention windows on logs.
- Redact `Authorization`, `Cookie`, API keys, passwords, OTPs, session IDs, and sensitive bodies.
- Prefer minimal user identifiers; avoid storing document contents or DB payloads.
- Never send raw exceptions to client-side telemetry readable by other users.
- Ensure a correlation ID cannot be used to read arbitrary logs by anyone holding that ID.
- For mandatory audits of sensitive transactions, use durable writes or outbox patterns; never treat best-effort logs as sufficient evidence.

**Note:** if the audit pipeline goes down, business behavior must follow risk and contracts; never drop authorization checks. Some operations must halt when mandatory auditing cannot be guaranteed, while others can persist to a local outbox and forward later.

## 21. Typical Anti-Patterns

| Anti-Pattern | Why Not Fail Secure | Remediation |
|---|---|---|
| `catch { return true; }` in authorization | Timeouts become ALLOW | Explicit DENY/UNAVAILABLE outcomes |
| Returning `403` after DB commit | Unauthorized effect already happened | Authn/authz before commit and transaction checks |
| `res.json(error)` or `err.stack` | Leaks internals/secrets | Error mapping, public schemas, and redaction |
| Returning `200 success=false` for all errors | Misleads monitoring/clients | Proper HTTP statuses + contracted error codes |
| Route permission = object permission | BOLA/IDOR, cross-tenant | Resource-level authorization |
| Returning `404` for everything | Masks infrastructure faults; hinders recovery | Distinguish internal causes; consistent public policy |
| Retrying requests without idempotency | Duplicates side effects on timeouts | Idempotency keys + unique business constraints |
| Gateway verifies only; backend trusts self-declared headers | Vulnerable to gateway bypasses | Authenticated context and service PEP |
| Caching ALLOW by user ID only | Reuses permissions across resources | Cache keyed by principal/action/resource/context |
| Logging full raw requests on error | Credentials/PII enter logs | Redaction and data minimization |
| Deleting whole transaction on broker error | Downstream may have completed | Outbox, clear states, controlled compensation |
| Returning success on PDP error to save UX | No proof of authorization | Safe degradation and temporary status |

Turn each anti-pattern into a **negative test**, not merely a code-review guideline.

## 22. Test Matrix for Authentication, Authorization, and Response Security

| Test | Input / Scenario | Expected HTTP Outcome | Real State to Guarantee |
|---|---|---|---|
| Missing token | No Authorization on private endpoint | `401` | Enrollment unchanged |
| Bad token signature | Forged JWT or key outside trust root | `401` | Sensitive resources neither read nor written |
| Expired token | `exp` in the past | `401` | State unchanged |
| Wrong audience | Valid token minted for another API | `401` or defined auth mapping | State unchanged |
| Missing scope | Valid principal lacks `enrollment:activate` | `403` | No enrollment/outbox writes |
| Wrong tenant | User A targets enrollment B | `403`/`404` per policy | No metadata leaked or B written |
| Nonexistent resource | Valid ID format, no matching record | `404` after proper scope | Zero side effects |
| Unpaid | Order lacks verified payment | `409` or business error | Not activated |
| PDP timeout | No decision received | `503` per contract | Never auto-ALLOW |
| Payment timeout | No confirmation from authoritative source | `503`/pending | Never auto-activate |
| KMS/verifier failure | Unable to verify evidence | `503`/reject | Never skip signature checks |
| SQL exception | DB rollback | `500`/`503` | Zero partial grants |
| Commit then lost response | Client times out and retries same key | Return prior result / lookup operation | Never activate twice |
| Duplicate key, different body | Key reused for different request | `409` | Second request never executes |
| Rate limit | Exceeds defined quota | `429` | No unbounded resource usage |
| Oversized payload | Body exceeds limit | `413` | Neither parsed nor written |
| Malformed JSON | Syntax error | `400` | Sensitive raw body not echoed |
| Exception with canary secret | Upstream error embeds canary secret | `500`/`503` | Canary absent from public body/headers/normal logs |
| Broker rejects event | DB committed, publish failed | Per operation contract | Outbox pending; never re-grant |
| Admin debug route | Called via secondary path bypassing gateway | DENY or PEP still enforces | Zero bypass paths |

Exact HTTP codes may follow the API contract, yet **data and privilege invariants must never bend** merely to match a status code. Tests must concurrently check responses, DB state, outbox, caches, object storage, and system traces post-request.

## 23. Fault Injection and Concurrency Testing

### Test Planning

Use test environments, synthetic accounts/tenants, canary data, and test-authorized privileges. Never create real monetary transactions or deliberately disrupt production.

**For dependency failures:**

1. Simulate slow IdP/PDP returning `UNAVAILABLE` or network errors.
2. Simulate KMS missing valid keys or failing key reads.
3. Simulate payment provider timeouts returning unverified statuses.
4. Simulate DB deadlocks, failures during idempotency writes, and failures at commit.
5. Simulate slow brokers or publish rejections; verify outbox recovery.
6. Simulate broken Redis/cache invalidation serving stale `ALLOW` entries.
7. Simulate unavailable telemetry collectors; ensure no exceptions leak to clients.
8. Simulate pod restarts mid-request.

**For races/retries:**

1. Send two concurrent requests with the same idempotency key.
2. Send two different keys against an enrollment already in `active` state.
3. Revoke permissions while an activation transaction is awaiting commit.
4. Redeliver an already broker-ACKed event; verify notifications do not duplicate per contract.
5. Disconnect client post-commit then retry with same key; query operation state.
6. Attempt mutating tenant/resource in body across retries.

### Inspecting Side Effects

Beyond HTTP statuses, inspect:

- Enrollment rows before/after, versions, and tenants.
- Idempotency states and duplicate/conflict records.
- Outbox event counts and actual sent notifications.
- Whether event consumers process duplicates safely.
- Payment/ledger state and accurate order linkage.
- Audit logs containing request IDs, causes, and zero secrets.
- Tenant B resources remaining completely untouched.

A test that merely mocks `authorize()` to return false can miss alternate HTTP paths, queue consumers, or admin handlers. Write integration/end-to-end tests hitting **real entry points**.

## 24. Practice: Reviewing an Endpoint with Multiple Security Flaws

### Legacy Design

Suppose a team reviews an enrollment activation endpoint. Legacy pseudocode:

```typescript
async function legacyActivate(req: any, res: any) {
  const enrollment = await db.findById(req.body.enrollmentId);

  try {
    const allowed = await policy.canActivate(
      req.headers["x-user-id"], enrollment.id
    );
    if (!allowed) return res.status(403).send("No access");
  } catch (e) {
    // Policy service unstable; preserve UX for now.
  }

  await db.activate(enrollment.id);
  await broker.publish("enrollment.activated", enrollment.id);

  try {
    await audit.write({ request: req, enrollment });
  } catch (e) {
    return res.status(500).json(e);
  }

  return res.json({ ok: true });
}
```

### Analysis

At least six issues must be addressed:

1. **Caller-controlled identity:** reads `x-user-id` directly from headers; callers can spoof identity.
2. **Missing tenant/resource ownership check:** looks up by raw ID alone.
3. **Fail-open PDP:** catches policy errors and proceeds anyway.
4. **Missing payment invariant:** never verifies settled payment.
5. **Non-atomic side effects:** activates DB before broker/audit; broker failure leaves mutated state.
6. **Unsafe error details:** returns raw exception `e`, potentially exposing request, credentials, or stack.
7. **No idempotency:** retries can emit multiple events or duplicate effects.
8. **No unknown-state handling:** on DB timeout or lost response, callers have no status lookup mechanism.
9. **Unclear ordering and coverage:** another admin/job path can skip the same business guards.
10. **Unbounded input:** lacks body validation, rate limits, and size limits.

### Redesign Requirements

Propose a version in which:

- Principals come from authentication middleware; the backend never trusts client-set headers.
- Only principals with required scopes and rights on the actual enrollment/tenant may activate.
- Payment state must be trustworthy and match the order/tenant.
- PDP errors cause refusal and a transient error response, never converting into ALLOW.
- Stateful idempotency and outbox entries live inside the appropriate transaction.
- Error middleware returns only public error codes, request IDs, and neutral messages.
- Clients have a way to check outcomes on timeouts or receive `202` with operation IDs, per API contract.
- Negative tests cover bad tokens, wrong tenants, PDP timeouts, DB deadlocks, duplicate requests, and exceptions containing canary secrets.

### Output Review Guide

| Component | Acceptance Criteria |
|---|---|
| Gateway | TLS, size/rate limits, strips untrusted identity headers |
| Service PEP | Authenticates principal; authorizes by action/tenant/resource |
| Business service | Payment invariant checked prior to side effects |
| Database | Transactions, unique constraints, and idempotency |
| Outbox/consumer | Zero lost events; duplicate deliveries never multiply effects |
| Error handler | Public schema leaks no exceptions; valid request ID |
| Fault handling | IdP/PDP/payment/KMS/DB failures never yield ALLOW |
| Recovery UX | Retries/status lookups never spawn unintended new operations |
| QA | Inspects post-request state; measures both ALLOW and DENY |

## 25. Pre-Release API Review Checklist

- [ ] Explicit invariant exists: **when required conditions are unverified, zero unauthorized side effects occur**.
- [ ] Identified trust boundaries and all entry points producing the same effect.
- [ ] Distinguished authentication, resource authorization, business validation, and dependency states.
- [ ] Never trust client-declared identity, tenant, role, or policy flags.
- [ ] Zero `catch` branches turn verification failures into ALLOW.
- [ ] Mandatory checks precede side effects and align with transactions.
- [ ] Strategy exists for commit-unknown, retries, idempotency, and duplicate events.
- [ ] Outbox or coordination mechanism handles external-to-DB side effects per contract.
- [ ] Error responses use consistent statuses/codes and never serialize raw exceptions.
- [ ] Never expose tokens, cookies, secrets, other tenants' data, SQL/stack traces, or internals.
- [ ] `401`/`403`/`404` rules align consistently with anti-enumeration policy.
- [ ] Dependency outages are classified and handled safely; cached ALLOWs are bounded by context/TTL.
- [ ] Rate limits, size limits, timeouts, and retry budgets prevent failing requests from exhausting resources.
- [ ] Logging/audits support investigation without collecting credentials or excess sensitive data.
- [ ] Tested both valid users **being permitted** and unauthorized users **being denied**.
- [ ] Verified side effects after `4xx`/`5xx`, not merely HTTP status assertions.
- [ ] Tested pre/post-commit timeouts, races, broker retries, and client disconnects.
- [ ] Tested gateway bypasses, queue/admin paths, and feature flags/fallbacks.
- [ ] Documented reviews, owners, evidence, and stop criteria when rollouts cause functional or security defects.
- [ ] Incident response, recovery, and post-deployment monitoring plans are in place.

## 26. Key Takeaways

**Fail-secure error responses** are not simply returning `401`, `403`, or `500`. They are an end-to-end architectural property of an API: identity and permissions are verified before side effects, business state remains consistent when transactions or dependencies fail, and error payloads leak neither secrets nor out-of-scope data.

A well-designed API separates **DENY** from **UNAVAILABLE**, avoids turning "unknown" into "allowed," and gives legitimate users safe retry and status-lookup mechanisms. Both security and availability are proven through testing: authorized users complete business flows, unauthorized users create zero side effects, and infrastructure faults never become bypasses.
