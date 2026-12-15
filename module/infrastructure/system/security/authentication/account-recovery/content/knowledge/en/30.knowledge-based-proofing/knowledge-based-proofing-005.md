# Knowledge proofing attempt limits

## 1. Objectives and limits of the control

In a legacy account recovery flow, users may be asked about personal information, usage history, or pre-registered answers. If the system allows unlimited tries, an attacker can guess, vary answers, and accumulate information from service responses.

**Knowledge proofing attempt limits** are restrictions on issuing question sets and checking answers. They control the guessing budget allowed by the system, even when the tester switches sessions, changes IP addresses, or moves to another support channel.

This control has a foundational limit: answers about personal life may already have been exposed, made public, or known by acquaintances. NIST SP 800-63A-4 does not permit using knowledge-based verification or knowledge-based authentication to perform identity verification under that guideline. Therefore, setting attempt thresholds does not turn knowledge questions into an identity-proofing method that satisfies that requirement. [NIST SP 800-63A-4 — Identity Verification Methods](https://pages.nist.gov/800-63-4/sp800-63a/proofing/#identity-verification-methods)

This lesson focuses on controlling risk in systems where a knowledge-question step still exists, such as during a transition period or when collecting supplemental fraud signals. New designs should use recovery methods suited to the account's assurance level rather than treating knowledge questions as a path to re-grant access.

After this lesson, learners will be able to:

- Precisely define an attempt and distinguish it from issuing questions.
- Enforce limits across multiple scopes without letting new sessions reset history.
- Design counting mechanisms resilient to concurrent submissions, retries, and provider errors.
- Prevent abuse of recovery limits to cause denial of service against victims.
- Keep question outcomes separate from authority to reset passwords, MFA, or passkeys.

## 2. Why both rate and total attempt counts must be limited

Rate limits answer the question: "within a short time window, how many requests are processed?" Total attempt limits answer: "for this target, how many guessing opportunities have been granted within policy scope?" The two mechanisms complement each other.

For example, allowing one attempt per minute without a longer-term cap still creates many guessing opportunities in a day. Conversely, a limit of three attempts per session has little effect if someone can create thousands of sessions.

A simple model illustrates the effect of attempt counts. Suppose a question set has three questions, each with four choices, requiring all three right. If answer combinations are equally likely and the attacker knows nothing, there are `4 × 4 × 4 = 64` combinations. Trying three distinct combinations has a success probability of `3/64`, or roughly `4.69%`, instead of `1/64` for a single guess.

This is only a mathematical example under strict assumptions. Real answers are not uniformly distributed and can be correlated. If an attacker already knows all answers, one attempt is enough. Increasing question count or reducing attempts does not compensate for already-exposed answers.

Per-question feedback makes the problem worse. If the service confirms which questions are right, a tester can keep the known answers and only vary the rest, rather than guessing an entire set without hints.

## 3. Defining the unit being counted

### 3.1. Challenge issuance and answer evaluation are two distinct budgets

| Event | Appropriate budget | Reason to track |
| --- | --- | --- |
| Request to generate a question set | Challenge issuance | Prevents requesting many sets to pick easy questions and limits cost |
| Submitting a new, eligible answer set | Answer evaluation | This is a guessing opportunity |
| Resending the same request due to connection loss | Same attempt if idempotency is valid | Avoids double-counting solely due to retries |
| Reusing the same retry identifier with changed answers | Request constraint violation | Must not grant free checks |
| Submitting malformed data prior to answer comparison | Traffic and input rate limits | Not necessarily a guess, yet can still cause abuse |
| Calling again after budget exhaustion | Request blocked before checking answers | Must not continue running comparison logic behind the scenes |
| Waiting for a provider result | Attempt already reserved | Not having a result yet does not mean the evaluation opportunity was not spent |

An easy-to-explain design counts **one submission of the full answer set** as one attempt. The server scores that set without returning per-question outcomes to the client. The number of questions in the set must not serve as the remaining attempt count.

If the UI submits one question at a time, each comparison can provide a separate guessing opportunity. In that case, the budget model must reflect reality; an entire chain of comparisons cannot be called "one attempt" to obscure how many chances the tester received.

### 3.2. Count before knowing right or wrong

For a guessing budget, every accepted check consumes an attempt, including one that produces a match. Counting only wrong tries delays enforcement until after outcomes are known and easily causes confusion under concurrent requests.

The system can still maintain a mismatch counter for risk analysis. That metric is distinct from the counter of authorized evaluation attempts.

An attempt must be reserved before running comparisons or sending answers to a provider. If the counter is incremented only after checking answers, multiple concurrent requests can observe the same remaining attempt.

## 4. Limit scopes that must work together

### 4.1. By challenge and recovery request

A challenge needs an expiration, a fixed question set, a maximum attempt count, and a server-side binding to the recovery request. Never let the client choose the target account, question version, or remaining attempts.

Limiting by recovery request prevents requesting a new question set inside the same case to regain the full budget. However, that alone is insufficient if the tester can open a new recovery case.

### 4.2. By target account

The budget bound to the target account must persist independently of cookies or browser sessions. Requests targeting the same account must pass through the same counting scope, even when sent from multiple IP addresses.

The server must map aliases of the same account to a stable internal identifier. If email and username have separate counters, someone can multiply guessing opportunities simply by changing how they reference the same target.

Counting keys must also include tenant context in multi-tenant systems. Arbitrary client-supplied identifiers should not serve as the authoritative source of counters.

OWASP recommends binding failed login counters to the account rather than IP address alone. When applying this principle to a legacy recovery step, restrict the question route without turning unauthenticated recovery requests into a way to lock the victim's login. [OWASP — Authentication Cheat Sheet: Account Lockout](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#account-lockout)

### 4.3. By source and service-wide

Limits by IP, network range, or device signals help curb bots and protect resources. They do not replace target-based limits: a botnet can distribute across many sources, while many legitimate users can share one IP.

Service-wide or provider-level limits protect processing capacity and cost. When infrastructure quotas run out, the outcome must be deferral or routing to an approved channel—not skipping verification to let recovery proceed.

### 4.4. Across channels performing knowledge questions

Website, mobile app, call center, and support workflows must share the target budget if they all perform the same kind of knowledge check. If each channel grants five separate attempts, the effective total exceeds the threshold published for an account.

Alternative routes using independent evidence may have their own budgets according to their risk. Disabling all recovery methods is unnecessary when the question route exhausts attempts. What must be avoided is another channel continuing to ask the same facts and silently granting a fresh budget.

## 5. Designing counting windows and cooldowns

| Mechanism | Effect | Points to watch |
| --- | --- | --- |
| Lifetime limit per challenge | Blocks repeated guessing on the same question set | Creating a new challenge must not clear the target counter |
| Fixed window | Easy to implement and explain | Bursts of requests can occur on both sides of a window boundary |
| Sliding window | Evaluates total attempts over the most recent period | Requires state or algorithms guaranteeing the chosen limit |
| Token bucket | Controls average rate and burstiness | Refilling tokens still grants additional attempts over time |
| Cooldown | Temporarily pauses accepting new attempts | Does not replace a long-term budget |
| Longer threshold to switch routes | Reduces slow, prolonged guessing | Requires a support path that does not keep relying on the same questions |

If the requirement is "no more than five attempts in any 24-hour period", a counter resetting at 00:00 does not satisfy that intent. Five attempts right before and five right after the reset become ten attempts in a very short interval.

Cooldowns should be checked using trusted server time. The client may display wait times, but must not decide that the wait has ended. Process restarts or node failovers must not reset history either.

Requests rejected after exhausting attempts should not continuously push back when the route reopens for the victim. If an abuse-driven cooldown extension exists, it must follow a dedicated policy that assesses denial-of-service risk, rather than being a side effect of every endpoint call.

### Example configuration for analysis

The numbers below illustrate only relationships among limits, not default safe thresholds or NIST/OWASP requirements:

```yaml
legacyKnowledgeStep:
  challengeLifetime: PT5M
  maxEvaluationsPerChallenge: 3
  maxEvaluationsPerTargetRolling24Hours: 5
  maxChallengesPerTargetRollingHour: 2
  cooldownAfterChallengeExhausted: PT15M
  onTargetBudgetExhausted: INDEPENDENT_RECOVERY_ROUTE
  answerMatchGrantsRecovery: false
```

In this example, a second challenge must not grant three additional attempts if the account only has two remaining in its 24-hour window. Waiting out the 15-minute cooldown from the previous challenge also does not restore attempts spent in the longer window.

Real values must be decided based on potential damage, answer guessability, verification cost, and user support capacity. A very low threshold is still insufficient if answers are already known; an overly low threshold without alternative routes can hinder legitimate users.

## 6. Preventing challenge re-issuance from creating free attempts

Issuance budgets control viewing or requesting new question sets. They must apply before the system calls a provider or sends question data to the client.

When a user selects "try another set of questions", the system must determine whether this changes the challenge within the same request, creates a subsequent challenge, or switches routes. Regardless of the choice, account-level counters and evaluation history remain intact.

Certain events must never automatically reset the budget:

- Reloading the page, clearing cookies, or opening a private window.
- Changing IP, device, or application.
- Using a username instead of the email for the same account.
- Requesting another recovery link or creating a new recovery case.
- Moving from self-service UI to a support agent to be asked the same facts.
- Updating the UI, deploying a new service version, or restarting caches.

A new challenge may have a fresh expiration, but a fresh expiration is not a reason to wipe target history. Likewise, reordering questions does not create independent evidence.

## 7. Atomicity when multiple requests arrive concurrently

### 7.1. Check-then-decrement bug

Suppose an account has one attempt left, and two nodes concurrently execute the following logic:

```text
if remainingAttempts > 0:
    compareAnswers()
    remainingAttempts = remainingAttempts - 1
```

Both can read one remaining attempt and both run the comparison. The actual budget is exceeded even though the final counter might appear valid. Per-JVM in-memory variables do not solve this across a multi-node cluster.

Proper design requires an atomic operation to check state, reserve an attempt slot, and record the attempt identifier together. Database transactions or storage mechanisms with equivalent guarantees can be used. In-process locks suffice only when the entire execution scope truly resides in that single process.

### 7.2. Reserve first, evaluate later

Each accepted answer submission should create an attempt record with a unique identifier and an initial state of `RESERVED`. Reservation consumes the budget even before an outcome exists.

Mandatory checks should be handled as one unified acceptance operation:

1. Challenge belongs to the right request and server-determined account.
2. Challenge is open, unexpired, and matches the policy version.
3. No retry request has already been recorded for the same identifier.
4. All mandatory budgets have capacity and cooldowns have ended.
5. One attempt is recorded simultaneously across required scopes.

If any scope lacks budget, do not run answer comparison. Multi-scope reservation must avoid partial acceptance where one scope is charged and another bypasses its limit. Without cross-store transactions, the design must explicitly state how it stays conservative, handles partial reservations, and prevents exceeding budgets.

The pseudocode below assumes core counters by challenge, request, and target reside within the same transaction boundary:

```text
submitAnswers(serverContext, challengeId, idempotencyKey, answers):
    validateSizeAndStructureBeforeAnswerComparison(answers)
    applyTrafficAbuseControls(serverContext)

    fingerprint = keyedFingerprintOfCanonicalRequest(answers)

    reservation = transaction:
        lockRelevantStateInStableOrder(serverContext, challengeId)

        prior = findAttempt(serverContext, challengeId, idempotencyKey)
        if prior exists:
            require prior.requestFingerprint == fingerprint
            return prior.withoutNewEvaluation()

        require challengeBelongsTo(serverContext)
        require challengeIsOpenAndNotExpired()
        require serverCooldownHasEnded()
        require everyMandatoryBudgetHasCapacity()

        chargeOneSlotToEveryMandatoryBudget()
        createUniqueAttempt(status=RESERVED, fingerprint=fingerprint)
        return reservationForNewAttempt()

    if reservation.isExistingAttempt:
        return authorizedViewOfExistingOutcomeOrPending()

    enqueueEvaluationExactlyForThisAttempt(reservation.attemptId)
    return PENDING
```

`serverContext` here is recovered by the server from a restricted session or valid case. The client must not pass a different `targetId` to pick a more favorable counter.

The enqueue function name only expresses intent to associate work with an attempt; it does not by itself guarantee exactly-once delivery over a network. Retry and provider handling still require explicit design.

### 7.3. The final attempt must still be evaluated

When exactly one attempt remains, the system is allowed to reserve that attempt and process the outcome. After reservation, no further submissions are accepted because remaining capacity is zero.

Do not check "are attempts remaining" a second time after deducting the slot and reject the valid final attempt itself. Instead, authority to evaluate the attempt rests on the previously granted reservation record.

If the last attempt does not match, the challenge transitions to exhausted. If it matches, the outcome only completes the supplemental knowledge step. In either case, do not wipe target budget history to reopen guessing opportunities.

## 8. Retries, timeouts, and indeterminate outcomes

### 8.1. Idempotency must bind to identical content

A client losing a response may resend the same request. When the idempotency identifier, challenge, and normalized content match, the system returns the prior attempt's status instead of re-scoring or charging another attempt.

If the same idempotency key carries different content, reject as a conflict. Do not let an old identifier act as a license to test unlimited new answer sets. Identifiers must also be properly scoped and records retained long enough so retries do not inadvertently become new requests.

If a content fingerprint containing low-entropy answers is needed, do not use a plain broadly stored hash. A server-protected keyed MAC prevents anyone holding the fingerprint record from easily running offline dictionary guessing. Fingerprints remain sensitive data and should be kept only per defined idempotency needs.

### 8.2. Timeouts do not create free attempts

A timeout can occur after a provider has checked the answers but before the system receives the result. Therefore, attempts cannot be refunded by default on every network error.

The conservative approach is to keep the attempt charged, mark the outcome `UNKNOWN` or `PENDING_RECONCILIATION`, and query the same transaction again. Do not resubmit answers as a new transaction while uncertain whether the prior one executed.

Only adjust budgets under defined recovery rules, such as reliable proof that the evaluation never ran. Adjustments must be audited and must not become a way for users to trigger errors for extra attempts.

### 8.3. Distinguishing application budgets from provider side effects

A worker may receive the same job twice due to duplicate queue delivery. Use the attempt ID as a deduplication key on the processing side and use provider idempotency if supported.

If the provider lacks idempotency and the previous call returned an indeterminate outcome, exactly-once execution cannot be claimed solely via an internal database flag. Reconcile or pause that automated branch without granting additional guessing opportunities.

Late-arriving results must be reconciled against the exact transaction, attempt, challenge, and still-valid request. A matching result arriving after the request was canceled must not revive the case or create new recovery authority.

### 8.4. When the counter store is unavailable

If remaining budget cannot be determined with certainty, the system has no basis to accept new checks. Hold that route in a paused state or switch to an approved independent method.

Never fall back to empty per-node counters. Never treat cache data loss as an account with zero prior attempts. When using TTLs, retention must cover counting windows, cooldowns, in-flight requests, and corresponding anti-retry needs.

## 9. Exhausting attempts does not mean locking the account

An attacker may know the victim's email and intentionally submit wrong answers. If every failure locks the entire account, the recovery endpoint becomes a denial-of-service tool.

OWASP recommends not locking an account merely because of an attack on forgot-password functionality. For this problem, the default impact of exhausting attempts should be scoped to the abused question branch, while valid sign-in and independent recovery routes are handled under separate policies. [OWASP — Forgot Password Cheat Sheet: Account Lockout](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-lockout)

Additional mitigations can include pausing challenge issuance, source throttling, distributed behavior detection, and routing legitimate users to independent evidence. Do not require users to prove identity using the very questions whose budget was exhausted.

Support agents should not simply click "reset attempts" after hearing a caller provide a few personal facts. If exceptions are permitted, verify via a sufficiently strong independent method, enforce role authorization, and log reason and exception limits. Knowing answers must not automatically grant authority to erase the trail of previous guesses.

Success at the knowledge step should also not automatically reset counters to zero. Clearing history or reopening budgets may occur only under explicit conditional policy, not based on a match that an attacker might have produced.

## 10. User feedback and preventing information leakage

Before authority over the account is proved, responses should avoid disclosing:

- Whether the target account exists or has registered a question set.
- Which questions were right, which were wrong, or how close each answer was.
- Whether a specific personal fact appears in reference data.
- Exactly which counter and signal triggered anti-abuse controls.

The system may state that the request is incomplete and provide next instructions, while controlling message content, response codes, and timing differences usable for account enumeration. No single identical error string guarantees protection against every inference channel on its own.

Within a restricted session established on a sufficiently trusted basis, the UI may display wait-time guidance or remaining submissions if policy permits. Displayed values are advisory only; the server still re-checks on request receipt and may find the budget changed due to concurrent activity.

An example message for an in-progress session:

> Unable to complete this step. Follow the alternative recovery instructions or try again when the service allows.

Messages must not say "you got two out of three questions right". Nor should they imply that switching browsers will create new chances.

## 11. Logs and operational metrics

The system must be able to explain why an attempt was accepted, blocked, or held in an indeterminate state. Records may include:

- Internal references for account, request, challenge, and attempt.
- Policy version, reservation timestamp, and processing status.
- Budget scope that caused a denial and server-side re-evaluation timestamp.
- Provider transaction and reconciliation status on errors.
- Staff identity, reason, and exception scope if applicable.

Do not record answers, reference ground truths, or full personal facts in ordinary logs. Detailed match/no-match outcomes also require access control; logs must not become a lookup channel for answers.

Useful metrics include target exhaustion rate, challenges issued without answer submission, properly deduplicated retries, unreconciled transactions, and frequency of staff budget resets. Many IPs targeting one account suggests distributed guessing; one source targeting many accounts can suggest broad probing.

A high completion rate is not enough to conclude the route is safe. Monitor both account takeover indicators and denial-of-service impact. When a fact is confirmed exposed, the solution may be retiring the fact or removing the question step rather than merely lowering attempt thresholds.

## 12. Scenarios the design must explain

| Scenario | Expected behavior |
| --- | --- |
| Two nodes concurrently receive two answers when one attempt remains | Only one new attempt is reserved; the other does not run comparison |
| User resends identical content and idempotency key after network loss | Returns status of the prior attempt; does not create a new check |
| Same idempotency key but one answer changed | Rejects conflict; does not check new content for free |
| Switches IP and opens a new recovery request | Target-level budget remains unchanged |
| Provider received request but response timed out | Attempt stays charged; look up or reconcile the prior transaction |
| Shared counter store temporarily unavailable | Pause the question route; do not initialize an empty local counter |
| Exhausts question attempts on website, then calls support | Support does not grant extra attempts of the same type outside budget |
| Stranger intentionally exhausts victim's attempts | Does not automatically lock all logins or revoke authenticators |
| Final attempt matches reference data | Completes supplemental signal if still valid; does not grant recovery authority |
| Matching callback arrives after case was canceled | Does not revive case and does not issue a new token |

These scenarios clarify policy semantics before choosing technologies. The invariant to achieve is that the number of actual checks granted never exceeds the budget the system committed to.

## 13. Relation to account recovery authority

For accounts with a lost password, MFA, or passkey, knowledge-answer outcomes can only participate in the case within their defined scope. They do not on their own permit changing recovery email, removing MFA, adding a new passkey, or opening a full session.

The final decision flow must rest on sufficiently trustworthy recovery evidence bound to the right account. If change authority is subsequently issued, that authority must have an explicit action scope, expiration, and single-use control. Decisions on handling sessions and authenticators suspected lost or compromised belong to the recovery-completion step.

Good attempt limits have three traits: budgets persist across sessions and channels; reservation occurs before any comparison; and exhaustion leads to safe handling without unfairly locking the entire account. They reduce guessing opportunities in a remaining route while keeping clear the need to transition to stronger recovery methods.
