# Authorization failure response

## 1. Authorization error responses are part of business control

In the **Error Semantics** chapter, an authorization failure response must accurately express what happened: the system denied a subject from performing an action on an object within a specific context. It must help the client respond appropriately, limit information disclosure, and preserve an investigation trace.

A “Permission denied” message does not by itself prove the system is secure. If the server already changed a price or sent a refund before returning the error, the control has already failed. Conversely, an overly detailed response can help a caller enumerate orders of another tenant, discover approver identities, or infer sensitive object state.

In the business logic security module, this design directly relates to preventing:

- Valid action types targeting the wrong object, such as refunding another customer's order.
- Calling an approval step directly that the account is not permitted to perform.
- Self-approval, exceeding monetary authority limits, or using someone else's privileges.
- Exploiting error messages to enumerate resources and find ways to bypass workflows.
- Resending a request after an error and creating duplicate changes or reading another user's outcome.

The goal is to keep four components consistent: **the authorization decision, the actual business outcome, the public response, and the internal audit record**.

## 2. Distinguishing authentication, authorization, and business rules

### 2.1. Three distinct questions

| Check layer | Question | Failure example |
| --- | --- | --- |
| Authentication | Who is calling, and is that identity verified? | Missing credentials or expired session |
| Authorization | Is this subject allowed to perform this action on this object? | Employee lacks approval rights; order is outside assigned scope |
| Business rules and state | For an authorized subject, is the operation valid right now? | Request is cancelled, version changed, or no refundable balance remains |

An authenticated account does not implicitly have access to every object. An account with the `REFUND_AGENT` role also does not implicitly have permission to refund across all tenants or approve its own requests.

Boundaries must be defined by the product contract. For instance, “not in the approver group” is an authorization error; “request was already approved earlier” may be a state conflict. Attribute-based policies can also evaluate object state; what matters is classifying consistently and not disclosing state to callers who are not permitted to know it.

### 2.2. Fundamental HTTP semantics

| Status | Semantics relevant to this lesson |
| --- | --- |
| `401 Unauthorized` | Lacks valid authentication credentials for the target resource; the response must include `WWW-Authenticate` with a suitable challenge |
| `403 Forbidden` | The server understood the request but refuses to authorize it; not limited to credential issues |
| `404 Not Found` | No current representation found, or the server is unwilling to disclose that one exists; can be used to conceal forbidden resources |

These meanings follow [RFC 9110, Sections 15.5.2–15.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2). The name “Unauthorized” on 401 is easily misread; do not use 401 for all permission errors just because of that wording.

For example, an API using Bearer authentication can send the following challenge when authentication is required:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="business-api"
Content-Type: application/json
Cache-Control: no-store

{
  "code": "AUTHENTICATION_REQUIRED",
  "message": "Authentication is required to continue.",
  "request_id": "req-a81f"
}
```

The challenge must match the API's actual authentication mechanism. The example does not require every system to use Bearer or the same realm.

## 3. Deciding when to return 403 and when to conceal with 404

### 3.1. Knowing an object exists and acting on it are different permissions

Suppose a system has three subjects:

- Customer An is allowed to view their own order but not perform internal refund operations.
- Staff member Bình is allowed to handle orders within an assigned scope, but lacks refund approval permission.
- User Chi belongs to another tenant and is not allowed to know the target order exists.

For An or Bình, a generic 403 response for the forbidden action may be appropriate if confirming the object's existence reveals nothing beyond their view permissions. For Chi, the product may choose the same 404 response as when an ID does not exist.

This is an information-disclosure policy choice, not a blanket rule that “every authorization failure is always 404” or “logged-in users always get 403.” The decision must be made by the server from trusted context, not from a client-supplied `show_details=true` parameter.

### 3.2. Two illustrative public responses

The object may be known, but the action is not permitted:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store

{
  "code": "ACTION_NOT_ALLOWED",
  "message": "You are not permitted to perform this operation.",
  "request_id": "req-b72e"
}
```

Unwilling to disclose that the object exists:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json
Cache-Control: no-store

