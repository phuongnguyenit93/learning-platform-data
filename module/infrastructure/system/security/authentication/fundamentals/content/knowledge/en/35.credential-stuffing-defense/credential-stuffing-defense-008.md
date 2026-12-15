# Lockout trade-off — Balancing credential guessing defense against account lockout risk

## 1. What is the lockout trade-off?

**Account lockout** is a mechanism that temporarily prevents an account from making certain login attempts after multiple failed authentications are detected. The goal is to slow brute force and certain forms of password guessing. However, if simply submitting wrong passwords can lock an account, an attacker can intentionally trigger lockouts on other people's accounts. This is **account lockout denial of service (DoS)**.

Therefore, lockout design always involves a trade-off: stricter controls make it harder for attackers to test credentials, yet can also lock legitimate users out of access. Overly loose controls allow attackers to try many passwords or use leaked credentials. The challenge is not picking a single lockout threshold, but coordinating throttling, risk detection, MFA, session protection, and recovery to match the attack type.

Example: an employee portal locks accounts after five wrong password entries. An attacker knows an executive's email address and deliberately sends five wrong requests. The account locks even though the executive never touched the system. If the attacker repeats this for hundreds of employees, the anti-brute-force control becomes a service disruption tool.

In the **Credential guessing defense** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this topic connects passwords, MFA, passkeys, credential stuffing, sessions, tokens, and account recovery. Learners must model trust boundaries and balance resistance against phishing, replay, and login abuse with account availability.

## 2. Distinguishing brute force, password spraying, and credential stuffing

The three attack types have distinct characteristics, so a simple failure counter can miss them:

| Attack type | How attackers probe | Why simple lockout can fail |
| --- | --- | --- |
| **Brute force** | Tries many passwords for one account or a few accounts. | Per-account counters can detect it, yet attackers can also deliberately lock victims out. |
| **Password spraying** | Tries a few common passwords across many accounts. | Each account sees only a few failures and never hits the lockout threshold. |
| **Credential stuffing** | Uses username/password pairs leaked from other services. | Each account may receive only one attempt; pairs can be distributed across many IPs. |

Credential stuffing is particularly dangerous because attackers are not necessarily guessing passwords. They test login credentials that were previously valid on another service. If users reuse passwords, a single attempt can succeed immediately.

Lockouts can slow focused brute force, yet they do not replace unique passwords, breached-password screening, phishing-resistant MFA, anomalous login detection, and session controls.

## 3. Hard lockout and DoS risk

**Hard lockout** typically locks an account after a fixed number of failures, forcing users to wait or contact support. This approach is easy to understand and can be useful in controlled environments, yet it creates a DoS surface whenever attackers know victims' identifiers.

Risks:

- Attackers can lock accounts without knowing passwords.
- Privileged or customer support accounts can be targeted for deliberate lockout.
- Password spraying can trigger mass lockouts when thresholds are low.
- Legitimate users can mistype due to keyboards, devices, or password managers.
- Helpdesks and recovery queues overload when many accounts lock simultaneously.
- If messages explicitly state an account is locked, the system can leak account status.

### When can hard lockout be appropriate?

Hard lockout can serve as one control layer in environments with verified identities, trusted support channels, and secure unlock processes. For example, an internal system with managed devices and a 24/7 helpdesk might apply temporary suspension to privileged accounts when clear signs of compromise appear.

Even then, policy-driven locks must be separated from routine credential errors, audited, notified via independent channels, and backed by verified unlock procedures. Hard lockout should never be the sole defense against all forms of credential guessing.

## 4. Soft lockout, throttling, and progressive delay

Rather than hard-locking immediately, systems can progressively raise attempt costs:

- **Rate limiting:** limits requests within a time interval.
- **Throttling:** slows down or restricts actions once thresholds are exceeded.
- **Progressive delay:** increases wait times after consecutive failures.
- **Risk hold:** temporarily holds high-risk requests for further verification.
- **Challenge:** requires an extra step such as an accessible CAPTCHA or appropriate MFA.

Illustrative delay example:

~~~text
delay = min(baseDelay * 2^consecutiveFailures, maximumDelay)
delay = addRandomJitter(delay)
~~~

This is just one form of backoff; no single threshold or wait duration fits all systems. Set an upper bound so legitimate users do not wait excessively, add jitter to reduce request synchronization, and implement delays without holding worker threads while waiting.

### Soft lockout still needs abuse protection

