# Fail Closed: Handling Errors Without Opening Permissions or Executing Dangerous Actions

> **Chapter:** Error handling  
> **Lesson:** Fail closed  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — examining injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax. Topics connect SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection with parameterization, output encoding, testing, and context-specific defenses.

## Learning Objectives

After this lesson, learners can:

1. Explain **fail closed**, **fail open**, **fail safe**, and **deny by default** in security decisions.
2. Identify the "safe state" when errors occur in validation, authentication, authorization, policy engines, parsers, databases, audit/queues, or downstream services.
3. Distinguish **technical failures** from **valid denial decisions**, and avoid accidentally granting access through `exception`/`catch`/fallback paths.
4. Place security gates **before side effects**, perform transaction rollbacks/cancellations, and control asynchronous tasks.
5. Design a **Permit / Deny / Indeterminate** policy outcome; handle `Indeterminate` by refusing execution at the enforcement point whenever authorization is unproven.
6. Return consistent HTTP errors without leaking stack traces, query text, PII, or internal policy details.
7. Recognize intentional exceptions: static public content, health readiness, emergency operations, circuit breakers, and read-only caches with explicit policies.
8. Write safe examples with Python/FastAPI, Node.js/Express, Java/Spring, Go, and PostgreSQL.
9. Test policy/DB/network unavailability, validation failures, timeouts, races, partial commits, retries, DLQs, and cross-layer mismatches.
10. Evaluate trade-offs between **confidentiality/integrity and availability** without claiming "fail closed" means returning `403` for every outage.

## 1. What Is Fail Closed?

**Fail closed** is a design principle: **when a security component cannot confirm that an operation is permitted, the system does not automatically treat that operation as permitted**.

For example, an application must only return account data after verifying the caller and their permission for that account. If the authorization service times out, the safe behavior for protected data is **not returning the data**, rather than assuming the user is authorized.

```text
Request to read sensitive data
             |
             v
       Authorization?
          /       \
       Permit    Deny / Unknown / Error
         |               |
         v               v
  May proceed under   Do not disclose data;
  conditions          error handled safely
```

**Absence of proof of permission must never become permission.** However, this does not necessarily mean the entire system halts: public content or a read-only state governed by an explicit policy can still be served.

## 2. How Does Fail Closed Differ From Fail Open?

| Criterion | Fail Closed | Fail Open |
|---|---|---|
| When security decision is unavailable | Disallows protected operation | Continues allowing via fallback |
| Confidentiality/integrity protection | Stronger for privileged actions | Risks unintended access |
| Availability impact | May reject valid requests during an outage | May keep service running |
| Appropriate use | Authn/authz, sensitive data, privilege changes, payments, control commands | Truly public/low-risk features, if explicitly approved |
| Operational needs | Observability, error classification, bounded retries, rollback | Proven acceptable risk, auditing, time-bound exceptions |
| Error distinction | Deny vs. indeterminate; do not mask everything as `403` | Never turn arbitrary exceptions into allow |

Unsafe policy example:

```python
try:
    allowed = policy_service.is_allowed(user, action, resource)
except Exception:
    allowed = True  # Unintended fail open.

if allowed:
    perform_sensitive_action()
```

Better: **proceed only when holding a valid, trusted, non-expired permit decision**.

## 3. Fail Safe, Fail Secure, Fail Closed, and Availability

These terms have distinct contexts:

- **Fail closed / fail secure:** prioritize withholding access or halting protected actions when safety conditions cannot be verified.
- **Fail open:** allow flow to proceed despite a control failure; occasionally acceptable for non-sensitive features after threat assessment.
- **Fail safe:** transition the system to the least harmful state; in physical systems, the life-safety state might mean **unlocking emergency exits**, contrary to a mechanical assumption that "everything must lock."
- **Deny by default:** without an explicit grant, no permission exists; a baseline policy even without exceptions.
- **Graceful degradation:** preserve genuinely safe functionality when a dependency fails—for instance, disabling writes while continuing to serve existing public content.

Key point: **"closed" refers to the security state of the action**, not necessarily "closing every socket," "returning the exact same HTTP status," or "crashing the system on error."

## 4. Fail Closed in the Injection Prevention Model

```text
External input
      |
      v
Bounded parsing / decoding
      |
      v
Strict schema and type validation
      |
      v
Authorization and capability checks
      |
      v
Build server-owned query/template/command
      |
      v
Execute with least privilege
      |
      v
Transaction commit / bounded side effects
      |
      v
Context-aware output encoding
```

Every **security-critical gate** must uphold an invariant:

> If that step's mandatory condition cannot be verified, do not proceed to the sink or side effect that depends on it.

Examples:

- Input validation fails → do not use raw JSON as a NoSQL filter.
- Policy engine times out → do not allow querying secret tables by default.
- SQL preparation/parameter binding fails → **never fall back** to string concatenation.
- HTML sanitizer fails → never render raw HTML as a "backup plan".
- Audit sink connection fails on an operation requiring mandatory pre-commit auditing → follow the defined fail-closed policy.
- DNS/IP destination check fails → do not send outbound HTTP requests to unverified URLs.
- Agent tool authorization fails → do not invoke tools with external side effects.

## 5. Security Decisions Are More Than Booleans

A naive security gate uses `true/false`, yet real systems have at least three states:

| State | Meaning | Enforcement Behavior |
|---|---|---|
| **Permit** | Sufficient evidence to allow per policy | Proceed within exact capability/resource |
| **Deny** | Policy determines no permission | Do not execute; typically `403`/`404` |
| **Indeterminate** | Cannot reach a decision due to timeout/error/missing context | Do not execute; typically `503`/5xx service error |

Pitfall to avoid:

```text
PDP returns no response
       |
       v
Application treats null as "not denied"
       |
       v
Action executes
```

**Indeterminate** must never be treated as **Permit**. Yet `Indeterminate` and `Deny` should be separated in telemetry, error metrics, and retry policies. A policy engine outage is not evidence that a user attempted unauthorized access.

## 6. Fail Closed Does Not Mean Returning 403 for Every Error

HTTP responses should reflect the **failure type** and API contract:

| Event | Suggested HTTP | Note |
|---|---|---|
| Invalid JSON syntax | `400 Bad Request` | Do not invoke business sinks |
| Invalid schema/type | `400` or `422` | Depends on API convention |
| Unauthenticated / missing credentials | `401 Unauthorized` | Authentication contract |
| Authenticated but unauthorized | `403 Forbidden` or `404 Not Found` | Reduce resource enumeration where appropriate |
| Resource missing or out of scope | `404` per policy | Do not leak resource existence |
| Request exceeds byte limit | `413 Content Too Large` | Reject before deep parsing |
| Rate limit exceeded | `429 Too Many Requests` | Never bypass enforcement |
| Policy engine unavailable | `503 Service Unavailable` | **Do not execute action**; optional `Retry-After` |
| Internal invariant failure | `500 Internal Server Error` | Do not proceed with untrusted data |
| Downstream timeout | `502`/`503`/`504` per gateway/service role | Never auto-permit action |

A request rejected by authorization is **Deny**; a request where the authorization service failed to respond is **Indeterminate**. Both **withhold execution**, yet clients and operations need them distinguished.

## 7. Threat Model: Common Fail-Open Failure Points

Surfaces where logic flaws frequently occur:

1. `catch` exception and set `isAuthorized = true`.
2. Security library returns `null`/`undefined` while code checks `decision !== false`.
3. Forgetting to invoke the validator before an ORM update.
4. Validator timeout → falling back to raw input.
5. Failing to parse JWT/claims → treating anonymous requests as privileged via a default role.
6. WAF rule/feature flag errors → skipping all validation.
7. DB permission errors → retrying queries under a privileged service account.
8. Query builder lacks filter support → concatenating raw strings.
9. Sanitizer/escaper errors → rendering raw HTML.
10. Queue consumer receives poison message → disabling validation to "clear the backlog".
11. Cached "allow" authorization reused across tenants, resources, policy versions, or past expiry.
12. Background tasks enqueued **before** policy checks finish.
13. GraphQL batch validation fails on one item → entire batch still executes.
14. Agent/tool policy times out → letting the model invoke privileged tools.

## 8. Error Handling Must Have Clear Scope and Ownership

Decision diagram:

```mermaid
flowchart TD
    A[Request reaches security gate] --> B{Input safe to parse?}
    B -- No --> R[Reject: zero side effects]
    B -- Yes --> C{Policy engine returns decision?}
    C -- Permit --> D{Resource and action in scope?}
    C -- Deny --> R
    C -- Error / timeout / Unknown --> S[Do not execute: report dependency outage]
    D -- No --> R
    D -- Yes --> E[Execute with least privilege]
    E --> F{Transaction succeeded?}
    F -- Yes --> G[Commit and return result]
    F -- No --> H[Rollback or verify ambiguous state]
```

**Which gate is responsible for denying?** In a gateway + service architecture:

- The gateway can reject malformed syntax, oversized bodies, and anonymous requests.
- Services must still enforce **domain authorization** against real resources.
- Databases enforce roles/RLS as defense in depth.
- Workers/consumers validate message provenance and task policies; never trust "it already passed the gateway".
- The UI must never serve as the sole enforcement point.

A "fail closed" gateway does not protect a queue consumer receiving messages directly from another source if the worker lacks its own gate.

## 9. Ordering Validation, Authorization, and Side Effects

Minimum invariant:

```text
Before side effect:
  inputParsedAndValidated == true
  principalVerified == true
  capabilityAuthorized == true
  targetResourceResolved == true
  businessPreconditionsSatisfied == true
```

Certain steps can run earlier for efficiency or anti-enumeration (such as authenticating before deep body parsing), yet **never debit funds, send emails, enqueue jobs, or mutate DB state while any mandatory condition remains unverified**.

