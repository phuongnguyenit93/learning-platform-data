# Recovery API authorization

## 1. Account recovery still requires authorization

Users turning to recovery can usually no longer sign in through ordinary means. Therefore, some APIs must accept requests from callers without a full login session. That does not mean the entire recovery API is allowed to skip authorization checks.

Two questions must be distinguished:

- **Authentication:** What is the request proving, and with which credential?
- **Authorization:** Given that proof, which operation may the request perform on which account, and at which step?

Knowing an account's email is only enough to request starting the flow in a properly designed system. Possessing a password reset token may permit a narrow operation after the system verifies its validity. It does not implicitly grant permission to delete MFA, register a new passkey, change an email address, or call an administrative API.

**Recovery API authorization** is the binding of authority to continue to the exact account, tenant, purpose, evidence, and current state of a recovery attempt.

The endpoints and values in this lesson are an illustrative model; route names are not a mandatory standard.

## 2. Staged authorization model

The design should use contexts with distinct permissions rather than a generic flag such as `isRecovery=true`.

| Request context | May be permitted | Does not automatically authorize |
| --- | --- | --- |
| No recovery evidence yet | Submit an initiation request per public policy | Reading account information, changing credentials |
| Restricted challenge context | Submit evidence for the specific challenge, request resend within limits | Marking self as verified, changing code destination |
| Recovery authorization requirements met | Execute the exact granted action | Calling arbitrary account APIs |
| Authorization consumed, expired, or revoked | Receive a result indicating it can no longer proceed | Causing new changes |
| Normal login session | Actions permitted by session policy | Bypassing verification requirements for sensitive operations |
| Authorized support personnel | Explicitly assigned support actions | Arbitrarily skipping verification steps or acting across tenants |

A pre-verification challenge context does not yet prove the account owner's identity. It may grant only the operations necessary to complete the challenge. If a secret credential protects this context, that credential must be handled as a secret; do not equate it with a lookup ID.

The general principle is least privilege, deny by default, and per-request authorization checks, as described in the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). Hiding buttons in the UI or forcing users through a specific screen does not replace API checks.

## 3. Public initiation API does not grant account modification authority

An initiation request may look like this:

```http
POST /api/recovery/requests HTTP/1.1
Host: accounts.example
Content-Type: application/json

{
  "identifier": "learner@example.test",
  "purpose": "password_reset"
}
```

The response may use a neutral message:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches, recovery instructions will be sent."
}
```

In this model, receiving `202` does not prove that the account exists, that a challenge has been solved, or that the sender has authority to change the password. The server determines which purposes are supported and which conditions apply to the actual account.

Do not return a token capable of directly changing credentials to a public request merely because the request supplied a valid email. Evidence must be delivered or verified through a policy-approved channel.

The [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) advises avoiding response differences that reveal accounts and using time-limited, single-use tokens. These measures support the recovery flow; whether the final action is permitted still needs to be evaluated separately.

The code delivery channel must be taken from trusted account state or an approved verification workflow. A client-sent `sendTo` parameter must not replace the registered recovery channel on its own.

## 4. Authorization decisions require all bindings

An authorization decision for a credential-changing operation can be expressed as follows:

```text
ALLOW only if:
    credential is valid for the recovery service
    credential maps to this recovery attempt
    attempt belongs to the target account and tenant
    requested action matches the granted purpose
    required evidence is satisfied and still fresh
    workflow state permits this transition
    grant is not expired, consumed, cancelled or revoked
    current account policy still permits the operation
```

A server-side authorization record may carry these attributes:

```text
RecoveryGrant
  grantId
  attemptId
  accountId
  tenantId
  purpose
  allowedAction
  evidenceReferences
  verifiedAt
  expiresAt
  state
  policyVersion
