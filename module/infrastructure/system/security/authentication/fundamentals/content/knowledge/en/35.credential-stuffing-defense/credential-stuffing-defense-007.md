# Backoff

## 1. What is backoff?

**Backoff** is a mechanism that forces a retry request to wait longer after consecutive failures or when the system detects signs of abuse. In authentication, backoff slows down guessing passwords, OTPs, or other verification steps, making credential stuffing and password guessing time-consuming, reducing attempt rates, and making it harder to scale across many accounts.

Credential stuffing typically uses usernames/emails and passwords leaked from other services. Attackers automate testing these credential pairs across many websites because some users reuse passwords. Password spraying tries one common password across many accounts; brute force tries many passwords against one account. Backoff slows down these behaviors, but it must be coordinated with rate limiting, MFA, bot detection, breached-password screening, and risk monitoring.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, backoff is an anti-login-abuse control. It directly impacts legitimate user experience, availability, and account access. If an account is simply locked after a few wrong attempts, an attacker can intentionally enter wrong attempts to prevent the owner from signing in. Thus, the design must balance slowing attackers, avoiding account enumeration, and preventing denial of service.

After this lesson, learners can:

- Distinguish backoff, rate limiting, temporary lockout, and account suspension.
- Design bounded progressive delay and exponential backoff.
- Combine counters by account, IP, device, network, and transaction.
- Handle concurrency and distribution so limits cannot be bypassed.
- Protect password, OTP, MFA, recovery, and reset endpoints.
- Reduce account enumeration and lockout DoS.
- Choose how to reset/decay counters and handle retries fairly.
- Monitor credential stuffing and test abuse scenarios.

## 2. What problem does backoff solve?

If a login endpoint accepts thousands of attempts per minute, attackers can test leaked credential lists at scale. Even when each password verification has a high computational cost, the system can still be abused to probe credentials or exhaust CPU.

Backoff adds a time cost to sequences of failed attempts. For example, after a number of wrong inputs, the system increases wait times from short to long. Attackers can no longer fire requests at unlimited speed; legitimate users can still sign in after waiting or completing an additional verification step.

Primary goals:

- Reduce the attempt rate for passwords or verification codes.
- Make large-scale automation more expensive.
- Buy time for the system to detect and respond.
- Protect authentication resources from abnormal load.
- Provide an opportunity to pivot to MFA, challenges, or risk-based review.
- Reduce an attacker's ability to retry immediately after every failure.

Backoff does not prove a user is an attacker. A single mistake can stem from forgetting a password, keyboard errors, stale autofill, or sync issues. Therefore, harsh penalties should not be applied from a single isolated error.

## 3. Distinguishing backoff and related controls

| Control | How it works | Goal |
| --- | --- | --- |
| **Backoff** | Increases wait time between attempts after failures | Reduce retry velocity |
| **Rate limiting** | Caps requests within a time window | Protect endpoints and resources |
| **Temporary lockout** | Temporarily denies a specific action or principal | Temporary block when strong signals exist |
| **Account suspension** | Disables an account via administrative/risk decision | Prevent access during incidents or violations |
| **CAPTCHA / bot challenge** | Requires extra interaction proof or bot check | Raise automation cost |
| **MFA / step-up** | Requires an additional authentication factor or context | Increase assurance |
| **Credential screening** | Checks whether passwords are common or leaked | Prevent weak/reused secrets |

Backoff and rate limiting complement each other. Backoff can apply to a sequence of failures for one account or challenge; rate limits usually cap requests per source or endpoint over an interval. Backoff should not be treated as a substitute for system-wide rate limiting.

Temporary lockout may be needed in high-risk situations, yet hard per-account lockouts can be abused for DoS. Prioritize slowing down, step-up, or source-based limits before locking accounts long-term.

## 4. Progressive delay and exponential backoff

A progressive delay policy increases wait time as failure counts rise. Simple tiers can be used:

| Consecutive failures in window | Example wait time |
| --- | --- |
| 1–2 | No delay or minimal delay |
| 3 | 2 seconds |
| 4 | 5 seconds |
| 5 | 10 seconds |
| 6 | 20 seconds |
| 7 | 40 seconds |
| 8 or more | 60 seconds or policy ceiling |