{
  "code": "RESOURCE_NOT_FOUND",
  "message": "Resource not found.",
  "request_id": "req-c63d"
}
```

Under this concealment policy, the “ID does not exist” branch and the “ID exists but is outside visible scope” branch must have equivalent public response shapes. If both return status 404 but the second branch's body has `TENANT_MISMATCH`, concealment is broken.

Do not return the owner's name, actual tenant, approval state, or list of missing roles just to explain in greater detail to a subject who is not allowed to know that data.

### 3.3. Information can leak outside the body as well

Inspect these as well:

- Headers such as `ETag`, `Last-Modified`, `Location`, or object metadata.
- File download links, job status pages, and search APIs covering the same data.
- List results, record counts, batch item messages, and report export paths.
- Pronounced differences in execution paths and response times between real IDs and non-existent IDs.

You cannot promise every network request takes the exact same time. The goal is to eliminate unnecessary systematic differences and test for enumeration across repeated calls. Adding an arbitrary sleep does not fix data already leaked in the body or headers.

The public error code itself is also an information channel. You may need multiple internal codes but only a single public code for branches that must remain concealed.

## 4. Separating internal reasons from the public error contract

A system may need to know the exact reason for a denial for investigation, while the client should only receive a safe notification.

| Illustrative internal reason | Usable public response | Notes |
| --- | --- | --- |
| `OBJECT_OUTSIDE_VISIBLE_SCOPE` | 404, `RESOURCE_NOT_FOUND` | Do not confirm the actual tenant or owner |
| `ACTION_PERMISSION_MISSING` | 403, `ACTION_NOT_ALLOWED` | Only when confirming the object context is permitted |
| `SEPARATION_OF_DUTIES_VIOLATION` | 403, product-approved message | May explain self-approval is disallowed if that detail is permitted publicly |
| `DELEGATION_NOT_VALID` | 403 or concealed response per context | Do not treat a self-declared header as valid delegation |
| `AUTHORIZATION_EVALUATION_UNAVAILABLE` | Generic service error per contract | Unable to evaluate, not a definitive decision that the caller lacks permission |
| `VISIBLE_RESOURCE_STATE_CONFLICT` | Business conflict error per contract | Only describe state when the subject is allowed to know it |

Example internal record for a denial:

```json
{
  "event_type": "AUTHORIZATION_DENIED",
  "request_id": "req-b72e",
  "actor_id": "user-17",
  "tenant_id": "tenant-08",
  "action": "REFUND_APPROVE",
  "target_ref": "RFD-42",
  "internal_reason": "SEPARATION_OF_DUTIES_VIOLATION",
  "policy_version": "refund-approval-v4",
  "decision": "DENY",
  "public_status": 403,
  "public_code": "ACTION_NOT_ALLOWED",
  "business_effect": "NOT_APPLIED"
}
```

Only set `NOT_APPLIED` when there is evidence from the execution boundary. If it is unknown whether a commit occurred, record an undetermined outcome instead of inferring from the HTTP status.

Identity and tenant in the record come from the verified authentication context. Do not copy an `actor_id` from the request body as the true identity. If you need to log the ID the caller tried to access, clearly distinguish it as requested input—not necessarily an existing object that resolved successfully.

`request_id` links the response to internal traces; it is not a password to open logs or access objects. This field should be generated or validated at the system boundary so it cannot contain arbitrary caller-injected data.

Do not send stack traces, SQL queries, server file paths, policy expressions, tokens, or sensitive record contents in responses. Internal records must also be minimized, bounded in size, and access-controlled for reading.

## 5. Denial must happen before side effects

### 5.1. Intentional processing order

A sound sequence for a state-changing business command is:

1. Validate protocol safety, payload size, and minimal structure to accept the request.
2. Authenticate identity and establish tenant/delegation context from trusted sources.
3. Look up the object within visible scope or apply the concealment policy.
4. Check action permissions, relationship to the object, and relevant authorization conditions.
5. Check state, version, approvals, and business invariants per the action contract.
6. Only when all required conditions pass, persist changes, required audit records, outbox entries, and idempotency results within the designed transaction boundary.
7. Return a response accurately reflecting the known outcome.

This is an ordering of responsibilities, not a requirement that every check live in a single function. Partial checks at a gateway do not replace object-level checks in the business service. Hiding a button in the UI also does not protect the API against direct calls.

Parsing or blocking unsafe input may need to happen before authentication; “authenticate first” should not be read as requiring loading an unbounded body first. However, do not perform detailed business checks that leak object state to someone not yet authorized to know it.

### 5.2. Do not authorize against a stale snapshot and then mutate different data

Suppose a staff member has permission on a request while it belongs to their team. Between the check and the update, the request is reassigned to another team. If the operation still relies on the stale check when policy requires evaluation at execution time, a time-of-check to time-of-use flaw can occur.

For attributes affecting authorization decisions, protect the link between evaluated data and modified data using locks, versioning, or an equivalent mechanism. Ownership transfers, approval changes, and permission revocations must follow consistent conventions.

In distributed systems, permission revocation and effective timing must have an explicit contract. Do not claim permissions update instantaneously across every node if TTL-based caches are in use. Decision caching must be designed alongside revocation requirements and policy propagation delay.

### 5.3. A 403 response does not reverse an already sent transaction

The following pseudocode is a design flaw:

```java
refundGateway.sendRefund(command);  // Side effect already occurred externally.
authorization.requireCanRefund(principal, order);
return acceptedReceipt();
```

If the authorization check fails, returning 403 does not recall the refund instruction already sent. Putting the external call inside a database transaction also does not make a database rollback reverse the payment gateway.

A command blocked at the authorization boundary must stop before any side effect requiring that permission. In asynchronous flows, do not create an outbox item that could execute a forbidden command and assume returning an error is enough. If a compensating task exists for side effects that already occurred, it is a separate business workflow with its own permissions, state, and audit trail.

### 5.4. When the authorization evaluator fails

Being unable to evaluate permissions and having evaluated them as denied are two different outcomes:

```text
ALLOW         -> continue only if other business conditions also pass
DENY          -> stop the action and map response per public disclosure policy
INDETERMINATE -> never grant permission by default; handle evaluation failure per contract
```

For example, an unreachable policy service is not proof that the user lacks a role. The system can return a generic service error such as 503 with a non-disclosing message while refusing to execute the action without a valid allow decision. This is an application contract choice, not a rule that all internal failures map to the same status.

Do not catch an exception and fall back to a broader default account. Do not skip checks merely because the environment is degraded. If cached decisions or emergency break-glass access exist, they must be explicitly designed and governed policies, not an accidental `catch` branch.

## 6. Centralize error mapping while keeping authorization decisions in the right place

### 6.1. Response handlers do not make authorization decisions on behalf of services

Endpoints should share a response contract and error-mapping mechanism. OWASP recommends centralizing access control failure handling, failing safely, and avoiding sensitive details in error messages. See [OWASP Authorization Cheat Sheet — Exit Safely when Authorization Checks Fail](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#exit-safely-when-authorization-checks-fail).

Centralizing handlers does not mean checking permissions only in controllers. Rules must be enforced at a layer all relevant entry points pass through, including APIs, jobs, admin tools, and internal calls needing the same guarantees.

A Java pseudocode model for mapping:

```java
ApiResponse mapAccessFailure(AccessFailure failure, SafeRequestContext context) {
    // Kind and disclosure are server-side data, never taken from the request body.
    if (failure.kind() == FailureKind.AUTHENTICATION_REQUIRED) {
        return errors.authenticationRequired(
            context.requestId(), authenticationChallenge.forThisApi()
        );
    }

    if (failure.kind() == FailureKind.EVALUATION_UNAVAILABLE) {
        return errors.serviceUnavailable(
            "SECURITY_CHECK_UNAVAILABLE",
            "Unable to process the request at this time.",
            context.requestId()
        );
    }

    if (failure.disclosure() == Disclosure.HIDE_EXISTENCE) {
        return errors.notFound(
            "RESOURCE_NOT_FOUND",
            "Resource not found.",
            context.requestId()
        );
    }

    return errors.forbidden(
        "ACTION_NOT_ALLOWED",
        "You are not permitted to perform this operation.",
        context.requestId()
    );
}
```

This snippet illustrates responsibility, not a standalone runnable example. The helpers set appropriate statuses and headers, use a fixed public schema, and do not serialize raw exceptions. `AccessFailure` represents only classified access failures; the handler must not treat every programming bug as an authorization failure.

The `HIDE_EXISTENCE` decision must come from a trusted policy. Do not infer disclosure permission simply because a repository found a row—an existing row does not mean the caller is allowed to know it exists.

If a repository intentionally queries within the visible scope and finds nothing, the system may only know `NOT_FOUND_OR_NOT_VISIBLE`. There is no need to run a privileged secondary query to tell the two apart just to produce a more specific error message.

### 6.2. Dangerous exception-handling patterns

```java
try {
    authorization.requireCanApprove(principal, refund);
} catch (AccessDenied denied) {
    logger.warn("Approval denied");
}