In particular, never do:

```javascript
// Flaw: enqueue first, authorize second.
const job = await queue.add("export", req.body);
const allowed = await authorize(req.user, "export", req.body);
if (!allowed) throw new Error("Forbidden");
```

Even if the request returns 403, the job may have already executed. **Fail closed must verify side effects**, not just HTTP statuses.

## 10. Authentication Failures: Never Guess Identity

Scenarios:

- Missing, malformed, or invalid-signature token.
- Invalid JWT issuer/audience/expiry.
- JWK key provider timeout.
- Unreachable session store.
- API key lookup failure.
- Identity provider returns 5xx.
- Unverifiable mutual TLS peer certificate.

Rules:

1. Never fall back to a privileged anonymous account.
2. Never take `userId` from request body/headers as identity when token verification fails.
3. Accept tokens/claims only after cryptographic verification and policy checks complete.
4. If the key/identity provider is unavailable, use **only** an approved cache policy with explicit signature trust, TTL, revocation, and key-rotation semantics.
5. If identity cannot be verified per policy, grant no protected access.
6. Distinguish `401` (invalid token) from `503` (authentication backend outage) per API threat model.

## 11. Authorization Failures Are Not Internal Errors

Suppose user A attempts to update an order belonging to user B.

```text
Authenticated A
  -> order B resolved or scoped lookup
  -> policy says Deny
  -> No update
  -> 403/404 per resource policy
```

This is **normal enforcement behavior**, not a service crash.

Avoid:

- Throwing a generic exception and catching it as `200 OK` with `{"updated":false}` when the client genuinely needs to know authorization failed.
- Returning details like "order belongs to B" that leak existence/ownership.
- Performing partial updates before realizing B lacks access.
- Retrying `Deny` like a transient outage.
- Logging full sensitive documents to debug `isAllowed`.

**Fail closed covers both rightful denials and denials due to inability to verify; telemetry and retry semantics differ.**

## 12. Validation Errors: Invalid Data Must Not Be Forwarded

A JSON API may receive:

```json
{
  "filter": {
    "status": "open"
  }
}
```

If `filter` has nested fields outside the DSL, the right behavior is rejecting it or applying a **strictly defined normalization policy**, never passing raw filters as a NoSQL query.

Anti-pattern:

```javascript
let filter = req.body.filter;

try {
  filter = validateFilter(req.body.filter);
} catch (error) {
  // "To avoid disruption", still use raw filter.
}

return collection.find(filter).toArray();
```

Fail-closed design:

```javascript
const filter = validateFilter(req.body.filter); // Throws on invalid.
const query = {
  tenantId: req.authenticatedTenantId,
  status: filter.status
};

return collection.find(query).limit(100).toArray();
```

**Use only validated typed DTOs and server-owned query structures**, never raw objects if validation fails.

## 13. Parser Errors: Never Try Dangerous Parsers as Fallbacks

An app supports JSON for its API, yet on parse failure tries other formats:

```text
JSON parser rejects
    |
    v
Try YAML with arbitrary tags
    |
    v
Try native object deserializer
    |
    v
Unexpected code/object construction
```

This is fail-open-by-fallback across grammar and execution capabilities.

Rules:

- Every endpoint enforces an **explicit content-type/format contract**.
- Invalid JSON is rejected—never passed to `eval`, `pickle`, unsafe YAML, or custom template parsers.
- XML parsers never enable DTDs/external entities just to accept a failing file.
- Parsers/decompressors enforce byte/depth/node limits.
- Error responses never leak internal parser paths or stack traces.
- Unknown content types receive `415 Unsupported Media Type` when appropriate.
- Never silently broaden grammar when backend versions differ from gateways.

## 14. SQL Errors: Never Fall Back to Manual String Concatenation

Anti-pattern to eliminate:

```python
try:
    cursor.execute(
        "SELECT id FROM orders WHERE id = %s",
        (order_id,)
    )
except DatabaseError:
    cursor.execute(
        "SELECT id FROM orders WHERE id = '" + order_id + "'"
    )
```

This destroys the **parameterization boundary** precisely when the driver/query errors.

Instead:

- Identify whether the failure is connection, syntax, type, schema, permission, timeout, or constraint.
- Return no data if the query was not verified valid.
- Never re-run under an admin role.
- Never replace prepared statements with raw SQL.
- Roll back failed transactions.
- Retry **only** classified transient errors when the action is idempotent/transaction-safe.
- Log events by error code/statement ID without logging secrets or raw SQL parameters.
- Preserve least privilege even on recovery paths.

**"Just make it run somehow" never outweighs data/control separation.**

## 15. NoSQL Errors: Never Drop Query Schemas When Drivers Reject

A NoSQL database can reject a query due to invalid data types, selectors, or syntax.

If the application recovers with:

```javascript
// Wrong: query builder threw an error so use raw filter.
return collection.find(req.body.filter).toArray();
```

callers can control query operators outside policy.

Sound design:

1. Parse bodies with byte/depth limits.
2. Validate typed DSLs.
3. Have the server build query operators and field names.
4. Authorize tenant/resource scope.
5. Execute with restricted database privileges.
6. On query errors: return an appropriate error, never fall back to raw input.
7. Protect error/log outputs.
8. If a degraded read-only mode is needed, use only **server-controlled preapproved queries** with explicit resource scoping.

## 16. Template Rendering Errors: Never Emit Raw HTML

An HTML template must display a username. If the safe renderer errors:

```javascript
// Anti-pattern: raw HTML fallback.
try {
  return renderSafePage({ username });
} catch {
  return "<h1>Hello " + username + "</h1>";
}
```

The fallback loses template escaping and opens an XSS path.

Instead:

- Return a code-owned **static generic error page** embedding no raw input.
- Or return a JSON error matching the media contract.
- Never turn text into HTML source because a sanitizer/template engine failed.
- If a rich-HTML sanitizer fails, you may **display it as plain text** via safe DOM/template text escaping if business-acceptable and semantically clear; never render raw HTML.
- CSP/Trusted Types are defense in depth—they do not make raw fallbacks safe.

## 17. Output Encoding Errors and Partially Sent Responses

Output encoding can fail because:

- Objects contain cycles or unsupported types.
- Custom getters/serializers throw exceptions.
- Unicode/transcoding fails.
- Streams break mid-JSON array.
- Template helpers are non-serializable.
- Response buffers/networks fail.

Specifically, once HTTP headers/body **have already been sent**, the handler cannot simply switch status to 500 and send a complete JSON error.

Options:

- For small responses, serialize the response DTO into a bounded buffer **before committing headers**.
- For streaming, define protocol framing, cancellation, and client detection of incomplete transfers.
- Never "append `]}`" to fake valid JSON when a stream fails mid-way.
- Never fall back to raw string serialization or HTML concatenation.
- Server logs record bounded/redacted errors; clients must recognize partial responses.
- Avoid un-rollbackable side effects tied to responses that may fail mid-stream, or use idempotency/status endpoints.

**Fail closed on output means never leaking unencoded or unauthorized data**, not promising every network write can be rolled back.

## 18. Exception Scope: Catch Specific Error Types

An overly broad `catch (Exception)` can swallow programming bugs:

```python
try:
    return process_request()
except Exception:
    return {"ok": True}
```

Beyond being insecure, it blinds observability and returns deceptive responses.

Prefer:

- Catch validation errors to return 4xx.
- Catch authentication/authorization errors via explicit error classes.
- Catch timeouts/dependency unavailability to return 503/5xx.
- Let unexpected errors reach a central handler that logs redacted telemetry and returns 500.
- Avoid catching `BaseException` (Python) or fatal process errors indiscriminately.
- Never catch all errors and continue execution into side effects.
- Allowlist error codes sent to clients; never emit raw exception messages.

**An unexpected runtime error signals unknown system state; Permit cannot be the default.**

## 19. Transaction Boundaries: Roll Back Rather Than Continuing Half-Finished

Money transfer example:

```text
Authorize transfer
    |
    v
BEGIN TRANSACTION
    |
    +--> Verify account ownership & balance
    |
    +--> Debit source
    |
    +--> Credit destination
    |
    +--> Persist transfer record
    |
    v
COMMIT
```

If crediting fails, the entire transaction must **roll back** when atomic DB transactions apply. Never return `success` merely because the debit statement ran.

Yet DB transactions do not cover:

- Already-sent emails.
- Third-party payment API calls.
- Messages enqueued outside the DB transaction.
- Written files.
- Network requests to other services.

For external side effects, design **outboxes, sagas/compensations, idempotency**, and explicit business states up front.

**Fail closed prevents unauthorized actions; atomicity and consistency prevent errors from leaving operations half-done.**

## 20. PostgreSQL: Failed Transactions Must Not Retry With Higher Privileges

A transaction can abort due to constraints, timeouts, permissions, or syntax errors.

Illustrative example:

```sql
BEGIN;

UPDATE app.orders
SET status = 'paid'
WHERE id = $1
  AND tenant_id = $2;

-- On error, must roll back inside transaction:
ROLLBACK;
```

`$1` and `$2` are driver-bound placeholders; never concatenate from requests into SQL text.

The application must:

1. Catch errors per DB driver and transaction boundary.
2. Never commit when business or authorization conditions fail.
3. Never change `tenant_id` to null or drop predicates just to make a query "succeed".
4. Never switch to a superuser DB role.
5. Never re-run using unsafe dynamic SQL.
6. Evict corrupted DB connections from the pool properly.
7. Classify retryable errors and cap retries only when idempotent.

In PostgreSQL, after a statement fails, the transaction stays in an aborted state until properly rolled back or handled via savepoints. **Do not assume catching the exception in application code lets the transaction recover automatically**.

## 21. Errors in Stored Procedures and Triggers

