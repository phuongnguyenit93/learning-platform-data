# Limiting Attempts and Preventing OTP Code Reuse

## 1. The Problem: A Correct Code Is Not Always Used Properly

One-Time Passwords (*OTPs*) are typically short and easy to type, such as six digits. That convenience creates two design risks:

- **Online code guessing:** if the system allows unlimited tries, an attacker can keep submitting guessed codes until hitting a match.
- **Code reuse (*replay*):** if the server re-accepts an OTP that already succeeded, the same proof can open extra sessions or approve extra actions.

For instance, an employee gets a six-digit TOTP from an authenticator app and logs in successfully on browser A. While that code remains displayed in the app, another request submits **that exact code** from browser B. If the server only checks the code against the current time **without marking it used**, the second request may also succeed.

This lesson belongs to the **One-Time Passwords** chapter, module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to **understand the nature of multi-factor authentication and related factors**. It covers **general security**, independent of programming languages or products.

**Core principle:** The verification server (*verifier*) must **limit guesses** and **accept each valid code at most once within its applicable validity scope**. Expired codes must never revive; resending a code or starting a new session must never erase failure history for a throttled subject.

## 2. Learning Objectives

After this lesson, you can:

1. Distinguish **correct code**, **still valid**, **right context**, and **never previously used**.
2. Explain why a six-digit OTP needs *rate limiting* even when a password is already required.
3. Design limits by account/authenticator, challenge, request source, and delivery channel.
4. Distinguish replay protection across **TOTP**, **HOTP**, and **random codes sent over SMS/email/apps**.
5. Spot bugs that reset failure counters on requesting a new code, logging in again, or changing IP addresses.
6. Understand why marking a code as used must be **atomic** across authentication servers.
7. Balance anti-guessing against risks of **false account lockouts**, service disruption, and code-sending abuse.
8. Verify authentication behavior through practical scenarios and security acceptance criteria.

## 3. OTP Types and State Requirements

| Type | How Is the Code Generated? | How Is Validity Bounded? | Replay-Prevention State |
|---|---|---|---|
| **TOTP** (*Time-Based OTP*) | From shared secret and time step | Time window, bounded clock skew | Store accepted time step/code per authenticator |
| **HOTP** (*HMAC-Based OTP*) | From shared secret and counter | Device counter and finite search window | Advance verifier counter on success; never re-accept older values |
| **SMS/voice/email OTP** | Service generates random code and sends via channel | Expiration and purpose of each challenge | Store challenge state: unused, consumed, expired, revoked |
| **Transaction approval code** | Can be OTP or dedicated challenge | Besides expiration, must bind to specific transaction | Mark used **for that exact transaction**, unusable for others |
| **Recovery code** | Backup code set issued to user | Typically valid until used/revoked | Each recovery code is consumed once |

**Do not equate OTP with MFA.** An OTP can be one factor in an MFA process; a code delivered to **the same compromised channel** or used as the sole login mechanism does not prove the system has two independent factors. Attempt limits and replay protection only safeguard **one portion** of authentication.

## 4. Concise Threat Model

~~~mermaid
flowchart TD
    U["Legitimate user"] -->|"Receives or generates code"| O["OTP"]
    O --> V["Verifier"]
    A["Party without code"] -->|"Repeated guesses"| V
    B["Party with old code"] -->|"Resends used code"| V
    C["Multiple sessions/IPs"] -->|"Distributes requests"| V
    V --> L["Shared attempt limits"]
    L --> X{"Valid code, unexpired,<br/>right context, unused?"}
    X -- No --> R["Reject + record"]
    X -- Yes --> T["Atomic consumption"]
    T --> S["Issue session or allow action"]
~~~

**Assets to protect:** accounts, login sessions, transactions, authenticators, code-generation secrets, and service availability for legitimate users.

**Attack vectors to consider:** continuous guessing from one source, distributed guessing from many sources, requesting resends to refresh guess budgets, submitting the same code in two sessions, sending concurrently to multiple servers, and exploiting weaker recovery paths.

