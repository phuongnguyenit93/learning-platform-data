# Clients Must Not Use Errors to Bypass Controls

APIs return errors when a request cannot be processed, yet how a client reacts to errors can also introduce vulnerabilities. For example, an application receives `403 Forbidden` and automatically calls a less-protected legacy endpoint; encounters a timeout from the authorization service and defaults to allowing the operation; or receives a validation error and resends the payload with the controlled field removed. When a system relies on the client stopping at the right moment, an attacker can modify the client, call the API directly, or simulate an alternate execution flow to bypass controls.

The core principle is that **the server must independently enforce every security control on every request and every side effect**. Clients can display messages, prompt for re-authentication, guide input fixes, or retry safe operations. The client is not a trust boundary deciding whether the caller has permissions. An error, a missing response, or an unresponsive dependency must never become a reason for the server to allow an action by default.

Within `SECURITY_API_SECURITY`, API errors must be designed across endpoints, objects, and business workflows. Authentication, authorization, validation, conflict, quota, and infrastructure errors must be distinguished; simultaneously, every execution path, fallback, retry, and recovery must uphold security invariants.

## 1. Why Can Error Handling Become a Bypass Path?

Errors often occur at boundaries between multiple components: frontends, API gateways, authentication services, authorization services, databases, message brokers, and downstream APIs. If one component interprets an error differently, the system may fall into a weaker processing path.

Typical scenarios:

- The client receives `403` and calls an older or fallback endpoint that does not check the same permission.
- The authorization service times out; the API treats the absence of a response as no denial and allows the request.
- Token introspection fails; the gateway skips the check to preserve availability.
- The validation service is unresponsive; the backend skips validation or falls back to overly permissive defaults.
- The rate limiter fails; the API continues allowing all requests and exhausts resources.
- The API returns `404` for a cross-tenant object; the client uses another search/export endpoint to locate that data.
- The client treats `401` and `403` identically, refreshes tokens automatically, or switches to anonymous mode and continues the operation.
- Response parsing errors cause the client to skip status checks and still display or proceed to the next step.
- Unbounded retries cause requests with side effects to execute multiple times.
- GraphQL returns HTTP `200` with `errors`; the client only checks HTTP status and treats partial data as complete success.

In these cases, the issue is not whether an error was returned. The issue is that an error branch dropped a control that the success branch is required to enforce.

## 2. The Server Is the Authoritative Decision Point

The client cannot be the final enforcement point for authentication, authorization, tenant isolation, or business invariants. Users can modify JavaScript, patch mobile binaries, send requests with curl, invoke APIs from scripts, or bypass the UI entirely.

At a minimum, the server must independently verify:

1. Are credentials valid, from the right issuer/audience, and neither expired nor revoked?
2. Is the authenticated principal permitted to invoke this function/action?
3. Does the object belong to the principal's tenant and data scope?
4. Are the fields being read or updated within granted permissions?
5. Is the input valid and compliant with business rules?
6. Does the current state permit the side effect?
7. Are quotas, concurrency, and resource limits still within bounds?
8. If a dependency serving security decisions fails, is the action safely halted?

Hiding buttons, disabling forms, or showing "Access denied" on the client only improves UX. Endpoints must still verify permissions when requests arrive. Similarly, clients cannot turn an error response into proof that an operation was accepted.

### 2.1. Checking at Every Entry Point

If the same business capability has a REST endpoint, GraphQL resolver, message consumer, admin route, and background job, every entry point must pass through an equivalent policy. Never protect the main endpoint while letting export, batch, legacy, or worker endpoints assume the request was already checked on the client.

For service-to-service calls, caller identity and delegation context must be verified at the receiving service. Do not trust headers like `X-User-Role`, `X-Tenant-Id`, or `X-Authorization-Result` unless created and protected over an established trust channel.

## 3. Fail-Open and Fail-Closed

When a component required for decision-making fails, the system must have an explicit policy. Two common modes are fail-open and fail-closed.

