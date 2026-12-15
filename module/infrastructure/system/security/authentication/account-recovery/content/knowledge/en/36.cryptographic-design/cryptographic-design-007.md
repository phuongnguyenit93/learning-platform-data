# Cryptographic failure handling: handling cryptographic errors in account recovery

## 1. Cryptographic failure is an access-control decision branch

In an account recovery flow, cryptography protects proofs that can lead to resetting a password, replacing MFA, or registering a new passkey. A valid signature is not enough by itself to grant access; even more critically, when a signature cannot be verified, the system must never treat it as valid proof.

**Cryptographic failure handling** is the design of system behavior when cryptographic material cannot be reliably generated, verified, or used. This behavior includes deciding which step to halt, what state to preserve, which message to return, whether retries are allowed, and what operations must investigate.

For example, the KMS key management service times out right while verifying a recovery token. Two handling approaches produce completely different levels of security:

- Allowing the password reset to proceed on the assumption this is merely an infrastructure error: an availability incident becomes an authentication bypass.
- Pausing credential changes, preserving account state, and instructing the user to retry: access still requires verified proof.

This article focuses on failure branches in the account recovery module. The diagrams, state names, error codes, and policies illustrated below form a reference design; they must be adapted to the real risk model and deployment architecture.

## 2. Invariants that must still hold during errors

Before naming exceptions or choosing HTTP status codes, define the business invariants:

1. Never change a password, MFA, passkey, or recovery address if required proof has not been successfully verified.
2. Infrastructure failures never increase the trust level of a request.
3. A single-use token must never complete two independent operations, even when two requests run concurrently.
4. An already committed operation must never execute again merely because the client did not receive the response.
5. Errors never expose tokens, keys, passwords, backup codes, or information that helps distinguish existing accounts.
6. When recovery invalidates old sessions, the new authentication state and session-invalidation mechanism must be consistent before granting subsequent access.

This is the meaning of **fail closed** at the authorization boundary: without a reliable verification result, do not execute the action requiring that result. It does not mean permanently locking accounts, wiping all proofs, or halting the entire system whenever an auxiliary service errors.

A failure sending a notification email after recovery has already committed can be handled via a retry queue. A failure verifying a MAC before replacing MFA must block that change. The two steps play different security roles and cannot share a blanket "continue on error" policy.

## 3. Classify errors before choosing handling

Do not lump every situation into `INVALID_TOKEN`. Externally, a generic message can be shown, while internally enough detail is needed for accurate handling.

| Category | Example | Decision on recovery privilege | Internal action |
| --- | --- | --- | --- |
| Invalid input | Oversized token, malformed Base64, missing envelope fields | Grant no access | Block early with size limits and strict parsers |
| Invalid proof | Wrong MAC, wrong signature, wrong AEAD tag | Grant no access | Record sanitized verification failure |
| Unmet business constraint | Token expired, already used, wrong purpose, or wrong account | Grant no access | Retain detailed reason in internal processing flow |
| Dependency temporarily unavailable | KMS timeout, HSM busy, unable to read token state | Grant no access at the dependent step | Bounded retry or ask the user to return later |
| Misconfiguration or deployment error | Unable to load required key, unsupported algorithm | Grant no access | Alert and prevent affected instances from serving that branch |
| Suspected security incident | Compromised key, nonce reuse, invalid key material provenance | Discontinue use of the affected trust path | Isolate, revoke, and investigate per scope |
| Unknown write outcome | Connection lost right after password-change commit | Do not assume the operation failed | Read stored operation state before deciding to retry |

MAC stands for message authentication code. AEAD stands for authenticated encryption with associated data. In both cases, an authenticity check failure means the data is untrusted; never take provisionally decrypted bytes and continue processing.

An expired token is a business outcome, not evidence that KMS is broken. Conversely, an unresponsive KMS does not prove the token is invalid. Separating the two avoids both wrongly blocking users and overlooking infrastructure incidents.