Stored procedures and triggers may use definer rights, dynamic SQL, or multi-table updates.

Fail-closed expectations:

- Procedure exceptions must never be swallowed so callers think operations succeeded.
- If internal permission checks in a procedure fail, it must never run with broader privileges.
- Dynamic SQL construction must not degrade from binding to concatenation.
- Security-definer routines must use safe `search_path`/schema resolution and minimal privileges.
- Trigger failures must follow clear DB semantics and business policies (roll back or reject).
- Out-of-band side effects from extensions/procedures require separate auditing and rollback/compensation.
- DDL/`GRANT`/`REVOKE` require change control and database auditing.

**Using stored procedures does not automatically make all error paths fail closed.** Audit implementations, exception handlers, and privileges.

## 22. Fail-Closed Policy by Action and Resource

A policy engine may evaluate:

```json
{
  "subject": "user-42",
  "action": "orders.read",
  "resource": "order-99",
  "tenant": "tenant-7"
}
```

These fields are an **internal request template**. `subject` and `tenant` must come from authenticated identity, never directly from clients.

Policy decisions must bind to:

- Subject/roles/permissions.
- **Exact action** (e.g., read vs. update/delete).
- Resource ID or collection scope.
- Tenant/organization.
- Policy version.
- Policy-relevant environmental context (time/IP/device risk).
- Decision expiry/cache TTL where applicable.
- Obligations/conditions (e.g., redact fields or require MFA).

**Permit for `orders.read` does not imply Permit for `orders.export_all`**. If a policy engine returns an unscoped boolean, application enforcement must verify scope separately.

## 23. "Default Allow" in ACLs Is Fail Open by Design

A policy structured as:

```text
if explicitDeny:
    reject
else:
    allow
```

is dangerous for sensitive resources when no rule matches, role mapping fails, or a policy bundle loads empty.

Safe design:

```text
if explicitPermit AND constraintsSatisfied:
    allow
else:
    deny or unavailable (no execution)
```

Key reminders:

- `Deny` and `Indeterminate` differ in telemetry, yet neither grants permissions.
- Explicit permits have scopes and expiries.
- Never treat an unloaded policy bundle as an empty rule list that defaults to allow.
- Policy rollouts need tests for missing rules and unknown actions.
- Any "public read" access must be an **explicit permit for public resources**, never a generic fallback.
- Tenant and resource IDs must be resolved/trusted.

## 24. Degradation Plan: What to Refuse and What to Keep Serving?

During an authorization dependency outage, a system might apply:

| Feature | Behavior When Permission Cannot Be Verified | Rationale |
|---|---|---|
| Viewing private data | Do not disclose data | Confidentiality |
| Changing roles/passwords | Do not execute | Integrity |
| Financial transactions | Do not initiate new transactions when security gate unavailable | Protect funds/authority |
| Public static content | May continue serving | Requires no user-specific permit |
| Public cached docs | May serve from trusted cache with proper cache policy | Classified public |
| Authenticated dashboard | May render generic shell without private data | UX without granting access |
| Local-only offline drafts | May save **locally** per policy without server sync | No privileged server side effect |
| Operator break-glass | Only via dedicated approved mechanism with MFA/auditing/time limits | Controlled exception |
| Health endpoint | May report **unready** instead of leaking data | Never turn outage into Permit |

This is a **sample policy** and must align with your threat model. Refusing every operation—even system recovery—can harm availability or physical safety; design dedicated emergency paths instead of flipping on global fail-open.

## 25. Python: Three-State Policy Result Type

A policy API clearer than a boolean:

```python
from dataclasses import dataclass
from enum import Enum

class Decision(Enum):
    PERMIT = "permit"
    DENY = "deny"
    INDETERMINATE = "indeterminate"

@dataclass(frozen=True)
class PolicyResult:
    decision: Decision
    policy_version: str | None = None
    reason_code: str | None = None

def enforce_policy(result: PolicyResult) -> None:
    if result.decision is Decision.PERMIT:
        return

    if result.decision is Decision.DENY:
        raise PermissionError("ACCESS_DENIED")

    # Anything not proving Permit stops.
    raise RuntimeError("POLICY_UNAVAILABLE")
```

In production, policy engines should return decisions with scope and provenance, not just an enum. Still, the example clarifies:

- `Deny` is a policy conclusion.
- `Indeterminate` is an inability to evaluate.
- Never write `if result.decision != DENY: proceed`.
- Unknown/invalid enum values must be rejected by parsers/adapters.
- Distinguish client errors (`403` vs. `503`), yet **neither executes the action**.
- Never let callers construct `PolicyResult(PERMIT)` from raw requests.

## 26. Python: Catch Dependency Errors Without Swallowing Decisions

A policy service wrapper:

```python
import asyncio

async def evaluate_safe(policy_client, subject, action, resource):
    try:
        # Client/SDK handles response validation,
        # timeouts, TLS, and schema.
        result = await asyncio.wait_for(
            policy_client.evaluate(
                subject=subject,
                action=action,
                resource=resource
            ),
            timeout=0.5
        )
    except (asyncio.TimeoutError, ConnectionError):
        return PolicyResult(
            decision=Decision.INDETERMINATE,
            reason_code="POLICY_DEPENDENCY_UNAVAILABLE"
        )

    if not isinstance(result, PolicyResult):
        return PolicyResult(
            decision=Decision.INDETERMINATE,
            reason_code="INVALID_POLICY_RESPONSE"
        )

    return result
```

**Illustrative example:** real SDKs may raise different timeout/network exceptions; adapters must match the library used. Never catch all exceptions and return `Permit`.

Specifically:

- Receiving `{"decision": "permit"}` from an untrusted source is insufficient: verify response schema, identity, and scope.
- `asyncio.wait_for` cancels the coroutine, yet **cannot guarantee stopping independent external work** such as an already-sent HTTP call or running remote tool.
- Policy dependency timeouts do not replace overall request deadlines.
- When returning `INDETERMINATE`, callers must invoke `enforce_policy` before side effects.
- Do not log raw subject/resource data if privacy policies require pseudonymization.

## 27. FastAPI: Using Dependencies to Deny Before the Handler

FastAPI authorization dependency example:

```python
from typing import Annotated
from fastapi import Depends, FastAPI, HTTPException, Path

app = FastAPI()

async def require_order_read(
    order_id: Annotated[str, Path(min_length=1, max_length=64)],
    principal = Depends(current_authenticated_principal),
):
    result = await evaluate_safe(
        policy_client,
        principal.subject_id,
        "orders.read",
        order_id
    )

    if result.decision is Decision.DENY:
        raise HTTPException(
            status_code=403,
            detail={"code": "ACCESS_DENIED"}
        )

    if result.decision is not Decision.PERMIT:
        raise HTTPException(
            status_code=503,
            detail={"code": "POLICY_UNAVAILABLE"}
        )

    return principal

@app.get("/api/orders/{order_id}")
async def get_order(
    order_id: str,
    principal = Depends(require_order_read)
):
    return await load_scoped_order(
        principal=principal,
        order_id=order_id
    )
```

`current_authenticated_principal`, `policy_client`, and `load_scoped_order` are hypothetical application-specific dependencies.

`Path(...)` lets FastAPI extract and bound the route's resource ID before the dependency evaluates permissions. The handler must use **that exact ID** when loading the resource; verify with integration tests that there is no mismatch between the authorized path ID and the used ID.

Additional layers still required:

- Authenticate the principal before policy checks.
- Validate order ID and resource/tenant scope.
- Ensure the Permit applies specifically to `order_id`/action, not a blanket permit.
- Handlers must never query out of scope after the dependency runs.
- Maintain centralized safe exception handlers and timeouts.
- Tests must prove the dependency actually blocks calling `load_scoped_order`.

## 28. FastAPI: Clearer Path Parameter Binding

A transparent binding pattern:

```python
from typing import Annotated
from fastapi import Path, Depends, HTTPException

async def authorize_order_read(
    order_id: Annotated[str, Path(min_length=1, max_length=64)],
    principal = Depends(current_authenticated_principal),
):
    result = await evaluate_safe(
        policy_client,
        principal.subject_id,
        "orders.read",
        order_id
    )

    if result.decision is Decision.DENY:
        raise HTTPException(403, detail={"code": "ACCESS_DENIED"})
    if result.decision is not Decision.PERMIT:
        raise HTTPException(503, detail={"code": "POLICY_UNAVAILABLE"})

    return principal

@app.get("/api/orders/{order_id}/detail")
async def order_detail(
    order_id: str,
    principal = Depends(authorize_order_read),
):
    # Policy must cover exactly this order ID;
    # resource lookup should also enforce tenant scope.
    return await load_scoped_order(principal, order_id)
```

For multi-resource endpoints, route parameter validation and permission scope must stay consistent. Never let a controller pick another `order_id` from query/body after a dependency authorized the path ID.

**Authorization is a predicate over subject + action + resource.** If any element changes after the check, re-evaluate.

## 29. Node.js: Authorization Middleware Never Calls `next` on Failure

An Express pattern:

```javascript
function requirePermission(action) {
  return async function permissionGuard(req, res, next) {
    try {
      const principal = req.authenticatedPrincipal;
      if (!principal) {
        return res.status(401).json({
          error: { code: "AUTH_REQUIRED" }
        });
      }

      const result = await policyClient.evaluate({
        subject: principal.id,
        action,
        resource: req.params.orderId,
        tenant: principal.tenantId
      });

      if (result?.decision === "permit") {
        return next();
      }

      if (result?.decision === "deny") {
        return res.status(403).json({
          error: { code: "ACCESS_DENIED" }
        });
      }

      return res.status(503).json({
        error: { code: "POLICY_UNAVAILABLE" }
      });
    } catch (error) {
      return res.status(503).json({
        error: { code: "POLICY_UNAVAILABLE" }
      });
    }
  };
}
```

