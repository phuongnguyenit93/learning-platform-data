# Automated guessing attacker in the account recovery flow

## 1. The threat to model

**An automated guessing attacker uses software to test large numbers of candidate values to bypass a verification step in the recovery flow.** The target value may be an OTP, backup code, password reset token, change-cancellation confirmation code, or answer to a weak verification step.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, users may lose their password, MFA, passkey, or authentication device. When that happens, the system opens an alternative path to prove account control. That alternative path becomes a target if an attacker can submit enough guesses, regenerate challenges, or switch to a channel with weaker conditions.

Example: Lan loses the phone containing her authenticator app. The service permits recovery via an OTP sent to the registered email, followed by enrolling new MFA. An attacker knows Lan's email but does not control the mailbox. They submit OTP values programmatically and look for ways to expand attempt counts. If guessing the OTP right suffices to attach new MFA, a weak verification step can lead to account takeover.

Three outcomes must be distinguished:

| Outcome | Meaning for the threat model |
| --- | --- |
| Bypassing recovery evidence | Attacker guesses a value accepted by the backend |
| Account takeover | Attacker completes remaining steps to replace factors or gain access |
| Disrupting recovery | Attacker exhausts attempt budgets, triggers mass emails or SMS, making it hard for the owner to finish |

Guessing one step right does not always mean completed takeover. However, that step must not be dismissed merely because another confirmation screen sits behind it: one must specify exactly what evidence the later screen requires and whether it is enforced on the backend.

## 2. Capabilities, objectives, and boundaries of the actor

### 2.1. What the attacker should be assumed capable of

A realistic model may assume the actor can:

- Know or infer emails, phone numbers, or usernames of many targets.
- Call APIs directly instead of using the browser UI.
- Rotate IP addresses, browsers, cookies, and device fingerprints.
- Run many concurrent requests, distribute across machines, and vary pacing.
- Recreate recovery sessions, request code resends, and switch between endpoints.
- Observe HTTP status codes, response payloads, response times, and throttling points.
- Probe slowly over long periods, or spend a few guesses across very many accounts.

These capabilities do not imply the actor controls mailboxes, SIMs, or servers. For the pure guessing problem, state the assumption that codes are generated properly and have not leaked. If a code appeared in logs, was stolen via phishing, or was sent to an address controlled by the actor, that is a different path; increasing entropy will not fix that leak.

### 2.2. Assets to protect

Assets go beyond the current password. Protect:

- Authority to change password, MFA, passkeys, and recovery contact info.
- Authority to issue sessions, refresh tokens, or enroll new factors.
- Confidentiality of recovery codes and tokens.
- Legitimate users' ability to recover.
- Budgets for sending email, SMS, request handling, and support.
- Information about whether an account exists or is undergoing recovery.

A flow that prevents takeover yet allows bots to lock any user's recovery path still carries significant risk.

### 2.3. Guess distribution patterns

| Probing pattern | Distribution | Weakness commonly exploited |
| --- | --- | --- |
| Single-target focus | Very many attempts against one account | Missing per-account or per-purpose limits |
| Multi-target spraying | A few attempts per account | Detection triggered only on massive single-account volume |
| Distributed sources | Many IPs probing one target | IP-only rate limiting |
| Challenge regeneration | Each new code or session grants fresh attempts | Budget reset on resend |
| Channel or endpoint switching | Alternating across email, SMS, app, and legacy APIs | Paths granting the same authority counted separately |
| Low-and-slow probing | Few requests per time window | Monitoring only short burst spikes |

Count guesses according to how the actor benefits, not solely according to how APIs are split across services.

## 3. Data flow and trust boundaries

A code-based recovery flow can be depicted as follows:

```mermaid
flowchart LR
    A[User or bot] --> G[Request gateway]
    G --> R[Recovery service]
    R --> B[Attempt budget and anti-abuse store]
    R --> C[Challenge and single-use grant store]
    R --> I[Account and factor state]
    R --> D[Email or SMS delivery service]
    D --> U[Registered contact channel]
    R --> P[Narrowly scoped setup grant]
    P --> F[Replace factors and handle sessions]
```

Boundaries to watch carefully:

1. **From client to backend:** fields like `attempt_count`, expiration time, CAPTCHA state, or verification results sent by the client are not authoritative.
2. **From API gateway to recovery service:** a gateway limit can be bypassed if another API or internal route is reachable.
3. **Across service replicas:** in-memory counters per instance do not create a shared budget.
4. **From code check outcome to factor-change authority:** a valid code must produce authority with the right purpose and scope, not silently open all sensitive operations.
5. **From code-send job to receiving channel:** a successful send request does not prove the requester controls the channel.