If attackers can generate unlimited requests forcing the system to run expensive password hashes, soft lockout may not adequately protect resources. Multi-layered rate limiting, endpoint protections, aggregate load limits, and anomaly monitoring are needed. Never let an account become hard-locked solely because attackers keep firing requests from various sources.

## 5. Choosing counting dimensions: account, source, or system-wide?

No single counting dimension suffices:

| Control dimension | Advantages | Disadvantages |
| --- | --- | --- |
| **By account identifier** | Detects repeated attempts against one account. | Easily abused to lock victims; attackers can spread attempt counts. |
| **By IP** | Throttles a source sending excessive requests. | NAT, VPNs, proxies, and mobile networks group many users; distributed botnets evade easily. |
| **By subnet/ASN** | Spots suspicious source clusters or infrastructure. | Can affect legitimate users sharing a carrier or organization. |
| **By device/session** | Adds signals about known clients. | Fingerprints can change or be spoofed; not definitive identity. |
| **By client/application** | Protects endpoints and spots an abused integration. | Misses attack sources outside that client. |
| **System-wide** | Protects capacity and spots broad attack waves. | Must avoid overly aggressive limits causing broad impact. |

Practical designs combine multiple dimensions. Account counters catch focused probing; source counters restrict a single source; distinct-account and distinct-source metrics catch spraying and distributed brute force; global limits protect services from resource exhaustion.

Never treat IPs or browser fingerprints as proof of identity. They are solely risk signals that can be shared, changed, or forged.

## 6. Failure counters and time windows

A counter needs clear semantics:

- Which failures are counted: wrong password, wrong MFA, failed challenge, or all errors?
- Is the time window fixed or sliding?
- Does success clear the counter, or merely lower a risk score?
- Does the counter apply per account, source, device, client, or a combination?
- Are counters shared consistently across server instances?
- When an account does not exist, does the system handle it equivalently to avoid enumeration?

### Fixed window vs. sliding window

| Counting method | Description | Trade-offs |
| --- | --- | --- |
| **Fixed window** | Counts within fixed intervals, then resets. | Easy to implement, but attackers can exploit window boundaries to cluster requests closely. |
| **Sliding window** | Counts only attempts within a trailing interval from the current time. | Reflects recent behavior better, but requires storing/estimating events and more resources. |
| **Token bucket/leaky bucket** | Regulates request rate by quota and accumulation capacity. | Useful for rate limiting, but does not replace per-account risk analysis. |

Distributed counters require atomic operations or appropriate consistency mechanisms. If each node maintains its own counter, attackers can spread requests across nodes to exceed thresholds. If the counter store fails, the system needs defined fallback behavior rather than accidentally dropping all limits.

## 7. Do not let lockouts leak accounts

Public messages like "account is locked" can confirm an identifier exists. Attackers can use that to validate account lists or verify which victims are impacted.

On unauthenticated interfaces, use generic responses such as:

> Unable to complete sign-in with the provided information. Please try again later or use official support channels if you continue to experience issues.

More specific information can be delivered via verified channels or after users prove ownership of the account.

### Side channels to watch

Message text is not the only way lockouts leak:

- Different HTTP status codes between existing and nonexistent accounts.
- Different response bodies or redirects.
- Noticeable differences in response latency.
- CAPTCHAs/challenges appearing only when accounts exist.
- Recovery or OTP resend endpoints returning different statuses.
- Emails/SMS sent only for one group of identifiers with public responses confirming it.

Test all login, unlock, password reset, MFA recovery, and resend flows. Do not fix only the login message while leaving another endpoint leaking account state.

## 8. Lockout and credential stuffing: why one threshold is not enough?

Suppose a policy locks an account after six wrong attempts in 15 minutes:

- Focused brute force may stop after six attempts.
- Password spraying trying one password across thousands of accounts may never hit the threshold.
- Credential stuffing may try one leaked pair per account; if it succeeds right away, the failure counter never increments.
- Attackers can deliberately send six wrong passwords per account to lock users out en masse.

Therefore, additional control layers are necessary:

- Detecting many account identifiers probed from the same source or source cluster.
- Detecting one account probed from many different sources.
- Checking whether new or active passwords appear on known leak lists.
- MFA, preferring phishing-resistant methods for high-risk accounts.
- Risk-based challenges and post-success login evaluation.
- Session management, new-login notifications, and revocation capabilities.

Credential stuffing can succeed using valid credentials. Hence, watching failed logins alone is insufficient; monitor anomalous successful logins following suspicious patterns as well.

## 9. Risk-based authentication instead of hard locks