| Handling | Behavior | Risk / appropriate usage |
|---|---|---|
| Fail-open | Allow continuation when dependency fails to respond | Can bypass controls; consider only for non-sensitive functions with clearly bounded fallbacks |
| Fail-closed | Deny or halt when verification is impossible | Protects permissions and data; may reduce availability |
| Safe degraded mode | Allow only a proven-safe subset of actions when dependency fails | Requires careful design and testing; must never become a blanket bypass |

For authorization, token verification, tenant isolation, signature verification, and decisions with sensitive side effects, fail-closed must be the default. If caller authorization cannot be determined, do not execute the action.

Example:

```java
AuthorizationDecision decision;
try {
    decision = authorizationService.check(actor, action, resource);
} catch (AuthorizationServiceUnavailableException ex) {
    throw new ServiceUnavailableException(
        "Authorization decision is temporarily unavailable");
}

if (!decision.isAllowed()) {
    throw new AccessDeniedException("Action is not permitted");
}

performSensitiveOperation();
```

This snippet illustrates the principle: a dependency failing to return a decision does not mean `allowed=true`. Depending on the API contract, dependency failures can be returned as `503 Service Unavailable`, while explicit deny decisions are typically `403` or `404` per object concealment policy.

### 3.1. Safe Degraded Mode Requires Boundaries

Some functions can continue in a limited mode when dependencies are unavailable. For example, public read pages can serve caches explicitly marked public; non-sensitive dashboards can show stale data with a timestamp label. However, never use stale caches to make permission decisions on private data if the cache lacks proper revocation and freshness mechanisms.

A safe degraded mode must explicitly define:

- Which actions continue and which actions are halted.
- Which data is used, maximum staleness, and tenant isolation guarantees.
- Whether side effects are permitted.
- When normal mode resumes.
- Who has authority to enable/disable it and whether all changes are audited.
- Rate/concurrency limits while degraded.

Never use blanket configuration flags like `ignoreAuthorizationErrors=true` or `skipValidationOnFailure=true` just to keep the entire API running.

## 4. Do Not Use Client Fallbacks to Evade 401/403

`401 Unauthorized` and `403 Forbidden` have distinct meanings in HTTP:

- `401` usually indicates missing or rejected valid credentials; the server typically includes an appropriate challenge.
- `403` indicates the server understood the request yet denies the action under current policy.
- `404` is sometimes used instead of `403` to avoid disclosing whether an object exists.

Clients can handle `401` by prompting for login or executing a single designed token refresh flow. When refresh fails, the client must stop and require the user to re-authenticate. Clients must never drop the token and resend the same operation anonymously if that operation requires authentication.

For `403`, refreshing tokens usually does not resolve the issue because the caller is already authenticated yet lacks permission. Clients should show an appropriate message or guidance to request permissions. Do not automatically call legacy endpoints, switch user context, use fallback API keys, or try a broader role.

Safe client logic example:

```javascript
async function updateOrder(orderId, body) {
  const response = await api.patch(`/v2/orders/${orderId}`, body);

  if (response.status === 401) {
    await session.requireReauthentication();
    throw new Error("Authentication required");
  }

  if (response.status === 403 || response.status === 404) {
    throw new Error("You cannot perform this action");
  }

  if (!response.ok) {
    throw new Error("The order could not be updated");
  }

  return response.json();
}
```

This is purely client-side UX handling. The server must still verify tokens, permissions, and object scope. Never place authorization logic on the client and treat code like this as a protection layer.

## 5. Do Not Turn Dependency Errors into Default Permissions

Dependencies that may participate in security decisions include:

- Authorization/policy decision points.
- Token introspection or key/JWKS retrieval.
- Tenant/account status services.
- Fraud/risk engines.
- Consent/approval services.
- Signature/key registries for webhooks.
- Quota/rate-limit services.
- Schema/validation services or external verification services.

For each dependency, define which errors deny, which can be retried, which may use caches, and maximum allowed cache staleness.

