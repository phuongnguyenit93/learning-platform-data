# Account lockout: limiting failed logins without turning account locking into a DoS tool

**Account lockout** is a mechanism that temporarily restricts or requires additional verification when an account experiences too many failed authentication attempts within a time window. Its goal is to slow down brute-force, password spraying, and credential stuffing, while alerting users and operations teams to anomalous activity.

Lockout can help protect login flows, but **locking an account solely based on failed attempt counts can also be abused by attackers for denial of service (DoS)**. If anyone can submit a few wrong passwords to lock another person's account, an attacker can block the victim from logging in without ever knowing the password. Therefore, account lockout must be designed alongside **rate limiting, progressive delay, risk-based authentication, MFA, password KDF resource bounds, and secure recovery**.

This article belongs to the **Account security** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers storing and verifying passwords securely against offline guessing, distinguishing one-way password hashing from general-purpose encryption, comparing Argon2id/bcrypt/scrypt/PBKDF2, salting, tuning work factors, upgrading hashes, and securing login flows. This article focuses on **controlling failed authentication attempts and account lock states** in real-world applications.

**Core principle:** lockout is an online risk-reduction layer, not a replacement for a strong password KDF, unique salts, MFA, or rate limiting. A good policy must **slow attackers down without letting them easily lock out legitimate users**, and must operate consistently across the entire system.

## 1. What problem does account lockout solve?

Attackers can guess passwords in several ways:

- **Brute-force:** trying many combinations against a single account.
- **Password spraying:** trying a few common passwords across many accounts to stay below per-account thresholds.
- **Credential stuffing:** trying username/password pairs leaked from other services.
- **Distributed guessing:** spreading requests across many IPs, devices, or nodes to bypass local counters.
- **Targeted guessing:** trying passwords related to the victim, often at low velocity.

Account lockout primarily reduces attempts against **one account identifier** within a time period. It helps when an attacker focuses on one account, but may be insufficient against password spraying or distributed credential stuffing.

| Technique | Target of limit | Role |
|---|---|---|
| **Account lockout** | One account or credential identity | Restricts repeated attempts on the same account |
| **IP/source rate limit** | Source address or network | Reduces burst requests from one origin |
| **Device/session throttling** | Client/device/browser context | Slows a specific client, if signals are trustworthy enough |
| **Global rate limit** | Entire service/tenant/route | Protects capacity and mitigates distributed attacks |
| **Progressive delay** | One account or auth flow | Increases wait time after multiple failures |
| **MFA/step-up challenge** | Account showing risk signals | Requires additional authentication evidence |
| **Password KDF** | Each password attempt | Increases cost of offline hash guessing |

No single mechanism completely replaces another. **A strong KDF protects password hashes when a database is exposed; lockout and rate limits control online attempts.** If the hash database is stolen, an attacker can guess offline without calling the login endpoint, so account lockout is not involved.

## 2. Threat model: locking an account can also be an attack

Suppose a system locks an account after 5 wrong attempts. An attacker knows the victim's email but not the password:

~~~text
Attacker -> POST /login, username=victim, password=wrong-1
Attacker -> POST /login, username=victim, password=wrong-2
Attacker -> POST /login, username=victim, password=wrong-3
Attacker -> POST /login, username=victim, password=wrong-4
Attacker -> POST /login, username=victim, password=wrong-5

Result: victim is locked out, even though the attacker never guessed the password.
~~~

This is **lockout denial of service**. If the account has high privileges or is critical to business operations, an attacker can disrupt work with a simple request script.

### Assets and actions to protect

- **Login availability:** legitimate users can still access their accounts during accidental mistypes or targeted attacks.
- **Credentials:** do not make brute-force/password spraying easy.
- **Auth service availability:** do not let millions of KDF operations exhaust CPU/RAM.
- **Account state:** must not flip from ACTIVE to LOCKED due to an untrusted request without controls.
- **Recovery:** attackers cannot use lockout to force a victim through a weaker recovery flow.
- **Admin/support privileges:** staff cannot arbitrarily unlock accounts or drop MFA without audit.

### Attack scenarios

| Scenario | Goal | Risk |
|---|---|---|
| Sending wrong passwords for a victim | Trigger lockout | Targeted DoS against the account |
| Password spraying across many accounts | Evade per-account thresholds | No single account crosses threshold, yet many are probed |
| Distributed credential stuffing | Exploit password reuse | Unauthorized login if credentials match |
| Hammering login/reset endpoints | Overload KDF, DB, limiter | Service-wide DoS |
| Sending logins for non-existent accounts | Measure responses and latency | Account enumeration |
| Locking an admin then impersonating support | Exploit unlock procedures | Social engineering and privilege escalation |
| Attacking the shared rate limiter | Cause limiter errors or high latency | Fail-open or widespread false lockouts |

**Lockout must not be treated as proof of account compromise.** It is only a signal: there were many failed authentication attempts as counted by the system. The cause could be a forgotten password, an old device, wrong autofill, a buggy password manager, or an attack.

## 3. Choosing the right lockout type

Not all lock policies behave the same. Before setting a threshold, define exactly what the system locks, for how long, and who can lift it.

| Policy type | Behavior | Pros | Cons |
|---|---|---|---|
| **Hard lockout** | Locked until admin or recovery unlocks | Stops further attempts on the account | Easy to abuse for DoS; increases support load |
| **Temporary lockout** | Locked for a finite duration | Self-recovers after cooldown | Can disrupt access; attacker can repeat |
| **Progressive delay** | Increases wait time by failure count | Less absolute lockout, slows attempt rate | Must control retries and distributed state |
| **Risk-based step-up** | Requires MFA/challenge on risk signals | Avoids unwarranted account locks | Requires secure challenge and recovery design |
| **Hybrid** | Combines delay, limiter, challenge, and short locks when needed | Balances protection and UX | More complex; needs observability and testing |