Systems can combine multiple signals to determine response levels:

- Attempt counts and velocity.
- Distinct accounts probed from one source.
- Distinct sources probing the same account.
- New devices, anomalous clients, or behavioral changes.
- ASNs, networks, or locations diverging from baseline.
- Credentials appearing in known breach data.
- Repeatedly denied MFA prompts or unusual push requests.
- Recent successful/failed login history.

These signals are not absolute proof. VPNs, roaming, NAT, and shared devices can create false positives. Policies should combine signals, apply thresholds, and support review—never auto-locking solely because an IP or location changed.

### Risk-tiered responses

| Risk level | Reference response |
| --- | --- |
| Low | Allow normal attempts, record baseline. |
| Slightly elevated | Backoff, rate limit, or accessible challenge. |
| Medium | Require appropriate MFA/step-up, throttle pace, and heighten monitoring. |
| High | Temporarily hold login, verify via independent channel, or lock suspected compromised credential. |
| Confirmed compromise | Revoke affected credentials, sessions/tokens, and execute incident recovery. |

The risk engine must be able to explain reasons internally, record policy versions, and measure false positives. Never expose threshold or rule details to attackers in public responses.

## 10. MFA and passkeys reduce the need for hard lockouts

MFA reduces the likelihood that a guessed or leaked password alone leads to account takeover. However, protection depends on the method:

- **TOTP/SMS OTP:** adds a factor, yet can be phished or forwarded.
- **Push:** carries MFA fatigue risk without number matching, cooldowns, and intent confirmation.
- **Passkey/WebAuthn:** offers stronger phishing resistance through origin/RP ID binding and private-key signatures.
- **Security key:** provides a strong possession factor if enrollment and recovery are protected.

MFA does not eliminate the need for rate limiting. Attackers can still spam logins, exhaust resources, cause push fatigue, or exploit recovery. Passkeys also fail to protect if the system exposes weak fallback paths enabling bypasses.

### Do not lock accounts on wrong MFA in easily abused ways

Attempt limits on TOTP or push approvals should apply per challenge/authenticator and source, paired with cooldowns. If attackers can request challenges and deliberately submit wrong inputs to lock the entire account, the system recreates a DoS vector. Challenges can be paused or recovery required without disabling all other valid credentials.

## 11. When to suspend a credential instead of locking an account?

When risk evidence centers on a single credential or device, suspending/revoking that specific target reduces blast radius:

- Lost passkey: suspend the specific credential ID; retain backup passkeys if policy permits.
- Exposed TOTP secret: revoke binding and require fresh enrollment.
- API key pushed to a repository: suspend/revoke key ID, rotate keys, and audit workloads.
- Suspected exposed client certificate: check PKI status and suspend/revoke the certificate.
- Password hit by credential stuffing: mandate reset or block password auth per policy; do not necessarily lock independent passkeys.

However, if signs point to full account compromise, account-level suspension and session/token revocation may be required. Scope must come from evidence and risk policy, not raw wrong-login counts alone.

## 12. Recovery after lockout

Legitimate users need a path to regain access without having a helpdesk turn off all controls:

- Allow waiting out throttling or verifying via an active independent factor.
- Password reset tokens must be short-lived, purpose-bound, and one-time.
- Factor recovery requires commensurate proof; never silently downgrade from passkeys to SMS/email.
- Notify via previously verified channels.
- For privileged accounts, apply stronger verification and approval workflows.
- Once compromise is confirmed, revoke associated credentials, sessions, and refresh tokens.
- Never reveal account existence or lockout status on public recovery pages.

Recovery must not turn into a bypass for attackers. If hard lockouts can be triggered remotely, unlocking should not rely solely on a recently altered email or phone number.

## 13. Monitoring and detecting password spraying/credential stuffing

To evaluate lockout policies, track multiple metrics:

| Metric | Meaning |
| --- | --- |
| Failed attempts per account | Detects focused attempts on one account. |
| Distinct accounts per source | Detects password spraying. |
| Distinct sources per account | Detects distributed brute force. |
| Successful logins after suspicious failures | Detects credential stuffing or targeted credential probing. |
| Lockout/throttle rate | Measures policy impact and DoS risk. |
| Unlock/recovery volume | Detects attackers attempting mass lockouts or recovery flow abuse. |
| MFA denial/push rate | Detects MFA fatigue and challenge abuse. |
| False-positive challenge rate | Measures impact on legitimate users. |
| Hash verification latency | Monitors CPU cost and DoS exposure. |

