# Attempt Limits by Account, Authenticator, and Request Source

A Multi-Factor Authentication (MFA) system requires a password followed by a six-digit OTP code. The service limits OTP entry to five attempts per code issuance, yet users can click **"Resend"** to get five fresh attempts. Attackers can also rotate IP addresses every few tries. On the surface, the system "has attempt limits"; in practice, those limits are bypassed by **creating new requests, switching factors, or rotating request sources**.

Secure design must constrain attempts across **multiple dimensions simultaneously**: **target account**, **authenticator/factor**, **authentication request or session**, and **access source**. Limits must coordinate to stop password guessing, OTP guessing, credential stuffing, push fatigue, SMS/email pumping, and distributed attacks without accidentally locking out masses of legitimate users.

This lesson belongs to the **Secure Authentication Flow Design** chapter in the Multi-Factor Authentication module. Principles apply to general security, independent of programming language, OS, or specific product.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **rate limiting**, **throttling/backoff**, **temporary lockout**, and **account lockout**.
2. Explain why counting solely by **IP**, solely by **account**, or solely by **newly issued OTP** is insufficient.
3. Identify event types needing control: password login, OTP verification, code issuance, push approval, backup code usage, recovery, and authenticator enrollment.
4. Design **multi-layer attempt budgets** tailored to each method, including blocking "switch channels to regain attempts."
5. Understand short-code guessing probabilities and the relationship among **code length, simultaneously valid codes, acceptance windows, and attempt counts**.
6. Architect counters, request state, concurrency handling, and multi-server environments so quotas hold under simultaneous requests.
7. Mitigate **account enumeration**, **denial-of-service (DoS)**, false user lockouts, and collateral impact on shared-network users.
8. Design monitoring, incident response, and test suites proving limits enforce per target and state.

## 2. Threat Model: Which "Attempt" Is the Attacker Consuming?

Before picking any threshold number, define **what action counts as an attempt** and **what attacker success means**.

| Abuse Pattern | Observed Behavior | Without Limits |
| --- | --- | --- |
| **Password guessing** | Trying many passwords against one account | Weak passwords guessed |
| **Credential stuffing** | Trying leaked username–password pairs | Mass takeover of password-reusing accounts |
| **Password spraying** | Trying a few common passwords across many accounts | Evades single-account limits |
| **OTP guessing** | Submitting many codes for one request or account | Increases chance of guessing short codes |
| **Request/OTP rotation** | Spawning new OTP requests to gain more tries | Bypasses per-request-only budgets |
| **MFA bombing/push fatigue** | Flooding approval prompts | User approves by mistake or annoyance |
| **SMS/email pumping** | Triggering large volumes of outbound codes | Financial cost, spam, sender-reputation damage |
| **Recovery guessing** | Trying backup codes, resets, or destination changes | Bypasses primary login methods |
| **Distributed attack** | Splitting attempts across IPs, proxies, devices, or sessions | Evades source-only limits |
| **Deliberate lockout** | Intentionally failing guesses against a victim account | Victim locked out and unable to log in |

These are **risk patterns for defense and authorized testing**, not instructions for attacking real accounts.

### 2.1. Distinguish Three Limit Types

- **Attempt limit:** caps failed **proof checks** (password, OTP, recovery code, auth response) within an appropriate scope.
- **Issuance limit:** caps **creating/sending new requests** such as SMS OTP, email OTP, push, or enrollment challenges.
- **Resource/traffic limit:** caps requests, connections, or compute per source and context to protect infrastructure.

Limiting only *issuance* still permits excessive OTP guessing; limiting only *attempts* still permits SMS spam; limiting traffic only by IP misses distributed attacks. **Layer these budgets** rather than using one counter for everything.

## 3. Three Primary Dimensions: Account, Authenticator, and Source

| Dimension | Suggested Limit Key | Stops | Limitation |
| --- | --- | --- | --- |
| **Target account** | Normalized account ID, tenant + account ID | Distributed guessing targeting one user | Can be abused to trigger account lockout |
| **Authenticator/factor** | Credential ID, enrollment binding, factor type + ID | Focused guessing on one OTP factor or recovery method | Attacker can pivot to another factor |
| **Request source** | Source IP, subnet, device/session signals, source reputation | High volume from single source, spraying, abuse | Shared IP behind NAT/VPN/mobile; IPs rotate |