// Wrong: execution continues after being denied.
refund.approve(principal.subjectId());
```

Logging does not terminate execution. The flow must return or throw to stop the action; if changes already occurred in a transaction, it must roll back according to the guarantees of the framework or infrastructure in use.

Likewise, do not catch every `Exception` and return 403. A database connection error, serialization bug, or programming error must be recorded and handled in its proper category rather than disguised as “user lacks permission.” That conflation misleads the client and hides real incidents.

You must also inspect error paths from authentication middleware, filters, interceptors, and business services. If each path emits a different HTML/JSON shape, the API becomes both harder to use and an unintended probing signal.

## 7. Do not substitute authorization errors for all business errors

An example contract for a refund API might be:

| Situation | Application error category | Illustrative response |
| --- | --- | --- |
| Lacks valid identity | Authentication | 401, authentication-required code |
| Can view request but cannot approve | Action authorization | 403, `ACTION_NOT_ALLOWED` |
| Not allowed to know the request exists | Object non-disclosure | 404, identical to not-found branch |
| Authorized to submit, but request not yet approved | State precondition unmet | 409, `REFUND_NOT_READY`, only when allowed to know state |
| Authorized, but command version is stale | Version conflict per command contract | 409, application conflict code |
| Negative amount or invalid format | Input validation | Input error category defined by API |
| Unable to evaluate permissions | Evaluation failure | Generic service error, do not execute command |

The rows for state and input errors are illustrative application contract choices. You do not need to force every business invariant violation into 403 merely because it relates to security. What matters is never disclosing state information before confirming the caller is allowed to know it.

For example, “Request is awaiting approval by manager Nguyễn Văn B for 450,000 VND” may fit an internal screen for an authorized user, but not an external caller probing IDs. The same internal fact may require different levels of detail depending on disclosure permissions.

Do not return `200 OK` with `success=false` on the rejection path of a REST API in this illustrative contract. Clients, proxies, and observability tools need to recognize a blocked request. For protocols with different error structures—such as per-field or per-batch-item results—explicitly define and test the application error layer rather than inferring everything from HTTP status alone.

## 8. Retries, idempotency, and permission changes

### 8.1. Clients should not blindly loop on a rejected request

In the application contract, clients should have recovery behavior matched to each error group:

- When authentication is required, go through the API's authentication flow; bound attempts and do not loop endlessly.
- When an action is forbidden, stop automated retries and display permitted guidance instead of endlessly refreshing tokens and re-calling.
- When a resource is not found under disclosure policy, do not probe secondary endpoints to extract remaining details.
- When there is a state conflict on a viewable object, re-read state or refresh the operation through a valid workflow.
- On transient failures or unknown outcomes, follow the retry, idempotency, and status-lookup contract; do not invent a new command with a new key “just to be sure.”

Some products include step-up authentication for sensitive actions. Challenge and response handling must follow the chosen protocol. Completing step-up authentication does not automatically grant a missing business privilege, such as self-approval or access to another tenant's order.

### 8.2. An idempotency key is not an access pass

Suppose a staff member submitted a valid command, the result committed, and it was saved under an idempotency key. Later, the staff member's permissions are revoked and they resend the same key.

The system must not simply find the key and return the full sensitive result. It must check identity, the idempotency record's scope, and current permissions for reading back the result per the product contract. Someone else who learns the key also does not automatically gain permission to read the receipt.

Conversely, denying the readback does not roll back the earlier transaction. Clients and audits must distinguish “not permitted to receive the result on this call” from “the earlier command was never executed.” Do not encourage users to change keys to retry a side effect that may have already occurred.

Do not store an authorization error response in a global cache keyed solely by URL or a client-supplied key. Identity scope, tenant, action, command content, and replay policy must all be accounted for. If rejections are stored under idempotency, clearly specify how they behave when permissions change; do not accidentally block an operation permanently after a user is legitimately granted permission.

### 8.3. When it is unknown whether a transaction committed

If connectivity drops after sending a command, a network or generic error does not prove the operation did not happen. Look up by command identifier within permitted scope, reconcile state, and handle retries of the same intent per contract.

Do not convert an undetermined commit outcome into `AUTHORIZATION_DENIED` simply because a subsequent result-read hit a permission error. The two events may need separate records linked by correlation.

## 9. Caches, headers, and UI must preserve the same semantics

### 9.1. Do not let caching mix subjects' permissions

404 is heuristically cacheable if appropriate directives are omitted; see [RFC 9110, Section 15.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.5). Therefore, choosing 404 alone is not enough to protect identity-dependent responses.

For sensitive business APIs in these examples, `Cache-Control: no-store` prevents storing responses under standard caching rules. Gateways, CDNs, and clients must also be configured properly; a header does not fix an intermediary configured to ignore it.

If the product intentionally caches data or authorization decisions, design cache keys, subject/tenant scopes, TTLs, and invalidation on permission changes. Do not cache solely by `/refunds/RFD-42` and share across everyone. Also do not let an unauthorized user's 404 populate a shared cache and cause an authorized user to receive that 404.

Success responses must also have cache controls. Protecting only the error path while mis-sharing success responses still leaks resources.

### 9.2. Headers must stay consistent with disclosure decisions

When concealing a resource, do not attach headers describing version, owner, or download URLs that appear only when the object exists. Request IDs and operational headers must not inadvertently embed sensitive IDs.

If the API returns links for follow-up actions, a link is not a new permission and the target endpoint must still authorize. Do not return a “request approval from manager X” link to someone not permitted to know that manager or resource.

### 9.3. UI must reflect safe recovery

A UI may show “You are not permitted to perform this operation” alongside product-approved guidance such as contacting support. Guidance need not list all roles, policy conditions, and other subjects' data.

Do not automatically log every user out upon receiving 403. One forbidden action does not necessarily mean the authentication session expired. Conversely, do not keep displaying stale success state as if a new operation succeeded after the server rejected it.

The UI may hide or disable buttons to reduce user mistakes, but the server still checks every protected call. The client also must not treat a guessable object ID or a previously rendered button as proof of current authorization.

## 10. Batches, background jobs, and alternative entry points

### 10.1. Batches must define all-or-nothing vs. partial semantics

For a command approving multiple requests, a product can choose:

- **All-or-nothing:** verify permissions and preconditions across the entire set consistently, committing only when all required items pass; when blocked, nothing is silently approved partially.
- **Partial outcomes:** each item has an explicit outcome per contract; forbidden items are not executed, while accepted items have distinct traces and results.

Do not process three items, hit a fourth item lacking permissions, and return a generic error leading the client to think everything rolled back while the first three remain persisted. With partial outcomes, do not let an item message leak the existence of another tenant's object. The same 404 concealment policy applies here.

The HTTP status of a batch envelope does not by itself convey every item's outcome. Schema, retry semantics, and per-intent identifiers must be clear enough that clients do not resubmit succeeded items as new commands.

### 10.2. Async jobs must not lose authorization context

When accepting a command, the server checks submission permission. If policy also requires permission at execution time, the worker must evaluate at that moment using securely persisted context. Do not replace the initiator with a fully privileged service account and bypass the delegated action's restrictions.

Distinguish the initiator, executing service, and delegation basis. Do not casually store or pass tokens in job payloads just for later reuse. Delegation models must have scope, expiration, and verification tailored to the product.

An “accepted job” response does not guarantee completion. If the job stops because permissions are no longer sufficient per policy, its status must reflect that and no unauthorized side effects may occur. Job status endpoints also require object-level authorization; knowing `job_id` does not grant permission to read failure reasons or output data.

### 10.3. Same guarantees across every execution path

Inspect all paths capable of modifying the same data: primary APIs, admin APIs, bulk operations, imports, jobs, and support tools. An alternative path must not skip authorization merely because it is “internal.”

A common bug is the main API returning 403 properly while another state-changing endpoint or the same action invoked via a different HTTP method still executes the change. Testing must cover business actions and objects, not only a single URL.

## 11. Auditing and observing authorization failures

A useful internal record typically includes the authenticated subject, action, object scope or requested reference, decision, reason code, policy version, timestamp, and request ID. Record only what the system actually knows.

If a scoped query finds no object, use an internal reason like `NOT_FOUND_OR_NOT_VISIBLE`; do not assert `TENANT_MISMATCH` without resolving the object. For evaluation failures, use an undetermined or infrastructure-error state instead of incrementing `DENY` counts as if evaluation had succeeded.

Do not log passwords, tokens, session cookies, or full requests in authorization error logs. Inputs such as IDs and reasons must be bounded and properly encoded for the log format to prevent log injection or breaking log viewers. Log stores and investigation dashboards must also be access-controlled according to sensitivity.

If a denial record is written inside a transaction that then rolls back, that record can roll back with it. A separate security-event logging path after the outcome is determined may be needed, with its own error handling and monitoring. Do not assume a `logger` call guarantees durable storage across every process crash. Guarantees must match system requirements.

Metrics can categorize denials by action and finite reason codes. Do not put individual `user_id`, `refund_id`, or exception messages into metric labels. A spike in denials can stem from probing attacks, broken integrations, permission changes, or release bugs; it is a signal for investigation, not automatic proof of fraud.

Returning 404 to conceal resources need not blind internal observability. However, dashboard or log viewers are not automatically entitled to see every resource hidden from external callers. Access control on observability sources is part of the design.

## 12. Testing both responses and what must not happen

Asserting HTTP status alone is insufficient. You must check database state, outbox entries, external system calls, caches, and public response fields.

| Scenario | Expected response per example contract | Additional evidence to verify |
| --- | --- | --- |
| Missing or invalid authentication credentials | 401 with appropriate challenge | Data untouched; privileged action not executed |
| View permission present, action permission missing | 403 with generic schema | State, price, amount, or approver unchanged |
| Real ID outside visible scope | 404 identical to not-found branch | Body and headers do not leak tenant, owner, or state |
| Completely non-existent ID | 404 under the same policy | No public error code distinguishing it from concealed branch |
| Body self-declares another `actor_id`, tenant, or role | Those fields ignored for identity/privilege | Audit uses verified principal; no over-privileged change |
| Creator attempts self-approval | Rejected per separation-of-duties policy | No valid approval decision or execution outbox created |
| Authorized, but business state disallows action | Defined business error; do not misclassify all cases as permission errors | Only expose state within permitted view scope |
| Authorization evaluator unavailable | Generic service error; never fail open | No side effects; traces distinguish unevaluated from denied |
| Exception caught in an intermediate layer | Flow still halts safely | Execution does not continue after log/catch block |
| Permissions or ownership change concurrently | Outcome matches effective timing and designed consistency mechanism | Stale check data not used in violation of contract at update time |
| Permissions revoked before replay | Do not return sensitive receipt if readback permission is gone | Old transaction not re-executed; commit history not rewritten as unhappened |
| Another user knows the same idempotency key | Cannot read out-of-scope result | Key does not act as an access pass or shared cache key |
| Two users hit the same URL through a cache | Each receives outcome for their own context | Success or negative responses not mis-shared |
| Batch has one unauthorized item | All-or-nothing/partial semantics match contract | No silent partial writes followed by an error implying full rollback |
| Accepted job lacks permission at mandatory execution point | Job status reflects stop | External partner not called; job reads still enforce authorization |
| Calling admin, import, or alternative HTTP method | Same business authorization guarantees | No alternative path bypassing blocks on primary API |
| Input contains newlines or HTML | Untrusted input not unsafely reflected in responses/logs | No forged log lines, script execution, or UI leaks |

For concealment tests, compare a set of real non-visible IDs against non-existent IDs. Normalize benign variable fields like request ID before comparing schemas and content; do not check only that both statuses match. Take multiple measurements to look for systematic timing differences while accounting for network jitter instead of concluding from one sample.

For side-effect tests, observe external gateways or their stubs too. An unchanged row does not prove no email, payment instruction, or job was sent. For concurrency tests, force contention at the check/update boundary and verify real guarantees rather than running calls sequentially.

Test data should use synthetic subjects, tenants, objects, and tokens; never use real secrets just to prove responses do not leak them.

## 13. Principles to uphold

A good authorization error response must match actual behavior and the information level the caller is permitted to know. Choosing a status code is only one part of that contract.

1. Distinguish missing authentication, permission denial, business conflict, and policy evaluation failure.
2. Choose 403 or a concealment response based on object-discovery permission; keep bodies, error codes, headers, and related endpoints consistent.
3. Authorize before side effects, protect the data decisions rely on, and terminate the flow on denial.
4. Use minimal public messages while preserving internal reasons accurate enough for authorized investigation.
5. Retries, caches, batches, and jobs must uphold the same authorization guarantees; neither an idempotency key nor a guessable ID grants access.
6. Test both what the client sees and what must not happen: no unauthorized changes, no execution commands emitted, and no object data leaked.
