# Per account rate limit

## 1. Why is per-account rate limiting needed?

In a recovery flow, IP-based rate limiting helps control the request source, but it is not enough to protect a specific account. Attackers can use multiple network sources simultaneously to request codes or try to guess a victim's code.

**Per account rate limit** is a mechanism that applies a budget or quota based on the target account, regardless of which IP, browser, or processing node the request passes through.

For example:

```text
Source A -> account U -> code attempt
Source B -> account U -> code attempt
Source C -> account U -> code attempt

Account U's budget must see all three attempts.
```

For account recovery when a password, MFA, passkey, or authentication device is lost, this mechanism serves several goals:

- Reducing the probability of guessing evidence with a small value space, such as an OTP.
- Reducing excessive email, SMS, or push notifications sent to the same person.
- Limiting the creation of too many recovery cases for the same account.
- Reducing the impact of switching IPs, opening new sessions, or changing channels to bypass quotas.

Per-account rate limiting is one layer of control. The service still needs limits by request source, endpoint, infrastructure capacity, and risk level.

OWASP mentions per-account rate limiting as a measure against excessive automated recovery requests. [OWASP, Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request)

## 2. You must define which action is being counted

A single counter named `recoveryCount` is usually not clear enough for policy design. An initiation request is not the same as an SMS send, and an SMS send is not the same as an OTP comparison.

| Budget type | Unit counted | Purpose |
| --- | --- | --- |
| Recovery initiation | New request or case admitted according to policy | Reduce burst case creation |
| Instruction delivery | A valid send command issued | Reduce user annoyance and cost |
| Evidence attempt | A candidate permitted to be checked | Limit guessing probability |
| Consecutive failures | Failed verification within the scope of the corresponding credential or policy | Enforce retry limits |
| Sensitive operation | Number of times an authorized change is permitted | Control business-logic abuse |

Budgets can work together, but they should not be cleared or incremented together merely because they share the word "recovery."

For example, successfully sending an email is not a successful authentication. It must not automatically clear the failed attempt count of someone trying to guess a code.

### An illustrative policy table

The numbers below only explain how scopes are divided, not default recommendations to apply:

| Action | Scope | Illustrative policy |
| --- | --- | --- |
| Send instructions | Account, across all supported channels | Maximum 3 send commands in 15 minutes |
| Resend too close to previous | Account | Coalesce or delay during minimum wait interval |
| Code comparison | One challenge | Maximum 5 candidates across the entire challenge lifetime |
| Code comparison | Account, short-code evidence group | Maximum 12 candidates in a 30-minute sliding window |
| Authenticator retries | By authenticator type and assurance requirements | Separate consecutive limit, if required |

A quota within a time window does not automatically replace a requirement on consecutive failures. When applying a specific assurance standard, all relevant conditions must be satisfied simultaneously.

## 3. Identifying the right account key

### 3.1. Count by stable internal identity

Once the account has been identified in the appropriate context, the internal ID along with the service or tenant scope should be used to construct the budget key.

```text
account-budget:
    realm_id
    internal_account_id
    action_group
```

Do not rely solely on the email string entered by the caller if the same account has multiple identifiers recognized by the service. If each alias has an independent quota, a sender can rotate aliases to increase total attempts on the same account.

Also avoid relying solely on:

- IP: multiple IPs can still target the same account.
- Cookie or device ID: a sender can open a new session or copy values.
- Request ID: creating a new request can create a new budget.
- Endpoint name: switching endpoints can bypass a policy that was meant to be shared.

### 3.2. Distinguish counting by input from counting by resolved account

Public endpoints typically receive an identifier before the caller proves control over the account. At this stage, rate limiting itself must not reveal account existence.

This can be split into two layers:

1. **Input-identifier layer:** normalize according to the service's rules and track budgets for both existing and non-existing identifiers.
2. **Internal-account layer:** after internal processing resolves the account, apply a shared budget across all corresponding aliases and channels.

The first layer does not replace the second. Nor may the second layer produce a public message that appears only for real accounts.

If reducing identifier exposure in key names is needed, HMAC with a server-side secret key and clearly structured encoded data can be used. This is a data-exposure reduction measure, not a sender authentication mechanism or a guarantee of full data anonymity.

Do not arbitrarily apply dot-removal or plus-address stripping rules to all emails. Identifier normalization rules must be consistent with the account system.

## 4. Code-guessing limits must look at the total budget

### 4.1. Code length and attempt count are directly related