**Important addition:** most flows also need **request/challenge ID** or **transaction ID** as a **single-request** limit scope. Yet request counters **must never stand alone**, because creating a new request must not wipe account-level attempt budgets.

~~~text
                    Login Request
                          |
                          v
            +-------------+-------------+
            |             |             |
            v             v             v
       Per-Account   Per-Factor     Per-Source
            |             |             |
            +-------------+-------------+
                          |
                          v
                 Per-Request/Session
                          |
                          v
                 Evaluate Combined Policy
                          |
                +---------+---------+
                |                   |
                v                   v
         Permit Attempt       Throttle/Deny
                |
                v
          Verify Proof
          + Record Outcome
~~~

**Principle:** permission to verify must check **all relevant limits**. Once a critical limit is reached, rotating IPs or spawning a new OTP request must never restore attempts along another dimension.

### 3.1. Account Identifiers Must Be Stable

- Use the **internal account ID** after resolving the account; in multi-tenant systems, include **tenant/realm**.
- Normalize login inputs per system rules so the same account is not counted under multiple equivalent spellings.
- Never conflate two accounts in two tenants merely because they share an email address.
- For nonexistent accounts, still apply **source/request limits** and return non-disclosing responses; avoid unbounded storage of arbitrary stranger-submitted names.

### 3.2. "Per Authenticator" Must Be Specific Enough

Suppose an account has two registered TOTP apps and one passkey:

- Count TOTP failures **per binding** if distinguishable.
- Maintain a **shared account-wide OTP budget** so attackers cannot rotate across TOTP apps to double or triple guesses.
- For passkeys/WebAuthn, do not mechanically apply OTP rules to **local PINs**: local PIN/UV is often enforced by the authenticator itself, while the verifier limits challenge creation, assertion failures, and service-side abuse.
- For recovery codes, maintain commensurate budgets/throttling and **never let backup methods act as wholly independent guessing pools**.

### 3.3. Source Is a Signal, Not an Identity

One IP can represent thousands of users behind **NAT, VPN, corporate gateways, or mobile carriers**. Hard-blocking an entire IP after a few failures lets attackers block legitimate peers on that network.

Conversely, attackers rotate IPs constantly. Therefore:

- Source limits aid anti-abuse **yet do not replace** account-level limits.
- Combine network reputation, prefix-level rates, session/device signals, and conditional load shedding.
- Never treat passive device fingerprints as a **second authentication factor**; they are risk signals and can drift.

## 4. Why Do Short OTPs Need Controlled Attempt Budgets?

Suppose an OTP has **six uniformly random digits**. The code space has \(10^6\) possibilities. With **one valid code** and one independent guess:

\[
\Pr(\text{guess right in one try})=\frac{1}{10^6}
\]

Given \(q\) distinct guesses, for \(q\) small relative to the code space:

\[
\Pr(\text{success})\approx \frac{q}{10^6}
\]

Illustratively, **five guesses** against one random code give roughly \(5/10^6\) probability—**not** an actual risk ceiling ready to copy blindly into every system.

### 4.1. Factors Changing the Math

- **Multiple simultaneously valid codes:** TOTP may accept adjacent time steps; multiple pending codes might stay live if design permits.
- **Code length and distribution:** six digits cannot compare directly to eight digits if generation is biased or flawed.
- **Cumulative attempts:** resends, backup methods, or rotated IPs add attempts without a shared budget.
- **Phished code values:** adversaries who phish a live code need not guess; attempt limits **do not replace** anti-phishing controls.

With \(w\) distinct valid codes at once, a rough upper estimate for \(q\) guesses is \(qw/10^d\) for \(d\)-digit codes when values are small relative to the space. This is a **mental model**, not a substitute for verifying PRNGs, time windows, and verification state.

**Conclusion:** short codes remain usable inside properly engineered protocols **because** of attempt budgets, expiration, anti-replay, and layered controls. Never invoke "one million possibilities" to skip attempt limiting.

## 5. Common Rate-Control Mechanisms