| Dependency | When unavailable | Reference safe behavior |
|---|---|---|
| Token verifier/introspection | Cannot verify token | Do not accept unverified tokens; local verification allowed if trust/keys remain valid |
| Authorization service | No permission decision | Deny or return `503`; never allow by default |
| Tenant status/entitlement | Unknown if tenant is locked | Halt sensitive actions; use cache only if freshness policy permits |
| Fraud/risk engine | No risk decision | Apply approved fallback policy; do not auto-skip step-up for high-risk transactions |
| Rate limiter | Cannot check quota | Apply local emergency cap or reject expensive actions; do not open indefinitely |
| Signature key registry | Cannot fetch verification key | Do not process unverified webhooks/messages |
| Audit sink | Cannot write mandatory audit event | For sensitive actions, halt before commit or use a durable local outbox |

Not every dependency requires strict fail-closed behavior. What matters is classifying by impact: if a failure can leak data, grant unauthorized permissions, or cause irreversible side effects, halt or use a proven-safe fallback mechanism.

### 5.1. Caching Authorization Decisions

Caching can reduce latency, yet also allows stale decisions to remain active after permissions are revoked. Define cache keys containing principal, action, resource, tenant, and policy version appropriately; keep TTLs short relative to risk; invalidate when roles/permissions change; and define behavior on cache misses or backend errors.

Do not use a cache key containing only `userId` across all objects. Never let an `ALLOW` decision for resource A be reused for resource B. For sensitive actions, re-verify permissions close to the side effect and handle race conditions when permissions are revoked.

### 5.2. Local Token Verification Is Not a Bypass

If the introspection service is temporarily failing, a resource server can verify JWTs locally when it holds trusted signing keys, validating algorithm, issuer, audience, expiry, and required claims. This is a pre-designed alternate verification mechanism, not skipping authentication. For opaque tokens that cannot be verified locally, never assume a token is valid simply because introspection timed out.

## 6. Validation Errors Do Not Mean Skipping Validation

Clients must not interpret validation errors as cues to drop protective fields or send broader payloads. The server must validate every request independently of the frontend.

Errors prone to creating bypasses:

- Validation fails on a field, so the client strips that field and resends; that field was actually server-managed `tenantId`, `ownerId`, or `role`.
- The backend fails to parse the request and falls back to a less constrained DTO/entity.
- An older version accepts fields prohibited in the newer version.
- Object reference check errors cause code to skip object authorization and proceed with updates.
- Validation service fails, so the API accepts raw data.

The server should use DTO allowlists, reject unknown/sensitive fields per contract, and verify business rules prior to side effects. If a field is invalid, return a stable public error code; do not silently strip the field and proceed with sensitive operations.

Unsafe example:

```java
try {
    validator.validate(request);
} catch (ValidationException ex) {
    // Unsafe: keep processing with unvalidated input.
}
service.update(request);
```

Safer example:

```java
Set<ConstraintViolation<UpdateRequest>> violations =
    validator.validate(request);

if (!violations.isEmpty()) {
    throw new RequestValidationException("VALIDATION_FAILED");
}

authorization.requireCanUpdate(actor, resource);
service.update(request);
```

The specific order between validation and authorization can be adjusted to avoid exposing out-of-scope objects, yet both must complete prior to side effects. Never catch an exception and continue processing unvalidated input.

## 7. Error Responses Must Not Become Oracles

Discrepancies in errors can expose accounts, objects, tenants, permissions, or internal states. Attackers can use error endpoints to probe data and pick suitable bypass paths.

Examples:

- `404 Order not found` for non-existent IDs, but `403 Order belongs to another tenant` for real IDs.
- `EMAIL_NOT_REGISTERED` for unregistered emails and `INVALID_PASSWORD` for existing emails.
- `API_KEY_REVOKED` distinct from `API_KEY_UNKNOWN`, aiding key prefix probing.
- `Validation failed: internal field isAdmin is supported` exposes the model and permission fields.
- Error responses returning policy rule names or role names allowing attackers to tune requests.