Logs must include timestamps, correlation IDs, pseudonymized account references, clients, minimized source metadata, outcomes, and policy versions. Never log passwords, OTPs, recovery codes, cookies, access tokens, or refresh tokens.

### Alerts and responses

- Sharp spike in distinct accounts per source: investigate spraying.
- Spike in distinct sources per account: investigate distributed brute force.
- Multiple successful logins after anomalous probing: inspect sessions, devices, and subsequent actions.
- Surge in lockout/recovery requests: investigate DoS or recovery abuse.
- Rising password hash latency: check load and endpoint limits.

Never automatically lock every account tied to an alert. Responses must reflect signal confidence, impact scope, and disruption risk.

## 14. Pseudocode: combining throttling and risk policy

The snippet below illustrates the conceptual flow, not thresholds to deploy directly in production:

~~~text
handleLogin(identifier, source, device, password):
    normalizedId = normalizeIdentifier(identifier)
    risk = evaluateSignals(normalizedId, source, device)

    if globalCapacityLimitExceeded():
        return genericTemporaryFailure()

    if sourceRateLimitExceeded(source):
        recordEvent("source_throttled", risk)
        return genericTemporaryFailure()

    account = lookupAccount(normalizedId)
    hashToVerify = account.passwordHash if account exists
                   else configuredDummyHash

    passwordValid = verifyPasswordWithSafeHashLibrary(
        password,
        hashToVerify
    )

    recordAttemptAtomically(
        accountReference = pseudonymize(normalizedId),
        source = reduceSourceMetadata(source),
        outcome = passwordValid and account is active
    )

    if not account exists or not account is active or not passwordValid:
        applyProgressiveAccountAndSourceThrottling(risk)
        detectSprayingAndDistributedGuessing()
        return genericLoginFailure()

    if risk.requiresChallenge:
        return requireConfiguredMfaOrRiskChallenge()

    if risk.indicatesCompromise:
        return holdForIndependentVerification()

    session = createSessionAfterAllRequiredFactorsPass(account)
    rotateSessionIdentifier(session)
    recordSuccessfulLoginAndMonitorPostAuthBehavior(session, risk)
    return success()
~~~

Implementation principles:

- Counters and rate limits must behave consistently across multiple instances.
- Nonexistent accounts still need a branch that curbs timing enumeration.
- Never lock permanently solely from untrusted requests.
- Incomplete MFA/pending challenges must never produce an authenticated session.
- When compromise signs exist, evaluate existing sessions/tokens and enforce revocation policies.
- Public messages must not disclose account state or internal rules.

## 15. Practical scenario: attacker deliberately locks employee accounts

An internal application enforces a hard lockout after five failed logins within ten minutes. An attacker obtains employee emails from a public source. They send five wrong-password requests for each email, distributed across many IPs.

### Consequences

- Many legitimate accounts lock even though no credentials were guessed.
- The helpdesk receives a flood of unlock requests.
- Employees cannot access services during business hours.
- The attacker can repeat the cycle as soon as accounts are unlocked.
- If the interface displays "account locked," the attacker confirms which identifiers exist.

### Alternative design

1. Remove fixed hard lockout as the sole response.
2. Apply per-account progressive delay alongside source, subnet, and global capacity rate limits.
3. Detect distinct accounts per source and analyze distributed sources.
4. Use MFA/passkeys and risk challenges per policy; do not send unlimited pushes.
5. Keep public messages generic; deliver specific information over verified channels.
6. Only suspend credentials or accounts when commensurate evidence/risk thresholds are met.
7. Provide secure recovery and session management.
8. Monitor lockout rates, false positives, recovery volume, and successful logins after attempt sequences.

The desired outcome is making continued credential guessing and widespread disruption difficult for attackers, while legitimate users retain ways to log in or recover access.

## 16. Testing lockout policies