| Mechanism | How It Works | Fits | Operational Risk |
| --- | --- | --- | --- |
| **Fixed window** | Counts per fixed time interval | Simple limit for normal traffic | Bursts can spike across window boundaries |
| **Sliding window** | Counts recent events in trailing span | Sensitive to per-account bursts | Higher state/compute overhead |
| **Token bucket** | Tokens refill at rate; requests spend tokens | Smooths traffic allowing bounded bursts | Misconfig may permit oversized bursts |
| **Progressive backoff** | Wait grows after repeated failures | Slows online guessing; avoids hard locks | Adds latency for real users |
| **Cooldown/temporary suspension** | Pauses one attempt type for finite duration | Severe threshold breaches | Risk of DoS abuse if applied unconditionally |
| **Risk-based challenge/step-up** | Demands stronger checks as risk rises | Anomalous sessions, high-volume sources | Can affect UX/accessibility |

**No single algorithm protects every dimension.** An effective design typically combines:

- **Verification budgets** per account and factor.
- **Issuance budgets** per account, destination, and source.
- **Infrastructure traffic limits** per source and resource.
- **Adaptive controls** under distributed attack.

### 5.1. Failures, Successes, and Counter Resets

Never adopt a blanket rule **"any success resets every counter on the account to 0."** Attackers could use one weak factor/session to refresh guessing budgets for another method.

Design must specify:

- Success at **which step** and proven by **which authenticator**?
- Should corresponding failure counters clear, or should windowed risk budgets persist?
- After **password reset, new OTP issuance, IP change, or request retry**, which counters stay intact?
- When **cooldown expires**, should guessing speed snap back immediately?

One succeeded request **is not** proof that prior suspicious activity ended.

## 6. Placing Limits at the Right Stages of the MFA Flow

An authentication session may flow through:

~~~text
START
  |
  v
Identify account and check preconditions
  |
  v
Verify password / first factor
  |
  v
Create pending MFA request
  |
  +--> Issue SMS/email/push if needed
  |
  v
Verify OTP / authenticator response
  |
  v
Anti-replay + consume request
  |
  v
Issue session per policy
~~~

Every arrow marks a **state boundary**. Limits must apply **before expensive work or sensitive code checks**, rather than merely logging failures after privileges were granted.

### 6.1. Password Step

Combine:

- **Account-scoped** failure budgets blocking distributed guessing on one victim.
- **Source** controls and multi-account patterns spotting spraying/stuffing.
- Non-disclosing handling for nonexistent accounts without exposing existence via wording or stark processing differences.
- Backoff or step-up on suspicion instead of permanent locks after a handful of errors.

**Never advance to MFA simply because an earlier request checked a valid password.** Passing the first factor must bind to exact account/session/challenge, expire quickly, and never be client-declared.

### 6.2. HOTP/TOTP Verification Step

- Count **wrong code entries** per **factor or binding**, alongside an **account-wide OTP budget**.
- Also count **per challenge/session** to stop hammering one request.
- Bound TOTP **clock drift** and HOTP **look-ahead sync windows**; never widen indefinitely to "fix login issues."
- Upon accepting an OTP, enforce **code/counter/time-step anti-reuse** and update state consistently.
- Never let creating new challenges or changing device IDs wipe failure counts.

For HOTP, separately limit **counter resynchronization**, since letting callers submit consecutive codes to resync can open extra guessing surface if unprotected.

### 6.3. Server-Issued SMS/Email Codes

Two separate concerns:

1. **Send count:** stops SMS pumping, email spam, costs, and annoyance.
2. **Verify count:** stops guessing; bind codes to **account, purpose, request, expiry** and mark consumed on success.

Clicking **"Resend code"** must not grant a full fresh guessing budget. If a new code is issued, make old-code invalidation rules clear and keep **account-level verification budgets active**.

Limit by **account/destination/channel/source**, while carefully handling shared destinations (e.g., team mailboxes) and response privacy.

### 6.4. Push Approval

Push typically faces **approval fatigue** more than numeric guessing. Limit:

- Frequency of **creating MFA requests**, total pushes per account and target device.
- Number of **concurrent pending requests** and notification resends per request.
- Patterns where users repeatedly tap **Deny/Report suspicious**.
- Spam bursts from single or distributed sources.