These numbers are illustrative only. Systems must select thresholds based on UX, authentication load, bot capability, and risk level. No single delay table fits every application.

### 4.1. Exponential backoff

Exponential backoff multiplies wait times exponentially past a starting threshold:

~~~text
delay(n) = min(max_delay, base_delay * 2^(n - threshold))
~~~

Where:
- `n` is the consecutive failure count recorded within the window.
- `threshold` is the failure count where delays begin.
- `base_delay` is the initial wait duration.
- `max_delay` is the upper bound.

For instance, with a 2-second `base_delay` and a 60-second `max_delay`, delays can climb 2, 4, 8, 16, 32, and cap at 60 seconds. The goal is to raise retry costs without forcing legitimate users into unbounded waits.

### 4.2. Jitter

If every client receives the exact same fixed schedule, many requests can retry at the same instant, creating traffic spikes. Jitter adds slight randomness to wait times.

~~~text
scheduled_delay = min(max_delay, base_delay * 2^attempt)
actual_delay = scheduled_delay * random_factor
~~~

`random_factor` can be chosen within a narrow band around 1 per policy. Jitter helps distributed retries and reduces request synchronization. For interactive logins, keep displayed wait times understandable; avoid erratic fluctuations that confuse users.

### 4.3. Upper bounds and recovery times

Backoff needs a ceiling. If delays grow without bound, legitimate users can get stuck after typing mistakes or attackers can cause prolonged lockouts. Upon reaching the ceiling, the system can hold the maximum delay, require step-up, or transition to controlled recovery.

Establish clear recovery rules:
- Counters can decay gradually after a period without failures.
- Successful login can reset the account counter after complete verification.
- IP/network counters should not reset merely because one account logged in successfully.
- A successful password reset should not automatically clear all abuse signals on other sources.
- Compromise events may require retaining counters or heightening monitoring.

## 5. Backoff should span multiple dimensions

Counting failures by account alone is insufficient. Attackers can distribute trials across many accounts or many IPs. Counting by IP alone is also insufficient because botnets have many sources, while legitimate users can share NAT, VPNs, or corporate networks.

Designs typically combine multiple dimensions:

| Dimension | Counter / signal | Key considerations |
| --- | --- | --- |
| **Account candidate** | Failures tied to an identifier/principal | Avoid hard locks enabling attacker DoS against a victim |
| **Source IP** | Attempts from a network address | NAT/VPNs may be shared by many users |
| **Network / ASN** | Abuse patterns from an address range or provider | Do not block an entire large network from one signal |
| **Device/session** | Signals from a known device or session | Fingerprints can change and are not definitive identity |
| **Identifier velocity** | One source trying many identifiers quickly | Detects password spraying and enumeration |
| **Endpoint / tenant** | Load and errors per endpoint or tenant | Isolate tenants so one does not degrade others |
| **Challenge / factor** | Attempts on OTP, TOTP, or push approval | Separate counters per challenge and method |

### 5.1. Account-based backoff

Per-account counters detect concentrated attempts against a single principal. However, if the system returns "account locked" or blocks all logins after a few wrong inputs, an attacker only needs the identifier to cause disruption.

Mitigate risk by:
- Using progressive delays instead of immediate long account locks.
- Preserving a valid login path with step-up or recovery.
- Never revealing account state to unauthenticated callers.
- Combining account counters with source, device, and risk signals.
- Preventing unauthenticated requests from resetting counters or extending lockouts indefinitely.
- Providing support workflows when real users are impacted.

### 5.2. IP and network-based backoff

Per-IP counters slow down bots from a single source. Yet an IP does not equal one user: offices, schools, mobile carriers, and VPNs place many users behind one public address.

Avoid locking an entire IP for long durations just because one account entered wrong credentials repeatedly. Combine per-endpoint quotas, soft thresholds, challenges, or scoring; incorporate account and device signals in decisions.

### 5.3. Device and browser signals

Device cookies or device signals help distinguish sessions, yet must not be treated as proof of identity. Cookies can be cleared, devices shared, fingerprints spoofed, and browser privacy features can alter signals.

Never allow clients to report their own attempt count or retry timestamp and trust that value server-side. Backoff must be computed and enforced on the server or a trusted control layer.

## 6. Avoiding account lockout denial of service