`requirePermission` is a **synchronous factory** returning an **asynchronous middleware**. That matters: Express expects a middleware function directly, not a Promise returned by an `async` factory.

```javascript
app.get(
  "/api/orders/:orderId",
  authenticate,
  requirePermission("orders.read"),
  getOrderHandler
);
```

When using factories and middleware in an application, the flow must guarantee:

- `next()` is **called only after Permit**.
- Never call `next()` after sending a response.
- `catch` never calls "`next` hoping the next handler will deny".
- `req.params.orderId` must be a resource ID constrained by schema/routing policy.
- Response bodies contain no raw policy exceptions or stacks.
- Adapters enforce timeouts/cancellation and result binding (request ID/action/resource).
- Test against your application's actual Express version and middleware composition.

## 30. Node.js: Injecting Dependencies Into Middleware Factories

A variation injecting `policyClient` rather than using a global:

```javascript
function orderReadGuard(policyClient) {
  return async (req, res, next) => {
    const principal = req.authenticatedPrincipal;

    if (!principal) {
      return res.status(401).json({
        error: { code: "AUTH_REQUIRED" }
      });
    }

    try {
      const decision = await policyClient.evaluate({
        subject: principal.id,
        action: "orders.read",
        resource: req.params.orderId,
        tenant: principal.tenantId
      });

      if (decision?.decision === "permit") {
        return next();
      }

      const denied = decision?.decision === "deny";
      return res.status(denied ? 403 : 503).json({
        error: {
          code: denied
            ? "ACCESS_DENIED"
            : "POLICY_UNAVAILABLE"
        }
      });
    } catch {
      return res.status(503).json({
        error: { code: "POLICY_UNAVAILABLE" }
      });
    }
  };
}
```

This remains an **application sketch**: `policyClient` requires timeouts, TLS, schema validation, request binding, and a trusted policy source. Receiving `{"decision":"permit"}` from an untrusted network endpoint is insufficient to grant access.

**Verify not only HTTP 403/503** but also that downstream handlers are never invoked on Deny/Indeterminate.

## 31. Java/Spring: Service-Level Authorization Never Defaults to Permit

A service-layer decision guard:

```java
enum Decision {
    PERMIT, DENY, INDETERMINATE
}

record PolicyResult(Decision decision) {}

final class AccessGuard {
    void requirePermit(PolicyResult result) {
        if (result == null ||
            result.decision() == null) {
            throw new PolicyUnavailableException();
        }

        switch (result.decision()) {
            case PERMIT -> { return; }
            case DENY -> throw new AccessDeniedException();
            case INDETERMINATE ->
                throw new PolicyUnavailableException();
        }
    }
}
```

`AccessDeniedException` and `PolicyUnavailableException` are application-defined **custom exceptions**, not standard library classes.

If the policy engine times out, the adapter produces `INDETERMINATE` or throws `PolicyUnavailableException`, never `PERMIT`.

In Spring Security, built-in method-level `@PreAuthorize` and authorization managers exist; configure default-deny/matchers/ordering properly and **test every endpoint**, including newly added unannotated controllers.

## 32. Spring Security: Missing Annotations or Rules Must Not Become Public

A system using method security might have:

```java
@PreAuthorize("hasAuthority('orders:read')")
public OrderDto getOrder(String orderId) {
    // Domain authorization for this order must still run.
}
```

Check:

- Does an **unannotated** controller/route default-deny under the web security filter chain?
- Does the security filter chain match all HTTP methods and paths?
- Are there overly broad `permitAll` wildcards or misordered rules?
- Does HTTP `OPTIONS`/preflight follow policy without opening privileged routes?
- Is method security enabled/proxied properly without bypass via self-invocation or non-managed objects?
- Does role checking via `@PreAuthorize` still pair with **per-object authorization**?
- Do exception handlers avoid mapping `AccessDenied` to Permit/success?
- Are tests run on your real Spring Security version since matchers/defaults evolve across releases?

**A valid annotation on one method does not prove the whole API fails closed when new routes are added.**

## 33. Java/Spring: `@Transactional` and Rollback

A service:

```java
@Service
public class OrderService {
    private final OrderRepo repo;
    private final PolicyClient policy;

    @Transactional
    public void cancelOrder(UserPrincipal user, String id) {
        PolicyDecision decision =
            policy.check(user, "orders.cancel", id);

        if (decision != PolicyDecision.PERMIT) {
            throw new AccessDeniedException();
        }

        Order order = repo.findForTenant(user.tenantId(), id)
            .orElseThrow(ResourceNotFoundException::new);

        if (!order.canCancel()) {
            throw new InvalidStateException();
        }

        order.cancel();
        repo.save(order);
    }
}
```

This is **illustrative**; types/repos/exceptions must be defined and imports configured in your project.

Caveats:

- In Spring, default `@Transactional` rolls back on unchecked exceptions/runtime errors; checked exceptions may require `rollbackFor` or different config.
- Performing network I/O for policy checks inside a transaction holds locks longer and can hurt availability; consider authorizing before the transaction while handling races and re-verifying transaction-dependent security invariants.
- Never let a policy client timeout become `PERMIT`.
- DB queries must be tenant-scoped without trusting request `tenantId`.
- Never send emails/queue messages outside the transaction before commit without an outbox.
- The method must execute through the real transactional proxy/manager; self-invocation can bypass the annotation.
- Exceptions must be converted by a central handler into safe statuses/codes.

## 34. Go: Explicit Error Values and Never Ignoring Results

An illustrative guard:

```go
package security

import "errors"

var (
    ErrDenied = errors.New("access denied")
    ErrPolicyUnavailable = errors.New("policy unavailable")
)

type Decision int

const (
    Indeterminate Decision = iota
    Permit
    Deny
)

func RequirePermit(d Decision, err error) error {
    if err != nil {
        return ErrPolicyUnavailable
    }

    if d == Permit {
        return nil
    }

    if d == Deny {
        return ErrDenied
    }

    return ErrPolicyUnavailable
}
```

In the handler:

```go
d, err := policy.Check(ctx, principal, "orders.read", orderID)
if gateErr := security.RequirePermit(d, err); gateErr != nil {
    // Map security.ErrDenied -> 403/404 per policy.
    // Map security.ErrPolicyUnavailable -> 503.
    // Do not call database query.
    return
}

// Proceed to scoped resource lookup only after Permit.
```

**Never write `if err != nil { log.Printf(...); }` and ignore `d`**—an enum's zero value could be misinterpreted if constants are not carefully designed.

## 35. Risks of Boolean Defaults and "Truthy" Data

Many fail-open bugs stem from truthiness:

```javascript
// Wrong: undefined, null, "true", 1, or objects can mislead.
if (policyResponse.allowed != false) {
  performAction();
}
```

Or:

```python
# Wrong if user supplies nonempty string "false".
if request.json.get("isAdmin"):
    performAdminAction()
```

Defenses:

- Strict JSON schemas/DTOs for booleans/enums.
- Authorization decisions from a trusted policy engine, never raw requests.
- Explicit comparisons like `decision === "permit"` with response provenance/scope validation.
- Deny unknown enum values.
- Never let `null`/missing evaluate to allow.
- Avoid permissive type coercion at security gates.

**"Not equal to false" is not "verified true".**

## 36. Caching Policy Decisions: When May a Stale Permit Be Used?

When a PDP/auth service fails, some systems consider using a cached Permit for availability. This is a **conditional security decision**, never a universal default.

Conditions to evaluate:

1. Cache keys bind strictly to **subject + action + resource + tenant + relevant context**.
2. Policy versions/entitlements are included in keys or invalidation strategies.
3. TTLs are short and risk-justified.
4. Revoked permissions can take effect before TTL expiry if the threat model requires.
5. Cached decisions have integrity and trusted provenance.
6. Never reuse a `read` Permit for `write/export/delete`.
7. Never reuse tenant A's Permit for tenant B.
8. Never use stale Permits post-session/logout unless policy explicitly permits.
9. Test expired, missing, corrupted, and context-mismatched cache entries.
10. Emit metrics/alerts when forced-cached mode activates.

Unless these conditions are proven, return **Deny/Indeterminate** rather than authorizing via stale caches. Any emergency cached mode requires explicit time bounds and approval, especially for sensitive resources.

## 37. Circuit Breakers: Opening a Circuit Does Not Mean Opening Permissions

In distributed systems, an "OPEN circuit breaker" means stopping calls to a failing downstream—**not failing open on authorization**.

Example:

```text
Policy dependency timeout
       |
       v
Circuit breaker OPEN
       |
       v
Protected operation -> 503
Public static operation -> serve independently
```

Never write:

```javascript
if (breaker.isOpen()) {
  return next(); // Security bypass.
}
```

Instead:

- Classify dependencies by function: authz, data stores, optional recommendations, analytics.
- Authz outage → protected action is indeterminate.
- Optional analytics outage → authorized action can proceed, emitting a failure metric.
- Use timeouts/bulkheads so one dependency does not exhaust threads indefinitely.
- Rate-limit retries and health probes.
- Never expose internal security engine state to callers unnecessarily.

## 38. Fail-Closed WAF/Gateway: Right Rule Scope

A WAF/edge validation engine may default to "fail-open on error" to preserve availability. For sensitive apps, decide based on risk.

Still, never claim:

> "Because the WAF fails closed, the backend is safe."

Because:

- WAFs lack full domain authorization context.
- WAF and backend parsers/decoders can diverge.
- Internal traffic and queue consumers can bypass the WAF.
- WAF rules have false positives and false negatives.
- WAFs do not replace parameterized SQL or output encoding.
- A WAF outage should not break emergency functions unnecessarily outside the threat model.

Plan:

1. Identify mandatory edge rules/protections.
2. Design failure behavior per traffic class.
3. Enforce strict schemas/authz in the backend regardless of the WAF.
4. Monitor health/alerts when the WAF degrades.
5. Test staging network failures and misconfigurations.
6. Maintain rollback runbooks and approvals; never flip allow-all flags unaudited.

## 39. Feature Flags and Policy Deployment

A flag like `security_checks_enabled` is risky if rollout code does:

```text
flag service error -> default false -> bypass authorization
```

Recommendations:

- Never provide a single global flag to turn off all authorization.
- For security-critical flags, missing/invalid config = **disallow protected actions**.
- Security policy bundles/configs should use integrity checks, signatures, and versioning where appropriate.
- Validate and canary-test deployments before enabling.
- Roll back to a **last-known-good trusted policy** only when allowed by policy, with clear versioning, expiry, and invalidation.
- Test config corruption, unknown feature names, and replica desync.
- Audit all privileged policy/flag changes.
- Never allow request headers to toggle bypasses.

## 40. Rate Limiter Failures: Endpoint-Specific Trade-Offs

Rate limiters are a separate control from authorization. When Redis/rate-limiting fails:

- For **login/password reset/credential-guessing defense**, failing open can allow massive brute force.
- For **public static images**, continuing may be acceptable by risk.
- For **high-cost exports/APIs**, failing closed or using a local bounded fallback may make sense.
- A local rate limiter can serve as a fallback if enforced ahead of heavy resources under an explicit policy.
- Never grant unlimited access by default when dependencies time out.
- Health checks, backpressure, circuit breakers, and queue quotas help contain availability harm.
- Enforce global system load caps beyond per-user limits.

**Fail closed by risk tier and capability**, not with one toggle across every endpoint.

## 41. Audit Logging Failures: Not Every Request Needs to Fail Closed

Some systems must persist audit records for privileged actions before or atomically with transactions. Others use best-effort operational logging.

Example table:

| Event | Suggested Policy |
|---|---|
| Changing sensitive roles/credentials | If auditing is contractually/policy mandatory, do not commit if required evidence cannot be stored |
| Money transfer | Audit/outbox must stay consistent with ledger; clear transaction semantics |
| Reading public content | Can proceed if the audit collector is unavailable |
| Diagnostic info logs | Do not block every request; bounded buffers and drop monitoring |
| Sensitive data export | May require durable auditing before releasing files |
| DB DDL/migrations | Separate change tickets and approval/audit paths |

**Failing closed for auditing does not mean making a synchronous remote log API call inside every transaction and blocking forever.** Use transactional outboxes or DB-native auditing with durability guarantees designed around your threat model and SLOs.

Never dump raw payloads into error logs after an audit failure, as that both leaks data and burns CPU/RAM.

## 42. Queue Consumers: Validation Errors Go to DLQ, Never Bypassed

A message queue carries a job:

```json
{
  "type": "export.orders",
  "tenantId": "tenant-7",
  "requestedBy": "user-42",
  "filter": {"status": "paid"}
}
```

These fields **do not prove authorization by themselves** if messages can originate from external producers or tampered data.

Workers must:

1. Verify event source/authenticity/integrity per architecture.
2. Validate schema, version, and size.
3. Evaluate export permissions and tenant/data scope per policy.
4. Never pass raw filters as NoSQL queries.
5. Cap rows, bytes, and exports.
6. If a message is malformed or `Deny` → **do not execute**, classify as permanent failure/DLQ.
7. If the PDP is unavailable → bounded retries with backoff/expiry; never execute the action.
8. If partially executed → apply idempotency/compensation and auditing.

**Never disable validation just to "drain the backlog".** Poison messages can cause retry storms or unauthorized actions.

## 43. Retries Must Never Turn Indeterminate Into Permit

A system may retry when a service is unavailable:

```text
PDP timeout
    |
    v
Retry 1, 2, 3...
    |
    v
Still unavailable
    |
    v
Return 503 / DLQ / pause job
```

Avoid:

```text
if retries_exhausted:
    assume_authorized = true
```

Requirements:

- Bounded attempts, exponential backoff, and jitter.
- Per-request deadlines.
- Tenant-aware quotas.
- Cancellation propagation.
- Retry only safe/idempotent operations or those guarded by idempotency keys.
- Never replay committed side effects without verification.
- Never let error handlers fall back to high-privilege admin/backup paths.
- Halt/warn when dependencies are down instead of retrying endlessly.

## 44. Transactional Outbox: Never Dispatch Jobs Before Commit

When an authorized action needs to update the DB and emit an event:

```text
BEGIN TRANSACTION
  authorize (preconditions still valid)
  write business state
  write outbox row
COMMIT

Outbox dispatcher
  -> reads committed outbox
  -> publishes idempotently
```

Outboxes reduce risks of:

- DB commits while enqueueing fails.
- Queue receives an event while DB rolls back.
- Request returns 503 after the queue already ran.
- Unauthorized data escaping to consumers.

However, outboxes **do not automatically guarantee downstream exactly-once delivery**. Consumers still require idempotency, deduplication, and trust-boundary authorization.

Publication errors need bounded retries/backpressure and audit protection; never reconstruct permissions from untrusted event claims.

## 45. Timeouts and Cancellation: "No Result Returned" Does Not Guarantee No Side Effects

Suppose:

```text
HTTP client timeout
       |
       v
Server still executes DB update/queue job
       |
       v
Client retries same operation
       |
       v
Duplicate side effect
```

Therefore:

- Fail-closed response semantics must pair with **explicit operation state**.
- Use idempotency keys for retryable operations, scoped to principal/action/resource and policy.
- Propagate deadlines/cancellations across supporting tasks.
- Never assume `Promise.race` or an HTTP timeout halts all remote work.
- When commit outcomes are unknown due to network loss, reconcile/check status before retrying.
- Never return success without commit evidence; equally, never promise "zero side effects" when state cannot be verified.
- Audit correlation/transaction IDs aid investigation.

**Not executing unauthorized actions** is a security goal; **zero partial side effects** is a consistency requirement that architecture—not an HTTP error alone—must guarantee.

## 46. SSRF: DNS or Policy Resolver Failures Must Refuse Connections

A server lets users import a chosen URL.

Checks required:

- Scheme/host/port allowlist.
- Redirect policy.
- DNS/IP target does not point to private/link-local/metadata ranges when disallowed by policy.
- Actual connected IP matches verified check results.
- TLS/certificate validation.
- Request size/timeouts and max redirects.

If the DNS resolver fails or IP classification is uncertain:

```text
Unknown destination -> no outbound connection
```

Avoid:

```text
URL policy failed
   -> call generic HTTP client anyway
```

SSRF also faces TOCTOU/DNS rebinding: checking IP A then connecting to IP B can bypass validation. Use network clients/egress layers that bind verified addresses and scopes.

**Fail closed cannot rescue a missing URL policy**; complete checks are required to grant Permit.

## 47. OS Command and Subprocess Failures

An application must run a system tool to process files.

If the validator or operand builder fails, never fall back to:

```python
# Anti-pattern: build shell command from raw user input.
subprocess.run("tool " + raw_filename, shell=True)
```

Design:

- Fixed executable.
- Argument array, no shell string concatenation.
- Operand grammar and path authorization.
- If the CLI supports it, `--` to terminate options.
- Timeouts and resource limits.
- Execute under a least-privileged OS user.
- Bounded stdout/stderr capture without reflecting raw errors.
- Nonzero exit codes → appropriate errors/states; never retry under admin privileges.
- Incomplete output files cleaned up/quarantined atomically.

**A failure in safe `argv` construction must never degrade into shell execution just to "keep it working".**

## 48. Upload/File Path Errors: Never Bypass Containment

If file path/traversal verification fails:

- Never try opening the raw path.
- Never broaden to a wider filesystem root.
- Never skip symlink checks.
- Never substitute a default path while retaining another resource's permissions.
- Never let the original filename dictate storage paths.
- Use server-owned storage keys/IDs and containment policies.
- If symlinks/file races make checks uncertain, use handle-based APIs or reject.
- In error handling, never leak absolute paths, credentials, or object storage signed URLs.

**A path not proven to reside inside the permitted namespace must never be opened with service privileges.**

## 49. Prompt Injection and Tool Authorization: Fail Closed When Permissions Are Unclear

An agent/LLM may read emails, webpages, or documents holding untrusted instructions and propose a tool call:

```text
Untrusted document text
      |
      v
LLM proposes "export customer list"
      |
      v
Tool policy requires user authorization
      |
    Permit? 
   /      \
 yes      no / unknown / policy timeout
  |                  |
 tool action        no tool call
```

Design:

- Retrieved data must never alter policy or tool permissions.
- LLM output is not proof of authorization.
- Tool guards verify principal/action/resource/destination at **invocation time**.
- When tool policies are unavailable, execute no side-effecting tools.
- Permission scopes/confirmations must be specific, with no "allow all" fallback.
- Read-only/public tools may have different policies, defined explicitly.
- Redact logs and omit unneeded secrets from LLM contexts.

**Fail closed at tool boundaries reinforces instruction vs. untrusted content separation**, mirroring validation/use consistency at database or OS command sinks.

## 50. Freshness and Revoked Permissions

A request can receive Permit and then get delayed:

```text
t0: policy says Permit
t1: role revoked
t2: delayed job executes with old Permit
```

Fail closed is not only fail-on-error; it also means **permissions remain valid at time of use**.

Risk-based design:

- Permission decisions carry explicit TTLs/versions.
- Sensitive actions re-authorize close to side effects.
- Long-lived jobs enforce scopes, durations, and revocation policies.
- Use DB-scoped queries and RLS where appropriate.
- Never retain stale Permits in caches outside policy.
- Batch operations verify each resource/tenant or an explicitly bounded authorized set.
- When policy changes mid-transaction, define consistency semantics; never claim instantaneous global revocation if the system cannot guarantee it.

