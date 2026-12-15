# Binding token to transaction

## 1. Binding a token to a recovery transaction

In account recovery, a token should not carry a generic meaning of "user verified." It must specify which recovery attempt, which account, and which action this proof was issued for. Binding token to transaction means storing and verifying that relationship on the server before allowing step transitions or security-sensitive changes.

For example, the same account might simultaneously have a password reset request `R1` and an MFA recovery request `R2`. The user receives token `T1` for `R1`. Even if `T1` is valid and unexpired, the system must not use it to complete `R2`, change a recovery address, or enroll a new passkey outside the authorized scope.

OWASP emphasizes enforcing transaction authorization on the server, protecting transaction data from tampering, and verifying authorization before execution. This article applies those principles to account recovery; the data fields and states below form an illustrative model. [Source: OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 2. Distinguishing business transactions from database transactions

The word "transaction" has two meanings that must be kept separate:

| Concept | Example | Lifetime |
| --- | --- | --- |
| Business recovery transaction | Request `R1` authorizing password reset for account A | Can span several minutes across multiple HTTP requests |
| Database transaction | Block updating the password and marking the token consumed | Short, scoped to a single processing step |

A token is bound to a business transaction via server-managed identifiers and context. A database transaction ensures that permission checks and consumption occur atomically. Simply adding `@Transactional` to a method does not automatically create a business binding between a token and a recovery request.

Do not hold a database transaction open while waiting for the user to read an email, enter a password, or submit verification documents. Persist progress as durable data, then re-verify at each sensitive operation.

## 3. Risks when a token is only checked as "valid or invalid"

An implementation lacking binding often looks like:

```text
if verifyToken(input.token):
    resetPassword(input.accountId, input.newPassword)
```

Here, the token may be valid for A while `accountId` in the request is B. The endpoint is using the verification result of one target to authorize modifying another target.

Another bug still occurs when two requests belong to the same account: the backend stores `verified = true` in a shared session after verifying `R1`'s token, and then lets any recovery endpoint proceed. A caller can switch from password reset to MFA recovery, or apply old proof to a request with a new purpose.

Proper binding must answer all of the following simultaneously:

- Does the token belong to the exact recovery transaction being processed?
- Does that transaction belong to the exact account and tenant?
- Does this proof authorize the exact purpose and current step?
- Are the intent version, generation, expiration, and state still valid?
- Does the final security decision use the exact context that was checked?

Unpredictable identifiers help reduce enumeration, but they do not replace object-level authorization checks. [Source: OWASP IDOR Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html).

## 4. Data model for server-side binding

Two separate records can be used: the recovery transaction and the transaction's token.

| Object | Illustrative fields |
| --- | --- |
| `RecoveryTransaction` | `id`, `tenant_id`, `account_id`, `purpose`, `intent_version`, `state`, `expires_at`, `version` |
| `RecoveryToken` | `id`, `token_digest`, `transaction_id`, `intent_version`, `generation`, `allowed_step`, `expires_at`, `status` |

`transaction_id` is a workflow identifier, not a secret sufficient to grant permission. `token_digest` is the verifier for the secret string the user receives. Do not use `transaction_id`, email, or an auto-incrementing sequence number in place of a secret token.

Example server-side data:

```yaml
transaction:
  id: recovery_R1
  tenant_id: tenant_alpha
  account_id: account_A
  purpose: PASSWORD_RESET
  intent_version: 1
  state: AWAITING_EMAIL_PROOF
  expires_at: '2026-11-23T10:20:00Z'

token:
  id: token_T1
  transaction_id: recovery_R1
  intent_version: 1
  generation: 2
  allowed_step: SUBMIT_NEW_PASSWORD
  status: ISSUED
  expires_at: '2026-11-23T10:15:00Z'
```

The example intentionally omits the raw token or digest. Timestamps are for illustration only, not a recommended TTL for every system.

In multi-tenant systems, foreign keys and queries must preserve tenant scope. If `account_id` or `purpose` is denormalized onto the token table for fast lookup, there must be a way to keep it consistent with the source transaction. Conflicting duplicated data must not be resolved by picking the value from the request.

## 5. Establishing the binding before sending the token

An illustrative issuance flow:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Recovery API
    participant D as Data Store
    participant C as Established Channel
    U->>A: Request password recovery
    A->>A: Determine account, tenant, and purpose per policy
    A->>D: Persist transaction R1 and token T1 bound to R1
    D-->>A: Commit succeeded
    A->>C: Send link containing token T1
    C-->>U: Receive recovery link
```

The server creates the transaction and binds the token to it before the token can be used. The token's purpose and permissions are determined by the endpoint and server policy. Callers cannot append `purpose=MFA_RECOVERY` or `skipVerification=true` to alter verification requirements.

The token delivery channel must be selected according to established recovery policy. A new email address entered by an unverified user does not automatically become a trusted destination for receiving an authorization token for the account.

If asynchronous delivery is required, the delivery mechanism must tolerate retries and protect secrets in pending delivery queues. Do not put raw tokens into operational logs or routine events merely for convenient issuance tracking.

OWASP requires recovery tokens to be bound to a single user, stored securely, single-use, and appropriately time-limited. Additional binding to the transaction further narrows the usage scope in this design. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#general-security-practices).

## 6. Endpoints must derive the modification target from verified context

A request might look like:

```http
POST /recovery/recovery_R1/password
Content-Type: application/json

{
  "token": "<recovery-token>",
  "newPassword": "<new-password>"
}
```

The client-supplied path `recovery_R1` remains untrusted data. The server uses it to locate the transaction, and then must prove that the token belongs to this exact transaction. Knowing the ID or opening the right URL is not enough to establish permission.

There is no need to accept `accountId` from the body to pick the account whose password is changed. The target account is taken from the verified transaction. If the protocol echoes back an account or tenant ID, treat them strictly as values to verify against; do not use them to override the source context.

An illustrative acceptance condition:

```text
token.transaction_id == transaction.id
AND token.intent_version == transaction.intent_version
AND token.generation is accepted by the transaction's issuance policy
AND transaction.tenant_id == trusted_tenant_context
AND transaction.purpose == PASSWORD_RESET
AND token.allowed_step == SUBMIT_NEW_PASSWORD
AND transaction.state == AWAITING_EMAIL_PROOF
AND token.status == ISSUED
AND now < token.expires_at
AND now < transaction.expires_at
AND required_recovery_evidence_is_satisfied
```

The generation condition depends on policy: the system may allow only the latest token to work or keep multiple tokens valid within a controlled window. This must be explicitly chosen and enforced, rather than letting each endpoint apply a different rule.

The tenant context must be determined through routing configuration or a server-verified mechanism. A client-declared header or body field does not become a trusted source merely because it is named `tenantId`.

## 7. Checking and executing within the same atomic decision

The pseudocode below illustrates an approach that uses the token to complete password reset directly. The helpers represent a business contract, not a specific library:

```text
validate_request_shape_and_password_policy(input)
prepared_password_hash = hash_password(input.newPassword)

begin database transaction
    recovery = lock_recovery(input.transactionId, trustedTenant)
    token = lock_token_for(recovery.id, digest(input.token))

    if either record is missing:
        rollback; return GENERIC_FAILURE

    decision_time = authoritative_time_after_locks()

    require_matching_binding(token, recovery)
    require_purpose_and_step(recovery, token, PASSWORD_RESET)
    require_active_states_and_deadlines(recovery, token, decision_time)
    require_current_recovery_policy_and_evidence(recovery)

    update_password(recovery.account_id, prepared_password_hash)
    mark_token_consumed(token.id)
    mark_recovery_completed(recovery.id)
    invalidate_other_credentials_as_required_by_policy(recovery)
    insert_audit_and_notification_outbox(recovery.id)
commit

return PASSWORD_RESET_COMPLETED
```

The pseudocode assumes that the authorization decision records and password can be updated in the same transactional store. If any `require` condition fails, roll back and return a non-disclosing result. Do not continue executing after recording a binding error.

Password hashing can be performed before acquiring locks to shorten the transaction, though hashing is not yet authorization to modify the account. After acquiring locks, relevant policies, account state, and all active bindings must still be re-verified. Rate and resource limits must be placed ahead of this CPU-intensive operation.

If additional accounts or security objects must be locked, all related flows need a consistent lock order. Request cancellation, token resend, intent change, and recovery completion must all adhere to the same locking protocol or conditional versioning.

In an architecture where the password service resides in another system, a local database transaction cannot span network calls. Durable execution permissions bound to the transaction, intermediate states, and idempotent remote operations must be designed; do not assume a local annotation provides cross-service atomicity.

## 8. Intent binding and handling data mutations

Checking only `transaction_id` is still insufficient if transaction contents can be modified after a token is issued. For example, a transaction initially meant only for password reset might later have its `purpose` changed to MFA removal while keeping the same ID.

One way to handle this is to keep authorization-determining fields immutable after verification starts:

| Data | Handling when changed |
| --- | --- |
| Account or tenant | Create a separate transaction; do not transfer tokens to a new subject |
| Recovery purpose | Create a new intent and require corresponding proof |
| Scope of replaceable factors | Increment intent version and invalidate obsolete proofs |
| Notification target or sensitive evidence | Re-evaluate policy; do not trust client-modified values |
| Resend for the same intent | Apply the published generation policy |

`intent_version` describes the security intent version. It differs from `version` used for optimistic concurrency control, because updates like attempt count or last-read timestamp do not necessarily alter intent. A token must be bound to the matching intent version, not merely an arbitrary row version number.

The system can also store a fingerprint of the canonicalized intent dataset to detect changes. The field set, encoding scheme, and data source must be explicit; do not arbitrarily hash client JSON and treat it as authorized proof.

Do not include new passwords, recovery codes, or identity documents in public fingerprints, tokens, or logs. For standard password reset, the token can authorize choosing a new password for the right account; it does not need to contain the future password value. Password policy is still enforced when the user submits the new value.

## 9. Multi-step flows and temporary recovery grants

Some flows exchange a single-use token for a temporary recovery grant so the user can perform the next step. In that case, the binding must carry over into the grant:

```text
Email token T1
  → verify exact R1, exact intent, exact step
  → consume T1 and issue grant G1 atomically
  → G1 permits only the next step of R1
```

The grant must carry or reference `transaction_id`, account, tenant, purpose, allowed step, intent version, and expiration. Storing `recoveryVerified=true` in a general-purpose session removes most of these constraints.

Endpoints accepting the grant must still read the current transaction state, check for cancellation, and enforce time limits. It must be specified whether the grant has its own deadline or is bounded by the original transaction's deadline; do not accidentally extend permissions by repeatedly exchanging tokens across steps.

A restricted-privilege recovery session must not automatically become a full login session. For password reset flows, OWASP recommends having the user log in through the normal mechanism after completion, avoiding automatic login due to session complications. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password).

If a cookie is used for the recovery grant, state-changing request protections must match that cookie, including CSRF protection. Binding a token to a transaction does not automatically eliminate all browser-based attacks.

## 10. Two tabs, resends, and concurrent requests

| Scenario | Required behavior |
| --- | --- |
| Tab A opens `R1`, Tab B opens `R2` | Token or grant of R1 does not apply to R2 |
| Client changes transaction ID in URL | Verify token–transaction relationship and reject on mismatch |
| Token matches transaction but wrong endpoint | Verify `purpose` and `allowed_step` |
| Resending token for the same transaction | Obsolete older generations per explicit policy, not based on email arrival order |
| Canceling transaction while token is unexpired | Transaction state blocks associated tokens and grants |
| Two requests using the same token | Only one state transition and one business effect are committed |
| Client retries after losing success response | Do not repeat the security change with the same token |

Binding restricts a token to the exact transaction; single-use prevents replay within that same transaction. The two mechanisms complement each other. A token tightly bound to `R1` that can be reused multiple times can still cause unintended password changes.

If idempotency keys are supported, the key must be bound to the transaction, action, and appropriate authorization context. It does not replace the token and must not allow someone who only knows the key to read back sensitive data from a prior run. A retry response may only confirm completion status within the permitted scope.

## 11. Scope of protection and remaining limits

Transaction binding helps prevent taking a valid token from one request and using it for another request. It does not prevent a stolen bearer token from being used in the very transaction it was issued for. Delivery channel protection, HTTPS, avoiding token leakage in logs or third-party content, and abuse monitoring are still necessary.

Binding to a browser or device is a separate decision. Requiring the initiating browser and the email-opening browser to match can prevent users who lost a device from recovering. Allowing device switching requires a well-designed continuation protocol that preserves the subject and purpose. IP or User-Agent should not be treated as cryptographic proof of token ownership.

For MFA and passkeys, an email token bound to the right transaction does not automatically elevate verification assurance. Allowing removal of an old factor or enrollment of a new factor must rely on recovery policy, additional proof, and account risk. Technical binding does not validate an overly weak verification policy.

If a signed structured token is used instead of an opaque token, the transaction, subject, purpose, and expiration fields must reside inside the protected portion and be verified. A valid signature still does not prove the transaction has not been canceled or the token has not been used; those requirements generally need server state or an equivalent mechanism.

## 12. Responses and audit trail

Public responses should avoid disclosing which account or transaction a token is valid for when binding fails. A message like "Recovery request can no longer be used. Please start over." may be used. In a sufficiently verified flow, the UI may provide appropriate continuation guidance without exposing secrets.

Internally, causes must be distinguished for investigation:

- Token or transaction not found in the proper scope.
- Token does not match the transaction or intent version.
- Wrong purpose, wrong step, or insufficient additional proof.
- Transaction canceled, completed, expired, or token already consumed.
- Concurrency conflict, state-read error, or commit failure.

Do not mark another transaction's token as consumed simply because a request paired the wrong token with an ID. Attempt counters and rate limits must be scoped appropriately to prevent guessing without giving outsiders a way to arbitrarily lock accounts.

Audits may record internal transaction ID, internal token ID, processing step, outcome, intent version, and a controlled correlation ID. Do not log raw tokens, digests, new passwords, or URLs containing secrets. Audit viewing permissions must account for the fact that recovery identifiers and history are also sensitive data.

In the R1/R2 example, the right outcome is that T1 can only grant authority under R1's contract; successful verification does not grant general authority over R2 or the entire account. The final endpoint must use the exact verified account, purpose, and state when applying the change.