A common design flaw is locking an account after N wrong password attempts. An attacker can send N attempts against a victim's public email, preventing the victim from signing in. This is **account lockout DoS**.

Distinguish clearly:
- **Request/source delay:** slows down the source submitting attempts.
- **Account risk state:** records that an account is being targeted.
- **Credential failure:** a failed secret verification attempt.
- **Account suspension:** a high-impact decision locking an account.

DoS mitigation measures:
1. Do not allow unauthenticated attackers to permanently lock an account solely via wrong passwords.
2. Use progressive delays and limits across multiple dimensions.
3. Permit safe challenges or step-up when an account is targeted.
4. Keep external error messages consistent.
5. Prevent attackers from resetting counters via fake successes or recovery requests.
6. Provide verified recovery channels.
7. Monitor how many accounts are targeted simultaneously and watch for abnormal lockout spikes.
8. Allow users to sign in via a strongly authenticated channel if policy permits.

If an account genuinely shows signs of hijacking, temporarily suspending it or revoking sessions may be warranted per incident policy. That decision must rely on stronger evidence than raw password failure counts alone.

## 7. Backoff in credential stuffing and password spraying

Credential stuffing spreads a list of username/password pairs across many accounts. Password spraying tries a few common passwords across many usernames to evade account lockout thresholds.

Behavior patterns:

| Attack type | Indicators | Appropriate backoff |
| --- | --- | --- |
| **Single-account brute force** | Many passwords tried on one identifier | Account counter + source/device limits |
| **Password spraying** | One or few passwords tried across many accounts | Source/network velocity + identifier cardinality |
| **Credential stuffing** | Many leaked credential pairs, accounts, and sources | Risk scoring, breached-password detection, bot defense, multi-dimensional rate limits |
| **Distributed stuffing** | Source IPs constantly rotating | Account/identifier velocity, device signals, and global behavior analytics |
| **Enumeration** | Many identifiers probed for account existence | Generic responses, lookup limits, and monitoring |

Account-based backoff can miss password spraying because each account sees only one attempt. IP-based backoff can miss distributed stuffing. Therefore, observe system-wide: distinct identifiers, failure ratios, source dispersion, user-agent patterns, and automation indicators.

### 7.1. Breached-password screening

If a user enters an incorrect password, backoff does not make a weak password safe. On password creation or change, check whether the password appears in common or leaked password lists using an appropriate privacy-preserving method.

Never send plaintext passwords to external services. When using a breach-check service, follow a protective protocol designed for that purpose, or maintain an updated internal list.

### 7.2. Bot and automation detection

Combine:
- Request rates and timing patterns.
- Header consistency and TLS/client signals.
- Risk-based JavaScript challenges or CAPTCHAs.
- Device reputation and automation indicators.
- Cross-account credential probing patterns.
- Verified threat intelligence or abuse feeds.

Do not rely on CAPTCHA as the sole control; bots can solve them or outsource solving, while users with accessibility needs face friction.

## 8. Backoff for passwords, OTPs, and MFA

Each factor has distinct characteristics. Sharing a single counter across all flows can introduce vulnerabilities or cause unnecessary lockouts.

### 8.1. Password attempts

- Count failures server-side after credential verification.
- Use dedicated password hashing with appropriate cost.
- Limit requests before and during hashing to prevent CPU exhaustion.
- Apply account/source/network controls.
- Use error messages that do not disclose account existence or lock state.
- On success, reset the account counter per policy while preserving source telemetry.

High-cost password hashing resists offline cracking if the database is exposed, yet attackers can abuse online endpoints to force continuous hash computation. Rate-limit before expensive verification without creating an easily probed timing oracle.

### 8.2. TOTP and OTP codes

OTPs have smaller value spaces than long passwords, requiring strict attempt limits per challenge and per account. A TOTP/SMS/email challenge should include:
- Short TTL.
- Maximum attempt count.
- Separate resend quota.
- Cooldown after failure.
- Binding to account, purpose, and transaction.
- Single-use consumption upon success.
- Invalidating old challenges when issuing new ones per policy.

Never let attackers submit unlimited codes within the same time window. For TOTP, verify within the time step and a small drift window; never widen the time window excessively to compensate for clock drift. For SMS/email OTPs, rate-limit both code sending and code entry.

### 8.3. Push approval