Unguessable challenge IDs help limit certain probing techniques, yet do not replace code attempt limits. If anyone knowing an email can create a challenge for that account, the actor can still obtain a challenge ID themselves and guess its corresponding OTP.

## 4. Guessing surfaces extend beyond the OTP input box

| Surface | Scenario worth examining | Condition to protect |
| --- | --- | --- |
| Recovery request | Bot initiates across many accounts to learn state or trigger sends | Issuance throttling, appropriate public responses, and cost control |
| OTP verification | Bot tries many values for a live code | Finite budget, expiration, and atomic checking |
| Code resend | Bot requests new code for extra attempts or multiple live codes | Code replacement rules and continuous budget |
| Link tokens | Token has low entropy or derives from predictable data | Cryptographic randomness and sufficiently large space |
| Backup codes | Trying many codes against the lost-MFA endpoint | Limits per account, evidence type, and single-use enforcement |
| Questions or personal data | Bot tries common values or data leaked elsewhere | Evaluate evidence quality; do not treat public data as strong secrets |
| New factor enrollment step | Bot calls setup API directly without a valid recovery grant | Backend checks narrow grant, right account, and right purpose |
| Secondary endpoint or legacy version | Bot switches to a less-controlled path | Uniform enforcement of anti-abuse decisions and grant conditions |

Do not assume every factor is a secret string guessable like an OTP. For example, a challenge in a passkey protocol is not a secret the user keeps hidden; knowing the challenge does not suffice to forge a valid signature. In this context, actors typically target the fallback step to enroll a new passkey or bypass the old factor.

If an OTP intended for email verification is accepted by another endpoint to disable MFA, authority scope has expanded. That is a purpose-binding failure, even when the code was randomly generated well.

## 5. Estimating guessing success probability

### 5.1. Code space and effective attempt count

Suppose a six-digit code allowing leading zeros is drawn uniformly across all values:

```text
N = 10^6 = 1,000,000 values
```

If there is a single fixed valid code and the actor tests `q` distinct values before expiration, the success probability is `q / N`, for `q <= N`.

If each guess is independent, allowing repeated values, the probability is:

```text
P = 1 - (1 - 1/N)^q
```

When `q` is small compared to `N`, both models yield close results. For instance, five distinct guesses against a six-digit code give:

```text
P = 5 / 1,000,000
  = 0.000005
  = 0.0005%
```

This number is meaningful only under the stated assumptions. If generation is biased, the actor knows part of the code, or they can try more at another endpoint, the above result cannot be used as-is.

### 5.2. Multiple targets increase aggregate risk

Suppose there are 100,000 target accounts, each with a valid six-digit challenge where the actor can submit five distinct guesses. Assuming codes across accounts are independent:

```text
P(at least one correct guess)
    = 1 - (1 - 5/1,000,000)^100,000
    ≈ 39.3%
```

This example illustrates cumulative risk; it does not assert every real system has that many live challenges available. Challenge creation capability, issuance throttling, lifetimes, target count, and subsequent evidence all affect outcomes. Guessing correctly also does not prove account takeover is complete.

Nevertheless, looking solely at a tiny single-account rate can cause design teams to underestimate risk at service scale.

### 5.3. Multiple simultaneous live codes widen the accepted value set

If the system simultaneously accepts `c` distinct codes within the same space `N`, a single uniform guess has probability `c/N` of hitting an accepted value. With `q` attempts, a simple upper bound is:

```text
P <= min(1, q × c / N)
```

This bound is helpful for recognizing the impact of retaining multiple old codes, though it does not replace a specific model of generation, replacement, and consumption. If codes change over time, the accepted set at each point in time must be examined.

### 5.4. TTL alone does not create a small budget

Short time-to-live reduces the window in which a code can be used. It does not stop bots from sending many requests within that window. Without effective attempt limits, multiple sources and concurrent connections can produce huge attempt counts before TTL expires.

For link tokens that users do not need to type, a far larger random space than manual OTPs can be used. Illustrative example: with a uniform 128-bit random token, one valid value, and one billion distinct guesses, pure guessing probability is approximately `10^9 / 2^128`, or around `2.94 × 10^-30`. This result excludes token leaks or verification bugs.