```

This is an illustrative data model, not a standard claim list for every system. The essential point is that the server must have a trusted source for each condition.

An `accountId` in the request must not override the account bound to the grant. Nor does `tenantId` become trustworthy merely because the client placed it in a header. Client-supplied information may be used to select an initial lookup scope, but the final result must be checked against the authenticated context and record.

A grant for the right account with the wrong purpose must still be denied. A grant for the right purpose that has been cancelled also holds no authority, even if its original deadline has not expired.

## 5. Three authorization layers easily overlooked

### 5.1. Object-level authorization

For example, an API accepting `attemptId`:

```text
POST /api/recovery/attempts/{attemptId}/complete
```

If a request carries a credential for recovery attempt A but swaps the path to attempt B, the backend must reject it. Having an unpredictable UUID for `attemptId` does not replace binding checks.

[OWASP API1: Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) describes the risk of accessing unauthorized objects via client-controlled IDs. In recovery, the objects requiring protection include accounts, attempts, challenges, devices, and authentication factors.

Queries and authorization checks must consistently enforce tenant scope. Avoid looking up an attempt by a global ID and inadvertently using the account or policy of a tenant chosen by the request.

### 5.2. Function-level authorization

A credential permitting only `password_reset` must not be able to invoke `mfa_reset`. Adding an `/admin/` path, changing the HTTP method, or calling an older API version must also not expand permissions.

This corresponds to [OWASP API5: Broken Function Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa5-broken-function-level-authorization/). Permissions must be tied to the business action; endpoint names or the fact that an endpoint is unused by the UI do not create a security boundary.

Internal support APIs require dedicated permissions, tenant scoping, and corresponding approval conditions. Do not expose a “force complete recovery” endpoint relying solely on the request arriving from an internal network.

### 5.3. Property-level read and write authorization

Do not bind the entire client JSON directly onto the account entity or recovery record.

Example payload that must be rejected under the strict contract of a password-change endpoint:

```json
{
  "newPassword": "DEMO_NOT_FOR_USE",
  "accountId": "another-account",
  "mfaEnabled": false,
  "role": "ADMIN",
  "verified": true
}
```

The client must not determine `verified`, `role`, or MFA status through an operation intended only for changing a password. Use a request DTO containing only allowed fields; in this design, fields outside the schema are rejected.

Responses also need to select readable fields. A recovery progress API should not serialize the raw entity containing token hashes, verification artifacts, support notes, or lists of authentication factors.

Separating per-property read and write permissions aligns with [OWASP API3: Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/).

## 6. Authority depends on state and evidence freshness

An illustrative flow:

```mermaid
stateDiagram-v2
    [*] --> CHALLENGE_PENDING
    CHALLENGE_PENDING --> EVIDENCE_ACCEPTED: Evidence meets requirements
    EVIDENCE_ACCEPTED --> ACTION_AUTHORIZED: Current policy permits
    ACTION_AUTHORIZED --> COMPLETED: Execute and consume authorization
    CHALLENGE_PENDING --> CLOSED: Expired or cancelled
    EVIDENCE_ACCEPTED --> CLOSED: Expired or revoked
    ACTION_AUTHORIZED --> CLOSED: Expired or revoked
    COMPLETED --> [*]
    CLOSED --> [*]
```

The completion API must not accept a request merely because the client sent `step=complete` or because a prior verification request succeeded. The server must read the current state of the exact attempt and its bound evidence.

Evidence is also scoped. Successfully verifying an email challenge for attempt A does not verify attempt B. An old approval may no longer suffice if the account was recently flagged for an incident or policy requires a higher assurance level.

For MFA and passkeys, authority to initiate a recovery step must be separated from authority to replace an authentication method. [OWASP on MFA recovery](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa) emphasizes that recovery must not create a bypass for account takeover and that method selection depends on context.

Therefore, do not use a global rule such as “once email is verified, all factors may be removed.” Policy must specify which evidence is sufficient for each action. If the user has lost their current method, the system applies the designed alternative recovery path; it does not silently drop assurance requirements.

## 7. Recovery credentials must have a distinct scope

Either opaque tokens or integrity-protected tokens such as JWTs can be used. Packaging format alone does not produce a sound authorization model.

With opaque tokens, the backend looks up the corresponding grant record and checks its state. With JWTs, beyond verifying the signature against trusted configuration, it is necessary to validate issuer, audience, expiration, and applicable profile. See [OWASP REST Security on JWT](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html#jwt).

System-specific bindings such as purpose, tenant, and attempt must still be enforced. A valid signature does not mean the token can be used on any endpoint.

Several principles in this design:

- Recovery credentials have an audience and permissions distinct from application access sessions.
- Login tokens must not automatically become recovery grants merely because they describe the same account.
- Tokens from another environment or service must not be accepted due to an overly broad shared verifier.
- Expiration, consumption, or revocation is checked against the appropriate state source.
- After completion, do not continue using the recovery credential to access the profile.

In particular, an unexpired JWT does not itself reflect whether a grant has been revoked or already used. If an action must be single-use, the system still needs an appropriate tracking and consumption mechanism.

A request performing a narrow operation may look like:

```http
POST /api/recovery/password-reset HTTP/1.1
Host: accounts.example
Authorization: Bearer DEMO_RECOVERY_GRANT_NOT_VALID
Content-Type: application/json