Push backoff must limit prompt counts, dispatch frequency, and user denials. Excessive prompts allow attackers to induce MFA fatigue.

- Only send pushes after a valid login transaction.
- Display enough information for users to recognize the request.
- Use number matching or challenge context where supported.
- Apply cooldowns after repeated denials or timeouts.
- Allow users to report unsolicited prompts.
- Do not automatically re-send pushes continuously when there is no response.

### 8.4. Recovery codes and backup factors

Recovery codes are typically one-time secrets. Limit attempts, consume atomically, and prevent brute forcing the entire set. If multiple codes exist, ensure high entropy, per-account rate limits, and usage alerts.

## 9. Backoff for recovery and password resets

Recovery endpoints can also be abused for account enumeration, spam, or disruption.

Areas to protect:
- Rate-limit reset requests per account candidate and per source.
- Limit email/SMS resends per destination.
- Use random reset tokens with short TTL and single-use.
- Do not directly indicate whether an email corresponds to an account.
- Limit token and challenge attempts.
- Avoid letting continuous reset requests invalidate every valid link without clear UX.
- Notify verified channels safely.
- After successful reset, handle old sessions/tokens and credentials per policy.

Never use password reset backoff as a total account lock. Attackers can spam recovery to deny users link usage or flood inboxes. Use resend cooldowns and maintain clear state for the latest token alongside safe guidance.

## 10. Counters, time windows, and reset policies

A counter must clearly define: what events it counts, over which window, how it is shared across nodes, and when it resets.

Common strategies:

| Strategy | Calculation | Notes |
| --- | --- | --- |
| **Fixed window** | Counts within fixed intervals | Can allow bursts at window boundaries |
| **Sliding window** | Counts within a rolling timeframe | More accurate but requires storing/querying events or suited structures |
| **Token bucket** | Accumulates tokens at a rate; requests consume tokens | Suited for request quotas, does not directly represent failure streaks |
| **Leaky bucket** | Processes requests at a steady rate or queues them | Smooths load; avoid unbounded queues |
| **Consecutive failure counter** | Counts sequential failures since success or reset | Suits progressive delay, needs expiry/decay |

### 10.1. Sliding windows and decay

A sliding window prevents attackers from sending bursts right before and after a fixed-window boundary. Recent failure timestamps or decaying counter structures can be used.

Conceptual policy example:
- Each failure increases the score.
- After a period with no failures, the score decays.
- A verified successful login can reset the account counter.
- IP/network abuse signals persist under their own window.
- Compromise events retain risk state until remediated.

Never reset all counters after a single success from the same IP. Attackers could log into one compromised account and use that success to wipe their source's abuse history.

### 10.2. Atomic counter updates

In multi-instance systems, two requests can read the same old counter and write the same incremented value, losing a failure count. Use atomic operations in a shared store, scripted transactions, or equivalent primitives to increment counters and determine delays.

Counters and allow/retry decisions must coordinate consistently. If one node computes a delay that other nodes ignore, attackers can round-robin across nodes to bypass backoff.

### 10.3. TTL and bounded storage

Never store counters forever. Set window-aligned TTLs and cap key counts so attackers cannot fill caches with millions of fake identifiers. Nonexistent identifiers may need shadow counters to curb enumeration, protected by HMACs, TTLs, and quotas to prevent memory exhaustion.

## 11. Distributed systems and multi-tier controls

A login system may span CDN/WAF, API gateway, authentication service, identity store, MFA provider, and risk engine. Backoff can operate across tiers:

- Edge: limit IP/network and endpoint bursts.
- Gateway: quotas per route, tenant, and client.
- Authentication service: counters per account candidate, challenge, and factor.
- Risk engine: cross-account distributed behavior analysis.
- Identity provider: enforce login policies and step-up.
- Notification service: limit resends and alerts.

Do not let tiers have conflicting rules. For example, an edge returning 429 while the authentication service still increments the account counter; or a gateway passing traffic to a node not enforcing shared counters.

### 11.1. Avoiding reliance on a single counter store

If Redis/cache holding counters fails, the system must decide:
- Fail closed for high-risk endpoints.
- Apply temporary conservative local limits.
- Slow down or pause certain flows.
- Log telemetry for reconciliation after recovery.