**Sending a push does not equal successful authentication.** Every approval binds to exact **account, action, request, authenticator, expiry**, and single use.

Number matching, clear context, and user verification curb accidental taps, yet **do not replace send limits** and do not turn arbitrary push into phishing-resistant MFA.

### 6.5. Passkeys/WebAuthn and FIDO2 Keys

Do not force OTP assumptions onto every authenticator:

- **Local PIN/UV** is often throttled by the authenticator/device itself; the verifier need not know or dictate device PIN retry counts.
- Verifier still limits **challenge creation**, assertion failures, pending sessions, and resource-heavy calls.
- Valid assertions must pass **challenge, signature, RP ID/origin, UP/UV, and policy** checks, never relying on rate limiting alone.
- Invalid or expired WebAuthn requests fail cleanly; never turn **retrying stale challenges** into infinite attempts.

Cryptographic auth resists phishing far better than typed OTPs, yet **does not eliminate** DoS, API abuse, or post-login session hijack risks.

### 6.6. Backup Codes, Enrollment, and Recovery

Backup codes are infrequently used yet high impact. Requirements:

- Limit attempts **per account and recovery path**, not solely per code.
- Used codes cannot be accepted again; never reveal which codes on the list remain valid.
- Limit **recovery requests, factor enrollments, and destination changes**.
- Enforce strict rules for privileged accounts and support agents.

**Recovery must never enjoy unlimited guesses** once primary login is throttled. Meanwhile, limits must not become a trivial weapon locking out real owners permanently.

## 7. Illustrative Policy: Multi-Tier Budgets

The table below is a **lab discussion/testing example**, not mandatory thresholds, NIST defaults, or universal production settings.

| Scope | Lab Example | Action on Limit Hit |
| --- | --- | --- |
| **Single OTP request** | Max 5 failed code checks per request | Terminate request; user must start a valid new flow |
| **Account – all TOTP/SMS** | Max 10 wrong OTP checks per 60 min | Cooldown/step-up or deny per policy; never reset on "resend" |
| **Account – SMS issuance** | Max 3 sends per 10 min | Stop sending, give safe retry guidance |
| **Account – push** | Max 3 pending prompts per 10 min | Stop issuing pushes, monitor push fatigue |
| **Access source** | Dedicated token bucket for auth traffic | Shed load / extra challenge, avoid needlessly blocking whole NAT |
| **Recovery** | Separate tight budget per policy and account | Halt automation, route to controlled verification |

**Proper interpretation:** if a brand-new request still has fewer than five failures yet the account exceeded its shared OTP budget, it **must not continue verifying codes** merely because the new request is error-free. Simultaneously, an overloaded traffic source can be throttled even if that specific account has not hit its limit.

### 7.1. Multi-Path Guessing Example

Suppose account **U** has two factors: TOTP A and SMS B.

~~~text
Request 1: TOTP A, 4 wrong codes
Request 2: TOTP A, 3 wrong codes
Request 3: SMS B, 3 wrong codes
----------------------------------
Total wrong OTP attempts for account U = 10
~~~

Limiting only five tries per request or five tries per method lets attackers cycle requests/methods. A combined budget adds defense even when request sources change.

**However:** if the whole account locks without valid recovery, attackers can DoS U with bad guesses. Pair account-level limits with **finite cooldowns, strength tiers, and secure unlock/recovery paths**.

## 8. Concurrency and Multiple Servers

Limits hold only when **every request in scope observes consistent state**.

### 8.1. Race Condition Bug

Suppose one attempt remains. Two requests arrive nearly simultaneously:

~~~text
Request A                      Request B
   |                              |
   v                              v
Read counter = 4               Read counter = 4
   |                              |
   v                              v
Allow 5th attempt              Allow 5th attempt
   |                              |
   +--------------+---------------+
                  |
                  v
         Budget Exceeded
~~~

**Design requirement:** **checking and consuming an attempt must be consistent/atomic** at the limited scope. Likewise, upon successful verification, updating **OTP used state**, **request status**, and **session issuance** must prevent double-acceptance or lost updates when two requests race.

### 8.2. Multi-Node Deployments