Entropy, lifetime, attempt budgets, and permission binding solve different parts of the problem. Do not use a TTL number or a token length as a substitute for the entire threat model.

## 6. Designing attempt budgets around the authority the actor wants

### 6.1. Combining multiple limit dimensions

No single counter key meets all goals:

| Limit dimension | Primary purpose | Limitation when used alone |
| --- | --- | --- |
| Per challenge | Block heavy guessing on a specific code or grant | Can be reset by regenerating challenges |
| Per account and purpose | Aggregate attempts aiming at the same recovery privilege | Must manage denial-of-service risk against the victim |
| Per receiving channel or destination | Curb harassment and code-issuance costs | Does not stop verification attempts across multiple destinations |
| Per IP or network range | Reduce traffic from one source | Bots rotate sources; many legitimate users may share networks |
| Per device or session with signals | Add behavioral context | Cookies and device markers can change or be spoofed |
| Service-wide or risk tier | Spot multi-target spraying attacks | Must prevent one attack wave from shutting down all recovery |

Counters can use time windows, per-batch budgets, or other suitable mechanisms. What must be specified is which requests count, when budgets replenish, enforcement latency, and possible overshoot.

If using fixed windows, evaluate bursts immediately before and after window boundaries. Do not describe a limit as an absolute uniform cap when the actual algorithm allows boundary bursts.

Parameters like "maximum five entries" in this lesson are calculation examples only. Production policy must rely on code space, proof channel, target count, value of granted authority, and disruption potential; do not copy that number as a universal safe default.

### 6.2. Resending must not open unlimited guesses

A mistake-prone design:

```text
Each challenge has 5 attempts.
Each resend creates a new challenge with 5 attempts.
No shared budget per account and purpose.
```

An actor can turn "five attempts" into hundreds by requesting new codes. The flaw persists if the resend endpoint and new-request endpoint maintain separate counters.

Specify the relationship between:

- Code issuance or resend budget.
- Per-challenge verification budget.
- Cumulative budget per account and requested authority.
- Enforcement duration and conditions to switch to another verification flow.

If issuing a new code invalidates the old code, consider bots continuously generating codes so the code the user just received always fails. You can throttle resends, reuse an existing valid challenge per policy, or require extra conditions before replacement. Any choice must state the active code set clearly and never reset budgets arbitrarily.

### 6.3. Switching channels must not erase relevant history

Email and SMS may have separate limits protecting delivery destinations, yet if both grant MFA replacement authority, a shared evaluation layer for that authority is required. The actor should not exhaust budgets on each channel and then continue via a mobile app or legacy API as a brand-new user.

When it is not yet known whether an account exists, resource controls for public requests are still needed. Do not skip counters for nonexistent accounts in a way that creates an easily probed distinction from real accounts.

## 7. Atomic execution under concurrent requests

### 7.1. Check-then-increment counters are insufficient

Suppose only one attempt remains. Twenty concurrent requests all read "one remaining," then all check the code before incrementing failure count. The system granted far more guesses than policy allows even though every request executed a limit check.

Per-instance counters also multiply total permitted attempts by the number of running servers. Stale caches or an unchecked endpoint can likewise break effective budgets.

Reserving an attempt and deciding acceptance must have a consistent ordering. Conditional updates, locks, transactions, or equivalent mechanisms may be used. Regardless of technology choice, actual atomicity must be verified; merely using a shared store does not prove every operation is atomic.

### 7.2. Illustrative code-check specification

The snippet below is pseudocode expressing conditions to coordinate, not an implementation to copy verbatim:

```text
verifyRecovery(challengeId, submittedCode, requestContext):
    enforce traffic and cost controls at entry point

    within designed coordinated update scope:
        read authoritative challenge
        determine accountId and purpose from server-side data
        check challenge is valid, unused, and unrevoked
        check account lifecycle still permits this operation
        check required account, purpose, and context bindings

        reserve one attempt from mandatory budgets
        if unable to reserve attempt:
            do not evaluate candidate as a permitted guess

        compare candidate code against stored evidence
        if mismatch:
            retain consumed attempt and record outcome
            do not return distinguishing info useful for probing

        if match:
            consume challenge exactly once
            create narrowly scoped setup grant
            commit related changes consistently

    return outcome appropriate to caller's authorized visibility
```

Two easily missed points:

- **Failed attempts must be persisted.** If throwing an error rolls back the transaction holding the counter, bots can guess wrong without consuming budget.
- **One valid code must not create multiple independent grants due to races.** If network-error retries must be supported, retries should return the same permitted result or completed status rather than minting new recovery grants.

If shared budgets, challenges, and setup grants live in separate stores, coordination must be specified. For example, reserving an attempt upfront may burn one attempt if downstream processing fails; weigh this for UX and operations. Do not refund an attempt that actually checked a candidate code merely because the request timed out.

Do not hold database transactions open while waiting to send SMS or call external services. Dispatching notifications and verifying codes are tasks to coordinate by design, not by dragging network side effects into a long transaction.

### 7.3. When rate-limiting infrastructure fails

If the budget store is down, letting every request pass unthrottled turns an operational outage into an unlimited guessing window.

Define a degraded-mode policy: reject sensitive steps cleanly, apply an evaluated fallback limit, or switch to a path with suitable evidence. If the fallback limit lives per instance, calculate maximum overshoot across active instances; never treat it as equivalent to a shared budget.

User messages should indicate how to proceed appropriately. Do not return details telling the actor exactly when defenses are offline.

## 8. Generating, storing, and binding evidence

### 8.1. Unpredictable values from generation time

Codes or tokens must come from a cryptographic random source with a distribution matching the modeled space. A six-digit code of the right length derived from timestamps, sequence numbers, or account info can be vastly more predictable than the one-million-possibility model.

Challenge identifiers, OTPs, and post-verification setup grants serve different roles. Do not use a short manually entered code as a long-lived access token for all remaining steps.

### 8.2. Storing codes does not mean storing plaintext

Never write codes or tokens into logs, analytics URLs, traces, or error messages. A high-entropy token loses its protection if exposed via observability paths.

For small-space OTPs, storing an unkeyed hash still lets anyone reading the database enumerate the entire space to find the code. One design option is using a server-side keyed MAC bound to context such as challenge ID and purpose, with keys managed separately from challenge records. This does not replace data access controls or online guessing limits.

For very large random tokens, storing hashes for lookup or verification has different properties than short OTPs. Evaluate each secret type rather than forcing a single storage pattern onto every form of evidence.

### 8.3. Binding to the right authority and right moment

Server-side records need enough information to decide:

- Which account the evidence belongs to and which operation it serves.
- When it was issued, when it expires, and whether it was used or revoked.
- How many attempts remain and whether it fits within shared budgets.
- Whether any security or lifecycle change has invalidated old evidence.
- Upon success, what authority is granted, for how long, and for how many uses.

Accounts that were deleted, policy-disabled, or blocked from recovery must not reactivate merely because an old code still matches. A valid code is one input to a decision, not an override for all other conditions.

Upon recovery completion, handle remaining recovery grants and sessions per risk level, and notify trusted channels per policy. Do not restore old sessions or auto-skip MFA requirements just to shorten the flow.

## 9. Stopping bots while preserving legitimate recovery

### 9.1. Do not turn attempt limits into a victim-lockout tool

If knowing an email suffices to permanently lock an account after a few wrong tries, the actor no longer needs to guess right. They use the defense mechanism itself to block the account owner from accessing or recovering.

Distinguish between:

- Rejecting further guesses on a single challenge.
- Temporarily throttling evidence issuance or verification.
- Locking normal login.
- Terminating or disabling the account.

A counter tripped on a public flow should not automatically trigger all remaining consequences. Depending on risk, use progressive delays, multi-dimensional throttling, extra evidence, or verified resolution paths. Unlock conditions must be server-controlled and must not create an infinite budget reset.

### 9.2. CAPTCHA and device signals are supplementary layers only

CAPTCHA can raise automation costs, yet actors can hire solvers, use relay services, or bypass them otherwise. Passing a CAPTCHA does not prove account control.

Similarly, a "clean" IP, familiar cookie, or low-risk device should not turn a wrong OTP into a valid one. Signals adjust traffic handling and verification level within defined policy.

Delays must be enforced on the backend. A JavaScript countdown timer does not stop bots calling the API directly. Nor should servers hold excessive open connections just to sleep-delay, exhausting service resources before throttling the actor.

### 9.3. Public responses must not become an account enumeration tool

Before callers are authorized to know account state, avoid returning differing messages such as "email does not exist," "account recovering," and "code valid but missing MFA" in ways enabling bulk enumeration.

Examine HTTP codes, response structures, processing times, throttling behaviors, and triggered notifications. Not every request needs identical timing, yet processing branches should not emit clear, consistent distinguishing signals.

