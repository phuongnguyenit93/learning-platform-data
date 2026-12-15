# Question Answer Attempt Limits

## 1. Objectives and Usage Context

**Question answer attempt limits** are policies restricting how many times the system allows checking answers for security questions. A policy must clearly define: what counts as one attempt, which entities the budget is bound to, when retrying is permitted, and which actions can alter the budget.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, these limits are examined in flows where users lose passwords, MFA, passkeys, or authentication devices. The goal is to reduce the likelihood that an unauthorized person guesses answers and takes over account recovery authority.

Security questions have a fundamental weakness: answers can be easy to guess, known by acquaintances, or present in public data. OWASP currently presents guidance on security questions for maintaining legacy systems and warns against treating them as acceptable authentication factors in secure software. [OWASP — Choosing and Using Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Choosing_and_Using_Security_Questions_Cheat_Sheet.html#introduction).

Therefore, this lesson uses the context of **a legacy system being risk-reduced and migrated to more appropriate recovery methods**. The limits below are illustrative designs for controlling what remains. Answering correctly does not automatically grant authority to reset passwords, disable MFA, add passkeys, or create full sessions.

After this lesson, learners can:

- Distinguish attempt count limits, rate limits, and cooldowns.
- Design multi-layered budgets to resist IP rotation, new case creation, and parallel requests.
- Implement atomic attempt reservation before checking answers.
- Handle retries, expiration, and infrastructure errors without creating free guesses.
- Protect legitimate account owner access and record sufficient data for investigation.

## 2. What Do Attempt Limits Solve?

### 2.1. Answers Do Not Follow a Random Distribution

Suppose an answer has exactly 100 equiprobable possibilities, the attacker knows that set, and is allowed to try three distinct values. The probability of guessing correctly in this simple model is:

```text
P(success) = 3 / 100 = 3%
```

In reality, answers are not equiprobable. If the three most common values account for 20%, 10%, and 8% of accounts in a hypothetical population, three guesses in that order can cover 38% of the population. These are synthetic numbers to explain the difference, not actual statistics of a product.

If the attacker already knows the answer through personal information, a single check may suffice. Attempt limits reduce online guessing; they do not fix secrets that are already known.

Multiple questions also do not automatically yield independent probabilities. Hometown, school, and place of residence can correlate with one another. Do not mechanically multiply individual question probabilities and conclude the system has high security.

### 2.2. Budgets Must Be Summed Across Every Entry Path

Suppose each challenge allows three attempts, yet a requester can create 100 new challenges. Without an account-bound budget, total checks can reach 300.

Similarly:

- A limit of five attempts per IP can still be bypassed with multiple IPs.
- A limit stored in a cookie can be bypassed by clearing cookies.
- A limit in one instance's memory can be multiplied when running multiple instances.
- Separate limits for web and mobile can push total attempts higher than intended.
- Helpdesk re-checking answers can create an uncounted guessing path outside the counter.

The critical design question is: **what is the total number of candidate answers that all channels combined are actually permitted to check for the same account?**

## 3. Distinguishing Types of Limits

| Mechanism | Question it answers | Illustrative example |
| --- | --- | --- |
| Attempt budget | At most how many candidate answers may be checked? | Up to three answer sets per challenge |
| Rate limit | How many submissions or checks are allowed within a time interval? | Traffic limits per source and per account |
| Cooldown | At the earliest, when is the next check permitted? | Wait until `next_allowed_at` after a wrong attempt |
| Challenge expiry | Is permission to continue the challenge still valid? | Challenge expires after a set duration |
| Recovery step restriction | Once attempts are exhausted, which part is blocked? | Halt the security question branch, switch to another method |
| Account suspension | Should the entire account be restricted? | Separate incident-handling decision requiring appropriate evidence and policy |

A 30-second cooldown still allows many attempts in a day if there is no longer-term budget. A three-attempt budget allowing all three checks at the exact same instant can still generate load and reveal results rapidly without concurrency control.

Challenge expiration does not equate to clearing the account's attempt history. A challenge's lifespan and the retention window for counting attempts are independent concepts.

NIST SP 800-63B-4 specifies failure limiting for authenticators within its applicable scope; 100 is described as an upper bound under applicable conditions and may be set lower. Do not take that figure as a recommendation for "100 security question attempts." [NIST — Rate Limiting](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

## 4. Precisely Defining One Attempt

In the illustrative design of this lesson:

> One attempt is a structurally valid answer set accepted by the server into the verifier after reserving a slot in all required budgets.

A set of three answers counts as one composite candidate if the server returns only an aggregate result and does not store per-question correctness progress for the caller.

### 4.1. Classifying Before Counting

| Scenario | Consumes answer-check budget? | Handling |
| --- | --- | --- |
| Request exceeds allowed size or malformed JSON | No | Reject before verifier; still subject to source rate limits |
| No valid challenge or unauthorized to access challenge | No | Do not check answers; respond per anti-disclosure policy |
| Challenge has expired | No | Stop checking; do not reset account budget |
| Currently in cooldown | No | Do not call verifier; do not extend wait time solely due to blocked requests |
| Budget remains and answer set is well-formed | Yes | Reserve slot before comparing |
| Correct answer within a reserved attempt | Yes | Record passing this step; do not automatically clear account history |
| Client disconnects after server already ran check | Yes | Attempt was already used |
| System cannot determine whether verifier ran | Keep reserved attempt | Handle indeterminate state; do not automatically refund budget |
| Retry of exact same operation that already has a result | Does not create new attempt if idempotency is properly implemented | Return stored result without checking a new answer set |
| Retry with same ID but altered content | Do not grant free check | Reject conflict or require new operation per policy |

The fact that blocked requests do not consume verification attempts does not mean they go uncontrolled. HTTP rate limits and concurrency caps are needed to stop attackers from generating load with requests that never reach the verifier.

### 4.2. Avoiding Partial-Disclosure Verifiers

If the UI says "question 1 right, question 2 wrong," the attacker can keep question 1 fixed and focus on guessing question 2. APIs must avoid returning fields such as:

```json
{
  "question1Correct": true,
  "question2Correct": false,
  "matchedAnswers": 1
}
```

With an all-at-once policy, responses show only the aggregate outcome. Do not provide similarity scores, matching character counts, approximate matches, or hints generated from stored answers.

Changing questions after each failure can also let an attacker fish for easier questions. A challenge's question set must remain fixed on the server side; the account budget persists when a new challenge is created.

### 4.3. Normalization Must Not Become Implicit Multiple Guesses

If the system tries every variant of capitalization, diacritic stripping, transliteration, spell correction, and nicknames for a single submission, one HTTP request can correspond to many actual candidates.

Normalization rules must be defined at answer storage time, applied consistently, and versioned. For Vietnamese, stripping diacritics can merge originally distinct answers. Do not change rules merely to boost match rates without reviewing the impact on guessability.

This lesson does not prescribe a single universal normalization rule. The invariant to hold is that one attempt is evaluated strictly under the published rule, not expanded into unbounded fuzzy search.

## 5. Multi-Layered Budget Design

A policy can combine the following layers:

| Scope | Budget key | Objective |
| --- | --- | --- |
| Challenge | Server-generated challenge ID | Bound a single question session |
| Recovery case | Case ID bound to account | Prevent swapping challenges within the same case to get fresh attempts |
| Account and step type | Tenant + account ID + `SECURITY_QUESTIONS` | Prevent creating multiple cases or switching channels to keep guessing |
| Source | IP or source group trusted by the system | Reduce automated traffic and multi-account probing |
| Client or device | Trust-evaluated signals | Support abuse detection, not as sole key |
| Service-wide | Resource quotas and concurrency caps | Protect verifiers and databases |

Layers combine via logical **AND**: checking is permitted only when every mandatory condition allows it. Remaining attempts in one layer never compensate for an exhausted layer.

### 5.1. Illustrative Policy for Discussion

The following numbers are purely illustrative parameters, not benchmarked for production adoption:

| Parameter | Illustrative value |
| --- | --- |
| Max answer sets per challenge | 3 |
| Account budget in 30-minute sliding window | 5 reserved attempts |
| Account budget in 24-hour sliding window | 10 reserved attempts |
| Challenge lifespan | 10 minutes |
| Cooldown after failures | 5s, 10s, 20s; capped |
| Concurrent checks on the same account | 1 |
| When long-term budget is exhausted | Pause question branch; offer other suitable recovery methods |

An account that uses three attempts in challenge A and opens challenge B has only two attempts left in the 30-minute window, assuming prior attempts still fall inside that window. Challenge B has a local budget of three but cannot use all three.

Source limits need separate tuning based on baseline traffic and network traits. Shared networks, NAT, or proxies can place many legitimate users behind one IP; IP does not reliably identify an individual.

### 5.2. Choosing Window Algorithms Matching Goals

- **Fixed window:** simple to implement but can admit nearly double the limit around window boundaries.
- **Sliding window:** appropriate when guaranteeing total attempts in any given time span never exceed the cap.
- **Token bucket:** controls average rate and permits bursts up to a configured cap; not equivalent to an absolute total cap in every window.
- **Cooldown:** defines the earliest time a next attempt is allowed; must be paired with budgets.

If policy states "no more than five attempts in any 30 minutes," a fixed window aligned to clock half-hours fails to enforce that commitment.

Waiting out a window only ages old attempts out of the window; it does not make answers secret again. Patient attackers can still accumulate attempts over time. This is why dependency on security questions must be reduced.

## 6. Binding Challenges to the Right Account and Step

A challenge must be server-managed state, containing at minimum:

| Field | Purpose |
| --- | --- |
| `challenge_id` | Random identifier, not easily predictable or sequential |
| `tenant_id`, `account_id` | Target account determined server-side |
| `recovery_case_id` | Case containing the active step |
| `purpose` | E.g., `LEGACY_QUESTION_CHECK` |
| `question_set_version` | Question set and answer version in use |
| `normalization_version` | Applied normalization rule |
| `expires_at` | Expiration timestamp |
| `status` | Current state |
| `used_attempts`, `max_attempts` | Local budget |
| `in_flight_attempt_ref` | Reference to currently reserved attempt, if any |
| `policy_version` | Policy governing the challenge |

Knowing a challenge ID is not enough for authorization to answer. The challenge must be bound to an authorized recovery context, including checks on tenant, account, case, and purpose.

In the illustrative context, the requester sees questions only after a precondition step, such as verifying access to a registered channel using an appropriate recovery token. This acts as a barrier reducing abuse and question disclosure; it does not by itself prove the requester met all conditions to recover MFA or passkeys.

Never trust `account_id`, `max_attempts`, `remaining_attempts`, or `verified=true` from the client. Even if the client sends those values, the server must decide strictly from authoritative state.

### 6.1. Reference State Diagram

```mermaid
stateDiagram-v2
    [*] --> READY: Preconditions met
    READY --> EVALUATING: Attempt slot reserved successfully
    EVALUATING --> PROOF_PASSED: Passed and still valid
    EVALUATING --> READY: Failed, budget remaining
    EVALUATING --> EXHAUSTED: Budget exhausted
    EVALUATING --> INDETERMINATE: Outcome could not be determined
    INDETERMINATE --> READY: Old attempt closed, still eligible to try
    INDETERMINATE --> EXHAUSTED: No budget remaining
    READY --> EXPIRED
    EVALUATING --> EXPIRED: Past expiration
    READY --> CANCELLED
    PROOF_PASSED --> [*]
    EXHAUSTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

Cooldown can be represented by `next_allowed_at` instead of a separate state. The `PROOF_PASSED` state indicates only that the question step passed; it does not mean the account is authenticated or recovery is complete.

## 7. Reserving Attempts Atomically

### 7.1. The Read-Then-Increment Bug

The following snippet is unsafe under concurrent requests:

```java
if (counter.getUsed() < limit) {
    boolean matched = answerVerifier.verify(answers);
    counter.increment();
    return matched;
}
```

When the counter is 2 and the limit is 3, ten requests can simultaneously read one remaining slot and all verify answers together. If incremented only on failure, in-flight requests can still exceed the budget before the first result is written.

`synchronized` within one JVM does not solve multiple instances, multiple services, or multiple regions running concurrently.

### 7.2. Separating Reservation and Finalization Phases

A recommended model uses two short transactions with the verification step in between:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Recovery Service
    participant D as Authoritative State Store
    participant V as Answer Verifier
    C->>S: Submit one answer set
    S->>S: Check auth, structure, and source limits
    S->>D: Reservation transaction
    D->>D: Lock account budget then challenge
    D->>D: Check windows, cooldown, expiry, and state
    D->>D: Write reservation and consume attempt
    D-->>S: COMMIT reservation
    S->>V: Verify exact single answer set
    V-->>S: Aggregate result
    S->>D: Finalization transaction
    D->>D: Re-check valid authority and versions
    D->>D: Save result, step state, and audit
    D-->>S: COMMIT result
    S-->>C: Respond per recovery state
```

Conditions for the reservation transaction:

1. Obtain time from a unified server clock source.
2. Lock or conditionally update both account budget and challenge.
3. Check all required account budgets alongside local budget.
4. Check expiration, cooldown, and in-flight concurrency limit.
5. Create a unique reservation and increment counter or append ledger record.
6. Commit before calling the verifier.

For exact sliding windows, a ledger can store timestamps of each reserved attempt. Counting the ledger and inserting a new attempt must share the account budget lock; running `COUNT` then `INSERT` without locking can still exceed the cap.

If using PostgreSQL, `SELECT ... FOR UPDATE` holds locks on selected rows until transaction end and coordinates with other transactions acquiring the same locks. [PostgreSQL — Row-Level Locks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS).

Row locking has no effect if the budget row does not yet exist. Pre-create it or insert with a unique constraint and conflict handling before acquiring locks. All update paths must enforce a consistent lock ordering to reduce deadlocks.

### 7.3. Java Pseudocode for the Two-Phase Flow

This is pseudocode illustrating processing boundaries; authorization, transactions, storage, and verifier components must be implemented separately.

```java
QuestionStepResponse submit(
        AuthorizedRecoveryContext context,
        QuestionSubmission submission) {

    inputPolicy.requireBoundedAndWellFormed(submission);
    sourceLimits.requireAllowed(context.sourceContext());

    // Internally, reserve() re-checks context bindings,
    // all required budgets, cooldown, and state.
    ReserveResult reserve = attemptService.reserve(
            context, submission.challengeId());

    if (!reserve.allowed()) {
        return responsePolicy.forDeniedAttempt(context, reserve);
    }

    AttemptReservation attempt = reserve.reservation();

    VerificationResult result;
    try {
        result = verifier.verifyWholeSet(
                attempt.accountReference(),
                attempt.questionSetVersion(),
                attempt.normalizationVersion(),
                submission.answers());
    } catch (VerifierUnavailableException ex) {
        // Keep the consumed attempt; do not grant a free retry.
        attemptService.markIndeterminate(attempt.reference());
        return responsePolicy.temporarilyUnavailable();
    }

    // finish() takes only server results, never client-sent
    // "answersCorrect" flags.
    FinishResult finish = attemptService.finish(
            context, attempt.reference(), result);

    return responsePolicy.forFinishedAttempt(context, finish);
}
```

`reserve()` must commit the attempt before returning `allowed=true`. If it throws because it cannot reliably reserve budget, execution must not proceed to the verifier.

`finish()` needs to re-check:

- Reservation is still in a finalizable state and matches the account, case, and challenge.
- Challenge has not been canceled, superseded, or expired per policy.
- Question and answer versions have not changed in a way that invalidates the stale result.
- Recovery preconditions and account security state remain appropriate.
- The result has not already been applied by a prior finish call.

On wrong answers, save the failure outcome, update cooldown, and close or continue the challenge per budget. On right answers, transition the step to `PROOF_PASSED` once and mark the challenge used. Deciding to reset or issue a recovery grant belongs to a separate policy step.

Never throw an exception that rolls back failure recording after needing to persist a wrong outcome. The reserved attempt must persist, and the outcome event must be recorded within the designed transaction boundary.

### 7.4. An Authoritative State Store

A database or store supporting suitable atomic primitives can be used. Invariant requirements remain:

- Condition checking and attempt reservation form an effective atomic operation across the protected scope.
- Security counters never read from lagging replicas.
- All instances and channels share the same authoritative budget.
- State is not lost upon application process restarts.
- Data retention is not shorter than the window it needs to protect.

In multi-region deployments, replicating counters via eventual consistency can over-allocate budgets. Choose a model such as routing to an authoritative region per account, strongly consistent storage, or quota allocation with proven total bounds.

Caches may reject early to shed load, but decisions allowing the verifier to run must still pass through the chosen budget-enforcement mechanism.

## 8. Cooldown, Expiration, and Budget Recovery

### 8.1. Backoff Must Have a Cap and Reliable Time Source

An illustrative formula:

```text
delay(f) = min(delay_max, delay_base × 2^(f - 1))
next_allowed_at = failure_recorded_at + delay(f)
```

Where `f` is the failure count in the policy-defined scope, such as the failure streak for the question step on the account. Cap the exponent in code to prevent integer overflow.

Never sleep HTTP threads during cooldown. Store the earliest allowed retry time and return an appropriate response; subsequent submissions are re-checked by the server.

Requests arriving during the wait period should not extend `next_allowed_at`. If every blocked request pushes the wait time farther out, an attacker can keep the user blocked with minimal traffic.

### 8.2. Events That Must Not Create a New Budget

In this design, the following actions never clear the account's shared budget:

- Refreshing the page, signing out, or switching browsers.
- Changing IP, device, or language.
- Creating a new case, requesting a new link, or creating a new challenge.
- Choosing a different question set or switching to another channel's API.
- Getting one question in the set right.
- Expiration of an old challenge.
- One request answering correctly when overall recovery still does not meet requirements.
- Deploying a new application version.

Window budgets recover when old attempts age out of the window per policy. Decisions to reopen a longer-restricted branch require clearly defined conditions, such as completing another recovery method with sufficient assurance or a controlled support process.

If the user successfully authenticates with another strong means, the system can switch to the appropriate recovery path and bypass the need for questions. It is unnecessary to automatically wipe all abuse records to perform that path switch.

### 8.3. Preserving Access for the Account Owner

OWASP warns against locking accounts solely due to attacks on the forgot-password flow, as anyone knowing a username could exploit that to deny service to the victim. [OWASP — Forgot Password, Account Lockout](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-lockout).

In this lesson's design, exhausting question attempts restricts only **the security question step**. It does not automatically lock login via a valid passkey, revoke all sessions, or disable active MFA.

Alternative paths can be a backup authenticator, previously issued recovery codes, or an account-appropriate verification workflow. Policy must consider assurance and risk; do not switch to easier questions, ask for more public info, or let helpdesk bypass rules just because a caller claims urgency.

CAPTCHA may reduce some automation but does not enlarge answer budgets, does not replace identity verification, and does not fix answers that are already known.

## 9. Handling Retries, Failures, and Expired Data

### 9.1. Retries Must Not Become Free Guesses

The earlier pseudocode did not implement request idempotency. In that simple model, a resent request is a new request and can consume another attempt if allowed to verify. Clients should prevent accidental double-submits, though disabling a button is not a security control.

If the product supports idempotency:

- Idempotency keys must be bound to account, case, challenge, and authorized context.
- The first request creates one operation; retries only retrieve the status or result of that operation.
- Never reuse an old ID to evaluate a new answer set.
- Never re-run the verifier merely because the prior response was lost.
- Returned results must continue respecting recovery flow authorization and expiration checks.

To detect altered payloads, the system can use an HMAC fingerprint over a canonicalized request representation, with a protected dedicated key, stored only in short-lived idempotency state. This fingerprint must not be written to audits or used as answer analytics data. Never use an unkeyed hash of low-entropy answers as a fingerprint because it can be reversed.

Another option is disallowing payload resends for old operations and letting clients only poll status by operation reference. To submit a new answer set, a new operation must be created and go through reservation.

### 9.2. Process Crash After Reservation

If a server crashes after reservation, it is impossible to be certain the verifier did not run simply because no result was saved. The conservative rule in the example keeps the consumed attempt and transitions the reservation to `INDETERMINATE` after a processing timeout.

Cleanup tasks must:

1. Process only reservations that are genuinely past timeout.
2. Transition state via conditional updates without overwriting just-completed results.
3. Clear the in-flight marker only when the reference still points to that exact reservation.
4. Never decrement used attempts in the window.
5. Prevent late-arriving old workers from applying results after the reservation was finalized or superseded.

Versions or fencing tokens can reject late results. The "one in-flight attempt" limit here means one attempt still authorized to produce a valid outcome; if old workers still consume CPU after timeout, task management and resource limits are also needed.

Automatically refunding every attempt on timeout can create zero-cost guessing paths. If a system outage causes a legitimate user to lose an attempt, the remedy is another recovery method or a controlled support process.

### 9.3. Counter Retention Must Cover the Protection Window

If a challenge expires in 10 minutes but the account budget evaluates 24 hours, account history must not be purged on the challenge's TTL.

Distinguish among:

- **Limit-enforcement data:** persists long enough to compute windows and settle in-flight tasks.
- **Idempotency data:** persists for the supported retry period and related security needs.
- **Audit logs:** have separate retention per investigation needs and organizational policy.

Rotating HMAC keys, changing schemas, or migrating storage must not silently create fresh counters for the same account. If enforcement data is lost, the system must recognize an untrusted state rather than assuming used attempts equal 0.

### 9.4. When the Quota Store Is Unavailable

If the budget cannot be confirmed, do not proceed to check answers. Return a temporary error or switch to another policy-appropriate method, while emitting operational alerts.

This halts only checks depending on the failing counter. It does not require locking the whole account or disabling working authenticators.

Keeping per-instance local counters as fallback can multiply budgets by instance count. If a fallback mechanism is required, its aggregate total bound must be designed before deployment.

## 10. User Feedback and Anti-Disclosure

OWASP notes that messages, HTTP status codes, and processing times can create differences revealing account state. Generic UI messages alone are insufficient if APIs still return distinguishable details or behaviors. [OWASP — Authentication and Error Messages](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages).

Response design should distinguish two contexts:

| Context | Appropriate information |
| --- | --- |
| Caller entering only username or email at flow start | Uniform response, confirming neither account existence nor exhausted question attempts |
| Caller holding a valid authorized recovery challenge | May be instructed to wait, informed the challenge expired, or guided to switch methods per policy |
| Authorized internal audit system | Exact reason code, blocking limit layer, and linked identifiers |
| Support tools | Portion of state needed for support; never view answers or arbitrarily bypass budgets |

Example response in an authorized challenge context:

```json
{
  "status": "WAIT_REQUIRED",
  "message": "You can try again later or choose another recovery method.",
  "retryAfterSeconds": 20
}
```

`retryAfterSeconds` is strictly for UX. Even if the client edits it to 0 or skips the countdown, the server still checks `next_allowed_at`. If the budget is exhausted or the challenge will expire before the next attempt, responses should guide accordingly rather than promising an attempt will be available after waiting.

HTTP 429 can be used for rate-limited situations per API contract. Status codes and headers must stay consistent with each endpoint's anti-disclosure requirements.

A single random delay does not guarantee timing-analysis resistance when attackers collect many samples. Evaluate observable execution branches, avoid early exits leaking per-question outcomes, and limit how many samples an attacking source can collect.

Do not make users burn attempts on client-detectable input errors: provide format guidance, reasonable length limits, and required-field warnings. Such aids must never disclose stored answers.

## 11. Bypass Paths to Proactively Close

| Bypass path | Root cause | Appropriate control |
| --- | --- | --- |
| Creating a new case after three failures | Counting only per case | Shared account budget |
| Switching from web to mobile or helpdesk | Each channel has separate counters | Use unified limit service or equivalent mechanism with total bound |
| Rotating IPs continuously | Counting only per source | Combine account and source budgets |
| Spoofing IP headers | Trusting caller-supplied headers | Take source info only from configured trusted proxy chains |
| Sending parallel concurrent requests | Checking answers before reserving slot | Atomic reservation and concurrency controls |
| Swapping question IDs in payload | Server trusting client question set | Fixed question set in server-side challenge |
| Reusing same idempotency key with new answers | Deduplicating only by ID | Bind operation to content or forbid re-evaluating payloads |
| Waiting for restart or cache flush | Non-durable counters | Authoritative state store and state-loss policy |
| Exploiting window boundaries | Fixed window misaligned with promise | Choose algorithm matching window semantics |
| Intentionally causing timeouts | Auto-refunding on unknown outcomes | Keep reserved attempt, control late tasks |
| Asking staff to "try for me" | Support tools outside budget | No unlimited checking; prioritize appropriate alternative verification paths |

Key cardinality in the rate-limiting store is also a resource. If every nonexistent username creates a long-lived record, attackers can grow data unboundedly. Control public inputs and cardinality, creating account state only once the server has identified a valid target and eligible flow.

## 12. Audit and Operational Metrics

### 12.1. Recording Enough to Prove Limits Are Enforced

A reservation or finalization event can include:

```json
{
  "event_type": "recovery.question_attempt_finished",
  "attempt_ref": "attempt_demo_07",
  "tenant_ref": "tenant_demo_01",
  "account_ref": "account_demo_24",
  "recovery_case_ref": "case_demo_09",
  "challenge_ref": "challenge_demo_03",
  "occurred_at": "2026-11-23T03:00:15Z",
  "outcome": "NOT_MATCHED",
  "challenge_used_attempts": 3,
  "challenge_limit": 3,
  "account_window_30m_used": 3,
  "policy_version": "legacy-question-policy-v4",
  "next_state": "EXHAUSTED"
}
```

The values above are synthetic. `account_ref` should be a controlled internal reference; there is no need to use email as a correlation key in logs.

Never log answers, full request bodies, answer hashes, answer fingerprints, recovery tokens, or hint content. Detailed per-question outcomes, if unnecessary for business logic, should also neither be generated nor stored.

Distinguish **reserved**, **verified**, **finished**, and **blocked before verification** events. Do not count every HTTP 429 as an actual answer guess.

### 12.2. Monitoring Both Security and Usability

| Metric | Meaning |
| --- | --- |
| Verifier executions without valid reservation | Sign of a control bypass; target is zero |
| Answer sets evaluated per account in window | Direct check against policy |
| Reservations without outcomes | Detect task failures, timeouts, or potential exploitation |
| Throttled rate per account vs. per source | Distinguish focused attack from impacted shared source |
| New cases created after challenge exhaustion | Detect budget-refresh attempts |
| Rate of users successfully switching methods | Evaluate ability to continue recovery |
| Duration legitimate users are blocked on question step | Identify impact of cooldowns and outages |
| Share of recoveries still depending on questions | Track progress retiring legacy mechanism |

Alerts should lead to concrete action: inspect attack sources, investigate reservation errors, assist method switching, or fix configuration. Do not automatically send an email after every wrong attempt, as that can create a harassment vector against the victim's inbox. Abnormal activity notifications need their own frequency limits and policy.

## 13. Illustrative Walkthrough

A requester passed the challenge access precondition. The account uses the policy from Section 5; all attempts below occur within the same 30-minute window.

| Timestamp | Action | Result |
| --- | --- | --- |
| 09:00:00 | Submit 1st wrong answer set on challenge A | Consumes 1st attempt; wait until 09:00:05 |
| 09:00:05 | Submit 2nd wrong answer set | Consumes 2nd attempt; wait until 09:00:15 |
| 09:00:15 | Submit 3rd wrong answer set | Challenge A exhausted; account cooldown until 09:00:35 |
| 09:00:16 | Create challenge B and submit immediately | Not checked due to cooldown; account budget still has 3 used |
| 09:00:35 | Submit wrong answer set on B | Consumes 4th account attempt; next backoff is 40 seconds |
| 09:01:15 | Submit another wrong answer set on B | Consumes 5th attempt; 30-minute window budget exhausted |
| 09:01:16 | Rotate IP and send twenty parallel requests | Zero new verification attempts |
| Afterward | Choose another recovery method | Evaluated under that method's policy, without clearing question history |

Because the account limit was reached, challenge B could not spend its last local attempt within that window. As time passes, retry eligibility depends simultaneously on the long-window budget, challenge expiry, cooldown, and case state.

If the requests in the parallel burst caused the verifier to execute again, the bug lies in budget enforcement, even if the UI still displays "attempts exhausted."

## 14. Verification Scenarios During Implementation

The following table lists verification criteria for implementers, not a report that a specific system has run these tests.

| Scenario | Passing condition |
| --- | --- |
| One attempt left, multiple requests sent across instances | No more than one new candidate is accepted for verification |
| Creating new case or challenge | Does not clear remaining account attempts in window |
| Switching channels or rotating IPs | Account budget remains intact |
| Sending requests during cooldown | Verifier does not run; cooldown is not extended solely by blocked requests |
| Modifying client-side countdown | Server-side decision remains unchanged |
| Testing near two-window boundary | Attempt counts match published algorithm semantics |
| Server crashes after reservation | Attempt persists; not auto-refunded; late task cannot apply stale result |
| Quota store unavailable | Does not verify answers via an unguarded path |
| Retrying same operation | Does not evaluate a new answer set under the old operation's authority |
| One question right and one question wrong | Does not return per-question individual results |
| Challenge expires while verifier runs | Does not apply out-of-window result per policy |
| Answers updated in another flow | Stale-version result is not accepted automatically |
| Attack targets question branch | Valid login paths and other recovery methods are not automatically locked |
| Restart, scale-out, or region failover | Does not create extra budget beyond designed limits |
| Inspecting logs, traces, and support tools | No answers, answer hashes, or recovery tokens are logged |

The most important condition is being able to prove that actual verification executions are bounded system-wide. When migrating away from security questions, disable both legacy endpoints and support handling paths to avoid leaving a UI-removed mechanism active in the backend.

## 15. Reference Documents

- [OWASP — Choosing and Using Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Choosing_and_Using_Security_Questions_Cheat_Sheet.html): legacy system context and fundamental limits of security questions.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): automation resistance and avoiding response-based disclosure.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): preventing recovery flow abuse and victim account lockout risk.
- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): scope of throttling requirements for authenticators.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row-locking behavior when building reservation transactions.