**Trust boundary:** a phone or authenticator app can generate/receive codes; yet only the **server-side verifier** decides acceptance, counts failures, records consumption, and grants access. UI-only limits are insufficient because requests can bypass the UI and hit the server directly.

## 5. Why Are Attempt Limits Mandatory?

A six-digit OTP has **1,000,000 possibilities** from `000000` to `999999`. If the code is chosen randomly and uniformly with **one** valid value, the chance of guessing right on **one try** is:

\[
P \approx \frac{1}{10^6}.
\]

If multiple distinct codes may be tried, cumulative probability grows. Intuitively, when attempts are small compared to the code space:

\[
P_{\text{success}} \approx \frac{\text{attempts}\times\text{currently accepted values}}{\text{code possibilities}}.
\]

As a *mathematical illustration* with a single valid six-digit code, 5 independent guesses yield roughly `5/1,000,000`. This is **not an empirical measurement** or real-world attack prediction. If the verifier accepts multiple TOTP steps to tolerate clock skew, the number of simultaneously valid values rises; the validation window's effect must also be evaluated.

Factors like non-uniform codes, users having multiple authenticators, reissued codes, and high-value target accounts reshape the risk picture. Thus, **never rely on code length as a substitute for attempt limits**.

### Limits Under NIST

**NIST SP 800-63B-4** specifies capping consecutive failed authentication attempts when throttling applies: **no more than 100 attempts for a specific authenticator on an account**, after which that authenticator is disabled per applicable requirements. **100 is an upper bound, not a recommendation to allow 100 OTP tries before intervening.** Organizations may set stricter thresholds and apply progressive delays, bot detection, or risk signals. <https://pages.nist.gov/800-63-4/sp800-63b.html>

When applying standards, read all conditions for the authenticator type and standard version; do not assume one threshold fits every system. For short OTPs, practical policies usually **tightly limit each challenge**, paired with longer-term limits at the account/factor level, rather than merely waiting to hit the upper bound.

## 6. Designing Multi-Layered Rate Limiting

The primary limiting unit is the **account and authenticator**, not solely an IP address.

| Scope | What Is Tracked? | Which Risk Is Mitigated? |
|---|---|---|
| **Account + authenticator** | Total consecutive failures across sessions/devices and servers | Distributed guessing, opening new sessions to evade limits |
| **Single OTP challenge** | Wrong entries, expiration, consumption state | Brute-forcing a single issued code |
| **IP address/request source** | Request rate from one source or group | High-volume bots; strictly a secondary layer |
| **Device/session** | Abnormal frequency, context shifts | Assists abuse detection but is never the sole limiting key |
| **Resend channel** | SMS/email/push issuance count and cooldown intervals | Spam, cost inflation, recipient harassment |
| **Recovery features** | Backup code tries, factor swaps, resets | Bypass paths weaker than primary login |

### Example Policy for Discussion

An organization might set an **initial design** as follows, then tune by risk and user feedback:

- Per random OTP challenge: max **5 wrong entries**, after which that challenge no longer accepts attempts.
- Account/authenticator: additional limit, such as **10 failures in 15 minutes** triggering increasing delays or a verified alternative channel.
- Code resends: **cooldown interval** between requests and cap on total sends within a timeframe.
- Persistent failures: **hard threshold** and secure recovery workflow; check against mandatory caps in applicable standards.

**The numbers 5, 10, and 15 minutes are design examples, not mandatory NIST or OWASP values.** Real policies must be tested for security, user support, accessibility, and intentional account-lockout abuse.

**Do not:** count failures only in a session cookie, a UI button, or per IP. Attackers can distribute requests across sessions or sources, whereas legitimate users sharing a corporate IP could be falsely locked out if policies rely exclusively on IP.

## 7. Mistakes That Defeat Attempt Limits