Never default to failing completely open, as attackers can wait for counter store outages to mass-test credentials. Nor unnecessarily collapse all logins when a non-critical auxiliary service fails. Decisions must align with threat models and impact.

### 11.2. Do not use sleep to hold requests/threads

An implementation might call `sleep` inside a request handler to impose delays. If many requests sleep concurrently, attackers can exhaust threads/connections and cause DoS.

Better approaches:
- Return responses indicating appropriate retry timing when the API contract permits.
- Use schedulers or queues for async flows if needed.
- Enforce wait times server-side via state/counters without blocking threads.
- Cap in-flight requests and timeouts.
- Never trust a client merely because it waited; the server must re-check.

The `Retry-After` header helps legitimate clients know when to retry under API rate limits. For login responses, avoid leaking account state; message content and status codes must align consistently with policy.

## 12. User experience and error responses

Backoff messages must be clear without disclosing internal details or enabling account enumeration.

Principles:
- Use generic messages for nonexistent identifiers and wrong credentials.
- When applying cooldowns, explain that retrying later or using a safe recovery method is possible.
- Do not display exact failure counts if that aids attackers.
- Do not expose lockout thresholds or risk engine state.
- Support accessibility and assist users locked out by device issues.
- Avoid prompting CAPTCHA repeatedly for legitimate users.
- Allow established, sufficiently trusted alternative authentication methods.

Never say "this email is locked" to an unauthenticated caller. Display a message like "Unable to complete sign-in right now. Please try again later or use account recovery if you need assistance." Exact wording depends on product and policy.

### 12.1. Retry-After details

For public APIs, `429 Too Many Requests` and `Retry-After` can suit client/source rate limits. However, if a delay applies only to one account candidate, a distinct response can leak account state.

Return generic messages and enforce delays server-side; exact counters or wait times need not be published. Clients must never be permitted to bypass backoff by changing headers or opening new tabs.

## 13. Logging, metrics, and detecting credential stuffing

Backoff is only effective if the system measures results and detects layer bypasses.

Track:
- Failures per endpoint, tenant, account candidate, and source.
- Failure-to-login ratios.
- Distinct identifiers probed per source.
- Sources probing the same identifier.
- Retry frequency after delays.
- OTP resends and verification failures.
- Denied or timed-out challenges.
- Simultaneously targeted accounts.
- Rate of legitimate users delayed/challenged.
- Login success rates after backoff.
- Rate-limited requests per tier.

Never log passwords, OTPs, recovery codes, activation tokens, cookies, or access tokens. Identifiers in logs should be masked or use keyed pseudonymous references. Restrict dashboard access because login data can expose user lists.

### 13.1. Distinguishing attacks from user mistakes

A user can fail repeatedly if a password manager holds a stale secret. Systems must differentiate repeated attempts from a known device/session versus distributed patterns, multiple identifiers, or anomalous sources.

Never automatically label someone an attacker from a single metric. Combine signals, monitor false positives, and maintain support workflows.

### 13.2. Alerts and responses

When credential stuffing is detected:
1. Increase monitoring on affected endpoints/tenants.
2. Apply rate limits and backoff across appropriate dimensions.
3. Require challenges/step-up per risk policy.
4. Block clearly malicious sources when evidence suffices.
5. Check for account takeovers and anomalous sessions.
6. Revoke sessions/tokens for confirmed compromised accounts.
7. Notify affected users via verified channels.
8. Update password screening or threat intelligence.
9. Track false-positive rates and legitimate user impact.

## 14. Backoff policy example

A web service might use the following illustrative policy:

- At the edge, limit request bursts per IP and endpoint.
- For account candidates, start progressive delays after several password failures within a short window.
- Delays increase exponentially up to a ceiling.
- Slight jitter prevents synchronized retries.
- If an IP probes multiple identifiers, apply network-level challenges or throttling.
- If an identifier is probed from multiple IPs, raise its risk score and optionally require step-up.
- After a verified successful login, reset the account's consecutive-failure counter per policy.
- Do not clear network abuse counters just because one account logged in.
- For OTPs, use dedicated per-challenge counters and TTLs plus send quotas.
- For recovery, use generic responses, resend cooldowns, and one-time tokens.
- Never permanently lock accounts solely over wrong passwords.
- Monitor false positives, login completion, and abuse rates.