## 4. Handling errors at each cryptographic stage

### 4.1. When generating tokens or backup codes

OWASP requires recovery tokens to be generated using a cryptographically secure random source, sufficiently unpredictable, stored securely, time-limited, and single-use. These are foundational properties of recovery proofs. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

If the secure randomness source or token-creation step reports an error:

- Do not substitute the current timestamp, sequence numbers, ordinary random functions, or fixed tokens.
- Do not shorten the token to avoid storage errors or transport limits.
- Do not return "created successfully" if the token has not been durably stored as designed.
- Do not place an unrecorded token into an email or SMS hoping the save step will succeed later.

For high-entropy random tokens, a design may store only a digest for lookup and comparison. This differs from short OTP codes: a small value space still permits offline guessing of a plain digest if data is exposed. Protecting short codes must consider secret keys, attempt limits, and the risk model rather than mechanically copying long-token storage.

When passing a token to an email sender, design for the secret copy inside the queue as well. Secrecy can be maintained via an encrypted payload with short retention and restricted read access. Never write plaintext tokens into a general-purpose outbox and assume storing only digests in the token table protects the whole system.

### 4.2. When verifying MACs, signatures, or structured tokens

The processing flow should cleanly separate three layers:

1. Validate input size and structure.
2. Perform cryptographic checks using trusted configured algorithms and key sources.
3. Validate bindings such as purpose, account, tenant, expiration, credential version, and single-use state.

A `kid` field or algorithm name inside a token is sender-supplied data until verified against policy. Never use it as a file path, arbitrary key-download URL, or trigger to enable a weaker algorithm.

If a signature is valid yet the token is meant for "email confirmation", that token must not be used to "replace MFA". If the token has the right purpose yet belongs to a different tenant, it must still be rejected. Cryptography verifies a message's integrity; application policy decides whether that message carries authority for the specific action.

In particular, avoid the following handling pattern:

```text
try verifying token
if exception:
    read unverified payload
    extract accountId from payload
    continue reset to avoid disrupting the user
```

An exception may come from tampered input, a wrong key, or an unavailable service. None of those causes makes the payload trustworthy.

### 4.3. When decrypting recovery data

If evidence records or handoff details are protected with AEAD, the application may use plaintext only after the library reports successful authentication. Wrong tags, truncated data, or mismatched associated data must halt processing of that record.

Associated data can bind tenant, record type, or format version. Changing how associated data is constructed without version management can cause the system to lose the ability to read valid data. In that event, restore configuration or perform controlled migration rather than disabling tag verification.

With mechanisms requiring a unique nonce per key, suspected nonce reuse is a signal to review the security of the entire associated dataset. Do not merely catch an exception on one request and keep encrypting with a counter that may have rolled back.

### 4.4. When hashing a new password

If the password-hashing library or trusted parameter source fails to operate, never store plaintext passwords, never temporarily switch to a fast hash, and never mark recovery complete.

When preparing new credentials, complete failable steps before the state-mutating transaction, then re-verify critical conditions inside the transaction. This shortens database lock duration while still preventing a proof that expired or was revoked during the wait from being used to commit.

OWASP emphasizes selecting data-protection architectures and managing key lifecycles, including generation, distribution, replacement, and retirement. Applying those principles to the recovery flow in this article represents design decisions derived from them. [Source: OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html).

## 5. Designing state so errors create no shortcuts

Recovery progress can be modeled as follows:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PROOF_ISSUED: proof created and stored successfully
    PROOF_ISSUED --> PROOF_VERIFIED: cryptographic and binding checks passed
    PROOF_VERIFIED --> COMMITTED: transaction completed change
    PROOF_ISSUED --> REJECTED: invalid proof
    PROOF_VERIFIED --> REJECTED: final conditions no longer met
    PROOF_ISSUED --> TEMPORARILY_UNAVAILABLE: required dependency failed
    TEMPORARILY_UNAVAILABLE --> PROOF_ISSUED: retry while still valid
    COMMITTED --> [*]
    REJECTED --> [*]