{
  "newPassword": "DEMO_NOT_FOR_USE"
}
```

The backend retrieves the target account from the authenticated grant. The payload does not need an `accountId` to select an arbitrary account.

## 8. Authorization checks and state changes must avoid race conditions

The following processing pattern has a dangerous gap:

```text
read grant as unused
authorize request
update account
mark grant consumed
```

If two requests simultaneously read `unused`, both can proceed before the grant is consumed. Checking authorization once in middleware is insufficient to resolve contention at write time.

Pseudocode when data resides within the same transaction boundary:

```text
validate request schema and credential format
validate candidate password against password policy
prepare password hash without logging raw password

begin transaction
    lock recovery attempt and grant in a consistent order
    load target account in the same tenant scope

    authorize PASSWORD_RESET against current state and current time
    require grant is active and not consumed
    require evidence and account policy still permit this action

    update password hash
    mark grant consumed
    mark attempt completed
    record audit event and required follow-up work
commit transaction

return a minimal completion response
```

Checks can be performed before the transaction to fail fast, but the single-use authorization condition must be re-confirmed at the write point. Locking or conditional versioned updates can be used; the requirement is that no two unintended executions succeed.

If changes span multiple services, do not assume a single local database transaction covers every system. States, events, and retry handling must be designed so that re-sent commands do not create additional grants or complete multiple times.

`Idempotency-Key` only supports handling repeated requests under a designed contract. It is not a credential. Reading back a previous result also requires proper authorization and must not cause an already-consumed action to execute a second time.

## 9. Enforce at the backend, even when a gateway exists

A responsibility structure may look like:

| Component | Responsibility |
| --- | --- |
| Gateway or ingress layer | TLS, request limiting, stripping forged headers, credential authentication per architecture |
| API layer | Request contract, credential types, and actions accepted by the endpoint |
| Recovery business layer | Account/tenant/attempt/purpose binding, evidence, and state transitions |
| Data layer | Properly scoped queries, concurrency guarantees, and grant consumption |
| Audit and post-operation orchestration | Recording decisions, notifications, and session handling per policy |

If the system passes context via internal headers, a clear trust boundary is required. An `X-Recovery-Verified: true` header from the Internet must not be accepted as evidence. The gateway must strip client-supplied values, and the backend must accept context only over authenticated channels or mechanisms.

Do not protect only the web controller while leaving mobile APIs, GraphQL mutations, legacy endpoints, or background jobs invoking the same business logic without checks. Sensitive actions must pass through the same applicable business policy.

Rate limits, CAPTCHA, CORS, and CSRF solve different problems. They do not replace authorization bindings on the account and purpose. For recovery sessions using browser-sent cookies, appropriate CSRF protection is required; for client-attached bearer tokens, token protection and full authorization still apply.

## 10. Returning results and recording audit trails safely

At the public step, minimize differences that expose account existence. Once authorized to view an attempt, the API should return only the data needed for the current step.

Do not use responses to supply unauthorized callers with detailed lists of emails, phone numbers, passkeys, or reasons why an account was flagged for risk. Internal error codes meant for operations need not be returned verbatim to the client.

At the same time, the system needs to understand why a decision was denied. Audits can record:

```json
{
  "event": "recovery_authorization_decision",
  "requestId": "demo-request-38",
  "attemptId": "demo-attempt-72",
  "action": "PASSWORD_RESET",
  "decision": "DENY",
  "reasonCode": "PURPOSE_MISMATCH"
}
```

The example above contains no valuable credentials. In real deployments, identifiers and audit data must also be access-restricted, kept within tenant scope, and governed by retention policies.

Do not log new passwords, OTPs, tokens, or recovery cookies. Maintaining comprehensive audits does not justify capturing entire sensitive request bodies.

When recovery completes, close the recovery authorization and apply the corresponding login session, notification, or follow-up verification policies. Do not automatically upgrade a narrow grant into a full login session merely for navigation convenience.

## 11. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| Recovery APIs accept unauthenticated callers so every endpoint is public | Only specific operations are intentionally public; changing credentials requires corresponding authorization |
| An unpredictable UUID is enough to protect an attempt | Relationship checks with the credential, account, and tenant are still required |
| A token with a valid signature can perform every step | Audience, purpose, state, and action must match |
| The UI already verified it, so the completion API does not need to re-read state | Clients can call directly, skip steps, or replay requests |
| Permission to change the password grants permission to remove MFA | Each action has its own requirements and grant |
| An internal header that looks trustworthy is enough | The source of the context must be authenticated and protected against spoofing |
| One authorize check at the start of a request enforces single-use tokens | Atomicity is required at the moment of change and grant consumption |

A sound authorization decision is explainable: which credential permits which action, on which account and tenant, supported by which evidence, in which state it may continue, and when that authority ends. Recovery APIs must enforce these bindings on the server throughout the recovery flow.