Based on the threat model, response masking can return the same status/code/message for cases that should not be distinguishable. For example, cross-tenant objects can return `404` identically to non-existent objects. Nonetheless, record detailed reasons in controlled internal audits/logs.

Do not compare bodies alone. Differing timing, response sizes, headers, retry behaviors, and side effects can also create oracles. Execution times do not need to be strictly identical across all branches, yet avoid large unnecessary discrepancies that expose state.

### 7.1. Do Not Return Implementation Details

Do not include stack traces, SQL, table/column names, filesystem paths, framework exceptions, rejected values, tokens, or raw upstream bodies in responses. Clients need a stable `code` and actionable information; operations needs a correlation ID to look up redacted internal logs.

Example:

```json
{
  "type": "https://api.example.com/problems/access-denied",
  "title": "Request cannot be completed",
  "status": 404,
  "code": "RESOURCE_NOT_AVAILABLE",
  "traceId": "01J..."
}
```

Public messages can be more generic than internal reasons. Never use the trace ID as a token to access logs or resources.

## 8. Retries Must Not Duplicate Side Effects or Exceed Quotas

Clients and services commonly retry on timeouts, `429`, `502`, `503`, or `504`. Improper retries can turn a transient failure into multiple side effects or overload dependencies.

### 8.1. Retry Only Appropriate Errors

- Validation errors `400/422`: fix the request before resending; do not retry the same payload repeatedly.
- `401`: execute the designed refresh/re-authentication flow with bounded attempts; never fall back to anonymous mode.
- `403`: do not retry with broader credentials/endpoints; proper permissions are needed.
- `404`: do not assume the object can be accessed via another endpoint.
- `409`: read the latest state or resolve the conflict per contract; do not blindly repeat the operation.
- `429`: respect `Retry-After`, backoff, and quotas; do not rotate IPs/keys to evade limits.
- `5xx`/timeout: retry only operations with safe semantics or an idempotency key.

### 8.2. Idempotency for Operations with Side Effects

For creating payments, refunds, sending notifications, creating export jobs, or mutating state, use a stable idempotency key/operation ID across retries. The server must store the operation result or state so the same key never repeats side effects. Keys must be scoped by principal/tenant and action; reusing the same key with a different payload must be rejected per contract.

A timeout does not prove the operation did not happen. The server may have committed to the database or called the provider before the response was lost. Clients should query operation status or retry with the same idempotency key, never generate a new request with a different key to "try again."

### 8.3. Do Not Retry Using a Weaker Endpoint

Some clients have fallbacks like:

```text
POST /v2/payments/{id}/refund -> 403
POST /v1/payments/{id}/cancel -> 200
```

If v1 does not check equivalent permissions, the fallback becomes a bypass. Providers must enforce policies across all versions; clients must stop when denied rather than probing alternate endpoints.

## 9. Circuit Breakers and Safe Fallbacks

Circuit breakers open when a dependency fails repeatedly. They stop requests from continuing to overload the dependency, yet do not decide that business logic may skip the dependency.

Examples:

- Authorization circuit opens: return `503` or deny sensitive actions.
- Recommendation service circuit opens: can return non-personalized content if it does not affect permissions or private data.
- Fraud engine circuit opens: apply an approved fallback policy, such as requiring step-up verification or holding transactions in pending state; never automatically skip checks for all transactions.
- Audit sink circuit opens: use a bounded durable outbox/local buffer if policy permits; never silently drop mandatory audits.

Fallbacks must be reviewed as separate security branches. Verify that fallbacks do not alter tenant, actor, permissions, returned data, or side effects. Emit metrics every time a fallback activates and alert when thresholds are exceeded.

## 10. Inter-Service Errors and Security Context Propagation

In multi-service systems, service A may call service B to check or execute an action. If B returns an error, A must never assume the request was approved by B.

Principles:

- Propagate signed or verified identity/delegation context over trust channels.
- Each service verifies audience, issuer, expiry, and appropriate scopes.
- Never trust self-asserted role/tenant headers from external callers.
- Propagate correlation IDs for investigation, yet correlation IDs grant no permissions.
- If downstream authorization denies, upstream must not switch to a broader service account to execute on the caller's behalf.
- If downstream times out, do not record the action as succeeded or emit a "completed" event without confirmation.
- For asynchronous operations, message consumers still verify producer, tenant, authorization, and business state.

A broad-privilege service account can break attribution if used instead of the user without delegation. If a service is permitted to act on a user's behalf, explicitly record `actor`, `subject`, `caller`, and delegation proof per the audit model.

## 11. GraphQL, Batch APIs, and Partial Errors

Some protocols do not represent errors like REST. GraphQL can commonly return HTTP `200` alongside an `errors` field, and `data` may be a partial result. Clients checking only `response.ok` and consuming `data` may ignore errors in sensitive resolvers.

The server must enforce authorization at every resolver/field and object, regardless of whether the client reads `errors`. If a field is forbidden, the resolver returns no sensitive data even if the client ignores errors.

For batch APIs:

- Each item must be authorized and validated independently.
- Never let one item's error skip checks for remaining items.
- Responses must distinguish succeeded, denied, and unprocessed items.
- Batch retries require operation/item IDs to avoid repeating side effects for already-succeeded items.
- Never return partial success when the actual transaction state is unknown.

For gRPC, message queues, or other RPCs, status codes differ from HTTP yet the principles hold: `UNAVAILABLE` does not mean authorization is granted; `PERMISSION_DENIED` must not trigger a broader-privilege fallback; retries require idempotency.

## 12. Frontend Error Handling: Right-Sized Responsibility

Clients should handle errors to guide users and maintain a consistent experience:

| Error | Appropriate client behavior | What the client must not do |
|---|---|---|
| `400/422` | Show field errors, prompt to fix input | Strip rejected fields and resend sensitive requests |
| `401` | Refresh token within bounded flow or prompt re-login | Drop credentials and continue auth-required actions |
| `403` | Show insufficient permissions, offer access request path | Probe legacy endpoints or broader roles |
| `404` | Show not found/unavailable per contract | Probe other IDs/tenants to enumerate |
| `409` | Show conflict and reload state if appropriate | Blindly repeat side effects |
| `429` | Backoff and respect `Retry-After` | Rotate IPs, API keys, or accounts to evade quotas |
| `5xx`/timeout | Report transient error, retry safely with limits | Assume failure and create a brand-new operation |

Do not store sensitive error responses in analytics or public client logs. Do not display raw `detail` unless the server contract guarantees safe content; prefer mapping `code` to client-controlled messages.

## 13. Do Not Let Error Paths Bypass Auditing and Data Protection

Rejected requests may also require auditing, especially for sensitive actions or abuse patterns. However, audit logs must be bounded and never record secrets.

Appropriate fields to record:

- Principal/service identity, tenant, and endpoint/action.
- Standardized or pseudonymized object reference when needed.
- Decision: allow, deny, unavailable, validation failure, or fallback.
- Public error code and separate internal reason code.
- Correlation/operation ID and timestamp.
- Dependency/circuit breaker state if relevant.
- Whether side effects occurred and transaction state.

Never log passwords, tokens, API keys, cookies, private keys, full request bodies, or sensitive rejected values. Use structured logging, redaction, explicit access control, and retention. Prevent log injection from error strings or client data.

If mandatory auditing is part of the control, do not drop audits merely because the audit service fails. Use a transactional outbox or bounded durable local queue; if recording cannot be guaranteed, halt high-risk actions per policy.

## 14. Designing a Consistent Error Contract

Error responses should have a stable public code, semantically accurate HTTP status, and a trace ID for support lookup. Example:

```json
{
  "type": "https://api.example.com/problems/authorization-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "The request cannot be completed right now.",
  "code": "AUTHORIZATION_UNAVAILABLE",
  "traceId": "01J..."
}
```

Never return an assumed `ALLOW` or `DENY` when the policy engine has no result. Never use HTTP `200` for a failed operation if the client could mistake it for completed. If the API uses async operations, return `PENDING` only after the operation is durably persisted and has a queryable operation ID.

