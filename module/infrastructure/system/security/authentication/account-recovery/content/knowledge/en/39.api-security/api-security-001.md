# Recovery API resource model

## 1. The resource model determines what the API is protecting

An account recovery API does not merely accept an email and change a password. It manages a process with a purpose, evidence, deadlines, and permissions that change at each step. If everything is lumped into a single object with fields such as `userId`, `verified`, and `newPassword`, the boundary between client input and server decision is easily blurred.

The resource model must be able to answer these questions:

- Which recovery request is this, and for which account and tenant?
- Has the caller only declared an intent, or have they already proven something?
- Is the evidence sufficient for the exact action being requested?
- Is the recovery authorization still valid, revoked, or already consumed?
- Has the account change actually completed, or has it only been accepted?

Resource names and API paths help express these answers, but access control must be enforced on the server side. Nesting a challenge under a recovery request path does not by itself prove that the challenge belongs to that request.

In this lesson, the resources, states, and endpoints are an illustrative design for an account recovery module. They are not mandatory names defined by a standard.

## 2. Separating intent, evidence, and execution authorization

A model can start with the following components:

| Component | Role | What must not be inferred |
| --- | --- | --- |
| `RecoveryRequest` | Records the purpose and lifecycle of a request | Having a request does not mean the account can be changed |
| `Challenge` | Describes a verification step, such as an email token or backup code | Sending a challenge successfully does not mean the user has passed it |
| `VerificationAttempt` | Records a single submission and check of evidence | The client must not self-report the verification result |
| `RecoveryContext` | A narrowly scoped session context for continuing the flow | This is not implicitly a full login session |
| `RecoveryAuthorization` | Server-issued permission for a specific recovery action | Permission to reset a password does not include removing MFA |
| `RecoveryCompletion` | Outcome of executing the permitted change | Accepting a request does not guarantee the change has completed |

These components may be separate tables, records within the same aggregate, or internal service state. Not every component needs a public endpoint. In particular, there is no need to expose an API for the client to create a `RecoveryAuthorization` directly just because the model includes that resource.

A `RecoveryRequest` may contain internal information such as the following:

```text
id
resolvedAccountId
tenantId
purpose
state
createdAt
expiresAt
policyVersion
version
```

`resolvedAccountId` is the result of the server looking up and binding the account through a valid flow. It is not a field that may be arbitrarily modified from the request body. When no account has been identified or no matching account exists, the system must not fabricate a target account and process it as a real recovery.

`purpose` may represent `PASSWORD_RESET`, `MFA_RECOVERY`, or `AUTHENTICATOR_REENROLLMENT`. Separating purposes prevents verification policies and final actions from being mixed up. The model may split them into distinct request types if each type has a significantly different lifecycle.

## 3. Resource IDs and credentials are two separate concepts

An ID such as `rr_demo_001` is used to locate a request. An email token or a recovery session credential is used to prove authorization according to policy. The API must clearly define which category each value belongs to.