For many applications, **short temporary lockout or progressive delay combined with rate limits and MFA** poses less DoS risk than indefinite hard lockout. However, no single threshold or duration fits every product. Base it on your threat model, account types, risk level, compliance requirements, and operational data.

### Account lockout vs. credential lock

An account can have multiple sign-in methods: password, passkey, SSO, recovery, or MFA. Locking the entire account after wrong passwords may unintentionally block another secure method. Define the scope applied to:

- **Password credential:** separate limit on password verification attempts.
- **Account authentication:** overall account status.
- **MFA factor:** wrong OTP/recovery code attempts.
- **Recovery challenge:** attempts on recovery tokens or information.
- **Admin/security hold:** lock imposed by security decision or investigation.

Do not share one counter across all factors without a clear reason. An attacker should not be able to disable passkey sign-in simply by sending wrong passwords.

## 4. Threshold, time window, and lock duration

A policy needs at least three concepts:

1. **Failure threshold:** number of counted failures before triggering delay/lockout/challenge.
2. **Observation window:** time period used to count failures.
3. **Lock duration/cooldown:** restriction period after exceeding the threshold.

Illustrative example:

~~~text
failure_threshold = 5
observation_window = 10 minutes
temporary_lock_duration = 5 minutes
~~~

These numbers **only illustrate how to express a policy**, not a default recommendation. If an account has 5 failures in 10 minutes, the system can transition to cooldown or a step-up challenge per policy.

### Sliding window vs. fixed window

| Counting method | Description | Watch-outs |
|---|---|---|
| **Fixed window** | Counts in fixed time buckets | Burst attempts possible near the boundary between two windows |
| **Sliding window** | Counts only events within a rolling window | More accurate, but requires storing/approximating timestamps |
| **Token bucket** | Accumulates tokens; each request consumes a token | Suits rate limiting; not automatically equivalent to account lockout |
| **Exponential backoff** | Increases delay with failure count | Needs a cap and reset rules |

Fixed windows are easy to implement but suffer from boundary effects: when a 10-minute window resets, an attacker can send one batch at the end of the window and another immediately at the start of the next. Sliding windows or appropriate limiter algorithms reduce this effect.

### What gets counted?

The policy should specify clearly:

- Does a wrong password increment the counter? **Yes**, typically the primary event.
- Are wrong usernames/non-existent accounts handled with comparable cost and response? Anti-enumeration is required.
- Does wrong MFA use a separate counter? **Should be separated per factor/challenge**.
- Should a request rate-limited before running the KDF increment the password failure counter? Usually it should not count as a failed password verify; log a separate limiter event.
- Do network timeouts, DB errors, or KMS unavailability increment the counter? **Should not automatically count as a wrong password**, as the user may never have been verified.
- Do disabled/locked accounts increment the failed login counter? Clear rules are needed to prevent attackers from generating fake metrics or extending lockouts indefinitely.

Do not lump every HTTP 401/429/5xx into one counter. Distinguish **password mismatch**, **MFA mismatch**, **rate-limit rejection**, **service error**, and **policy denial**.

## 5. Progressive delay and exponential backoff

Instead of hard locking immediately after a few failures, the system can increase wait time:

~~~text
failure 1-2: no extra delay (still subject to normal rate limit)
failure 3:   1 second
failure 4:   2 seconds
failure 5:   4 seconds
failure 6:   8 seconds
...
cap:         15 minutes
~~~

This illustrates the mechanism, not a default policy. A conceptual function:

\[
d(n)=\min(d_{\max},d_0 \times 2^{\max(0,n-n_0)})
\]

Where:

- `n` is the number of consecutive failed attempts or exceeded steps.
- `d_0` is the initial delay.
- `n_0` is the threshold to begin increasing delay.
- `d_{\max}` is the maximum cap so wait times do not grow unboundedly.

### Controls needed

- **Cap delay:** do not let old failures leave an account waiting for days or months.
- **Reset policy:** define when counters/delays decay or clear after successful authentication.
- **Attacker-triggered delay:** if delays apply account-wide, an attacker can still slow down the victim. Combine with other signals.
- **Concurrent requests:** two nodes reading the same counter can miscalculate delays if updates are non-atomic.
- **Retry storm:** clients retrying continuously can increase load; return safe retry guidance where possible without leaking account info.
- **Timing:** delays must not create obvious differences enabling attackers to probe account existence.

**Progressive delay does not mean blocking synchronously inside a request handler to protect the system.** Holding workers/connections open during the wait can exhaust resources. It is better to record the next allowed timestamp and reject early or ask the client to retry later, per design.

## 6. Do not let attackers easily lock out victims

This is the most critical design requirement for account lockout.

### 6.1. Limit hard lockouts from wrong passwords alone

If policy allows any unauthenticated request to lock an account for a long time, an attacker only needs the identifier. You can:

- Prefer **progressive delay or step-up** before a hard lock.
- Use short, capped, self-recovering lockouts.
- Apply different thresholds by risk/account tier without exposing tiers externally.
- Incorporate source, device, and behavioral signals rather than account identifier alone.
- Provide recovery for legitimate users without letting attackers easily bypass via weak email/SMS.

### 6.2. Do not rely solely on IP

IPs can change, be shared via NAT/VPN/proxy, or be distributed across a botnet. Too tight an IP limit can lock many legitimate users on the same network; too loose an IP limit will not stop credential stuffing.

### 6.3. Use challenges/step-up properly