- Counters kept only in local server memory fragment under load balancing.
- Centralized or consistent state storage can fit; specify **availability, latency, and behavior when rate-limit backend fails**.
- If the counter store fails, never default to **unlimited unthrottled verification**. Design **fail-safe/degraded modes** fit for the service.
- Counter/window TTLs must match policy; clock glitches or state recovery must not inadvertently refresh whole budgets.
- In multi-region setups, account for replication lag or consistency models so **each region does not grant separate extra attempts**.

### 8.3. Conceptual Control Sequence

~~~text
function verify_evidence(account, factor, source, request, evidence):
    keys = relevant_limits(account, factor, source, request)

    reservation = atomic_check_and_reserve_attempt(keys, request)
    if not reservation.allowed:
        record_throttled_event()
        return safe_throttled_response()

    result = verify_evidence_with_correct_protocol(evidence)

    outcome = atomic_finalize_result(
        reservation, request, result,
        verify_still_active_and_not_consumed = true,
        update_counters_and_consume_on_success = true
    )

    if outcome.accepted:
        return authenticated_response()
    return safe_failure_response()
~~~

This is **conceptual pseudocode**, not runnable code or a complete distributed transaction template. Real systems must design **lock ordering, transactions, intermediate states, idempotency, and error handling** so no session is granted if the request expired or was consumed mid-check.

## 9. Preventing Account Enumeration via Attempt Limits

**Account enumeration** occurs when attackers distinguish existing from missing accounts via responses or app behavior.

Differences that leak info:

- "This account is locked" vs. "No such account."
- Remaining attempt counts shown only for real accounts.
- Processing speed or challenge differences starkly separating existing vs. missing accounts.
- OTP requests replying "Sent to ***1234" for real accounts yet specific errors for others.

### 9.1. Handling

- Use external messages that **avoid over-disclosure**, e.g., "Unable to complete authentication; check details or try again later."
- Record detailed reasons in **controlled security logs**, not public UI/APIs.
- Apply **source and request limits** even for unresolved accounts.
- Maintain reasonable parity in processing flows and responses without claiming absolute elimination of all timing channels.
- If legitimate users need remaining-attempt notices, deliver via **authenticated flows or appropriate recovery channels**.

**Never sacrifice operational safety** by returning identical text while silently blasting real users with messages. Control code issuance independently.

## 10. Account Lockouts and DoS: Stopping Attacks Without Locking Victims

Attackers need no password to send bad requests against a public username. If policy **hard-locks indefinitely after a few failures**, they weaponize security into denial of service.

Mitigations:

1. **Time-bounded backoff/cooldowns** instead of unconditional permanent locks.
2. **Separate per-factor and per-source budgets**, combined with aggregate limits to still defeat distributed attacks.
3. **Supplemental challenges** for anomalous traffic where fitting; ensure they are not trivially bypassed.
4. **Controlled alerts** to account owners on suspicious failure bursts; avoid alert fatigue.
5. **Secure recovery paths** letting real owners regain access without lowering assurance.
6. Detect **spraying from one source across many accounts** without mass-blocking innocent users.

**No single "after X failures lock everything for Y hours" rule fits all systems.** Cooldown length, budgets, and actions must be tuned to risk, real load, accessibility, and operational cost.

### 10.1. CAPTCHA Is Auxiliary, Not an Auth Factor

CAPTCHAs curb some automated traffic, yet:

- Do not prove control of a registered authenticator.
- Can impede users needing accessibility support.
- Never replace **verifier-side attempt limits**.
- Must not become a default way to **bypass exhausted verification budgets**.

## 11. Block Switching Paths to Escape Limits

MFA flows commonly have **fallbacks**, which frequently hide flaws:

~~~text
Account U
   |
   +--> TOTP A: limit reached
   |
   +--> SMS B: separate attempts still left?
   |
   +--> Email recovery: keep trying?
   |
   +--> Backup codes: keep trying?
   |
   +--> New session: resets counters?
~~~

**Design principle:** switching methods for legitimate needs should be permitted per policy, yet **must not regenerate unlimited verification budgets**. Enforce:

- **Account-wide** or assurance-tier budgets spanning equivalent-risk methods.
- Separate **per-factor** limits so spamming one weak channel does not needlessly break every strong factor without evaluating risk.
- Clear rules on **when fallbacks apply** and whether step-up or recovery is required.
- Dedicated budgets for **changing destinations** and **enrolling new authenticators** so new access paths cannot be added right after guessing failures.

Avoid a crude single counter where SMS typos permanently disable a user's **strong cryptographic key**. Balance anti-abuse with resilience.

## 12. Defensive Strategies by Scenario

### 12.1. Attacker Rotates IP After Every OTP Guess

**IP-only limits:** every new source gets a fresh budget; target account endures nonstop guessing.

**Better design:** enforce account/factor/request budgets **regardless of source**, while using source limits to shed traffic and detect distributed patterns.

### 12.2. Attacker Spams "Resend SMS" Repeatedly

**Limiting wrong codes alone:** service can still send huge SMS volumes.

**Better design:** decouple **issuance** and **verification**; cap sends per account/destination/source, define old-code handling clearly, and never grant fresh verify attempts on resend.

### 12.3. Many Office Users Throttled Behind Shared IP

**Hard IP bans:** one person's typos or one attacker sharing a network blocks the whole company.

**Better design:** use burst-tolerant source thresholds combined with account and behavioral signals; prefer graduated throttling/challenges over banning all legitimate users.

### 12.4. User Receives Many Pushes Despite Tapping Deny

**Counting only approvals:** system stays blind to harassment.

**Better design:** count **created/sent pushes, pending caps, Deny/Report events**; throttle and alert on push-fatigue signals. Never force users to tap Approve to make prompts stop.

### 12.5. Attacker Guesses Multiple Backup Codes

**Per-code counting:** each code accidentally gets its own budget.

**Better design:** limit per **account/recovery flow**, safely check codes and mark used; never return responses revealing which codes remain valid.

## 13. Event Logging, Metrics, and Alerting

Without operational visibility, rate-limiting policies can **block real users** or **miss distributed attacks** unnoticed.

| Metric / Event | Meaning |
| --- | --- |
| Failures per account, factor, and window | Identifies guessing targeting one account or factor |
| Accounts touched by one source | Identifies password spraying/stuffing |
| Throttled challenge rate per route | Spots misconfiguration or active abuse |
| Issued SMS/email/push volume | Tracks cost, spam, and push fatigue |
| Deny/Report suspicious counts | Signals uninitiated MFA prompts |
| Cooldown durations and recovery volume | Measures friction on legitimate users |
| Login success rate post-backoff | Checks whether policy causes excessive blockage |
| Missing-counter or store-error events | Catches moments limits might have been skipped |

### 13.1. Log Enough to Investigate, Never Secrets

Retain **event ID, timestamp, protected account reference, factor type/credential reference, request ID, outcome, policy version, appropriately handled source, and throttling reason**.

Avoid logging:

- Passwords, live OTPs, TOTP seeds, recovery codes, or private keys.
- Reusable session tokens or sensitive challenges.
- Overly granular IP/device identifiers beyond privacy policy.

Log access controls, retention, and aggregation must comply with data-protection laws and investigative needs.

### 13.2. Alerts Should Correlate Signal Chains

A single wrong OTP **does not prove an attack**. Clock drift on TOTP or typos generate failures too. Conversely, **a few failures across hundreds of accounts** may be far more alarming than many failures on one user.

Analyze across **source, time, account, method, subsequent outcomes**, plus signals like destination changes, recovery, or unauthorized factor edits.

## 14. Runbook When Limits Are Hit or Users Get Blocked

1. **Classify signal:** password/OTP guessing, issuance spam, push fatigue, source abuse, or operational bug.
2. **Confirm scope:** single account, single factor, single source, subnet, or multiple tenants.
3. **Check anti-bypass status:** were new requests created, new factors tried, or new sources still guessing past limits?
4. **Contain suspicious accounts:** if takeover indicators exist, audit sessions, factor edits, and sensitive actions; revoke access if needed.
5. **Assist legitimate users:** guide safe retry over proper channels without leaking remaining attempts to unverified callers.
6. **Unlock via procedure:** verify requester identity before altering/resetting limits on sensitive accounts.
7. **Tune policy with control:** document cause, before/after metrics, and timestamp; never "temporarily disable rate limits" and forget to re-enable them.
8. **Audit counter integrity:** if storage errors or races occurred, verify whether any requests passed when budgets should have denied them.