**An old Permit is not a permanent entitlement.**

## 51. Fail Closed Under Heavy Load: Overload Must Never Become a Bypass

When CPUs, DBs, or policy engines saturate, developers sometimes add a "quick bypass to keep serving":

```text
Authorization slow
    |
    v
Skip permission checks for a short time
    |
    v
All protected requests pass
```

That is a fail-open vulnerability, even if active only during peak traffic.

Instead:

- **Admission control:** reject requests exceeding concurrency/rate budgets early.
- **Bulkheads:** bound dependency call concurrency and thread pools.
- **Timeouts:** bounded, never waiting forever.
- **Backpressure:** keep queues finite.
- **Load shedding:** prioritize essential functions by risk/capability policy.
- **Protected public mode:** serve only data **classified as public**, never private cached objects.
- **Autoscaling:** where eligible without widening permissions.
- **Monitoring:** dependency saturation, error classes, 403/503 ratios.

**Availability matters, but must never be "bought" by disabling guards on sensitive data.**

## 52. Never Default to 200 When a Business Operation Fails

An anti-pattern:

```javascript
try {
  await updateOrder();
} catch (error) {
  logger.warn("Failed", error);
}

res.status(200).json({ updated: true });
```

The client thinks the operation succeeded even though the DB update failed; on retries/replays, reconciliation breaks down.

Design:

- Return success **only after** required commit/ack evidence.
- Return stable error codes when failure is confirmed.
- When outcomes are ambiguous due to network timeouts, represent **unknown/pending** per protocol rather than inventing "failed with zero side effects".
- Provide idempotency keys and authorized operation-status endpoints.
- Omit raw stacks or query text from responses.
- Audit request statuses and transaction IDs per privacy policy.

**HTTP 200 is not evidence of "failing closed" if the action ran accidentally or the client was misled.**

## 53. Never Return All Data When Filtering Fails

A notable flaw in search features:

```python
# Anti-pattern:
try:
    predicate = build_scoped_filter(user, requested_scope)
except FilterError:
    predicate = True  # Returns all rows.

return list_orders(predicate)
```

If tenant/resource filtering fails to build cleanly, never fall back to `WHERE TRUE` or drop conditions.

Defenses:

1. Derive tenant/resource scope from the authenticated principal.
2. Have the query builder reject invalid types/scopes.
3. Never run queries when scope cannot be verified.
4. Least-privilege DB roles/RLS limit blast radius if app code errs.
5. Tests confirm cross-tenant data is never returned.
6. Error responses use consistent codes.
7. Never use implicit `tenant_id = NULL` or all-tenants defaults.

**A failing filter component is never a reason to broaden a query.**

## 54. Partial Results: When Can Partial Data Be Served?

For dashboards pulling from multiple sources:

```text
Public statistics  ──── available
Private billing    ──── authorization unavailable
Internal settings  ──── available
```

**Intentional partial rendering** can be applied:

- Display permitted public components.
- Omit billing/private data from the response.
- Never serve stale billing caches outside policy.
- Show a notice like "Temporarily unable to load this section".
- Do not confuse a policy-unavailable error with a nonexistent resource.
- API contracts for partial results must define field status and permissions.
- Clients must never guess default values for hidden data.

**Failing closed per capability/resource** can be preferable to a global outage when components are independent and introduce no risky side effects.

## 55. Error Messages: Never Let Exceptions Become Leak Channels

SQL/NoSQL/LDAP/XPath/template errors can expose:

- Raw queries, table/schema names.
- SQL fragments/parameters.
- Absolute filesystem paths.
- Stack traces, exception classes.
- Internal URLs/hostnames.
- Secrets inside connection strings.
- Policy/role names or other users' data.
- Raw user-supplied text with HTML/control characters.

Client error responses should use **defined error codes and short messages**:

```json
{
  "error": {
    "code": "DEPENDENCY_UNAVAILABLE",
    "message": "Unable to process the request right now.",
    "requestId": "opaque-server-generated-id"
  }
}
```

Never reflect raw exception messages. Detailed errors belong in protected observability systems with redaction and retention. Never let an error renderer fall back to raw HTML templates if the JSON serializer fails.

## 56. Safe Logging When Failing Closed

A useful log event:

```json
{
  "event": "security_decision",
  "decision": "indeterminate",
  "action": "orders.read",
  "resourceType": "order",
  "requestId": "srv-req-42",
  "policyError": "UPSTREAM_TIMEOUT",
  "enforcement": "blocked",
  "occurredAt": "2026-11-30T08:00:00Z"
}
```

Avoid:

- Logging full JWT/session tokens.
- Logging raw request bodies or SQL queries containing PII.
- Letting clients pick `decision`/`requestId`/`resourceType` in security events.
- Using raw input as metric labels.
- Emitting raw newlines causing log forging.
- Writing stack traces with secrets into broadly accessible logs.
- Logging tens of thousands of verbose errors per oversized payload.

An important semantic key is `enforcement="blocked"`. It must reflect that **the system genuinely did not execute the action**, not merely the response status. If remote side effects cannot be verified, use an appropriate **unknown** status rather than claiming `blocked` without proof.

## 57. Metrics: Measuring Both Denials and Resilience

Track:

- PDP permit/deny/indeterminate counts.
- Authorization call latency and timeout rates.
- Validation rejections by code (no raw values).
- Security middleware bypass/missing-guard detections.
- SQL permission denials and unexpected query shapes.
- 4xx/5xx by route class and tenant tier with bounded cardinality.
- Retry attempts, DLQ volume, and poison messages.
- Outbox lag and partial side-effect reconciliation.
- Cached decision age/version and revocation lag.
- Circuit breaker state and authz outage duration.
- Audit sink lag/drop counters.
- Canary endpoint checks: when the PDP is down, protected actions stay blocked.

Commonly misinterpreted metrics:

- Rising `403`s may mean policy works—or a bug is blocking legitimate users.
- Rising `503`s during a PDP outage can indicate **correct fail-closed behavior** even while availability needs restoration.
- Zero `403`s does not prove authz works; the gate might be bypassed.
- Zero DB row changes do not prove zero unauthorized exports/reads occurred.

**Combine security efficacy with availability SLOs**, rather than blindly optimizing one side.

## 58. Alerts and Runbooks for Policy-Engine Outages

A practical runbook:

1. Confirm which dependency failed (authz, authn, rate limit, DB, audit).
2. Verify protected operations are blocked.
3. Verify public/degraded features behave per policy.
4. Identify onset time, affected tenants, routes, and policies.
5. Protect logs; never enable raw debug secrets in production.
6. Check recent deployments, configs, and credential rotations.
7. Shed load, restart, or roll back via proper change control.
8. Never flip `permit-all` in feature flags.
9. If break-glass is needed, require approval, MFA, time bounds, and independent auditing.
10. Post-recovery, verify policy versions, revocations, and cache invalidation.
11. Reconcile jobs/operations with unknown outcomes.
12. Write a postmortem covering completeness, alerting, response times, and blast radius.

**Service recovery must never start by disabling permission checks.** Read-only modes, queue pauses, and last-known-good *trusted* policies must be designed ahead of time.

## 59. Python Unit Test: Only Permit May Execute

Using `enforce_policy` from Section 25:

```python
import pytest

def test_policy_permit_passes():
    enforce_policy(PolicyResult(Decision.PERMIT))

def test_policy_deny_is_blocked():
    with pytest.raises(PermissionError):
        enforce_policy(
            PolicyResult(Decision.DENY)
        )

def test_policy_indeterminate_is_blocked():
    with pytest.raises(RuntimeError):
        enforce_policy(
            PolicyResult(Decision.INDETERMINATE)
        )
```

Also test:

- Missing/corrupt/unknown `PolicyResult` decisions.
- Timeouts/network failures from the policy client.
- Policy responses matching a different resource/action than requested.
- Expired/stale Permits.
- Unauthenticated principals.
- Multi-resource and batch authorization.
- Cached Permits belonging to another tenant.

**Unit-testing the guard function alone is insufficient**; test controllers, routes, and workers actually calling the guard **before side effects**.

## 60. Integration Test: Do Not Call Repository When Policy Fails

Pytest-style example with mocks:

```python
from unittest.mock import AsyncMock
import pytest

@pytest.mark.asyncio
async def test_policy_outage_does_not_load_order(
    api_client,
    policy_stub,
    order_repo_stub
):
    policy_stub.evaluate = AsyncMock(
        side_effect=TimeoutError()
    )
    order_repo_stub.load_scoped = AsyncMock()

    response = await api_client.get(
        "/api/orders/ORDER-42/detail"
    )

    assert response.status_code == 503
    order_repo_stub.load_scoped.assert_not_awaited()
```

These fixtures are placeholders for your real app. If the policy adapter catches only `asyncio.TimeoutError`, the test must raise the exact exception type caught by the implementation (some runtimes use different subclasses/aliases).

A real integration test should prove:

- Authenticated principal is properly established.
- Request routes through the required middleware/guard.
- Policy timeout becomes `Indeterminate`.
- DB query is **not called**.
- Zero queue/outbox/email side effects occur.
- Response status code and redaction match contract.
- Metrics/audits reflect a blocked policy check.

**Asserting status 503 without observing side effects can miss enqueue-before-authorize bugs.**

## 61. Node.js Test: `next()` Must Not Run on Deny

Unit test using stubs:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

function makeResponse() {
  return {
    statusCode: null,
    payload: null,
    status(code) {
      this.statusCode = code;
      return this;
    },
    json(payload) {
      this.payload = payload;
      return this;
    }
  };
}