When risk is present, the system can require MFA/passkey or an additional challenge. The challenge must:

- Be bound to account, purpose, session/attempt, and TTL.
- Have appropriate single-use/replay protection.
- Have its own rate limit.
- Not turn weak recovery into a bypass around password/MFA.
- Not disclose account existence through differing responses.

### 6.4. Recovery must not become a bypass path

If an account is locked, do not unlock it automatically with a long-TTL reset link, a predictable token, or support flows that only ask for public personal data. Recovery must require **sufficiently strong proof of control**, rate limits, and auditing.

### 6.5. Notify users without disclosing to attackers

Security notifications can be sent over a verified channel, such as a registered email/app. The message should state there was unusual login activity or the account needs verification; avoid sending passwords, OTPs, reset tokens, or details that let attackers determine exact thresholds.

## 7. Combining account lockout with multi-dimensional rate limiting

A more resilient system uses multiple limits with distinct scopes:

| Dimension | Example key | Goal |
|---|---|---|
| Account | HMAC(normalized account identifier) | Reduce repeated attempts on the same account |
| Source IP/network | IP prefix or network identity per policy | Reduce bursts from one source |
| Device/session | Evaluated device token or client context | Detect repeated clients |
| Tenant/organization | Tenant ID | Prevent one attacked tenant from impacting the whole cluster |
| Global route | Login endpoint/service | Protect overall capacity |
| KDF capacity | Semaphore/worker pool | Bound CPU/RAM for verify/hash |
| MFA/recovery challenge | Challenge ID/account/factor | Prevent brute-forcing OTPs and reset tokens |

**Do not use raw email/username as an exposed Redis key** unnecessarily. An internal key can be derived via HMAC with a separately managed secret over an identifier canonicalized per identity policy. The HMAC key is not a password pepper and must have a rotation plan.

### Illustrative distributed attack

If each node allows 10 requests/minute per account in local memory and there are 20 nodes, an attacker can spread requests to exceed the intended total limit. Exact numbers depend on routing and policy, but the lesson is that **local counters are not global counters**.

### Layers of limiting

~~~mermaid
flowchart TD
    A["Login request"] --> B["TLS, request size, syntax checks"]
    B --> C["Edge / IP / network limiter"]
    C --> D["Shared account + tenant limiter"]
    D --> E["Per-node KDF admission control"]
    E --> F["Read credential + validate hash metadata"]
    F --> G["Password KDF verify"]
    G --> H{"Password correct?"}
    H -->|No| I["Atomic failure state update"]
    H -->|Yes| J["MFA / risk / account-state checks"]
    J --> K{"Eligible?"}
    K -->|No| L["Restricted challenge / deny"]
    K -->|Yes| M["Issue session with current security state"]
~~~

Limiters should run **before expensive KDFs** whenever possible. However, do not return early in ways that leak account existence; for non-existent accounts, use an appropriate dummy path with bounded resources to minimize differences. Dummy KDFs must also have quotas and never become a DoS vector.

## 8. Password KDFs make lockout and capacity even more important

Password KDFs are designed to consume time/resources per attempt. Argon2id and scrypt also consume significant memory. This helps against offline guessing, but login endpoints must cap concurrent KDF operations.

Suppose an Argon2id configuration uses about **64 MiB** of memory cost per verify and a node allows 8 concurrent operations:

\[
M_{\mathrm{KDF}} \approx 64\ \mathrm{MiB} \times 8 = 512\ \mathrm{MiB}
\]

This estimates only the configured working set, excluding heap/runtime, native overhead, HTTP buffers, and OS memory. If 10 nodes run at full load, the total working set is roughly 5 GiB, yet **a single node can still OOM before the cluster runs out of RAM**.

### Keep login processing order clear

1. Check TLS, request size, data types, and cheap rate limits.
2. Check shared limiter/account risk state.
3. Acquire a KDF permit from a bounded semaphore/worker pool.
4. Read the credential from an authoritative source or with appropriate consistency.
5. Validate algorithm/cost/salt metadata before execution.
6. Execute verification via the password KDF library.
7. Atomically update failure state on mismatch.
8. If matched, check MFA/account state/session epoch before granting access.

Do not maintain unbounded queues holding request bodies and plaintext passwords. Under overload, reject or delay requests per policy instead of keeping secrets in RAM longer.

### Never lower work factors to dodge lockout/DoS

- Do not automatically switch from Argon2id to raw SHA-256 under high load.
- Do not create new hashes with lower cost on some nodes.
- Do not skip KDF verification to “preserve uptime”.
- Do not let clients choose the cost.
- Do not let tampered KDF metadata in records drive unbounded memory allocation.

**Rate limits and admission control protect the online service; KDF cost protects hashes offline.** Both objectives must be maintained.

## 9. Counting failures correctly

A failure counter can be updated from multiple nodes. If implemented non-atomically, concurrent requests can lose or miscount events.

Bug example:

~~~text
Current counter = 4, threshold = 5

Node A reads 4
Node B reads 4
Node A writes 5
Node B writes 5

Two failures, yet the counter only increments once.
~~~

This is a **lost update**. If lock status is derived from the counter, an attacker can exploit concurrency to bypass the threshold.

### Atomic increment and window

Options include:

- Redis Lua script/atomic commands with explicit TTL and policy.
- Database transaction with row locks or atomic updates.
- A dedicated limiter service with tested semantics.

Do not split incrementing the counter and setting its TTL into two unprotected operations where a crash in between could leave the counter never expiring. Use a script/transaction ensuring increment and TTL are applied atomically.

### State update pseudocode