**Never treat "unlock account" as a harmless clerical click.** If support agents can clear limits and reissue factors on weak verification, support itself becomes the bypass channel.

## 15. Security Test Matrix

Tests must use **authorized lab accounts, devices, sources, and services**; never guess codes or load real user accounts.

| ID | Lab Scenario | Required Proof |
| --- | --- | --- |
| **T1** | Exceed wrong OTP budget on one request | Request terminated/throttled per policy |
| **T2** | Spawn new OTP request after exhausting account budget | Account-level attempt budget is not replenished |
| **T3** | Switch IP/device while keeping target account | Account budget remains enforced |
| **T4** | Switch TOTP to SMS after repeated failures | Shared budget/fallback policy enforced |
| **T5** | One source tries few passwords across many test accounts | Source-level limit/monitoring spots spraying |
| **T6** | Multiple legitimate users share lab IP | Not all locked out due to one account's failures |
| **T7** | Resend SMS repeatedly | Issuance limits hold; old/new code policy clear |
| **T8** | Replay already-succeeded OTP | Rejected per anti-replay |
| **T9** | TOTP near time-step boundary | Accepted window matches config, never overly wide |
| **T10** | HOTP counter drift and resync | Dedicated attempt limit, no unbounded probing |
| **T11** | Concurrent OTP requests near budget exhaustion | Atomic counters prevent exceeding threshold |
| **T12** | Multiple nodes/regions handle same account | Global/combined budget stays enforced |
| **T13** | Failure of counter store in lab | Safe degraded mode per design, never unlimited tries |
| **T14** | Rapid push sends then Deny/Report | Push rate limit, pending cap, and alerts trigger |
| **T15** | Repeated wrong recovery codes | Independent recovery throttling, no valid code leak |
| **T16** | Nonexistent vs. real account | Responses conceal existence across wording/limits |
| **T17** | Same email across two tenants | Neither miscounted nor merged |
| **T18** | One successful login after failure streak | Does not clear all risk state outside policy |
| **T19** | Direct API path bypassing auth UI | API enforces identical anti-brute-force policy |
| **T20** | Active limit configuration updates | Versioned/audited and does not illicitly reset budgets |

### 15.1. Invariants to Maintain

- **Mandatory limit exhausted** → stop verifying proof in that scope.
- **Changing request, IP, factor, or resending** → never clears account-wide budgets.
- **Shared NAT source** → never treated as one user to lock all accounts.
- **Used or expired OTP** → never re-accepted.
- **Concurrent requests** → two attempts never slip past threshold via stale reads.
- **Failover across servers/regions** → never creates fresh attempts outside policy.
- **Unauthorized recovery use** → never bypasses limits via unverified support channels.
- **Exhausted budget** → never leaks account existence or authentication secrets.

## 16. Three Real-World Design Problems

### 16.1. Mobile Network Logins Sharing an IP

A system blocks an IP after three wrong OTP entries. Many legitimate users share that carrier IP. When one user mistypes, others get blocked too.

**Diagnosis:** treating source as identity and applying overly coarse bans.

**Improvement:** enforce account/request/factor limits to stop code guessing; throttle IPs with burst-tolerant policies and extra risk signals rather than mass-blocking.

### 16.2. "Resend Code" Refreshes Guesses

An app allows five wrong SMS OTP tries, yet each resend creates a new request with five fresh tries; users can resend indefinitely.

**Diagnosis:** per-request budget only; missing **account verification** and **issuance** budgets.

**Improvement:** limit total OTP tries per account, limit sends per account/destination/source, clarify which codes stay valid, and never reset budgets on resend.

### 16.3. Push Fatigue Across Multiple Sources

An account receives floods of pushes from login attempts spread across different IPs. No single IP hits its threshold so the system keeps sending.

**Diagnosis:** missing issuance and pending budgets **per target account/device**.