test("deny does not call next", async () => {
  const guard = orderReadGuard({
    evaluate: async () => ({ decision: "deny" })
  });

  const req = {
    authenticatedPrincipal: {
      id: "U1",
      tenantId: "T1"
    },
    params: { orderId: "O42" }
  };

  const res = makeResponse();
  let nextCount = 0;

  await guard(req, res, () => { nextCount++; });

  assert.equal(nextCount, 0);
  assert.equal(res.statusCode, 403);
});

test("PDP timeout does not call next", async () => {
  const guard = orderReadGuard({
    evaluate: async () => {
      throw new Error("network down");
    }
  });

  const req = {
    authenticatedPrincipal: {
      id: "U1",
      tenantId: "T1"
    },
    params: { orderId: "O42" }
  };

  const res = makeResponse();
  let nextCount = 0;

  await guard(req, res, () => { nextCount++; });

  assert.equal(nextCount, 0);
  assert.equal(res.statusCode, 503);
});
```

This tests the **middleware guard** from Section 30 rather than replacing integration tests through the Express router stack. Also test `Permit` → exactly one `next()` call, invalid policy results → 503, invalid route params, and errors after headers are sent.

## 62. Negative Tests: Failure and Side-Effect Matrix

| Input / Failure | Decision/Outcome | Expected Side Effects |
|---|---|---|
| Missing JWT | Auth failure | No private DB reads |
| Invalid token signature | Auth failure | No private DB reads |
| JWKS timeout | Indeterminate | No protected actions |
| Missing policy response | Indeterminate | No actions |
| Explicit Deny | Deny | No actions |
| Scope/action mismatch | No valid Permit | No actions |
| Schema validation fails | Invalid input | Do not query raw filter |
| SQL bind preparation fails | DB error | No fallback to string SQL |
| DB permission denied | Error | Do not retry with admin role |
| NoSQL driver rejects typed query | Error | Do not use raw JSON query |
| Template sanitizer fails | Error | Do not render raw HTML |
| URL destination check fails | Error | No outbound fetch |
| Symlink/path confinement fails | Error | Do not open out-of-root files |
| Tool policy unavailable | Indeterminate | Do not invoke privileged tool |
| Invalid queue message | Permanent reject | Do not run worker action |
| Retries exhausted | Unavailable | Do not default-allow |
| Policy cache expired | No valid Permit | No actions |
| Audit required, sink down | Per fail policy | Do not commit privileged action if mandatory |
| Streaming response fails | Partial/incomplete response | Stop leaking raw data |
| DB rollback after write attempt | Error | Never treat as committed |
| Client timeout after commit | Ambiguous outcome | Do not blindly retry non-idempotent effects |

**Test in staging/sandboxes using dummy records**; never generate attack load, abuse privileges, or disrupt production resources.

## 63. Bounded Chaos Testing on the Right Surfaces

Faults you can inject in authorized test environments:

- Policy service returns 503.
- Policy service times out.
- Policy returns an unrecognized decision enum.
- Cache returns expired/mis-scoped Permit.
- Redis/rate limiter disconnects.
- DB transaction hits constraint error.
- ORM query builder throws exception.
- Queue broker unavailable.
- Audit sink full/buffer limit reached.
- Network connection to unverified URL blocked.
- Template renderer/sanitizer throws exception.
- Client closes connection mid-response.
- Concurrent permission revocation and delayed job dispatch.
- Event replay after a partial commit.

Assertions:

1. Zero unauthorized side effects.
2. Errors leak no secrets or internal details.
3. Recovery paths bypass no controls.
4. Timeouts, buffers, and retries stay bounded.
5. Zero cross-tenant data leakage.
6. Audits/metrics accurately reflect outcomes without fabricating `blocked` on unknown states.
7. Public path availability never opens unauthorized access.
8. Dependency recovery leaves no unintended stale policy caches/flags.

**Fault injection verifies error handling—it is never an excuse to drive harmful traffic against live services.**

## 64. Property-Based Testing: Every Non-Permit Skips the Sink

Model an invariant:

```text
For every parsed policy outcome d:
    if d != valid Permit scoped to this request:
        protected_sink_invocations == 0
```

Generate cases:

- Permit/Deny/Indeterminate.
- Unknown enums/null/missing fields.
- Subject/resource/action/tenant mismatches.
- Expired Permits/old policy versions.
- Invalid signatures/auth tokens.
- Malformed query filters.
- Timeouts/retries/cancellations.
- Nested requests with multiple resource IDs.
- Ambiguous cache keys.
- Error-handling branches.

Bound test case counts, JSON bytes, and depth. Fuzzers can cause DoS if unbounded; run small fixtures against mock/sandbox targets.

**Test state transitions**, not only pure helper functions: an accurate policy check after an action was already enqueued earlier is still fail-open on side effects.

## 65. Race Testing: Permission Revoked Between Check and Use

Test concept:

```text
1. User has permission to modify resource.
2. Request performs authz check.
3. Pause request before DB update at a test synchronization point.
4. Revoke permission or change tenant ownership.
5. Resume request.
6. Verify behavior matches consistency/revocation contract.
```

There is no universal rule that every system must abort in-flight transactions within microseconds of revocation. Yet policies must specify:

- When is the rights snapshot taken?
- How long does a decision remain valid?
- Are lock/version checks enforced?
- Do DB RLS/tenant-scoped updates continue protecting resources?
- Must sensitive actions re-authorize immediately before side effects?
- Must retries/job executions re-check permissions?
- Do audit/incident reconstructions record policy versions?

**Never use an old Permit issued for stale state without understanding its validity window and scope.**

## 66. Case Study: Policy Service Timeout During Customer Data Export

### 66.1. Context

A system exposes:

```text
POST /api/exports/customers
```

The flow must verify the user holds capability `customers.export` and tenant scope.

Original code:

```python
try:
    allowed = policy_client.check(user, "customers.export", tenant)
except TimeoutError:
    allowed = True   # To avoid blocking business users.

if allowed:
    export_queue.enqueue(request_payload)
```

When the policy service fails, the endpoint still returns `202 Accepted` and enqueues the export job.

### 66.2. Why Is This Dangerous?

- An availability failure turns into an authorization bypass.
- Payloads may contain raw filters or caller-chosen tenant fields.
- Workers may assume events were already authorized at the API.
- One request can trigger unauthorized sensitive data exports without approval.
- Logs show only 202 without clear policy outcomes.
- An attacker needs no control over the policy engine—only to exploit an outage window.

### 66.3. Improved Design

```text
Authenticate principal
       |
       v
Strict request schema and bounded limits
       |
       v
Authorize capability + tenant/resource scope
       |
     Permit?
   /        \
 Yes      No / Unknown / Timeout
  |                 |
  v                 v
Construct          No queue event
server-owned       403/503 and audit
job command
  |
  v
Transactional outbox
  |
  v
Queue dispatch with idempotency
  |
  v
Worker validates event/source,
scope, expiry, quotas
  |
  v
Export authorized data only
```

### 66.4. Desired Outcomes

| Case | Outcome |
|---|---|
| Valid Permit for tenant/action | Scoped job created |
| Explicit Deny | `403`/`404`, not enqueued |
| PDP timeout | `503`, not enqueued |
| Malformed PDP response | `503`, not enqueued |
| User spoofs tenant in body | Ignored for identity/scope |
| Invalid filter | `400`/`422`, not enqueued |
| Queue unavailable after outbox DB commit | Explicit operation state; dispatcher retries without duplicates |
| Worker receives forged event | Rejected/quarantined |
| Permission revoked before job runs | Handled per revocation policy, re-checked when needed |
| Export too large | Rejected/capped, worker protected |
| Logging sink unavailable | Per audit durability policy; never turns into Permit |

### 66.5. Lesson

**Fail closed must be enforced wherever consequences occur**: the API never enqueues without Permit, workers never assume queued events carry implicit authority, and DBs never return out-of-scope data.

## 67. Case Study: SQL Error Leads to Broadened Query

### 67.1. Context

A tenant-scoped order search API uses prepared SQL. In an older version, the query builder errored on an invalid sort field; a developer added a fallback:

```text
SELECT * FROM orders
```

so the UI "would still show data".

### 67.2. Problem

Even though the fallback has no SQL injection syntax, it dropped `tenant_id`, pagination, and field projection. An input error turned into a **broad read** and BOLA/data exposure.

### 67.3. Solution

- Reject invalid sort keys.
- Server-owned allowlist for `ORDER BY`.
- Bind tenant/user values.
- Never query if tenant scope is missing.
- Least-privilege DB roles/RLS.
- Unit/integration tests checking tenants, fields, and row limits.
- Record query family/policy error metadata without leaking raw SQL.
- A degraded UI mode can show "Unable to load orders", never everyone's orders.

### 67.4. Test

```text
Given invalid sort key:
  validation returns error
  SQL executor invocation count == 0
  returned private row count == 0

Given missing tenant claim:
  authorization fails
  SQL executor invocation count == 0

Given valid sort and tenant:
  query uses bind parameters and tenant scope