~~~text
function recordPasswordFailure(accountKey, now):
    atomically:
        state = loadOrCreateState(accountKey)

        if state.windowExpired(now):
            state.failureCount = 0
            state.windowStartedAt = now

        state.failureCount += 1

        if state.failureCount >= policy.threshold:
            state.nextAllowedAt = max(
                state.nextAllowedAt,
                now + policy.cooldownFor(state.failureCount)
            )

        saveWithTTL(state, policy.stateRetention)
        return publicDecisionWithoutAccountDetails(state)
~~~

This is pseudocode; the implementation must handle atomicity, clock source, TTL, key rotation, and concurrency. The public response decision function should not return thresholds/counters or disclose account existence.

### When should counters reset?

There is no single rule. Options:

- Clear the counter after a successful password login.
- Decay gradually over time rather than clearing immediately.
- Retain a longer-lived risk signal, separated from the UX-facing lockout counter.
- Keep separate audit events even after the counter resets.

**A successful login does not necessarily erase all risk evidence.** If an account had many unusual attempts and then logged in correctly, it may warrant MFA, notification, or heightened monitoring.

## 10. Non-existent accounts and anti-enumeration

If an endpoint responds:

~~~text
Account exists, wrong password: "Account has been locked."
Account does not exist:         "User not found."
~~~

attackers can enumerate accounts. Differences in status code, body, response size, headers, or processing time can also leak information.

### Public response

Use neutral messaging, for example:

> Unable to sign in with the credentials provided. Please check your details or use the account recovery process.

For high-risk states, step-up can be requested without stating specifically whether the account is locked. Detailed notices can be sent via the user's **verified channel**.

### Dummy state for non-existent accounts

A system may maintain dummy state or use a similar processing path for non-existent identifiers to reduce timing enumeration. However:

- Do not persist a permanent fake account row in the database.
- Dummy KDF work must stay within global/per-node capacity budgets.
- Do not create unbounded dummy counters for every string an attacker sends.
- Do not return exact counters, thresholds, or lock durations.
- Do not try to make every request have identical latency via long synchronous waits; that can create DoS.

Anti-enumeration requires coordinating **response design, timing, rate limits, and monitoring**, not just one generic message.

## 11. Separating password failures from MFA and recovery failures

Passwords, OTPs, recovery codes, passkeys, and reset tokens have different entropies and characteristics. Sharing one counter makes policies confusing or easily DoSable.

| Event | Counter/state to track | Notes |
|---|---|---|
| Wrong password | Per-account password failure state | KDF ran and mismatched |
| Correct password | Success event, may decay/reset counter per policy | Insufficient if MFA is required |
| Wrong TOTP | MFA challenge attempt state | Bound to challenge/factor, short TTL |
| Wrong recovery code | Recovery attempt state | Very strict rate limit, never leak codes |
| Wrong/expired reset token | Reset challenge state | Do not increment password failure counter |
| Request rejected by limiter | Rate-limit event | Do not treat as password mismatch |
| DB/KMS timeout | Infrastructure failure | Do not count as user mistyping |
| MFA provider error | Dependency failure | Do not bypass MFA, do not blame the user |

### Do not lock the entire account over a single wrong OTP

If an OTP has a guessable code space within a short window, a separate limiter and replay protection are required. However, a wrong OTP should not by default lock the password credential long-term if the user has other authentication methods and the threat model does not require it.

Similarly, do not let someone who knows a username submit invalid reset tokens to lock password login. Flows need **separate state and appropriate rate limits**.

## 12. Handling counters on successful login

Several policies exist:

### Immediate reset

After password and MFA succeed, clear the current failure counter. Simple and clear, though it can lose signal if an attacker keeps trying and then a legitimate login occurs.

### Gradual decay

Decrement or expire the counter over time. Preserves risk signals longer, though care is needed so accounts do not remain delayed too long due to distant history.

### Separate counters from risk history

This is usually the cleanest separation:

- **Lockout counter:** short-lived state deciding delays/temporary restrictions.
- **Security event history:** audit log of notable failures per retention policy.
- **Risk score:** aggregated signal for step-up/alerts, not the sole direct trigger for locking.

Do not store raw passwords or password hashes in event history. Store event type, timestamp, pseudonymous account key, source metadata per policy, and outcome.

## 13. Secure recovery and unlocking

A useful lockout mechanism must offer recovery for legitimate users. Yet unlocking must never become a shortcut bypassing authentication.

### Recovery options

- Wait for temporary lockout to expire.
- Verify with an enrolled MFA/passkey.
- Perform a password reset via a high-entropy, TTL-bounded, single-use token.
- Use a pre-issued recovery code with replay protection.
- For privileged accounts, require an approved and audited support/admin workflow.

### What not to do

- Unlock simply by answering easily found personal information.
- Let support read or ask users to send passwords/OTPs in tickets.
- Send raw reset tokens to logs or chat channels.
- Allow password reset while leaving potentially compromised refresh tokens active without review.
- Automatically remove MFA when an account is locked.
- Set overly long recovery lifetimes without rate limits.

### Admin/support unlocking

If the organization allows staff to unlock accounts:

1. Enforce role- and scope-based permissions; not every support agent should unlock admins.
2. Audit who requested, who approved, which account, and why.
3. For sensitive accounts, use dual control or additional approval.
4. Do not allow this action to disable MFA, delete security events, or change recovery channels in the same uncontrolled step.
5. Notify via a trusted channel when unusual administrative actions occur.

## 14. Account lockout in distributed systems

If each node keeps counters only in RAM, an attacker can alternate requests through the load balancer to bypass the threshold. Conversely, if nodes see partial counters or differing TTLs/clocks, accounts can be locked inconsistently.

### Shared state model