~~~mermaid
flowchart TD
    A[Login request] --> B[Edge rate limit]
    B --> C[Validate input + normalize identifier]
    C --> D[Load risk counters]
    D --> E{Source / account risk?}
    E -- High --> F[Throttle / challenge / deny by policy]
    E -- Normal --> G[Verify credential]
    G --> H{Success?}
    H -- Yes --> I[Create session after policy checks]
    I --> J[Reset account failure counter as policy allows]
    H -- No --> K[Atomic failure counter update]
    K --> L[Calculate capped backoff + jitter]
    L --> M[Generic response; enforce retry time server-side]
    F --> N[Audit + monitor]
    M --> N
    J --> N
~~~

### 14.1. Pseudocode

~~~text
function authenticate(request):
    sourceDecision = edgeLimiter.check(request.source, request.endpoint)
    if sourceDecision.denied:
        return genericThrottledResponse()

    identifier = normalizeIdentifier(request.identifier)
    accountKey = keyedReference(identifier, tenantContext(request))
    sourceKey = sourceReference(request.source)
    deviceKey = trustedDeviceSignal(request)

    decision = sharedRiskStore.evaluate(
        accountKey = accountKey,
        sourceKey = sourceKey,
        deviceKey = deviceKey,
        endpoint = "login"
    )

    if decision.requiresChallenge:
        return genericChallengeResponse()

    if decision.retryNotBefore > serverNow():
        return genericRetryResponse()

    principal = lookupPrincipal(identifier, tenantContext(request))
    verifier = principal.passwordVerifier if principal exists else fakeVerifier

    valid = verifyPassword(request.password, verifier)

    if not valid or principal is absent or principal is disabled:
        failure = sharedRiskStore.recordFailureAtomically(
            accountKey, sourceKey, deviceKey
        )
        delay = cappedExponentialBackoff(failure.count) + boundedJitter()
        sharedRiskStore.setRetryNotBefore(accountKey, serverNow() + delay)
        auditSafeFailure(failure.reasonCode)
        return genericLoginFailure()

    if not policyAllowsAuthentication(principal, request):
        return genericLoginFailure()

    sharedRiskStore.resetAccountFailureCounter(principal.id)
    session = createSession(principal)
    auditSafeSuccess(principal.id)
    return success(session)
~~~

This pseudocode only illustrates the flow. Implementations must handle timing differences, fake verifiers, disabled accounts, MFA, password hashing, atomic transactions, races, retry semantics, and distributed consistency. Never return differing responses that disclose whether a principal exists.

## 15. Testing backoff

| Test case | Expected result |
| --- | --- |
| Single wrong entry | Does not cause excessive lockout |
| Multiple failures on one account | Delay increases per policy up to ceiling |
| Multiple accounts from one IP | Source/network controls detect velocity |
| One account from many IPs | Account risk rises without leaking state |
| Password spraying | Detects one source probing many identifiers |
| Distributed credential stuffing | Risk analytics detects distributed patterns |
| Concurrent requests across nodes | Counters lose no updates and delays enforce consistently |
| Retry right before `retryNotBefore` | Server rejects or throttles |
| Client changes IP | Account/identifier controls remain effective |
| Many users share NAT | Does not lock out all legitimate users |
| Nonexistent account | Response does not leak state |
| Consecutive wrong OTP entries | Challenge counters and cooldowns activate |
| Continuous OTP resends | Resend quotas/cooldowns enforced |
| Repeatedly denied pushes | Prompt throttling and risk policies trigger |
| Recovery request spam | Generic response, resend cooldown, and auditing |
| Successful login | Resets account counter per policy without clearing network abuse history |
| Password reset | Sessions/tokens and counters handled per policy |
| Temporary counter store outage | Falls back per threat model, never arbitrarily fails open |
| Attacker generates fake identifiers | Shadow counters have TTL and bounded storage |
| Thread exhaustion test | Backoff does not block request threads with sleep |
| Audit/log inspection | No passwords, OTPs, tokens, or unnecessary raw identifiers |
| Accessibility users | Suitable alternative challenge methods available |
| Lockout DoS simulation | Attackers cannot permanently lock victim accounts via wrong requests alone |

### 15.1. Measuring false positives