### 14.1. Distinguishing Public Codes and Internal Reasons

Example:

| Internal reason | Potential public code/status |
|---|---|
| Token expired/invalid | `AUTHENTICATION_REQUIRED` / `401` |
| Permission denied | `ACCESS_DENIED` / `403` |
| Cross-tenant object under concealment policy | `RESOURCE_NOT_AVAILABLE` / `404` |
| Policy service timeout | `AUTHORIZATION_UNAVAILABLE` / `503` |
| Validation rule failed | `VALIDATION_FAILED` / `400` or `422` |
| Invalid state transition | `STATE_CONFLICT` / `409` |
| Quota exceeded | `RATE_LIMITED` / `429` |
| Non-permission dependency error | `UPSTREAM_UNAVAILABLE` / `503` or contract status |

Mappings must be consistent and documented. Do not lump every error into `500`, which makes client handling difficult; likewise do not turn internal errors into `4xx` to avoid server investigation.

## 15. Testing Error Paths as Part of Security Testing

Happy-path testing is insufficient. For every critical control, test what happens when it denies, times out, returns invalid data, or is bypassed on the client.

| Scenario | Expected outcome |
|---|---|
| User lacking permission gets `403` | No side effects; other endpoints enforce the same policy |
| Client bypasses UI and calls API directly | Server still denies per authorization |
| Authorization service times out | Sensitive action fails closed or enters approved safe degraded mode |
| Token introspection fails | Unverified tokens are not accepted |
| Authorization cache stale after revocation | Revoked access takes effect within SLA/policy; no infinite cache |
| Validation service fails | Input is not treated as valid by default |
| Client tries legacy endpoint after `403` | Legacy endpoint also denies under current policy |
| Client swaps tenant/headers after `404` | Cannot read cross-tenant objects |
| Rate limiter unavailable | Emergency cap or reject; quota does not open indefinitely |
| `429` retried | Backoff, respects `Retry-After`, no request storm |
| Timeout after payment commit | Same idempotency key does not capture/refund twice |
| Retry `401` | Bounded refresh flow; no anonymous fallback |
| Retry `403` | Does not switch to broader role/API key |
| GraphQL partial error | Sensitive fields omitted; client handles errors/data per contract |
| Batch contains one forbidden item | Forbidden item has no side effect; other items follow independent policy |
| Audit sink fails | Durable audit fallback engages or sensitive action halts |
| Error body has internal exception | Response leaks no stack traces/SQL/secrets |
| Existing cross-tenant vs. non-existent object | Response masking per policy, no obvious enumeration oracle |
| Fallback/circuit breaker triggers | Does not alter actor, tenant, permissions, or data scope |
| Message consumer hits authorization error | Message quarantined/DLQ per policy; no side effects applied |

### 15.1. Fault Injection

In test environments, deliberately make the authorization service, token introspection, rate limiter, audit sink, and downstream providers time out or return errors. Verify the API never switches to allow-by-default. Also test crash windows before/after transaction commits and client retries.

### 15.2. Testing All Versions and Entry Points

Run negative authorization tests across REST v1/v2, GraphQL, batch, webhooks, message consumers, and admin APIs. Ensure no older version or alternate error path skips newer controls.

### 15.3. Verifying Side Effects

Do not assert status codes alone. Inspect the database, outbox, queues, payment sandbox, email sink, or audit records to verify denied requests did not mutate data. On timeouts, check operation state to know whether it committed.

## 16. Monitoring and Incident Handling

Monitor:

- Rates of `401`, `403`, `404`, `409`, `429`, and `5xx` per endpoint/client/tenant.
- Authorization dependency timeouts, errors, and circuit breaker states.
- Counts of fail-closed, safe degraded, and fallback activations.
- Client retry counts, refresh-token loops, and duplicate requests.
- Idempotency hits/conflicts and prevented duplicate side effects.
- Requests hitting legacy endpoints right after a newer version returns a denial.
- Abnormally sized error responses or repeated internal reasons.
- Audit write failures and outbox backlogs.
- GraphQL partial errors and batch partial successes.