~~~text
Auth node A ----+
Auth node B ----+---- Shared atomic limiter / account security state
Auth node C ----+
                        |
                        +-- failure count / window
                        +-- next_allowed_at
                        +-- risk signals
                        +-- TTL / policy version
~~~

The shared store needs:

- **Atomic increment/compare/update**.
- Clear TTL and expiration semantics.
- Protection against key collisions and inconsistent identifier normalization.
- Least-privilege network/service-account access.
- Cardinality bounds so attackers cannot create millions of junk keys.
- Appropriate backup/retention without storing unnecessary sensitive data.
- Failure plans when the shared store is slow or unreachable.

### Local + global controls

A common architecture:

- **Local KDF semaphore:** protects per-node RAM/CPU.
- **Shared account limiter:** prevents repeated per-account attempts across nodes.
- **Edge/source limiter:** dampens bursts by origin.
- **Global route/tenant budget:** protects overall service.

Do not rely on sticky sessions as the primary control. Nodes can restart, scale down, fail over, or requests may be rerouted.

### When the shared limiter is unavailable

A fail-open policy can cause brute-force spikes; fail-closed can take down login across the entire system. Design degraded mode in advance:

- Temporarily lower local quotas within an approved range.
- Keep KDF concurrency tight.
- Prioritize recovery/MFA functions by risk level.
- Reject or delay new requests when mandatory controls cannot be enforced.
- Emit operational alerts and measure outage duration.

Do not automatically drop all rate limits or lock every account when the shared limiter times out. This is a security/availability decision requiring policy and drills.

## 15. Password KDF and lockout: two distinct guessing-defense layers

Password KDFs like Argon2id, bcrypt, scrypt, and PBKDF2 make **each offline guess** resource-intensive. Account lockout and rate limiting reduce **online attempts** against the service.

| Scenario | KDF | Lockout/rate limit |
|---|---|---|
| Password hash database stolen | Critical | Not involved if attacker guesses offline |
| Attacker hammers login endpoint | Increases cost per verify | Limits request volume and attempt window |
| Password spraying across many accounts | Each record has its own KDF | Needs global/tenant/source controls, not just per-account lockout |
| Credential stuffing with valid passwords | KDF verify will succeed | Needs MFA/risk/device/session controls |
| DoS using wrong passwords | KDF can overload the server | Admission control, rate limits, and cooldowns |
| Attacker tries to lock out a victim | Cannot prevent sending wrong requests | Design avoids easily triggered hard lockouts |

### Do not confuse failure count with KDF cost

Increasing Argon2id memory/time cost does not replace lockout. Lowering the threshold does not make hashes harder to crack. Both mechanisms must be calibrated independently:

- KDF based on benchmarks, RAM/CPU, and security requirements.
- Rate limit/lockout based on online threat model, UX, and service capacity.

### Rehash failures must not increment the failure counter

When a password matches, the system may need to rehash an old record to the new policy. If the rehash/DB commit fails, **do not record it as a wrong password**. That is a separate infrastructure/migration error. Similarly, if verify times out due to overloaded KDF workers, do not automatically increment the failure count as a user mistype.

## 16. Pseudocode: login with rate limiting and lockout

The example below outlines the general flow. Limiter, store, KDF semaphore, and session functions are hypothetical interfaces, not copy-paste production code.

~~~text
function login(identifier, candidatePassword, requestContext):
    validateRequestShapeAndSize(candidatePassword)
    applyEdgeRateLimit(requestContext.source)

    accountKey = keyedIdentifier(identifier)
    accountState = sharedState.get(accountKey)

    if accountState.isTemporarilyRestricted(now()):
        return genericLoginFailureWithSafeRetryGuidance()

    applySharedAccountAttemptBudget(accountKey)
    applyTenantAndGlobalBudget(requestContext.tenant)

    withBoundedKdfPermit():
        credential = authoritativeCredentialLookup(accountKey)
        record = credential or approvedDummyCredential
        validateHashFormatAndCostBounds(record)
        matched = passwordVerifier(record.algorithm).verify(
            record,
            prepareByStoredEncodingPolicy(candidatePassword, record)
        )

    if not credential or not matched:
        if credential:
            atomicRecordPasswordMismatch(accountKey, now())
        else:
            applyBoundedDummyFailureHandling(accountKey)
        return genericLoginFailure()

    if accountState.requiresStepUp or account.requiresMfa:
        challenge = createRestrictedChallenge(accountKey, credential.version)
        return genericStepUpResponse(challenge)

    currentState = authoritativeAccountSecurityState(accountKey)
    if currentState.credentialVersion != credential.version:
        return genericLoginFailureOrFreshAuthentication()
    if currentState.disabled or currentState.resetRequired:
        return genericLoginFailureOrRecovery()

    atomicClearOrReduceLockoutCounter(accountKey)
    return issueSessionBoundToCurrentSecurityState(currentState)
~~~

### What the pseudocode leaves out

- `keyedIdentifier` must use consistent identifier canonicalization and a separately managed HMAC key; never use passwords or peppers.
- Shared state requires atomic operations, TTL, and policy versions.
- Attempt budgets should not lock an account solely for requests that never reached the KDF if that opens a DoS vector.
- Dummy credentials require bounded cost and quotas.
- Password verifiers must validate algorithm/cost before running the KDF.
- Failure state must be updated atomically cluster-wide.
- Current security state needs an appropriate freshness guarantee; reading a stale cache is insufficient for a recently reset account.
- MFA challenges have narrow scope, TTL, and replay protection; they are not full sessions.
- Public responses must minimize account enumeration.

## 17. Redis example: atomic counter with TTL

A common implementation bug is:

~~~javascript
const count = await redis.incr(key);
if (count === 1) {
  await redis.expire(key, windowSeconds);
}
~~~

