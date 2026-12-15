# Per recovery token limit

## 1. What does per-token limiting protect?

**Per recovery token limit** is a policy limiting the processing count or rate for a specific recovery token. The protected unit is the token issued by the server, not the IP, browser, or client-supplied account identifier string.

In account recovery when users lose a password, MFA, passkey, or authentication device, a token can be used to:

- Verify a code sent over a registered recovery channel.
- Exchange a recovery link for authorization to continue a bounded flow.
- Authorize a specific action, such as resetting a password.
- Continue a recovery case established under policy.

Every token type must have an explicit purpose. A token sent to reset a password should not automatically grant permission to disable MFA, change a recovery email, or sign in with full privileges.

OWASP recommends that recovery tokens be securely generated, sufficiently long, securely stored, time-bounded, and single-use. Rate limiting serves as an additional control over token processing. [OWASP, Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

This lesson uses application-defined state names and pseudocode to explain design principles. They are not mandatory schemas from a standard.

## 2. Distinguishing four types of limits

| Limit type | Question answered | Illustrative example |
| --- | --- | --- |
| Processing rate | Are too many requests arriving for this token? | Limit endpoint calls within a time period |
| Lifetime attempt budget | How many more candidates may this token compare? | At most 5 code comparisons before the token terminates |
| Successful use count | How many times was this evidence successfully redeemed? | Only one exchange of the token for recovery authorization |
| Expiration | Is the token still valid in time? | Reject after the expiration timestamp |

Numbers in this lesson are illustrative examples for explanation, not default configurations for every system.

These four conditions do not substitute for one another:

- An unexpired token may already be used.
- An unused token may already have exhausted its attempts.
- A single-use token may still be guessed multiple times beforehand.
- A per-minute rate limit can replenish attempts later; a lifetime budget must not auto-replenish that way.

In particular, the phrase "single use" typically describes one successful consumption, not automatically that the very first request—even a malformed one—must invalidate the token.

## 3. Token format determines how limits apply

### 3.1. Long, unstructured secret tokens

A link may carry a sufficiently strong random token. The server looks up the record by the token's digest rather than storing the raw token.

If the sender alters a single character, the digest generally matches no record. The system cannot tell it was a "failed guess on token T" purely from an unmatched string.

In this model:

- Requests with unmatched tokens must be controlled by source limits and endpoint capacity limits.
- Do not create a new persistent counter for every junk string.
- Once a valid token is resolved, apply the state and limits of that record.
- If someone steals the entire bearer token, rate limits alone do not distinguish them from the legitimate recipient.

High randomness and token protection remain essential. Do not weaken token entropy just because rate limiting is present.

### 3.2. Short codes bound to a recovery reference

Another design has:

```text
recovery_reference: reference to server-created context
candidate_code: code entered by the user
```

The server can look up the corresponding token from the reference and count every candidate admitted for comparison. Thus, even wrong candidates can be charged against the exact token budget.

The reference merely identifies context. It does not prove the sender is the account owner.

Do not equate all manually entered codes: on-demand OTPs and stored backup recovery codes have different lifecycle requirements. NIST requires that saved recovery codes be subject to throttling controls and invalidated after use. [NIST SP 800-63B-4, Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/#saved-recovery-codes)

### 3.3. Signed tokens, such as JWTs

Signatures verify issuer provenance and integrity of the signed claims. They do not record whether the token has been used or has exhausted its attempts.

If single-use state is required, the service must still maintain state management corresponding to issued tokens.

Do not extract an unverified `jti` from a payload and allocate arbitrary counters. Clients can alter payloads or send endless distinct identifiers to inflate resource consumption.

## 4. Lifetime budgets must bind to a stable token record

### 4.1. Illustrative state model

```text
RecoveryToken:
    internal_token_id
    realm_id
    account_id
    recovery_request_id
    token_family_id
    purpose
    secret_verifier
    issued_at
    expires_at
    admitted_attempts
    attempt_limit
    state
    consumed_at
    policy_version
```

The fields serve distinct roles:

- `internal_token_id` identifies the backend-managed token.
- `secret_verifier` verifies the secret using an appropriate mechanism.
- `admitted_attempts` counts candidates permitted to be checked.
- `state` prevents reuse of a terminated token.
- `token_family_id` links related issuance or replacement tokens, if the design uses families.
- `purpose` binds the token to its authorized operation.

Do not use raw tokens as cache key names or log them for easier searching.

### 4.2. Do not key by client representations

A token may pass through URL encoding, parsers, or different protocol layers. Decoding must follow the chosen format rules.

After resolving the token, the budget should attach to the record's internal ID. Do not let the same token receive multiple budgets simply because the sender varies string encoding, endpoint, or headers.

Also do not let the client choose `attempt_limit`, token purpose, target account, or policy version.

### 4.3. A lifetime budget is not a sliding window

For example, token T has a 10-minute expiration and at most 5 comparisons:

```text
4 candidates compared
    -> 1 attempt remaining in T's lifetime

Wait 1 minute
    -> still only 1 attempt remaining

Switch IP
    -> still only 1 attempt remaining

Send request to another node
    -> still only 1 attempt remaining
```

Waiting can restore admission in a separate rate limiter. It must not reset T's `admitted_attempts` back to 0.

## 5. Terminal states must not revive

A token in the illustrative design can terminate due to:

- `CONSUMED`: successfully used.
- `EXHAUSTED`: attempt budget depleted.
- `REVOKED`: revoked or superseded per policy.
- `EXPIRED`: expired.

```mermaid
flowchart TD
    A[ACTIVE] --> B{Valid time and attempts left?}
    B -->|Expired| C[EXPIRED]
    B -->|Out of attempts| D[EXHAUSTED]
    B -->|Yes| E[Reserve one attempt and verify]
    E -->|Match| F[CONSUMED]
    E -->|Mismatch, attempts left| A
    E -->|Mismatch, out of attempts| D
    A -->|Revoke| G[REVOKED]
```

If the limit is 5, the fifth candidate can still succeed while the token is valid and fewer than 5 attempts occurred before that check. It only terminates as exhausted after the final wrong result or when no attempts remain to grant.

Do not delete limit records too early and reconstruct `ACTIVE` state from a token that still carries a valid signature.

Data required to detect consumption or revocation must persist for the entire period during which any representation of the token could still be accepted. Purging expired records must account for system time rules and clock skew.

## 6. Where is an attempt counted?

### 6.1. Reject ineligible requests before comparison

Pre-checks may cover:

- Body size and field length.
- Code format.
- Caller source budget.
- Recovery context permitted by the server.
- Token purpose, account binding, and active status.

Malformed requests can still count against source or endpoint budgets. They do not necessarily need to drain a victim's token.

For short codes tied to a valid reference, each eligible candidate admitted for comparison must be reserved against both the token budget and related aggregate budgets.

### 6.2. Do not wait until verification finishes to increment the counter

If one attempt remains and multiple parallel requests read that state, all of them could proceed to code comparison.

Combine the remaining-budget decision and attempt reservation into an atomic operation. Once reserved, each compared candidate has consumed a share of the budget.

Distinguish wrong-code results from infrastructure errors. If every wrong code rolls back the transaction, the counter might never increment.

## 7. Pseudocode for a referenced short-code token

The example below applies to a token issued to verify a recovery code. It is not a mandatory universal algorithm for every token type.

```text
verifyIssuedRecoveryCode(recoveryRef, candidateCode, context):
    require boundedInputAndValidCodeFormat(candidateCode)
    require sourceAdmissionAllows(context)

    snapshot = resolveServerIssuedRecoveryContext(recoveryRef)

    result = transaction:
        account = lockAccount(snapshot.accountId)
        request = lockRecoveryRequest(snapshot.requestId)
        token = lockRecoveryToken(snapshot.tokenId)
        parentBudget = lockRecoveryVerificationBudget(account.id)

        require context.isAllowedFor(request)
        require token.accountId == account.id
        require token.recoveryRequestId == request.id
        require token.purpose == VERIFY_RECOVERY_CODE
        require request.isActive()
        require token.isCurrentUnderIssuancePolicy(request)

        now = trustedServerTime()

        if token.state != ACTIVE or token.expiresAt <= now:
            return INVALID_RECOVERY_EVIDENCE

        if token.admittedAttempts >= token.attemptLimit:
            token.state = EXHAUSTED
            return INVALID_RECOVERY_EVIDENCE

        if not parentBudget.canAdmit(now):
            return TEMPORARILY_UNAVAILABLE

        parentBudget.reserveAttempt(now)
        token.admittedAttempts += 1

        if not codeVerifier.matches(candidateCode, token.secretVerifier):
            recordFailureForApplicableRetryPolicy(account, token)

            if token.admittedAttempts >= token.attemptLimit:
                token.state = EXHAUSTED

            return INVALID_RECOVERY_EVIDENCE

        token.state = CONSUMED
        token.consumedAt = now

        evidence = createVerifiedEvidence(
            accountId = account.id,
            requestId = request.id,
            purpose = token.purpose,
            sourceTokenId = token.internalId
        )

        return VERIFIED_WITH_LIMITED_SCOPE(evidence.reference)

    return mapToResponseAllowedForContext(result, context)
```

### Key conditions of the example

**Attempts are reserved before comparison.** Two requests cannot both use the final attempt if all flows obey the same locking mechanism.

**An incorrect code is still a result to commit.** Token counters, parent budgets, and exhausted state must be persisted rather than rolled back like an infrastructure exception.

**Success consumes the token alongside recording evidence.** Never let one node record success while another node still sees the token as reusable.

**Returned evidence has bounded scope.** It records one recovery step, not automatically a full login session or permission to modify every authenticator.

**Additional retry rules still need enforcement.** If the evidence type or policy requires suspension after consecutive failures, the parent-budget check must cover that condition before granting another attempt.

**References must be re-validated under locks.** The snapshot only helps locate the target state; it must not bypass checking current account, request, and token bindings.

## 8. Limiter atomicity differs from recovery atomicity

A Lua script can make budget decisions and updates atomic inside Redis. Redis also notes that scripts run in a blocking manner during execution, so script work must be kept brief. [Redis, Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/)

However:

```text
Deduct attempt in Redis
    -> change password in database
```

does not automatically become a single transaction.

The service must choose an appropriate coordination strategy. One option for single-use token state is keeping the token, verification outcome, and related business mutation in the same transactional database.

If subsequent effects live in another system, progress state or a handoff mechanism capable of preventing duplicates is required. Never infer from the limiter deducting an attempt that an operation can only execute once.

Also distinguish:

- A rate limiter may tolerate a defined approximation margin.
- A code-guessing budget must adhere to the chosen protection level.
- Consuming a single-use privilege must never double-grant due to slow cache synchronization.

## 9. Resending and replacing tokens must not create infinite budgets

Suppose T1 is granted 5 attempts. The sender uses nearly all attempts and requests T2, then T3 and T4.

Without a recovery-case or account budget, total comparisons grow even though every token obeys its individual limit.

The design must coordinate:

| Scope | What is controlled |
| --- | --- |
| Token | Attempts and state of one specific token |
| Case or token family | Relationship between re-issuances within the same flow |
| Account | Total related activity on the same account |
| Caller source | One source requesting or trying too many times |
| Service | Resources, queues, and cost |

On re-issuance, clearly define:

- Whether the old token remains valid or is revoked.
- How many tokens may be active concurrently.
- Which budgets carry forward.
- Whether resends are coalesced or delayed.
- How much an unverified actor can disrupt a victim's in-use token.

Do not let a public resend request automatically revoke all authentication methods or all login sessions of an account.

Issuing a new token is a policy-governed lifecycle event, not a way to erase failure history on client demand.

## 10. Do not let opening a link waste attempts or consume tokens

### 10.1. Link scanners and page reloads

An email service or browser may prefetch URLs before the user clicks confirm. If the initial GET invalidates the token, legitimate recipients may see an "already used" link upon opening the message.

HTTP defines GET as having safe semantics: the client does not request business-state changes via read operations. This supports automated retrieval without treating every page load as a confirmation action. [RFC 9110, Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1)

In this lesson's model:

- GET renders a preparation page without completing the password reset.
- Page loads are not counted as code-guessing candidates.
- GET remains subject to source and endpoint resource limits.
- A controlled POST performs the token exchange or action confirmation by design.

Using POST alone does not prove the sender is the account owner. Token, context, and authentication controls must still be valid.

### 10.2. New password policy errors are not necessarily token errors

A user may submit a new password that fails complexity policy. Do not arbitrarily treat that as a failed token guess when the two serve different purposes.

One approach is:

1. Verify the token and consume it once.
2. Issue a scoped recovery privilege with its own expiration.
3. Use that privilege for the new-password submission step.
4. Apply separate limits to that step.
5. Consume the privilege when the operation completes.

The follow-up privilege must be protected and bound to the exact account and purpose. Otherwise, exchanging a token for an intermediate privilege can inadvertently create an unbounded session.

## 11. Retries after network errors must preserve single-use semantics

The server may have committed successfully while the client missed the response. Resending the same token must not create an extra privilege or a new session.

Operations can be designed with a reference code and committed state so clients can inspect status through an appropriately authorized flow. The reference code itself does not grant permission to read recovery details or receive access tokens again.

Idempotency must bind to the account, operation, and necessary payload. Do not use an unverified idempotency key to skip token validation.

If the prior request did not commit, whether a retry is allowed depends on remaining persistent state. You cannot conclude what happened purely from a client-side timeout.

For infrastructure errors with unknown outcomes, prefer querying authorized operation status rather than assuming the token remains unused.

## 12. Exhaustion, revocation, and storage errors require distinct handling

### 12.1. Do not leak state to unauthorized callers

Responses such as "token does not exist," "token valid but out of attempts," and "token belongs to a locked account" convey different levels of information.

The service should choose an appropriate public message, such as being unable to proceed with this evidence, along with safe guidance to restart or use authorized support channels.

Detailed classifications can stay internal. Never expose remaining attempts, internal token IDs, or account status merely because a request contains a recovery reference.

### 12.2. Exhausting one token does not automatically lock the whole account

Outsiders may try to exhaust a short code's attempts if they hold enough context to submit candidates. Source limits, scope management, and keeping still-valid strong authentication paths available per policy are necessary.

However, you cannot simultaneously allow unlimited attempts on the same token and claim a finite guessing budget. The design must accept this trade-off and provide a controlled recovery path when a token terminates.

### 12.3. Cache loss must not restore budgets

If token state cannot be read, do not default to `attempts = 0`.

In particular, never handle a cache miss by recreating an active token without checking the authoritative source. Cache eviction, restarts, or node switches are not token re-issuance events.

For sensitive steps, state-store errors may require pausing verification. The system must distinguish this from genuinely invalid or exhausted tokens for proper operational handling.

## 13. Applied scenarios

**Scenario A — Concurrent arrival on the final attempt:** T has one attempt left while two requests submit codes simultaneously. Reservation decisions must be atomic; only one candidate is permitted to be compared.

**Scenario B — Replacing tokens after every wrong guess:** each token has its own limit, but case or account budgets remain enforced. Creating new tokens does not open unlimited guessing opportunities.

**Scenario C — Bearer token stolen:** someone obtaining the intact token can redeem it before the recipient. Per-token limits do not replace protecting delivery channels, tokens, and recovery authorization decisions.

**Scenario D — Link scanner opens the URL:** loading the page does not consume the token or exhaust verification attempts; state-changing steps require an action matching the design.

**Scenario E — Wrong code triggers rollback:** if the counter is not committed after a business error, the limit has no effect. Admitted attempts and terminal states must be persisted.

**Scenario F — Token used, then cache cleared:** the authoritative store must still show the token is no longer active. Never reconstruct privileges from data solely because its signature remains valid.

## 14. Self-check questions

1. How do processing rate, lifetime attempt count, and successful use count differ?
2. Why can an unmatched opaque token string usually not be counted as a failed attempt on a specific token?
3. Does a token with a valid signature automatically guarantee single use?
4. How should a correct candidate on the final attempt be handled?
5. What can happen if a wrong request rolls back the counter?
6. Why must token resends coordinate with case and account budgets?
7. Why should a GET on a recovery page not automatically complete the operation or consume the privilege?
8. When cache lacks token data, why must full attempts not be re-granted by default?

The core point is managing tokens as privileges with explicit purpose, expiration, and state. Per-token limits are only effective when attempts are admitted consistently, terminal states never revive, and re-issuances remain subject to the recovery flow's shared budgets.