Suppose there is a uniformly random 6-digit code, with one valid value out of a set of one million values. If 5 distinct values are allowed to be tried for the same code, the probability of guessing correctly is:

```text
5 / 1,000,000 = 0.000005 = 0.0005%
```

This example only considers online guessing against a uniformly generated code. It does not account for code theft, phishing, random generation flaws, or other concurrently accepted evidence.

If the system creates multiple independent challenges, each allowing 5 attempts without a shared budget, the total probability increases. A small limit per request does not guarantee a small limit per account.

### 4.2. Sending a new code must not grant unlimited guesses

One quota-bypass path:

```text
Nearly exhaust attempts
    -> request a new code
    -> counter resets to 0
    -> continue trying
```

NIST specifies online guessing limits for relevant authenticator types; for out-of-band authentication secrets referenced in the specification, generating a new secret must not reset the failure count. [NIST SP 800-63B-4, Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/)

Applied to this lesson's model:

- A new challenge has its own state and expiration.
- The per-account attempt budget continues to reflect permitted attempts.
- The consecutive failure counter is preserved according to the authenticator's policy.
- Switching from SMS to email does not automatically grant a completely independent short-code budget if policy requires a shared budget.

If a standard sets a maximum threshold for an authenticator, that threshold should not be interpreted as the default number of attempts that must be granted for every OTP. The service must choose a level appropriate to its risk and satisfy applicable requirements.

## 5. Choosing the right time model

### 5.1. Fixed window

A simple fixed window can count attempts within each time interval, such as 15-minute intervals aligned to clock boundaries.

The point to watch is the boundary: if 3 attempts are allowed per window, a sender can use 3 attempts right before the window ends and 3 attempts right after entering the new window.

This is not necessarily an implementation bug. It is the behavior of the algorithm and must align with what the policy promises to protect.

### 5.2. Sliding window

A sliding window examines activity over the most recent interval, such as 30 minutes measured backward from the decision timestamp.

Storing every timestamp yields different results from approximating with buckets. You need to know the error margin of the implementation before using it for strict limits.

### 5.3. Token bucket

A token bucket allows a controlled burst and then refills budget at a defined rate. It is suitable when you need to clearly describe short-term admission capacity and long-term rate.

For OTP guessing, a steadily refilling token bucket alone may not satisfy consecutive retry limits or challenge-lifetime limits. Those conditions must be checked separately.

### 5.4. TTL is not a reset policy for every counter type

A time-window counter can expire with its window. A consecutive failure counter should not be cleared simply because a developer reused the same cache TTL.

Similarly, do not inadvertently extend the wait duration indefinitely every time another request is rejected, unless that is an intentional policy whose impact on the victim has been weighed.

A design must be able to specify:

- When a budget is replenished or a window expires.
- Whether rejected requests alter the reopening time.
- What conditions allow resetting the consecutive counter.
- Which state must be retained longer than the lifetime of a single challenge.

## 6. Quota decisions must be atomic across all nodes

### 6.1. Read-then-increment can over-admit

For example, the account has exactly one attempt remaining:

```text
Node A reads remaining = 1
Node B reads remaining = 1

A allows code check
B also allows code check
```

Two nodes granted two attempts when only one remained in the budget.

A "check remaining budget, then increment later" flow requires an atomic boundary. Simply using a shared data store while separating operations without protection can still result in a race condition.