If the process crashes after incrementing the counter but before setting the TTL, the key can persist longer than intended. Wrap increment + TTL inside **one atomic script/transaction** according to your Redis deployment's semantics.

Illustrative Lua pseudocode:

~~~lua
-- KEYS[1] = limiter key
-- ARGV[1] = window TTL seconds
-- Return the updated count.
local count = redis.call('INCR', KEYS[1])
if count == 1 then
  redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
end
return count
~~~

This script only illustrates a **fixed-window counter**. It does not implement sliding windows, lock duration, atomic comparison against account state, key cardinality controls, or degraded mode. If multiple fields must be updated together, design a suitable script/transaction and check Redis deployment semantics and cluster key-slots.

### How should keys be constructed?

Conceptual example:

~~~text
accountLimiterKey =
  "auth-fail:" + HMAC(rateLimitKeyVersion, canonicalAccountIdentifier)
~~~

Do not use raw passwords, raw emails, or session tokens as keys. Canonicalization must follow account identifier policy; do not apply password normalization rules to email/username or vice versa.

## 18. Lockout state machine pseudocode

A state machine helps distinguish account states and decide public responses:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DELAYED: failures cross soft threshold
    DELAYED --> ACTIVE: cooldown / valid auth
    DELAYED --> STEP_UP: risk threshold
    STEP_UP --> ACTIVE: challenge success + policy checks
    STEP_UP --> TEMP_LOCKED: repeated challenge failures
    ACTIVE --> TEMP_LOCKED: hard threshold / high risk
    TEMP_LOCKED --> ACTIVE: expiry + fresh checks
    TEMP_LOCKED --> RECOVERY_REQUIRED: repeated abuse / policy
    RECOVERY_REQUIRED --> ACTIVE: approved recovery + security checks
    RECOVERY_REQUIRED --> DISABLED: account deactivation decision
~~~

### State does not equal HTTP response

An account can be in `TEMP_LOCKED`, yet the public response remains a generic login error. A non-existent account can receive the same response without creating a real account record. Do not let the frontend decide lock state based on text or a client-supplied field.

### TTL and state retention

- Failure counters can have short TTLs matching the observation window.
- Lock state can persist until `next_allowed_at` or approved resolution.
- Security audit history has separate retention and is not deleted when counters reset.
- Risk signals can expire per their own policy.
- `RECOVERY_REQUIRED` state must be durably persisted with a clear resolution path, not dependent on ephemeral Redis keys.

Do not keep all account security state in a cache that can be lost on restart if losing that cache reverts a restricted account back to unrestricted without further checks.

## 19. Privileged accounts and critical tenants

Admin, operator, service owner, or sensitive-data accounts may need stricter policies. Yet simple hard lockouts can still cause DoS or operational disruption.

Consider applying:

- Mandatory MFA/passkeys and phishing-resistant authentication where appropriate.
- Tiered thresholds/delays by risk tier without exposing tiers publicly.
- Earlier alerting on password spraying or unusual logins.
- Dual-control and audited unlock workflows.
- Restricting logins to trusted management networks where available, without treating IP as sole proof.
- Separately managed break-glass accounts, heavily monitored and periodically tested.

**Do not create a break-glass account with a weak password or no MFA just to avoid lockout.** If an emergency path is needed, it must have strong credentials, proper offline custody, least privilege, alerts, and post-use review.

## 20. Observability: measuring attacks without adding new risks

A system needs to know whether lockout is blocking attacks or inconveniencing legitimate users.

| Metric | Meaning | Notes |
|---|---|---|
| Password mismatch count | Count of failed password verifies | Separate from timeouts/service failures |
| Temporary lockout count | Count of restricted accounts | Do not log raw identifiers in metric labels |
| Progressive delay distribution | UX impact and throttling effectiveness | Track p95/p99 login latency |
| MFA step-up rate | Rate of requiring additional factors | Watch challenge failures/replays |
| Recovery request/success | Users' ability to self-recover | Watch for recovery abuse |
| Source/ASN/device risk | Signs of distributed attacks | Follow privacy and retention rules |
| Shared limiter latency/error | Dependency health | Alert on degraded mode |
| KDF queue depth/rejections | CPU/RAM saturation | Monitor per-node and cluster-wide |
| Lockout support tickets | False positives / DoS impact | Categorize by root cause |
| Admin unlock events | Privilege abuse risk | Audit actor, approver, and reason |

### Do not log sensitive data

Never log:

- Plaintext passwords or full password hashes.
- OTPs, recovery codes, reset tokens, session/refresh tokens.
- Peppers, API keys, or raw secrets.
- Full request bodies of login/reset endpoints.

You may log event codes, timestamps, policy versions, pseudonymous account IDs, permitted source metadata, and outcomes. If using HMAC identifiers for correlation, maintain key versions and proper access controls.

### False positive alerts

A spike in lockouts can be caused by:

- Password managers storing an outdated password across multiple devices.
- A buggy mobile client retrying aggressively.
- SSO/password migrations altering authentication flows.
- Bots intentionally locking out victims.
- Actual credential stuffing.
- Shared limiter or replica failures producing bad counts.

Do not automatically conclude every locked account is compromised. Analyze telemetry and independent signals.

## 21. Common anti-patterns