| Mistake | Consequence | Proper Design |
|---|---|---|
| Counting failures in browser | Switching session/UI resets counter | Enforce controls on verifier |
| Limiting only by IP | Multiple IPs can still guess one account | Primary limits keyed by account/authenticator |
| Issuing a new code clears failures | Users or attackers get endless guessing rounds | **Carry relevant failure counters across resend requests** |
| Each server keeps local counters | Distributed requests evade limits | Consistent/atomic shared state |
| Limiting verification but not code sending | SMS/email spam, high cost, harassment | Limit issuance/resends too |
| Permanently locking entire account with no recovery | Denial of service for legitimate users | Bounded backoff and protected recovery |
| Keeping old code valid after sending new code | Multiple codes simultaneously usable unintentionally | Clear replacement/revocation policy |
| Counting failures only after code expires | Wrong guesses while valid go uncounted | Record every invalid attempt per policy |
| Successful login via weak path wipes all traces | Hides prior suspicious activity | Reset counters per defined rules while keeping independent audit logs |

Specifically, **a new code must never clear the relevant failure budget**. NIST emphasizes for out-of-band secrets that issuing a new authentication secret must not reset the consecutive failed-attempt count.

## 8. “Single-Use” Must Be a Server-Side Property

OTPs do not vanish from screens after use. With TOTP, users still see the same code until the next time step; with SMS, the text remains in their inbox. **Single-use must be enforced at the verifier.**

A request may succeed only when all conditions hold simultaneously:

1. **Right subject:** code belongs to the registered account/authenticator.
2. **Right purpose:** login, password reset, or matching action approval.
3. **Right session/challenge or transaction:** if the code is bound to a specific request.
4. **Still valid:** unexpired and not revoked.
5. **Cryptographically valid:** securely matches the issued or computed code.
6. **Unconsumed:** no prior successful verification used that proof.
7. **Within attempt budget:** throttling and lockouts permit processing.

For example, an email verification code for **password reset** must not implicitly authorize **approving a money transfer**. A valid code in the wrong context must still be rejected.

### State Machine for Random OTPs

~~~mermaid
stateDiagram-v2
    [*] --> Issued: Create challenge
    Issued --> Issued: Wrong entry, increment counter
    Issued --> Consumed: Valid check and atomic consume
    Issued --> Expired: Exceeds lifetime
    Issued --> Revoked: New code sent or canceled per policy
    Issued --> Blocked: Attempt budget exhausted
    Consumed --> [*]
    Expired --> [*]
    Revoked --> [*]
    Blocked --> [*]
~~~

**Consumed**, **Expired**, **Revoked**, and **Blocked** are terminal states for that challenge. Transitioning **Issued → Consumed** must be **atomic**, or two concurrent requests could both observe “unused” and both succeed.

## 9. TOTP Replay Protection: Remembering Accepted Steps

**TOTP** is computed from a shared secret and time step value. RFC 6238 commonly recommends a **30-second** step; the verifier may permit bounded clock skew to help users.

Common point of confusion:

- *Within a single time step*, the device usually displays an unchanging OTP value.
- That the code remains visible and algorithmically valid **does not permit reusing it after a successful verification**.
- RFC 6238 requires that a verifier **must not accept a second time** an OTP that has already successfully authenticated within the relevant step/window.
- If the verifier accepts past/future steps, replay protection must span the **entire accepted window**, not merely the current step.

**State to record per authenticator:** accepted time step or consumed proofs over the validity period. Once a code passes, persist consumption **before** letting the session/action use the result. Marking must ensure no parallel request can also authenticate with that code.

> Example: User A's TOTP is accepted at time step `T`. A second request submitting the same code for step `T` is rejected, even though the clock is still inside those 30 seconds.

### Skew Windows and Risk

Checking more steps helps users with skewed clocks succeed, yet **increases how many values can match**. Choose the window based on authenticator clocks, real latency, and risk. Keep server clocks synchronized; never leave wide windows open arbitrarily.