| Scenario | Expected result |
| --- | --- |
| One account receives many wrong passwords from one source | Progressive throttling/backoff; no permanent lockout by default. |
| One source tries a few passwords across many accounts | Spraying detected via distinct-account metrics. |
| Many sources probe one account | Distributed brute force detected; risk-based policy applied. |
| A leaked credential tested across accounts | Stuffing pattern detected and successful logins monitored. |
| Attacker tries to lock victim out | Cannot trigger hard lockout solely with a few unauthenticated requests, absent special controlled policies. |
| Many users share NAT | Does not lock/challenge everyone solely due to shared IP. |
| Requests distributed across multiple app nodes | Counters and rate limits stay consistent by design. |
| Nonexistent account | Response/status/timing not easily distinguished from existing account. |
| User mistypes due to typo | Can retry after reasonable backoff; not suspended long-term needlessly. |
| MFA challenges spammed | Cooldowns/limits apply; does not create MFA fatigue. |
| Passkey active, password throttled | Passkey still functions if account-level policy permits. |
| Credential confirmed compromised | Revokes/replaces credential and handles associated sessions/tokens. |
| Recovery requests spammed | Rate-limited without leaking account existence. |
| Rate-limit store unavailable | Falls back per policy; never silently drops all controls. |
| Password hash service overloaded | Capacity protected; no unbounded queues or sleeping workers. |
| Legitimate user hits false positive | Suitable verification/recovery path and auditing exist. |

### Evaluating effectiveness and impact

Do not measure only blocked brute force attempts. Evaluate:

- Share of legitimate logins throttled/blocked.
- Time required for legitimate users to regain access.
- Number of locked accounts per source and tenant.
- Rate of spraying/stuffing detection prior to successful logins.
- CPU load and latency of password hash verification.
- Challenge rates, MFA denials, and false positives.
- Resilience when a dependency such as Redis, IdP, or the notification service fails.

## 17. Lockout trade-off design checklist

- [ ] Brute force, password spraying, and credential stuffing distinguished.
- [ ] Hard per-account lockout not used as the sole control.
- [ ] Account lockout DoS risk evaluated before setting thresholds.
- [ ] Rate limits combined across account, source, subnet/ASN, device/client, and system-wide.
- [ ] Progressive delay/backoff implemented with suitable caps and jitter.
- [ ] Counters have clear windows and semantics; updated atomically and usable in distributed setups.
- [ ] IP/fingerprints not treated as sole proof of identity.
- [ ] Public responses curb account enumeration across login, unlock, and recovery.
- [ ] Spraying and distributed brute force detected via distinct-account/source metrics.
- [ ] Anomalous successful logins monitored alongside failed logins.
- [ ] Appropriate MFA/passkeys used; push fatigue prevented and weak fallbacks disallowed.
- [ ] Specific credentials suspended/revoked on compromise evidence; distinguished from account suspension.
- [ ] Recovery enforces purpose binding, TTL, one-time use, and independent verification.
- [ ] Post-compromise session/token revocation policy in place.
- [ ] Audits support investigation without logging passwords, OTPs, cookies, or tokens.
- [ ] False positives, lockout rates, recovery volume, latency, and capacity measured.
- [ ] Tested against NAT, VPNs, botnets, race conditions, dependency failures, and broad attacks.

## 18. Self-check questions

**Question 1.** Why can hard lockout after a number of failures become a DoS?

**Hint:** Attackers only need the identifier and wrong passwords to lock accounts without compromising credentials.

**Question 2.** Why can a per-account counter miss password spraying?

**Hint:** Attackers try few passwords across many accounts; no single account reaches the threshold despite large total attempt volume.

**Question 3.** How does credential stuffing differ from brute force?

**Hint:** Credential stuffing uses leaked username/password pairs; brute force tries to guess passwords. A single stuffing attempt can succeed immediately.

**Question 4.** Why must per-account and per-source limits be combined?

**Hint:** Account limits catch focused probing yet can be abused to lock victims; source limits slow one source yet can be evaded by botnets and impact NAT.

**Question 5.** Should successful logins following suspicious probe sequences be monitored?

**Hint:** Yes. Credential stuffing can submit the right password; sessions, devices, and post-login actions must be evaluated.

**Question 6.** When a password is suspected leaked, must the entire account always be locked?

**Hint:** Not always. Password credentials can be blocked/reset while keeping independent passkeys if policy allows, alongside inspecting associated sessions/tokens.

**Question 7.** Why should detailed "account locked" messages not be shown to unauthenticated callers?

**Hint:** They can disclose account existence and security status; specifics should travel over verified channels.

## 19. Takeaways

**The lockout trade-off is the problem of balancing slowing credential guessing against preserving legitimate user access.** Hard lockout on a fixed per-account threshold can stop focused brute force, yet also enables attackers to cause DoS and cannot adequately detect password spraying or distributed credential stuffing. Robust designs combine multi-dimensional throttling, progressive delays, risk-based challenges, MFA/passkeys, anomalous successful login detection, and secure recovery. Credential, account, session, and token states must be managed separately; all responses must be evidence-driven, curb account enumeration, measure false positives, and preserve reliable recovery paths.