```

The diagram shows logical states; storing each state as a literal column is not mandatory. `PROOF_VERIFIED` is also not automatically a privilege reusable across arbitrary requests. If an application persists verification results across multiple screens, bind them to the exact recovery session, operation, account, and a short lifetime.

A temporarily unavailable state must never automatically refresh TTL. A token expiring while KMS is down must still be handled under expiration policy once the system recovers. Extending lifetimes for all tokens is a security policy change, not a technical retry action.

Do not consume a token merely when the user opens a URL. Email link scanners or reopening a browser tab can trigger unintended requests. Consumption belongs to the properly protected change-confirmation action, not a passive page load.

## 6. Single-use, atomicity, and unknown outcomes

### 6.1. Two concurrent requests

If the flow is "read valid token, change password, mark as used" across three operations without atomic constraints, two requests can both pass the read step.

A reference model uses a database transaction to combine:

- Checking and transitioning the token from unused to used via a race-safe condition.
- Updating the account credential against an expected version.
- Incrementing the session-revocation version or writing mandatory session-invalidation state.
- Recording the operation outcome and notification event into an outbox.

If any required step fails, the transaction must roll back. For components outside the same database, do not assume cross-service atomicity; explicit coordination and a clear authorization boundary are needed.

Conceptual SQL example for claiming token usage:

```sql
UPDATE recovery_token
SET used_at = :now,
    operation_id = :operation_id
WHERE token_id = :token_id
  AND account_id = :account_id
  AND purpose = :purpose
  AND used_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > :now
  AND credential_version = :expected_version;
```

The statement must affect exactly one row inside the transaction containing the account mutation. Those conditions do not replace verifying the token secret. `token_id` may merely be a public lookup identifier; knowing it does not equal possessing the proof.

If updating the credential fails after this statement, rollback must also revert marking the token used. If steps run across two separate datastores, this single SQL snippet is no longer sufficient to uphold the invariant.

### 6.2. Commit succeeded but response was lost

Suppose the database committed the new password and marked the token used, yet the connection to the application dropped before receiving the result. Returning a definitive "nothing changed" message is wrong; immediately creating a new reset operation can cause duplicate effects.

Distinguish:

| Internal outcome | What is known | Handling |
| --- | --- | --- |
| `NOT_COMMITTED` | Evidence exists that the transaction did not commit | Can retry per policy |
| `COMMITTED` | Durable outcome has been read back | Return the stored outcome; do not redo |
| `OUTCOME_UNKNOWN` | Whether the transaction committed is undetermined | Query/reconcile via operation identifier |

An idempotency identifier is only useful if the outcome is durably stored and bound to the same account, recovery session, and request intent. Never allow one key to be reused to change to a different password or authentication factor. Never store plaintext passwords in idempotency records; mechanisms detecting differing requests must also avoid creating another store where passwords can be easily probed.

An outcome-lookup endpoint must never become a public account-lookup endpoint. It still requires appropriate recovery-session authorization and returns minimal information.

## 7. Illustrating the error-handling boundary

The pseudocode below emphasizes decision ordering; the functions are abstract components, not built-in Java APIs:

```text
completeRecovery(request):
    boundedInput = parseWithLimits(request)
    context = requireRecoveryContext(boundedInput)

    previous = findAuthorizedOperationResult(context, request.operationId)
    if previous exists:
        requireSameOperationIntent(previous, request)
        return previous.publicResult

    try:
        proof = verifyCryptographyAndBindings(
            boundedInput.token,
            context.account,
            context.purpose
        )
        preparedCredential = prepareCredential(request.newCredential)
    catch RejectedProof:
        recordSanitizedRejection()
        return genericProofRejected()
    catch RequiredDependencyUnavailable:
        recordDependencyFailure()
        return temporarilyUnavailable()
    catch UnexpectedFailure:
        recordSanitizedUnexpectedFailure()
        return genericFailure()

    try:
        result = transaction:
            requireCurrentRecoveryPolicy(context)
            requireProofStillCurrent(proof)
            claimUnusedProofConditionally(proof)
            changeCredentialWithExpectedVersion(preparedCredential)
            persistSessionInvalidationBoundary(context.account)
            saveOperationResult(context, request.operationId)
            appendNotificationOutboxWithoutPlaintextSecrets()
        return result.publicResult
    catch CommitOutcomeUnknown:
        return reconcileOrReturnPending(context, request.operationId)
    catch ConditionalConflict:
        return resolveAlreadyCompletedOrReject(context, request.operationId)
    catch KnownRolledBackFailure:
        return temporarilyUnavailable()