Once inside an authorized context, users need clear enough guidance: whether the code expired, whether resends are throttled, and which support paths exist. That clarity must stay within the scope of permitted disclosure.

### 9.4. Fallback paths must maintain appropriate evidence levels

When a user no longer has their phone or passkey, another channel may be needed. Do not let bots simply click "I can't use this method" to drop into easily guessed questions or have support skip verification.

Manual support needs its own authority, evidence, and controls. Failing an automated rate counter is not evidence that the requester is the account owner.

## 10. Design scenario: Five attempts, yet effectively not five

A service allows resetting MFA using a six-digit OTP sent to the registered email. Each challenge allows five wrong tries. New codes remain valid independently of old ones, creation limits are IP-only, and the mobile API uses a separate counter.

An attacker knows the victim's email without reading the mailbox. They rotate IPs, create 20 live challenges, and submit five distinct values to each challenge.

If the codes are independent and lack a shared limit, 100 comparisons are accepted across 20 challenges. The probability of at least one hit is roughly `100 / 1,000,000` while probabilities remain small, under the stated assumptions. That excludes additional attempts on the mobile API.

Do not compute this as `100 × 20 / 1,000,000` for this exact scenario: each request checks against only one challenge's code. The factor of 20 only applies if an endpoint actually accepts any code in the 20-code set per attempt. Distinguishing these two behaviors avoids both underestimating and exaggerating risk.

A fix requires coordinating multiple decisions:

1. Enforce a shared verification budget per account and MFA-reset purpose across all equivalent APIs.
2. Limit issuance, resends, and simultaneous live challenges; define clearly when old codes expire.
3. Reserve attempts and consume codes atomically, even when requests hit multiple instances.
4. Once evidence suffices, issue a grant usable only to configure the allowed factor, with expiration and single-use.
5. Handle remaining recovery grants, sessions, and notifications upon completion.
6. Monitor multi-target spraying while providing a path for users whose budgets were exhausted by bots.

This plan must still be evaluated against email trust levels and account value. Strong guessing controls do not by themselves prove a single email channel always suffices for every MFA reset request.

## 11. Observability and requirements for specifications

### 11.1. Useful signals

Track issuances, resends, failed verifications, budget rejections, successes, and completed factor replacements. Distinguish raw request counts from code comparisons actually permitted.

Notable patterns include:

- One account receiving probes from multiple sources.
- One source or cluster trying a few attempts across very many accounts.
- Many new challenges appearing right after previous challenges exhaust attempts.
- Traffic shifting between channels or endpoints after throttling.
- Verification spikes without corresponding growth in legitimate completions.
- Unusual increases in resends, blocks, or support escalations among legitimate users.

Use operational identifiers and appropriate reason codes, with controlled access and retention periods. Do not log OTP candidates, tokens, passwords, or full contact channel contents solely for attack analysis.

A high count of blocked requests does not suffice to conclude the design works. Observe the requests that still got through, budget overshoot, and legitimate users' completion rates. Slow or distributed attacks may not create obvious traffic spikes.

### 11.2. Behavioral properties to verify during testing

| Scenario | Expected outcome |
| --- | --- |
| Multiple concurrent requests when only one attempt remains | Permitted checks do not exceed the stated budget guarantee |
| Requesting new code, resending, or opening another session | Does not automatically replenish the entire shared budget |
| Rotating IP, cookies, or switching to mobile API | Shared per-account and per-purpose limits remain enforced |
| Submitting wrong code and transaction errors out | Permitted check attempt is still counted |
| Concurrent submission of the same valid code | Does not create multiple independent recovery grants |
| Retrying after timeout | Does not open extra guesses or re-issue grants outside policy |
| Using code for another account or purpose | Rejected on the backend |
| Using old code after grant revocation or lifecycle change | Does not alter factors or issue sessions violating current conditions |
| Budget store loses connectivity | Does not leave sensitive steps open to unlimited guessing |
| Bot exhausts victim's budget | Does not permanently lock the account by default; handling path exists |
| Low-volume probing across many targets | Ability to observe aggregate risk and apply suitable controls |
| Inspecting operational logs and traces | Yields no usable codes or tokens |

A complete specification must answer three questions: how many useful guesses an actor can make, what authority those guesses can obtain, and how the legitimate owner continues under abuse. The answers must remain consistent across the UI, APIs, instances, and every fallback path of the recovery flow.