A solid backoff policy must measure both abuse reduction and impact on legitimate users. Track:
- Percentage of legitimate logins delayed.
- Percentage of users repeatedly challenged.
- Rate of lockout-related support tickets.
- Share of targeted accounts where the owner still logs in safely.
- Rate of abuse continuing after backoff engages.

If false positives are high, revisit dimensions, thresholds, and signal combinations. Never simply raise delays for all users.

## 16. Review checklist

| Question | Sign of good design |
| --- | --- |
| Are backoff goals clear? | Password guessing, stuffing, OTP abuse identified |
| Are backoff and rate limiting distinguished? | Counters and quotas have distinct semantics |
| Does delay scale up with a cap? | Exponential/progressive policy has a max delay |
| Is jitter used where appropriate? | Prevents synchronized retries |
| Are counters multi-dimensional? | Account, source, network, device, challenge |
| Is lockout DoS avoided? | No permanent locks solely from unauthenticated failures |
| Is enumeration reduced? | External responses consistent and timing considered |
| Are distributed counters atomic? | Multiple nodes cannot evade or drop updates |
| Is TTL/bounded storage enforced? | Shadow counters cannot exhaust memory |
| Is password hashing protected? | Dedicated hash and rate limits before costly steps |
| Do OTPs/MFA have separate quotas? | Challenge TTL, attempt limits, and resend cooldowns |
| Is recovery protected? | One-time tokens, generic responses, and rate limits |
| Are counter resets accurate? | Account success does not erase source abuse history |
| Are threads never held by sleep? | Server-side retry enforcement and timeouts |
| Is there a failover policy? | Counter store errors do not default to fail-open |
| Are metrics and alerts sufficient? | Detects spraying, stuffing, distributed abuse, and false positives |
| Do logs avoid leaking secrets? | No passwords, OTPs, tokens, or cookies logged |
| Are DoS and UX tested? | Multi-node, NAT, recovery, and accessibility tested |

### Self-check scenarios

**Scenario 1:** An account experiences multiple wrong password attempts. Should it immediately be locked for 24 hours?

**Answer:** Not by default. That enables attackers to cause lockout DoS. Use capped backoff, source limits, step-up, and secure recovery per risk policy.

**Scenario 2:** One IP tries one password across 500 accounts, once per account. Do account counters detect this well?

**Answer:** No. Source/network velocity and distinct-identifier detection are required to spot password spraying.

**Scenario 3:** An attacker distributes credential stuffing across thousands of IPs. Is an IP rate limit alone enough?

**Answer:** No. Combine account/identifier velocity, device signals, risk analytics, breached-credential screening, and bot controls.

**Scenario 4:** Two servers process the fourth failure concurrently and both read the counter as 3. If updates are not atomic, what can happen?

**Answer:** One increment can be lost, weakening backoff. Atomic increments/transactions in a shared store are required.

**Scenario 5:** A user repeatedly enters wrong TOTPs. Can the same counter as passwords be used?

**Answer:** Maintain separate counters per challenge/factor and resend limits. TOTPs have different TTLs and code spaces than passwords; sharing counters can distort policies or obscure abuse detection.

**Scenario 6:** A user logs in successfully from an IP flagged for abuse. Should all counters for that IP be cleared?

**Answer:** No. The verified account's failure counter may reset per policy, but network abuse history must be preserved independently.

**Scenario 7:** Backoff is implemented via a 60-second `sleep` in every request. Is this safe?

**Answer:** No. Concurrent requests can exhaust threads and connections. Enforce retry times server-side using state/counters, timeouts, and quotas without sleeping threads.

## 17. Takeaways

**Backoff slows down sequences of failed authentication attempts to raise the cost of credential stuffing, password spraying, and guessing.** Effective policies use capped progressive or exponential delays, jitter where appropriate, and multi-dimensional counters. Backoff coordinates with rate limiting, MFA, bot detection, password screening, and monitoring.

Designs must avoid hard account lockouts that let attackers cause DoS, avoid disclosing account existence, update counters atomically across nodes, and enforce TTL/bounded storage. Passwords, OTPs, pushes, and recovery require separate quotas. Servers must enforce retry timing, never trust clients, and never hold threads with sleep. Measure both abuse reduction and false positives to protect legitimate users and service availability.