Redis documentation describes Lua scripts as a way to execute the read, decision, and update cycle atomically where processing occurs. This must be considered together with lock scope and deployment architecture. [Redis, Rate Limiter](https://redis.io/docs/latest/develop/use-cases/rate-limiter/)

### 6.2. Do not wait until verification fails to decide whether an attempt is allowed

If failures are only incremented after comparison, multiple parallel requests can all be checked before the counter reaches the threshold.

A simpler design to reason about is to **reserve one attempt before comparing evidence**. Every candidate permitted to be compared already consumes from the account and challenge budgets.

Afterward, consecutive failures can be updated additionally if the result is wrong. These are two distinct quantities:

- Number of candidates permitted to be checked.
- Number of consecutive verification failures per policy.

Do not assume that because a candidate is correct, all send and admission budgets should also be refunded.

### 6.3. When operating across multiple regions

It must be clear where authority lies to grant attempts for an account. If each region independently grants the full quota, the effective total quota can be multiplied by the number of regions.

One option is routing decisions for the same account to the same state owner. Another option is a budget allocation mechanism with explicit bounds.

Eventual synchronization of counters alone does not guarantee a strict global threshold.

## 7. Pseudocode for per-account OTP verification

The following example uses a database transaction and a sliding-window budget. It illustrates state boundaries, not complete production code.

```text
verifyRecoveryCode(requestRef, candidateCode, recoveryContext):
    require boundedInputAndValidCodeSyntax(candidateCode)
    require sourceAdmissionAllowsRequest(recoveryContext)

    result = transaction:
        requestSnapshot = resolveRecoveryReference(requestRef)

        account = lockAccount(requestSnapshot.accountId)
        request = lockRecoveryRequest(requestSnapshot.requestId)
        challenge = lockChallenge(request.challengeId)
        budget = lockAccountVerificationBudget(account.id, SHORT_CODE)

        require recoveryContext.isValidFor(account, request)
        require request.isAllowedToVerifyCode()
        require challenge.belongsTo(account, request)

        now = trustedServerTime()

        if challenge.isExpiredOrTerminal(now):
            return INVALID_OR_EXPIRED

        budget.discardWindowEntriesOlderThan(now - policy.window)

        if budget.attemptsInWindow >= policy.accountAttemptLimit:
            return TEMPORARILY_LIMITED

        if challenge.admittedAttempts >= policy.challengeLifetimeLimit:
            challenge.markExhausted()
            return INVALID_OR_EXPIRED

        if retryPolicy.isSuspendedFor(account, challenge):
            return RECOVERY_METHOD_UNAVAILABLE

        budget.reserveAttempt(now)
        challenge.admittedAttempts += 1

        if not codeVerifier.matchesStoredSecret(candidateCode, challenge):
            retryPolicy.recordFailure(account, challenge)

            if challenge.admittedAttempts >= policy.challengeLifetimeLimit:
                challenge.markExhausted()

            return INVALID_CODE

        challenge.consumeOnce(now)
        recordVerifiedRecoveryEvidence(
            account = account,
            request = request,
            purpose = challenge.purpose
        )

        retryPolicy.recordSuccessfulVerificationForRelevantScope(
            account,
            challenge
        )

        return VERIFIED_FOR_NEXT_STEP

    return mapResultToAuthorizedResponse(result, recoveryContext)
```

### Implicit conditions that must be implemented correctly

**Returning an incorrect result must still commit the counters.** If an exception causes the transaction to roll back every time a code is wrong, used attempts and failure counts may vanish. A failed verification response is a business outcome, not by default an infrastructure error to undo.

**Context must be verified on the backend.** The client must not be able to submit a different `accountId` to pick a cheaper counter or a "verified" flag to bypass controls.

**Locking mechanisms must be consistent.** All flows that can mutate related state must follow the same synchronization boundary; writing additional budget rows from another endpoint must not bypass the account lock.

**A correct result only authorizes the defined next step.** A valid OTP does not automatically become permission to disable all MFA, change all recovery addresses, or grant a privileged session.

**Do not call email or SMS providers inside a lock-holding transaction.** External side effects need their own handling mechanism, with duplicate-send prevention and appropriate state tracking.

## 8. Per-account limits must not leak account existence

### 8.1. A common response mistake

```text
Identifier has an account:
    after a few requests -> "Account has run out of recovery attempts."

Identifier has no account:
    always -> "If eligible, instructions will be sent."
```

A caller can use that difference to confirm account existence.

For the public initiation step, this design applies a generic message for instruction delivery. An internal quota may stop the service from sending further messages, without returning account budget details to an unprivileged caller.

Fields such as `remainingAttempts`, `accountLocked`, `nextAccountResetAt`, and corresponding headers can all leak information. Not only the response body needs to be reviewed.

### 8.2. 429 and wait notices

HTTP 429 indicates that the caller has sent too many requests and may include `Retry-After`; the standard does not mandate a single way to define the counting scope. [RFC 6585, 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4)

In this model:

- Public source-based limits can return a wait response under a generic contract.
- Decisions not to send additional notifications per account are enforced internally.
- At a step with an appropriate recovery context, the service may provide necessary wait guidance without exposing full access to the account's security state.

Do not treat possessing a request ID as sufficient grounds to expose all quotas or confirm that an account is real.

## 9. Avoid turning quotas into a disruption tool

### 9.1. Limiting one action differs from locking the entire account

An unauthenticated actor can intentionally consume a victim's budget. Therefore, hitting an email-sending quota should not automatically lock active passkey sign-in or revoke all valid sessions.

Separate the following:

- Temporarily not sending additional instructions.
- Temporarily disallowing additional code attempts on a specific recovery branch.
- Suspending an authenticator per retry requirements and assurance policy.
- Locking or restricting the entire account due to a separate incident-response decision.

These are actions with different scopes and consequences.

### 9.2. Acknowledging availability trade-offs

A strict per-account limit can be exhausted by outsiders. There is no option that simultaneously grants unlimited attempts and guarantees a bounded guessing budget.

To reduce impact, the service can combine source limits, anti-automation challenges, bounded wait periods, and still-active strong authentication methods.

An already-registered backup credential may lead to another authorized branch, with its own appropriate policy. This is not a "skip rate limit" button available merely because a user claims to be the account owner.

Support agents must likewise not clear counters or re-grant permissions merely because a caller asks. Resets require defined conditions, scope, and an internal audit trail.

## 10. When can counters be reset and what must be preserved?

A reset policy must answer precisely which type of state is modified.

| Event | What to consider |
| --- | --- |
| User clicks resend | Do not grant unlimited per-account attempt budget |
| Challenge expires | End the challenge; do not automatically clear related retry history |
| IP changes or new browser opens | Do not reset account budget |
| Code is verified successfully | Only adjust retries within policy-permitted scope |
| Authorized recovery completes | Invalidate used evidence and record state transition |
| Configuration changes or new version deploys | Do not accidentally create a new budget by renaming keys |

For window counters, old data can be cleaned up once it no longer affects decisions. For suspension or consecutive-retry state, retention duration must follow the rules of the corresponding policy.

If changing the algorithm or key schema, determine how existing budgets will be migrated. A deployment is not a reason for every account to automatically be re-granted a full set of attempts.

## 11. Handling rate-limit store failures

If the state store is unreachable, the application should not treat every account's budget as unused.

For high-risk OTP verification, a safe policy is to pause the verification step when it cannot determine whether attempts remain. For sending notifications, sending can be paused or delayed to protect recipients and cost.

Do not silently fall back to an in-memory counter per node while still claiming to preserve system-wide quotas.

A degraded mode, if designed, must have an explicit scope and budget. It must not quietly turn a dependency failure into unlimited code-guessing rights.

Internally, distinguish between:

- Out of budget.
- Wrong evidence.
- Challenge expired or already used.
- Credential suspended.
- Unable to check state due to infrastructure error.

A data-store error is not evidence that the user is attacking. Responses and notices must accurately reflect the system's ability to proceed.

## 12. Operational observability and applied scenarios

You can track admitted attempts, rate-limited attempts, actual notifications sent, coalesced requests, and dependency errors. Avoid placing account IDs as public metric labels or labels with unbounded cardinality.

Logs should not contain OTPs, recovery tokens, cookies, or full contact addresses unless necessary. Pseudonymous references must still be managed as linkable data.

Scenarios you must be able to explain:

**Multiple IPs targeting one account:** sources have separate budgets but share the account budget; changing IPs does not grant fresh attempts.

**Creating a new challenge after failed attempts:** a new challenge does not clear the window budget or consecutive retries of the protected scope.

**Two requests racing for the last attempt:** the admission decision must be atomic; only one request is allowed to check if only one attempt remains.

**Wrong code rolling back the transaction:** processing boundaries must be fixed so that used rate-limit state is still saved as a business outcome.

**Sending too many instructions:** the service restricts sending rather than automatically turning unverified requests into a full-account lockout.

**Rate-limit store failing:** sensitive steps pause or degrade according to defined policy; do not default to failing completely open.

## 13. Self-check questions

1. How do IP-based limits differ from account-based limits?
2. Why should code-sending budgets and code-attempt budgets be separated?
3. How can an account with multiple aliases bypass limits if keys are poorly designed?
4. Why must creating a new challenge not grant unlimited guessing attempts?
5. What happens when multiple requests check first and increment the counter afterward?
6. Why must a wrong-code result still commit rate-limit state?
7. When can an out-of-attempts response become an account enumeration tool?
8. How can a still-valid strong authentication branch be preserved without letting outsiders bypass limits?

The core point is defining the right account scope, the right action type, and the right reset conditions. A rate limit only protects recovery when nodes enforce decisions consistently, changing requests does not re-grant budgets, and unverified actors cannot use the mechanism to disclose or arbitrarily lock someone else's account.