If the same digit string happens to occur across two nearby steps, the design must handle step/consumption mapping consistently; never let an already-authenticated proof validate a second authentication within the validity window. See [RFC 6238, Validation/Resynchronization](https://www.rfc-editor.org/rfc/rfc6238).

## 10. HOTP Replay Protection: Monotonic Counters

**HOTP** relies on a **counter** rather than time. The verifier may search a forward counter range to accommodate users pressing generate without submitting earlier codes.

On success:

- Identify which counter produced the matching code.
- **Advance the verifier's counter** past it so older counters stop being valid.
- Ensure atomic updates under concurrent verification requests.
- Enforce attempt limits **across sessions** and a finite look-ahead search range.

If the device and verifier drift too far apart, the system needs a **controlled resynchronization flow** rather than expanding search range infinitely. RFC 4226 recommends throttling and per-device counter management; widening the look-ahead window increases the need to restrict guesses. See [RFC 4226, Sections 7.2–7.4](https://www.rfc-editor.org/rfc/rfc4226).

## 11. Replay Protection for SMS/Email OTPs and Recovery Codes

Unlike TOTP/HOTP, codes sent via SMS/email are typically issued by the service for **one specific challenge**.

**Standards distinction:** NIST SP 800-63B-4 **does not accept email as an out-of-band authentication channel**. Codes emailed for **email address verification** or **account recovery** are separate cases with separate rules; never label email OTP as a compliant out-of-band MFA factor simply because users type a code. Attempt-limiting and single-use principles still remain helpful when protecting such codes.

Design should include:

- Code generated by a **cryptographically secure random generator**; unpredictable from time, sequence numbers, or user info.
- An unpredictable **challenge ID**, bound to the exact account, purpose, context, and expiration.
- Protected code storage; for short OTPs with small value spaces, **unsalted/unkeyed SHA-256 is insufficient against offline brute force if the store leaks**. Consider HMAC with a separately protected server key or equivalent secure mechanism.
- Once valid: **only once** transition challenge state to `consumed`. Subsequent requests with that code are rejected.
- After expiration/revocation: codes must never become valid again merely due to client or clock changes.
- On sending a new code: clearly specify whether the old code is revoked; for simple flows, **invalidate the old challenge** to shrink active code count.
- **Never reset** account/authenticator failure counters when issuing a new code.

NIST SP 800-63B-4 requires out-of-band authentication secrets to be accepted **once**, completed within **no more than 10 minutes**, and rate-limited when shorter than 64 bits. **10 minutes is the maximum boundary in that requirement, not the ideal lifetime for every service**; shorter lifetimes can be chosen based on delivery-latency support. <https://pages.nist.gov/800-63-4/sp800-63b/authenticators/>

For **recovery codes**, each code in the backup set must be marked used after successful authentication. Unused recovery codes revoked when the user regenerates a new set must also become invalid.

## 12. Multiple Sessions, Multiple Servers: Atomic Consumption

A subtle implementation flaw occurs when two requests submit the same valid code to two verification servers:

~~~text
Time               Server A                   Server B
----------------------------------------------------------------
t0                 Read OTP: unused           Read OTP: unused
t1                 Verify code: match         Verify code: match
t2                 Issue session OK           Issue session OK
t3                 Mark used                  Mark used
~~~

Result: both requests succeed despite only one OTP existing. **The fix is not “compare codes faster”**, but ensuring **acceptance and consumption recording cannot succeed concurrently**.

### Conceptual Reference Transaction Pattern

~~~text
On request arrival:
  1. Check shared failure attempt budget.
  2. Verify account, purpose, challenge, expiration, and code.
  3. Execute atomic operation on authoritative state:
       at most one request flips "unused" -> "used"
       while recording verification outcome.
  4. Only the request winning the transition gets session/privileges.
  5. Losing requests are rejected as "already used".
~~~

This is **technology-agnostic pseudocode**. Real systems may use database transactions, conditional updates, or atomic primitives in shared state stores, yet must guarantee these properties:

- No two requests can both consume the same challenge.
- Attempt limits persist across workers and serving regions per design.
- Issuing sessions/privileges never occurs before knowing the request won consumption.
- Network errors/timeouts post-verification are handled deliberately; never allow uncontrolled “reuse OTP to retry”.
- Expired records are purged **without accidentally reviving** used codes or wiping active failure counters.

### Replay Prevention Is Not Generic HTTP Deduplication

Users may double-click due to slow networks. The verifier must still reject the **second OTP usage**; at the UX layer, the system can return the prior request's outcome via an **idempotency mechanism bound to the exact client, session, and action**. Never turn valid retry handling into an ability to mint multiple sessions/transactions from one authentication proof.

## 13. Balancing Security, UX, and Denial of Service

Overly loose limits invite code guessing. Yet **long-term account lockouts just because someone else entered a few wrong codes** can be abused to deny service to legitimate users.

Balancing measures:

1. **Tiered backoff:** enforce increasing wait times after repeated failures instead of immediate hard lockouts.
2. **Multi-layered limits:** account/authenticator stays primary; IP, device, and behavior are supporting signals.
3. **Lock individual challenges rather than always locking the whole account:** combine with cross-challenge caps to prevent endless new-code requests.
4. **Secure recovery paths:** legitimate users can prove identity via another approved method.
5. **Anomaly alerts:** detect bursts of code requests or failures without exposing codes or sensitive info.
6. **Neutral error messages:** never let public responses disclose whether an account exists, has a phone registered, or holds an active challenge.
7. **Accessibility support:** users experiencing SMS lag, assistive devices, or hardship need a valid channel without bypassing security policy.

**CAPTCHA is an auxiliary measure**, never a replacement for shared server-side limits. Throttling must also never reside solely in mobile apps or frontend JavaScript.

### What Should Users Be Told?

Display clear messages without exposing sensitive verification internals, for example:

> “The code you entered is invalid or can no longer be used. Please check your latest code, try again shortly, or choose a registered recovery method.”

When an account is throttled, support guidance must be clear and not encourage users to spam new code requests until one works. For already-used codes, never return the OTP value or hints helping attackers guess the right code.

## 14. Logging Events Without Exposing OTPs

To investigate guessing and replay, systems should log events such as:

| Event | Non-Sensitive Fields to Include |
|---|---|
| Code issued | Challenge reference ID, timestamp, purpose, channel, protected account ID |
| Wrong code entered | Timestamp, generic failure type, current attempt count, source per policy |
| Throttled/locked | Scope, duration, policy/reason code, correlation ID |
| Code consumed | Challenge/factor ID, purpose, consumption timestamp, resulting session |
| Reused code detected | Replay event, relevant system/mechanism, rejection decision |
| Code revoked/resent | Old and new challenge IDs, reason, binding status |
| MFA factor changed | Approver/request source, audit evidence, timestamp |

**Never log** verbatim OTP codes, TOTP/HOTP secrets, recovery codes, session tokens, or full SMS/email bodies. IPs, devices, account IDs, and metadata can still be personal data, requiring access restrictions, purpose limits, and retention policies.

When investigating suspected replay, distinguish **the same code submitted twice** from **accepted successfully twice**: only the second proves the verifier violated single-use. Rejecting a stale code proves the defense worked.

## 15. Four Practical Scenarios

### Scenario A — User Requests New Codes Repeatedly

A user does not receive SMS, clicks “Resend” repeatedly, and tries various codes. If every resend refreshes the **entire** guess budget, attackers can abuse code issuance to stretch brute forcing.

**Proper handling:** rate-limit issuance; specify that old codes are revoked upon creating new ones; keep account/authenticator failure counters across resends; provide guidance for slow networks or lost phone access.

### Scenario B — Valid TOTP Entered in Two Browsers

A user enters the same code on browsers A and B within the same 30-second step. If A succeeds, B must be rejected for **that reuse**, even while the code still shows on the phone.

**Proper handling:** store and verify consumption state **at the verifier** using atomic updates; never just check if the computed TOTP matches.

### Scenario C — Attacker Distributes Wrong Attempts

An account receives many wrong OTP entries from different networks; each IP sends only a few requests. Per-IP limits alone fail to catch the aggregate guesses.

**Proper handling:** count at the account/authenticator across sessions, supplemented by source and behavioral analysis; prevent attackers from trivially inducing indefinite lockouts on legitimate users.

### Scenario D — Payment Transaction and One-Time Codes

A user is prompted to confirm a beneficiary change. An OTP valid for transaction A must not approve transaction B.

**Proper handling:** bind the challenge to the **exact account, action, target, and transaction amount** per policy; consume the code atomically; require fresh verification if transaction details change. Never treat “valid OTP” as blank authorization for arbitrary transactions.

## 16. Acceptance Testing Checklist

Run tests strictly in **authorized test environments and accounts**. Never test brute force against production services or other people's accounts.

| Test Case | Required Outcome |
|---|---|
| Valid fresh, unexpired OTP in right context | **Succeeds once** |
| Resubmit the same already-succeeded OTP | **Rejected** |
| Two requests use same valid code near-simultaneously | **At most one** request accepted |
| Use account A's OTP for B | Rejected |
| Use password-reset OTP for another transaction | Rejected |
| Submit code after expiration | Rejected |
| Submit old code after newer code supersedes it per policy | Rejected |
| Repeated wrong guesses within one challenge | Blocked once challenge budget exhausted |
| Request new code after many failures | **Does not wipe** active limits at account/authenticator |
| Send wrong guesses across multiple sessions/IPs | Subject to shared account-level limits |
| Request code sends continuously | Throttled at issuance/delivery path |
| Use TOTP from already-consumed time step | Rejected, even if still inside validation window |
| Minor device clock skew within approved tolerance | Works within bounded window, still blocks replay |
| Consecutive failure threshold exceeded | Protection and recovery enforced; no infinite guessing |
| Inspect logs on failure/success | No OTPs, secrets, or tokens present |
| Legitimate user blocked by failures | Secure recovery path available; never bypass MFA via a weak question |

**Most important acceptance criterion:** there must be no way to use **an already-accepted code** to grant privileges a second time, even across two separate servers; and no way to gain an **unlimited** guessing budget by opening new sessions, rotating IPs, or requesting new codes.

## 17. Review Questions and Short Answers

1. **Why do six-digit OTPs need rate limiting?** Because the code space is small and vulnerable to online guessing.
2. **Is per-IP limiting enough?** No; limits must track account/authenticator across sessions.
3. **Should resending an OTP clear failure counts?** Not for active counters at the account/authenticator level.
4. **Can a TOTP still visible on screen be reused after succeeding?** No; the verifier must block replay.
5. **How does HOTP prevent replay?** By advancing the counter on valid match and never re-accepting older counters.
6. **Do SMS/email OTPs need a `consumed` state?** Yes; codes and challenges must validate at most once.
7. **Why are atomic updates necessary?** So two concurrent requests cannot both succeed using one OTP.
8. **What is the cost of a wider TOTP window?** It increases accepted values and demands stricter anti-guessing controls.
9. **Is NIST's 100-attempt figure a recommended allowance?** No; it is an upper bound under specified conditions—lower limits may be needed.
10. **Is permanently locking accounts after a few wrong tries always good?** No; it risks denial of service and locking out legitimate users.
11. **Is a code valid for purpose A valid for B?** No, if challenges are properly bound to purpose.
12. **Does OTP replay protection stop phishing and session hijacking?** No; channel protection, session security, and appropriate MFA methods must complement it.

## 18. Summary

A trustworthy OTP system must satisfy **two distinct yet complementary requirements**:

1. **Unguessable within a feasible online attempt budget:** generate sufficiently random codes, enforce server-side attempt limits per account/authenticator and challenge across sessions and servers. Issuing new codes must never grant endless guesses.
2. **Unreusable after success:** check expiration and context, persist consumed codes/steps/counters, and execute consumption **atomically** before issuing sessions or completing actions.

Short expiration **does not replace** replay protection; replay protection **does not replace** throttling; and neither **makes OTP phishing-resistant**. Pair with proper MFA policy, session management, secure recovery, and concurrency testing to reduce real-world risk.

## Official References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): requirements for failed attempt limits, single-use, OTP validity, and authenticator management.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP and out-of-band characteristics, replay resistance, and issuance limits.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): time steps, skew windows, and requirement never to re-accept an already-succeeded OTP.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): counters, look-ahead, throttling, and resynchronization.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login throttling, account lockout, balancing security and usability.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA factors, authentication lifecycle, and OTP method limits.