OWASP describes Broken Object Level Authorization when an API accepts an object ID without checking permissions for that specific object. Using UUIDs instead of sequential numbers does not replace authorization checks. [OWASP API1:2023](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

For example, a caller holding a context for `rr_demo_001` must not be able to change the path to `rr_demo_002` to read progress or create a challenge for another request. When accessing a challenge, the server also needs to verify the entire relationship chain:

```text
caller context -> recovery request -> challenge
                     |
                     +-> resolved account + tenant + purpose
```

The minimum checks in the illustrative model include:

1. The context or credential is valid and still active.
2. The context is authorized to access the exact recovery request.
3. The located challenge actually belongs to that request.
4. Neither the request nor the challenge has entered a terminal state that forbids the operation.
5. The invoked action falls within the permissions granted at the current step.

If a design allows continuing recovery merely by knowing `requestId`, then that ID is acting as a credential. In that case, it must be protected as a secret rather than being treated as a bearer token while simultaneously logged widely or placed in tickets as a harmless ID.

## 4. A set of endpoints that reflects the lifecycle accurately

The table below illustrates a browser flow. The recovery context is managed by the server; cookie-based operations require appropriate CSRF protection.

| Illustrative endpoint | Responsibility | Authorization boundary |
| --- | --- | --- |
| `POST /recovery-requests` | Accepts recovery intent | May be public; apply anti-abuse and anti-enumeration controls |
| `POST /recovery-sessions` | Exchanges valid initial evidence for a restricted context | Server verifies the evidence and resolves the corresponding request itself |
| `GET /recovery-requests/{requestId}` | Returns a minimal progress view | Requires a context authorized to read this request |
| `POST /recovery-requests/{requestId}/challenges` | Initiates or sends a policy-permitted verification step | Must not allow the client to arbitrarily choose the secret destination |
| `POST /recovery-requests/{requestId}/challenges/{challengeId}/attempts` | Submits evidence for a challenge | Outcome and attempt budget are managed by the server |
| `POST /recovery-requests/{requestId}/password-resets` | Executes password reset | Requires an active authorization for the exact purpose |
| `POST /recovery-requests/{requestId}/cancellations` | Cancels the request per policy | Requires appropriate cancellation authorization, not just knowing the ID |

In this approach, the initial email challenge is created by the server when the request is accepted. `POST /recovery-sessions` verifies the email token, records the corresponding evidence, and opens a context to continue the flow. Additional challenges appear only if the recovery policy requires them.

The final endpoint for MFA or authenticator re-enrollment requires its own corresponding authorization and schema. Do not use the password reset endpoint as a generic gateway that also accepts `disableMfa: true`.

### Public intake without disclosing accounts

The initial request may look like this:

```http
POST /recovery-requests
Content-Type: application/json

{
  "accountIdentifier": "learner@example.invalid",
  "purpose": "PASSWORD_RESET"
}
```

Illustrative public response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches, recovery instructions will be sent."
}
```

At this step, the design does not return account lists, internal IDs, MFA methods, or stored contact addresses. Do not return `404` specifically for a non-existent email while an existing email receives `202`. OWASP recommends consistent responses and processing times for both existing and non-existing accounts. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

A generic response still needs to be backed by consistent downstream behavior. If the client has a polling API that returns `ACCOUNT_NOT_FOUND`, the discrepancy is merely shifted to another endpoint. If a pre-verification receipt or flow handle is needed, the public model of that handle must also avoid becoming an account enumeration vector.

## 5. A public representation is not an entity copy

An internal recovery record may contain the target account, risk assessment, token digest, and attempt limits. These fields do not need to appear in the response.

Once a context authorized to read is established, a minimal representation may be:

```json
{
  "id": "rr_demo_001",
  "phase": "ADDITIONAL_VERIFICATION_REQUIRED",
  "nextAction": "SUBMIT_RECOVERY_CODE"
}
```

The IDs and values in this lesson are illustrative data. `nextAction` only guides the user interface. The server must still recompute the conditions when the client performs that action, rather than trusting a value echoed back by the client.

Fields that typically need to remain internal include:

```text
resolvedAccountId
riskScore
verificationPolicyDetails
tokenDigest
rawToken
attemptBudget
approvedBy
allowedSecurityChanges
```

Do not serialize the entity and merely hide fields on the frontend. Do not expose a `GET /recovery-requests` endpoint for unverified callers to list requests by email.

OWASP API3 distinguishes between exposing sensitive properties and allowing clients to modify properties they are not authorized to change. Explicitly selecting readable and writable fields is part of property-level authorization. [OWASP API3:2023](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/).

Therefore, the API must not accept a generic patch such as:

```json
{
  "state": "READY",
  "verified": true,
  "resolvedAccountId": "another-account",
  "attemptBudget": 999,
  "allowedSecurityChanges": ["DISABLE_MFA"]
}
```

The client submits evidence or requests an action; the server decides the states and permissions above. Input DTOs should contain only the business fields that the endpoint actually permits. Unknown fields may be rejected per the API contract, and must never be automatically bound onto the entity and persisted.

## 6. States express step-transition conditions

A simple lifecycle for a request can be described as follows:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> VERIFYING: Initial evidence accepted
    VERIFYING --> VERIFYING: Additional evidence required
    VERIFYING --> READY: Policy permits action
    READY --> COMPLETED: Change and authorization consumption succeeded
    PENDING --> EXPIRED
    VERIFYING --> EXPIRED
    READY --> EXPIRED
    PENDING --> CANCELLED
    VERIFYING --> CANCELLED
    READY --> REVOKED
```

The diagram focuses on the primary state transitions. An implementation may add other cancellation or revocation transitions per policy; transitions not drawn must not be assumed to be automatically permitted.

`READY` means the server has granted authorization for a defined action at that point in time. It does not guarantee the authorization remains usable indefinitely. When executing the change, the server must re-evaluate expiration, revocation, account status, and other conditions that may have changed.

One successful challenge does not automatically move every request to `READY`. For example, email evidence might satisfy a password reset policy, but not be sufficient for MFA recovery on a high-risk account. The decision depends on the purpose and system policy.

Attempt budgets must also be bound to the proper scope. If attempts are counted only per newly created challenge, an abuser can repeatedly create challenges to refresh their attempt count. The model must express limits tied to the request, account, method, or request source according to anti-abuse requirements.

## 7. Recovery authorization must be bound to the object and action

An internal `RecoveryAuthorization` may bind:

```text
authorizationId
requestId
resolvedAccountId
tenantId
purpose
allowedAction
audience
expiresAt
consumedAt
policyVersion
```