```

The crucial point is that every verification error branch terminates before privilege mutation. Moreover, `requireProofStillCurrent` does not merely check the signature again: it must verify conditions that may have changed, such as token revocation, recovery-session cancellation, or an incremented credential version.

Looking up prior results must check authorization before returning the outcome. A completed-operation record can handle retries for a consumed token, yet never turns a consumed token into permission to mutate credentials a second time.

If the system's sessions use caches or multiple regions, merely writing a revocation event and immediately issuing a full session can leave a window for old sessions. The design must clarify where the authentication service checks the revocation version and whether access may be granted when that state cannot be read.

## 8. External responses and internal details

OWASP recommends error handlers return generic responses for unexpected errors while keeping necessary details server-side. In recovery flows, this principle avoids leaking stack traces, key structures, or sensitive distinctions through messages. [Source: OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html).

A reference mapping:

| Situation | User message | Internal details |
| --- | --- | --- |
| Request to send recovery instructions | "If the information matches, you will receive instructions." | Access-controlled processing result |
| Token wrong, expired, used, or failed binding | "This link is no longer available. Please request new instructions." | Distinct reason code for investigation |
| Recovery dependency failing system-wide | "Temporarily unable to complete. Please try again later." | Dependency, error class, time window |
| Commit outcome undetermined | "Your request is being confirmed. Please check status." | Operation ID and reconciliation state |

Not every case must use the same HTTP status code. What must be protected is sensitive information inferable from overall behavior: content, status, headers, response times, and differences across branches.

For example, if the system calls KMS only after finding an account and returns `503` specifically on that branch, KMS errors could help enumerate accounts. Token issuance can be moved to asynchronous processing, or endpoint-wide unavailability policies can be applied before branching by account. Simply adding random delays does not prove timing leakage channels have been eliminated.

Logs must also be structured. A useful event might look like:

```json
{
  "event": "recovery_crypto_dependency_unavailable",
  "stage": "verify_proof",
  "dependency": "approved_key_service",
  "failure_class": "timeout",
  "request_correlation_id": "server-generated-id",
  "decision": "no_credential_change"
}
```

Never log raw tokens, query strings containing tokens, plaintext profiles, new passwords, secret keys, or entire requests. Exception messages from libraries or KMS must also be sanitized before entering logs or error-tracking systems. Correlation IDs should be server-generated or format-validated rather than copying arbitrary inputs.

## 9. KMS failures, key replacement, and service recovery

### 9.1. High availability must preserve trust policies

When KMS or HSM fails, fallbacks may exist if pre-designed and pre-approved, such as failing over to another serving endpoint of the same key service with equivalent policy.

Never call the following behaviors safe failover:

- Using a hardcoded key when the primary key cannot be fetched.
- Skipping MAC or signature verification to maintain success rates.
- Accepting unsigned tokens or algorithms outside the allowlist.
- Fetching keys from a token-supplied URL.
- Using a key revoked for suspected compromise to "rescue" pending requests.

If key caching exists, clearly specify which key types are cached, usage permissions, cache lifetime, and ability to receive revocations. Caching public keys for signature verification differs from exporting secret keys from an HSM. Never assume a cache mechanism reasonable for one key type suits all other key types.

### 9.2. An unknown `kid` does not mean the key store is broken

A `kid` outside the accepted key set can simply be invalid input. There is no need to call the key store endlessly for every unknown value. Conversely, when an instance fails to load the required key set under trusted configuration, that is an operational failure.

If key refresh is permitted for rotation, rate-limit refresh frequency, coalesce duplicate refreshes, and query only configured sources. These limits both protect infrastructure and prevent attackers from using forged tokens to amplify requests to KMS.

### 9.3. Post-incident recovery needs ordering

A reference sequence:

1. Determine whether the incident is a service outage, misconfiguration, or suspected key compromise.
2. Scope the affected token types, key versions, and time window.
3. Block issuance or use of proofs belonging to the untrusted path.
4. Restore approved key sources and policies; if compromise is suspected, rotate keys and decide appropriate revocations.
5. Reconcile operations with unknown outcomes before allowing state-mutating retries.
6. Reopen the recovery flow once authorization boundaries and session revocation operate properly.

Do not extend lifetimes of all tokens, reset every account, or force-replace all MFA because of a single timeout. Response scope must rest on incident evidence and the characteristics of the key types involved.

## 10. Applying to lost MFA, passkeys, or devices

When MFA or passkeys are lost, the final action typically replaces a high-assurance factor. Thus, a failure in one verification path must never automatically lower the standard of the replacement step.

For example, a user lost their phone and still has backup codes. The backup-code verification service is down. The system must not treat email ownership alone as sufficient to remove MFA if policy requires additional proof. It may switch to a dedicated independent identity-verification process with matching privilege limits and waiting periods.

Manual support workflows must also carry their own standards: who may approve, what evidence is required, how many approvers are needed, and which actions are allowed. A "bypass crypto error" button for support staff makes the security boundary hinge on a technical exception.

For passkeys, account recovery usually grants permission to register a new credential rather than decrypting to recover a lost private key. A failed proof-verification step must never produce that registration privilege. If the system issues a restricted recovery session to register a passkey, that session must carry an appropriate scope and lifetime rather than becoming a full-access session immediately.

## 11. End-to-end scenario

User A opens a valid recovery link to replace MFA. The token is still valid, yet the call to the key-verification service times out.

**First attempt:** the application classifies this as an unavailable required dependency, not an invalid token. Existing MFA and active sessions remain unchanged. The user sees a temporary notice; the system logs a sanitized event. The token is not automatically extended.

**Second attempt:** the key service is healthy again. The token passes cryptographic verification, matches the MFA-replacement purpose, and belongs to the right recovery session. The transaction claims token usage, replaces the MFA credential, records the session-revocation version, and saves the operation outcome. Then the response is lost on the way back to the client.

**Third attempt:** the client resends the same operation identifier. The system verifies the recovery session's lookup privilege, reads the committed outcome, and returns the completed state. It does not create another new MFA credential and does not reset the token to unused.

If another concurrent request used the same token for a different operation, the single-use condition allows only one transaction to succeed. The remaining request never receives access merely because the token passed signature verification moments earlier.

These three calls illustrate three distinct truths: dependency failures grant no privilege, commits do not depend on whether the client saw the response, and cryptographic verification does not replace concurrency control in business state.

## 12. Questions the design document must answer

Before implementing failure branches, the development team should document:

- Which proofs and states does each credential-change operation depend on?
- When a required component cannot be verified, at which boundary does the system halt?
- Can retry branches replay an already committed change or extend token lifetimes?
- Who may read the operation outcome once the token has been consumed?
- Does old-session invalidation remain effective when caches or a deployment region fail?
- Do logs, traces, email queues, or outboxes retain unintended copies of secrets?
- Do failover options preserve the same assurance level and trusted key sources?
- When a key is suspected of compromise, what must be revoked and what may continue operating?

Sound cryptographic failure handling makes error paths deterministic: privileges never escalate from missing proof, operations never repeat from lost responses, and operations teams have the information needed to restore service without exposing secrets.