| Anti-pattern | Why it is dangerous | Mitigation |
|---|---|---|
| Permanent lock after 5 failures | Attackers can lock victims out | Temporary lockout, delays, and secure recovery |
| IP rate limit only | Botnets/VPNs break limits, NAT locks innocents | Combine account/source/device/global |
| Account lockout only | Distributed password spraying evades per-account limits | Global/tenant/risk controls |
| Local in-memory counters per node | Distributed requests bypass thresholds | Shared atomic state |
| Incrementing counter on DB/KMS timeout | Users penalized when password wasn't even verified | Separate infrastructure failures |
| Counting 429 as wrong password | Corrupted counts and unwarranted lockouts | Classify events properly |
| Setting TTL in two non-atomic commands | Counters may never expire | Atomic script/transaction |
| Long synchronous waits in request handler | Ties up workers/connections and causes DoS | Store `next_allowed_at`, reject/retry |
| Returning “account locked” publicly | Account enumeration | Neutral responses |
| Letting support unlock without audit | Insider abuse / social engineering | RBAC, dual control, audit |
| Dropping MFA on password reset | Recovery becomes a bypass | Keep MFA and recovery policies independent |
| Dropping limiter when Redis fails | Brute-force spikes | Policy-driven degraded mode |
| Unlimited dummy KDF for unknown accounts | Attackers exhaust KDF resources | Quotas and capacity controls |
| Lowering Argon2id cost under high load | Produces weaker hashes | Admission control/capacity, never downgrade |
| Treating lockout as proof of ATO | User mistypes also cause locks | Combine with risk signals |
| Deleting all security history on login success | Loses attack evidence | Separate short-lived counter from audit history |
| Sharing one counter for password/MFA/reset | One flow locks another | Separate factor/challenge states |
| Issuing full session before MFA | Can bypass MFA on other APIs | Restricted pre-auth state |
| Relying on stale cache after reset | Old password/lock state stays active | Authoritative security state check |
| Logging raw email/password/hash | Creates new sensitive data stores | Pseudonymous identifiers, redaction |

## 22. Practical scenarios

### Scenario A — Attacker locks out an executive account

A system locks accounts after 5 wrong passwords until support unlocks them. An attacker knows the executive's email and sends 5 wrong requests every morning.

**Analysis:** This is targeted DoS against the account. Use capped temporary restrictions, progressive delay, risk-based step-up, and secure recovery; alert on repeated activity. Never let a known threshold become a remote permanent lock switch.

### Scenario B — Password spraying below threshold

A bot tries one common password across 10,000 accounts, once per account per day.

**Analysis:** Per-account lockout alone will not catch it. Use global/tenant/source/device signals, breached-password defenses, and MFA; analyze patterns without exposing account lists.

### Scenario C — Shared NAT with many users

An office has hundreds of employees behind one public IP. The IP limiter locks the whole network after a few failed requests.

**Analysis:** IP is just one signal, not a user identity. Combine account/device/tenant dimensions and suitable quotas; avoid hard-blocking every account due to one failure behind NAT.

### Scenario D — Redis runs out of connections

The shared limiter times out. One node fails open completely while another fails closed, causing inconsistent login behavior.

**Analysis:** Establish a unified degraded-mode policy, local KDF budgets, temporary quotas, and alerts. Do not handle exceptions inconsistently per node.

### Scenario E — Login request times out during KDF

A node is overloaded, verify times out, and the code increments the failure counter.

**Analysis:** This is not a password mismatch. Log an infrastructure/KDF capacity failure separately without penalizing the user with lockout. Cap KDF concurrency and return a safe retry error.

### Scenario F — Password manager sends an old password

A user has three devices; one hasn't synced the new password and repeatedly fails login.

**Analysis:** Long hard lockouts disrupt the user. Use delays/cooldowns, verified-channel alerts, and MFA-backed recovery; never email new passwords.

### Scenario G — Attacker floods millions of fake identifiers

To bloat Redis memory, a bot sends login attempts with millions of non-existent emails, once each.

**Analysis:** Counter key cardinality becomes a DoS vector. Apply source/global quotas, short TTLs, HMAC keys, key-creation limits, and bounded dummy state; do not allocate unbounded state for arbitrary strings.

### Scenario H — Wrong MFA locks password login

A user enters the correct password but mistypes an OTP, and a shared counter locks the whole account.

**Analysis:** Password failures and MFA challenge failures are distinct event types. Separate limiters/counters, bind challenges, and keep other secure methods available if policy allows.

### Scenario I — Admin unlocked by support

Support takes a call and unlocks an admin account based only on name/email and personal data questions.

**Analysis:** This is weak recovery. Require strong identity verification, role scoping, dual-control/audit, and never disable MFA during unlock.

### Scenario J — KDF cost lowered under cluster overload

One node drops Argon2id memory cost very low so login responds faster.

**Analysis:** Produces inconsistent, weaker hashes that attackers can trigger via DoS. Preserve KDF policy; reduce concurrency/queue or scale capacity instead of downgrading.

### Scenario K — Non-existent account responds differently

Existing accounts return 423 Locked; non-existent accounts return 404.

**Analysis:** Direct enumeration. Use neutral public responses, bound timing/side channels, and send detailed notices via trusted channels.

### Scenario L — Correct login after many failures

An account has multiple failure events and then logs in correctly with MFA.

**Analysis:** Short-term lockout counters can reset per policy, but retain security event/risk history for the required retention window. Do not wipe traces needed to investigate suspicious activity.

## 23. Acceptance test suite