Alert when a security dependency suffers prolonged failures, fallbacks spike, a client repeatedly probes other endpoints after `403`, retry storms appear, or side effects occur after a deny decision. Dashboards should separate public codes from internal reasons for investigation without exposing detailed reasons to callers.

Incident runbook:

1. Identify endpoint, actor, tenant, operation ID, and failing dependency.
2. Check whether the action executed based on transaction/audit state.
3. Keep fail-closed active for sensitive actions; never toggle a blanket bypass to restore availability.
4. If degraded mode is required, explicitly bound actions, tenants, duration, and approvers.
5. Reconcile timed-out requests that may have committed side effects.
6. Recover the dependency, check retry backlogs, and replay safely.
7. Revoke any temporary credentials or configurations used during the incident.
8. Document audit, root cause, and regression tests to prevent recurrence.

## 17. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Client is sole permission check | Direct API calls bypass UI | Server-side authorization on every endpoint |
| Allow on authorization timeout | Dependency outage grants access | Fail-closed or strictly bounded safe degraded mode |
| Fall back to legacy endpoint on `403` | Bypasses newer policy | Apply consistent policies across all versions |
| Drop token and continue on `401` | Anonymous fallback performs auth-required action | Re-authenticate or halt |
| Catch validation exception and proceed | Unchecked input causes side effects | Reject request and stop flow |
| Drop limits when rate limiter fails | Uncontrolled abuse and costs | Emergency cap or reject |
| Retry timeout with new operation ID | Side effect executed multiple times | Stable idempotency key and operation status |
| Treat GraphQL HTTP 200 as full success | Partial errors mask failed fields | Inspect `errors` and authorize in resolvers |
| Drop audits when audit sink fails | Loses trail of sensitive actions | Durable outbox or fail-closed per policy |
| Error body exposes object/permission | Enumeration and policy discovery | Public code masking, internal reasons in logs |
| Fallback uses broad service account | Loses user attribution and privilege escalation | Verified delegation and least privilege |

## 18. Review Checklist: Clients Must Not Use Errors to Bypass Controls

- [ ] Authentication, authorization, and tenant isolation are enforced server-side for every request.
- [ ] UI/client validation is strictly UX assistance, not a security boundary.
- [ ] Dependencies supporting permission/token/signature decisions cannot fail and default to allow.
- [ ] Safe degraded modes have defined action scope, data scope, TTL, owner, auditing, and tests.
- [ ] `401`, `403`, `404`, `409`, `429`, and `5xx` have clear semantics/documentation.
- [ ] Clients do not fall back to weaker endpoints/versions/credentials after security errors.
- [ ] Validation failures are not caught to continue processing unchecked input.
- [ ] Retries have budgets, backoff, `Retry-After`, and idempotency for side effects.
- [ ] Timeouts are treated as uncertain operation state; operation status/reconciliation exists.
- [ ] Authorization caches are keyed by principal/action/resource/tenant with TTL and invalidation.
- [ ] Error responses do not create account/object/permission oracles or leak implementation details.
- [ ] GraphQL, batch, message consumers, webhooks, and admin paths have equivalent controls.
- [ ] Audit failures have durable fallbacks or halt sensitive actions per policy.
- [ ] Tests cover fault injection, direct API calls, legacy fallbacks, cross-tenant, and side-effect state.
- [ ] Monitoring detects fail-open, fallbacks, retry storms, denial bypasses, and audit backlogs.

Clients may use errors to decide what message to display, whether to prompt for re-login, or when to retry a safe operation. Clients must not use errors as grounds to bypass authentication, authorization, validation, quotas, or business invariants. The server must uphold those controls across every endpoint and execution branch—even when dependencies time out, responses are incomplete, clients retry, or the system is in recovery mode. With clear error contracts, bounded fallbacks, and transactionally verified side effects, errors aid recovery without becoming bypass routes around security.