For example, an authorization for `PASSWORD_RESET` on account A must not be usable to change an email, remove MFA, affect account B, or call an administrative API. Accepting a token with a valid signature is not enough; the API must accept only the exact credential type and exact authorization intended for that endpoint.

If the authorization is represented by a self-contained token, there must still be a way to enforce single-use and revocation per the design. If the authorization is stored entirely server-side, the context credential must map to the exact record and be verified on operation.

At the final endpoint, the account identifier should be derived from the verified binding. The password reset body only needs to accept the data required for the action, such as the new password; it should not include a client-selected `targetUserId`.

Do not return the raw token, new password, or backup codes in the result representation. Supporting result retrieval after a network error is also not a reason to store those secrets in a business response cache.

## 8. Authorization consumption and account changes must be consistent

Two concurrent requests can both observe an unused authorization if the service performs only a “read, check, then update” sequence without concurrency control. That breaks the single-use semantics of the resource.

The following pseudocode illustrates a transaction boundary when all required data resides in the same database:

```text
begin transaction
  lock recovery request and authorization
  require matching account, tenant, purpose and action
  require authorization is active, unexpired and unconsumed
  require request is READY and current policy still permits action
  validate and update the account credential
  mark authorization consumed
  mark recovery request COMPLETED
  record completion and durable follow-up events
commit
```

This is pseudocode for a consistency model, not a password hashing algorithm or a complete transaction implementation. The goal is that only one change is allowed to commit for a single-use authorization; any failure before commit must not leave the authorization and the account in contradictory states.

If updating credentials, revoking sessions, and recording outcomes span different systems, a single local transaction cannot be assumed to cover everything. In that case, an explicit progress and recovery model is needed, such as an operation with an in-progress state alongside durable events and idempotent application mechanisms. Report completion only when the mandatory security conditions of the operation have been satisfied.

Email notifications can be processed asynchronously, but a notification delivery failure must not resurrect a consumed authorization or cause the same recovery to change the password multiple times.

## 9. HTTP status codes and retries must reflect true state

According to HTTP Semantics, `201 Created` indicates a resource was created; `202 Accepted` indicates acceptance while processing is not yet complete. POST does not inherently carry method-level idempotency guarantees. [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html).

In the illustrative design:

- The public recovery intake endpoint may return `202` with a generic message.
- The attempt creation endpoint may return `201` if the attempt record was created, but that status does not mean the evidence was valid; the outcome is still determined by the server.
- The password change endpoint may return `204` upon completion with no response body.
- If the final action is genuinely asynchronous, the response must indicate in-progress processing rather than reporting that the password was already changed successfully.

Losing a response after the server has committed is a different scenario from a token that was never used. The retry design must distinguish those two cases. An application-supported idempotency key can be bound to the context, request, and operation type to safely look up the outcome.

Using the same key with different input must not silently execute as a new command. The input comparison and result storage mechanism must avoid storing plaintext passwords or tokens. Idempotency does not extend an expired authorization and does not replace authorization checks; looking up a previous result also requires an appropriately authorized context.

## 10. API errors are also part of the public model

Problem Details can be used to describe machine-readable errors, without turning errors into a dump of the recovery entity. RFC 9457 highlights the risk of exposing internal information through error details. [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html#section-5).

Example error for a recovery context authorized to receive next-step information:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://accounts.example.invalid/problems/recovery-state-conflict",
  "title": "Cannot perform action at current step",
  "status": 409,
  "detail": "Please continue following the existing recovery instructions."
}
```

The `409` status code here is a contract choice for a state conflict after access control checks; it is not a mandatory response for every recovery error. Prior to verification, an error must not reveal whether an account exists, which MFA type is enrolled, or internal risk outcomes. Distinctions needed for operations can live in controlled audit logs linked by an appropriate correlation ID.

## 11. Signs that a model is granting too much authority

| Error-prone design | Consequence |
| --- | --- |
| A single DTO accepts both email and `verified=true` | The client can influence the verification decision |
| Checking only the request ID and accepting any challenge ID beneath it | Evidence can be mixed across requests |
| Allowing `purpose` to be modified after verification | Evidence for a weak action is reused for a strong action |
| Choosing the challenge destination via a new email in the body | The caller can route evidence to a destination they control |
| Treating a reset token as an ordinary access token in the API | Recovery privileges can expand into other functions |
| Resetting all attempt counters whenever a new challenge is created | The verification budget can be bypassed |
| Recording `COMPLETED` before mandatory security changes finish | The client receives a success status that does not reflect reality |

A sound resource model clarifies the relationship among requests, evidence, permissions, and outcomes. IDs locate the right objects; context and policy determine who may act; scoped authorizations specify which changes may be performed; and state and consistency mechanisms ensure those changes occur only the permitted number of times.