| Test case | Expected result |
|---|---|
| Single wrong password | Logs exact password mismatch event |
| DB/KMS timeout | Not counted as password mismatch |
| Rate limit rejects before KDF | Logs separate limiter event, does not wrongly increment password failure counter |
| Crosses soft threshold | Progressive delay or step-up per policy |
| Crosses hard threshold | Capped temporary restriction, no indefinite lock outside policy |
| Cooldown expires | Account returns to allowing attempts per policy |
| Valid password and valid MFA | Short-term counter reset/decayed per policy |
| Valid password but wrong MFA | No full session issued; separate MFA counter |
| Wrong recovery code | Separate counter/restriction for recovery |
| Wrong/expired reset token | Does not increment password failure counter |
| Concurrent requests on one node | Atomic counter prevents lost updates |
| Multiple nodes incrementing counter | Shared state reflects accurate total |
| Fixed-window boundary | No bursts exceeding designed limit |
| Sliding-window expiry | Counts only failures within defined window |
| TTL after crash | Counter does not persist forever due to missing expire |
| Many fake accounts | Does not create unbounded cardinality/state |
| Non-existent account | Response does not clearly disclose account existence |
| Locked account | Body/status/timing avoids obvious enumeration |
| NAT IP with many users | Does not wrongly lock all users from one IP |
| Bot distributed across nodes | Shared account/global controls remain effective |
| Shared limiter timeout | Policy-compliant degraded mode with alert |
| Local KDF pool full | Bounded queue / safe rejection, no OOM |
| Argon2id memory budget | Concurrency stays within per-node budget |
| Password manager sends old password | Reasonable recovery/cooldown, no permanent lockout |
| Targeted admin account | Step-up/alert/recovery per privileged policy |
| Support unlock | RBAC, audit, and appropriate approval enforced |
| Unlock preserves MFA | MFA policy remains in force |
| Rehash after valid login | Does not increment failure counter |
| Rehash DB commit error | Not recorded as wrong password |
| Tampered oversized KDF metadata | Rejected before resource allocation |
| Password hash matches but account disabled | No session issued |
| Password matches but stale credential version | Requires re-auth or rejects |
| MFA pending | Token/state has restricted scope only |
| Session after lockout/recovery | Issued only after checking security state |
| Counter reset after success | Audit history retained per retention policy |
| Login logs | No plaintext, full encoded hash, OTP, or token |
| Metric labels | No raw email/username/sensitive session ID |
| Clock skew across nodes | Window/cooldown relies on controlled time source |
| Retry storm | No long synchronous waits holding connections; limiter stays stable |
| Password spraying | Tenant/global metrics or risk detection triggers |
| Recovery flow abuse | TTL, single-use, rate limit, and audit all operate |

Combine unit tests for the state machine, integration tests for the shared limiter, multi-node concurrency tests, KDF/RAM load tests, and fault drills for Redis/KMS/database outages. **Never use real user passwords in tests**; use synthetic fixtures.

## 24. Account lockout implementation checklist

- [ ] Defined threat model: brute-force, password spraying, credential stuffing, distributed guessing, and lockout DoS.
- [ ] Policy specifies threshold, observation window, cooldown, and reset conditions.
- [ ] No indefinite hard lockout based solely on wrong passwords.
- [ ] Appropriate progressive delay/temporary restriction/step-up with capped duration.
- [ ] Separated password failures, MFA failures, recovery failures, rate-limit rejections, and infrastructure errors.
- [ ] Failure counter not incremented on DB/KMS/KDF service timeouts or unverified requests.
- [ ] Multi-dimensional rate limits: account, source, device/context, tenant, and global route.
- [ ] Cross-node shared counters with atomic updates and explicit TTLs.
- [ ] Not relying on local in-memory counters or sticky sessions as primary controls.
- [ ] Cardinality/key creation bounded against fake identifiers.
- [ ] Account identifiers in limiter keys consistently canonicalized and appropriately protected.
- [ ] Public responses do not leak account existence, counters, or thresholds.
- [ ] Dummy path for non-existent accounts is quota-bounded and does not create KDF DoS.
- [ ] KDF verify/hash uses a semaphore, bounded queue, and per-node RAM/CPU budget.
- [ ] Work factor never lowered and fast hashes never used as fallback under overload.
- [ ] Account lockout does not automatically disable MFA or grant weaker recovery.
- [ ] Recovery tokens/challenges have high entropy, TTL, purpose binding, single-use, and dedicated limiters.
- [ ] Admin/support unlocks enforce RBAC, auditing, and dual control when needed.
- [ ] Privileged accounts have stricter policies and separately managed break-glass accounts.
- [ ] Login success handles lockout counters per policy without deleting security history.
- [ ] Rehash errors are not misrecorded as password failures.
- [ ] Account state/credential version is checked before issuing a session.
- [ ] Shared limiter outage has an approved and rehearsed degraded mode.
- [ ] Dashboards distinguish mismatches, lockouts, MFA failures, KDF overload, and false positives.
- [ ] Logs/metrics exclude plaintext passwords, full password hashes, OTPs, recovery codes, and tokens.
- [ ] User notification and support workflows exist for attack-induced lockouts.
- [ ] Test suite covers concurrency, multi-node, clock skew, rate-limit outages, and recovery abuse.

## 25. Conclusion

**Account lockout** slows online password guessing, but if accounts lock too easily, the defense itself becomes a DoS tool. Systems must clearly define **thresholds, counting windows, cooldown durations, counted event types, and recovery paths**, while separating password failures from infrastructure errors, MFA, and recovery.

A sound design combines **temporary lockout or progressive delay, shared rate limiting, KDF CPU/RAM bounds, risk-based step-up, and MFA**, with cluster-wide atomic counters, anti-enumeration responses, controlled recovery, and auditing. **Strong password KDFs remain essential** to protect hashes if the database is breached; lockout only governs attempts through online services.

**Bottom line:** The goal is not to lock users out as fast as possible, but to **make attacks difficult and expensive while keeping a safe path open for legitimate users**. Design lockout as part of a layered authentication architecture, measure false positives and operational impact, test both distributed attacks and lockout DoS, and never weaken password hashing standards to compensate for an inadequate login-limiting policy.