**Improvement:** count all pushes targeting the account and receiving authenticator, cap pending requests, handle Deny/Report, inspect anomalous sources, and guide users to reject uninitiated prompts.

## 17. Applied Exercises

**Exercise 1 — Diagram the flow:** design a password → TOTP flow tracking per-account, factor, request, and source counters. Mark when attempts are charged, OTP marked used, and session issued.

**Exercise 2 — Probability:** in an ideal model with one valid six-digit code, estimate risk at 5 and 100 attempts. Explain why this understates real risk if TOTP accepts multiple time steps.

**Exercise 3 — Cross-factor budgets:** an account has TOTP, SMS, and recovery codes. Build a per-factor/per-account budget table showing how legitimate fallback avoids wrongful lockouts without permitting infinite guesses.

**Exercise 4 — Source limits:** a company has 3,000 employees behind one corporate NAT. Propose source throttling so one employee's typos do not block the entire firm.

**Exercise 5 — Concurrency tests:** two OTP requests arrive simultaneously with one try remaining. Specify initial state, expected atomic outcome, and safe lab log evidence.

**Exercise 6 — Error responses:** write two unauthenticated error messages concealing account existence while giving clear next steps to throttled legitimate users.

**Exercise 7 — Observability and ops:** pick five metrics from Section 13, define sample alerts and response steps, and show how to avoid over-logging seeds, OTPs, or IPs.

## 18. Self-Check Questions

**Q:** Is limiting failures solely by IP enough to stop OTP guessing?

**A:** No. Attackers rotate IPs, while legitimate users share IPs. Budgets by **account/factor/request** plus source controls are required.

**Q:** Why should SMS resends not grant five fresh guesses for the account?

**A:** Because attackers can inflate tries by spawning new requests. **Per-account verification** budgets must not reset on resend; issuance limits are a separate layer.

**Q:** If six-digit OTPs have one million combinations, is throttling still needed?

**A:** Yes. Short codes face online guessing; cumulative tries, multi-step windows, and multiple factors raise success odds. Rate limiting is an essential control.

**Q:** Once a password matches, may accumulated wrong-OTP counters be cleared?

**A:** Not by default. Password success does not prove prior OTP failures were benign. Follow explicit decay/reset and risk-state policies.

**Q:** Should FIDO key PIN retry counts be modeled like server OTP limits?

**A:** Not mechanically. PIN/UV is typically handled and throttled by the authenticator; the server governs challenges, assertion validation policy, and service-side abuse.

**Q:** Why can hard-locking accounts after a few errors be dangerous?

**A:** Attackers can trigger failures deliberately to block real owners from logging in. Use bounded cooldowns/backoff and protected recovery instead.

**Q:** Does CAPTCHA replace verifier attempt limits?

**A:** No. CAPTCHAs primarily slow bots, are not authentication factors, and cannot guarantee stopping all guessing requests.

**Q:** Why must counters update atomically?

**A:** If two concurrent requests both read "one try left," both may get verified. Checking and charging budgets consistently stops race-condition overruns.

**Q:** Do nonexistent accounts need rate limiting?

**A:** Apply source/request limits while keeping responses non-disclosing to conceal account existence. Avoid persisting real account records for arbitrary stranger-entered names.

## 19. Summary

Safe attempt limiting in MFA must be a **multi-layer policy**, not one counter placed on one form:

1. **Per account:** stops distributed guessing against a single victim and aggregates budgets across requests/methods.
2. **Per authenticator:** honors distinct OTP, push, passkey, or recovery mechanics; never conflates local PIN retries with server code checks.
3. **Per source:** curbs traffic abuse and spots spraying without treating IPs as sole identity.
4. **Per request and purpose:** each challenge has expiry, attempt limits, and anti-replay state.
5. **Per event type:** separates **code/push issuance** limits from **proof verification** limits.
6. **Operationally:** atomic state across servers, zero account disclosure, avoiding wrongful lockouts, and protected recovery.

**Remember:** **An IP-only limit is bypassed by rotating sources; a request-only limit is bypassed by spawning new requests; a factor-only limit is bypassed by switching methods.** Real protection comes from **combining attempt budgets across account, authenticator, source, and request**, enforcing consistently at the verifier, monitoring abuse, and preserving valid access for real users.