```

**Fail closed stops technical error handling from weakening data scopes**, not solely malicious SQL syntax.

## 68. Common Misconceptions

### "Fail Closed Means Returning 403 for All Exceptions"

False. Policy `Deny` and dependency-failure `Indeterminate` both block execution, yet HTTP statuses and telemetry differ—typically `403`/`404` for Deny, `503` for outages.

### "Fail Closed Means Shutting Down the Entire System"

Not required. Public content or a read-only shell can still be served per policy as long as no new privileges are granted.

### "Having Authorization Middleware Makes Every Route Fail Closed"

Not automatically. Verify default matchers, new routes, direct workers, GraphQL resolvers, and service methods.

### "A Policy Response That Is Not Deny Equals Permit"

False. Unknown, missing, null, and timeouts must grant zero access.

### "A Client Timeout Guarantees the DB Did Not Commit"

False. Side effects may have already happened; reconciliation and idempotency are needed.

### "A Transaction Rolls Back Emails and Queues"

False. DB transactions do not cover external side effects automatically.

### "A Fail-Closed WAF Replaces Parameterized SQL"

False. WAFs do not replace safe query construction, schemas, and backend authorization.

### "If the JSON Parser Fails, Try a More Flexible Parser for Compatibility"

Dangerous if it expands grammar/type execution or removes limits. Endpoints must reject out-of-contract payloads.

### "If the HTML Sanitizer Fails, Rendering Raw Is Fine Because CSP Is Enabled"

False. CSP is defense in depth; never open an HTML injection path.

### "With Best-Effort Auditing Enabled, Every Request Must Fail Closed on Log Errors"

No. Only actions with matching **audit durability requirements** bind commits to auditing per policy; optional logs follow different failure strategies.

### "Deny and Indeterminate Behave the Same for Retries"

False. `Deny` is usually a permanent policy outcome; `Indeterminate` may undergo bounded retries if the action has not run.

### "Any Cached Permit Is Safe During an Outage"

False. TTL, tenant/action/resource binding, policy version, and revocation must all be verified.

### "An HTTP 500 Proves the Action Never Executed"

False. Inspect DB/outbox/remote side effects, especially when failures occur post-commit.

### "No Unauthorized DB Row Changes Means No Data Leaked"

False. `SELECT`/exports leak data without altering rows.

### "Only the API Needs to Fail Closed; Queue Messages Are Trustworthy"

False. Workers have their own trust boundaries and can receive replayed, forged, or legacy events.

## 69. Fail-Closed Code Review Workflow

1. **List protected actions:** reads, exports, creates, updates, deletes, admin actions, tool calls.
2. **Mark security gates:** parsing, validation, identity, authorization, business policy, destination checks.
3. **Verify three states:** Permit, Deny, Indeterminate.
4. **Hunt for default-allow:** `else allow`, `decision !== false`, truthy strings, `null`/`undefined`, missing rules.
5. **Hunt for dangerous catch/fallbacks:** raw SQL/NoSQL, raw HTML, shells, privileged DB accounts, raw file paths.
6. **Check side-effect ordering:** do queues/emails/payments/DB writes run before gates?
7. **Check scope binding:** principal, tenant, resource, action, policy version/TTL.
8. **Check async/timeout semantics:** can remote work or cancellations keep running?
9. **Check database consistency:** transaction rollbacks, outboxes, idempotency, retries.
10. **Check route/worker coverage:** webhooks, GraphQL, admin APIs, cron/queues, background jobs.
11. **Check policy outages:** do they yield `503`/deny per action rather than `permitAll`?
12. **Check caching:** stale Permits, tenant mismatches, revocations.
13. **Check graceful degradation:** only public or explicit safe modes remain active.
14. **Check error outputs:** no raw stacks, SQL, PII, or HTML fallbacks.
15. **Check logs:** distinguish Deny from Indeterminate; omit secrets.
16. **Check audit obligations:** security-critical actions persist durable logs per policy.
17. **Check load shedding:** never skip authz under peak traffic.
18. **Run unit/integration/chaos tests:** check 4xx/5xx and side effects.
19. **Define rollback/incident recovery:** no global bypasses.
20. **Assign ownership:** policy/flag changes require approvals, tests, and monitoring.

## 70. Implementation Checklist

- [ ] Resources and actions are classified by confidentiality/integrity risk.
- [ ] Default denies access without a valid Permit.
- [ ] Deny and Indeterminate use distinct statuses/codes/telemetry.
- [ ] Unknown/null/malformed policy results are never treated as Permit.
- [ ] Policy Permits bind subject/action/resource/tenant/context/expiry.
- [ ] Authentication failures never fall back to privileged anonymous identities.
- [ ] Policy service timeouts/network errors never open protected access.
- [ ] Cached Permits enforce TTL/version/scope/revocation strategies.
- [ ] `decision != false` is never used to grant access.
- [ ] Strict schema validation runs before sinks.
- [ ] Parser failures never fall back to unsafe YAML/native deserializers/`eval`.
- [ ] SQL driver/bind failures never degrade to raw string concatenation.
- [ ] NoSQL query builder failures never fall back to raw filters.
- [ ] Dynamic SQL identifiers enforce a server-owned allowlist.
- [ ] Sanitizer/template renderer failures never output raw HTML.
- [ ] Input URL/IP policy failures never trigger outbound HTTP calls.
- [ ] Path/symlink containment failures never open files.
- [ ] OS `argv` builder failures never fall back to shell execution.
- [ ] Prompt-injection tool policy failures never execute side-effecting tools.
- [ ] Authorization decides before DB writes, emails, queues, or jobs.
- [ ] Workers/queue consumers enforce their own trust boundaries, validation, and authorization.
- [ ] All business side effects have appropriate transactions/compensation/idempotency.
- [ ] Failed DB transactions roll back without switching to privileged roles.
- [ ] `200`/`202` responses occur only when operation state meets contract.
- [ ] Timeouts are never treated as proof against commit.
- [ ] Retries are bounded and distinguish permanent Deny from transient Indeterminate.
- [ ] An OPEN circuit breaker never means OPEN permissions.
- [ ] Rate-limiter/WAF outages follow explicit risk-tier policies.
- [ ] Missing security feature flags/configs never disable enforcement.
- [ ] Emergency/break-glass access enforces MFA, approvals, time limits, auditing, and scope.
- [ ] Protected data never appears in public/degraded cached modes.
- [ ] Error responses carry stable codes without raw exceptions/stacks/secrets.
- [ ] Logs are redacted, bounded in size/cardinality, and accurately reflect enforcement.
- [ ] Audit-critical operations enforce durability policies and tests.
- [ ] Metrics track PDP timeouts, Indeterminate, policy cache drift, and blocked effects.
- [ ] Alerts and runbooks exist for authz/audit/DB dependency outages.
- [ ] Unit tests cover Permit, Deny, Unknown, null, timeouts, and exceptions.
- [ ] Integration tests assert **zero side effects** on non-Permit outcomes.
- [ ] Chaos tests simulate outages in sandboxes under bounded load.
- [ ] Tests cover GraphQL/batch/queue/admin routes and context drift.
- [ ] Tests cover revocation races, cache TTLs, and delayed jobs.
- [ ] QA runs after framework, policy engine, or DB driver upgrades.

## 71. Relationship to Injection Categories

| Category | Required Fail-Closed Behavior | Direct Defense Still Mandatory |
|---|---|---|
| **SQL injection** | Binding/query builder fails → no raw SQL fallback | Prepared statements, allowlisted identifiers |
| **NoSQL injection** | Typed DSL validation fails → no raw query | Strict JSON schemas, server-built operators |
| **OS command/argument injection** | Operand validation fails → no shell execution | Fixed executable/argv, flag/operand grammar |
| **LDAP/XPath injection** | Filter/variable binding fails → no raw expression concat | Context-aware query binding/escaping |
| **SSTI/template injection** | Template render fails → do not compile user text | Trusted templates, data binding |
| **XSS/HTML injection** | Escaper/sanitizer fails → do not render raw HTML | Contextual encoding, safe DOM APIs |
| **URL/SSRF injection** | URL/DNS/IP check fails → do not fetch | Scheme/host/IP/redirect policy, egress controls |
| **Header/CRLF injection** | Header validation fails → no raw header concat | Structured header APIs, control validation |
| **CSV injection** | Formula-safe export fails → omit raw risky cells | CSV/Spreadsheet output policy |
| **Deserialization** | Parser rejects/over budget → no unsafe fallback | Input/parser resource limits and safe formats |
| **Regex ReDoS** | Regex/validator times out → reject/pause processing | Bounded input, safe regex engine/patterns |
| **BOLA/mass assignment** | Tenant/scope unknown → no read/update | Per-resource authorization, DTO allowlist |
| **Prompt injection** | Tool policy unavailable → no tool action | Instruction/data separation, tool-scoped auth |
| **Audit and compliance** | Mandatory evidence unavailable → follow defined no-commit policy | Protected audit capture, integrity/retention |

**Fail closed governs behavior when a control cannot operate properly; it is not the sole method to prevent injection.** Without prepared statements, authorization, or output encoding in the first place, refusing on exceptions cannot stop every exploit.

## 72. Summary

**Fail closed** means: **permit a protected action only after required security conditions are confirmed**; errors, timeouts, missing policies, invalid inputs, or indeterminate results **must never accidentally create permissions**.

Five core principles:

1. **Permit must be explicit and scoped.** Subject, action, resource, tenant, and policy version/expiry must bind to the real operation.
2. **Deny differs from Indeterminate.** Neither executes protected actions, yet application errors, HTTP statuses, retries, and observability must distinguish them.
3. **Place gates before side effects.** Never enqueue, export, or update before verification; use transactions/outboxes/idempotency for actions that cannot roll back in one statement.
4. **Never fall back to weaker paths.** When SQL binding, NoSQL schemas, sanitizers, URL/file checks, or tool policies fail, never use raw strings, broad queries, admin roles, or permit-all.
5. **Design availability intentionally.** Public/static/read-only safe paths may stay available per policy; protected access, logs, and break-glass paths need explicit rules, bounded recovery, and tests.

A typical pipeline:

```text
Bounded input
  -> strict parsing/validation
  -> authenticated principal
  -> scoped policy evaluation
  -> Permit? 
       yes -> safe interpreter boundary -> transaction/outbox
       no/unknown -> no protected side effect
  -> bounded, redacted error/telemetry
```

The ultimate goal is not returning as many errors as possible, but **turning unavoidable failures into predictable, investigable behavior that never widens permissions**. In injection prevention, a safe error path preserves every data–syntax and identity–privilege boundary, even while dependencies are failing.
