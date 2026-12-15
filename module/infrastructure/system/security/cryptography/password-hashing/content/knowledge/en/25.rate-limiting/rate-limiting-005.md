# Backoff

**Backoff** in login protection is a mechanism that **increases the required wait time** after failed credential verifications or when abusive signals appear. If an actor keeps submitting wrong passwords, the system forces attempts to occur less frequently instead of processing every request immediately. Backoff slows **online password guessing** and protects resources when password verification functions such as Argon2id or scrypt carry significant compute and memory costs.

The lesson **"Backoff"** belongs to the **Rate limiting** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. Its scope covers designing progressive delays, choosing limiting signals, enforcing limits consistently across multiple instances, preventing adversary-triggered account lockouts, error handling, and testing. It complements storing and verifying passwords with **Argon2id, bcrypt, scrypt, or PBKDF2**, unique salts, work factors, and hash upgrades; it **does not replace** dedicated password hashing.

> **Principle:** Backoff controls **the rate of attempts against the live service**; it does not make a weak password hard to guess and does not stop an attacker from **guessing offline** once they hold a copy of the hash database. Design must balance **abuse reduction**, **preventing account enumeration**, and **stopping adversaries from easily locking out legitimate users**.

## 1. How Does Backoff Differ from Rate Limiting?

**Rate limiting** is the broad concept: a system caps the number of requests or amount of work permitted over a time period. **Backoff** is a specific response strategy: the wait interval **grows progressively** as additional failures or risk signals accumulate.

| Mechanism | Basic Operation | Well Suited For |
| --- | --- | --- |
| Fixed limit | E.g., allow at most `K` requests within a time window | Overall traffic caps, general API limits |
| Token bucket | Each request consumes a token; tokens refill at a configured rate | Allowing small bursts while capping long-term rate |
| Sliding window | Counts requests over a rolling time interval | Tracking continuous request density |
| **Progressive backoff** | After failures, require waiting longer before the next try | Curbing repeated password guesses and KDF occupation |
| Hard account lockout | Blocks for a duration or requires an unlock workflow | Certain high-risk cases, though easily abused for DoS |
| Admission/concurrency control | Caps tasks executing simultaneously | Protecting Argon2id/scrypt RAM and CPU |

These mechanisms **can be combined**. For instance, a token bucket per source stops request floods, per-account/session backoff slows password guessing, and a concurrent hashing cap protects RAM during sudden traffic spikes.

### 1.1. Why Not Just "Allow 5 Tries Then Lock"?

Hard per-account limits are vulnerable to **denial of service (DoS)**: an attacker intentionally submits 5 wrong passwords for someone else's email to lock that account. Bounded backoff raises the cost of further guesses without necessarily locking the account indefinitely. Even so, **naive per-account backoff can still be abused** to delay a victim's logins; multiple signals and delay caps are therefore necessary.

## 2. Which Attack Models Does Backoff Defend Against?

### 2.1. Single-Account Brute Force

An adversary picks one target account and sends many candidate passwords. If the server processes every request immediately, guessing speed is bounded only by network bandwidth and server capacity. Backoff forces subsequent attempts to be delayed or temporarily rejected.

```text
Without backoff:
  wrong -> try again -> wrong -> try again -> wrong -> try again -> ...

With backoff:
  wrong -> wrong -> wrong -> short wait -> wrong -> longer wait
                                         -> wrong -> longer wait (up to cap)
```

### 2.2. Password Spraying

An adversary tries **a few common passwords across very many accounts**, hitting each account only a few times. With per-account backoff alone, the threshold may never trigger. You also need signals covering **source, network, device, aggregate behavior, and distinct accounts probed**, subject to your architecture and privacy rules.

### 2.3. Credential Stuffing

An adversary uses username–password pairs leaked from other services. Many attempts may **succeed immediately** if users reuse passwords; thus backoff is only a rate-slowing layer. You also need **MFA/passkeys, unique passwords, anomalous-login detection, and session controls**—never rely solely on counting wrong passwords.

### 2.4. Attacks on Password KDF Resources

Argon2id and scrypt are chosen partly for being **memory-hard**, making offline guesses costly. During login, **the server pays that same verification cost**. If an attacker sends many concurrent requests, every request consumes RAM/CPU even when every password is wrong.

Backoff reduces **sustained traffic over time**, yet cannot handle **thousands of simultaneous initial requests**. KDF concurrency limits and admission control are required **before** calling the memory-intensive verification function.

## 3. Capped Exponential Backoff

A common model increases delay exponentially after a number of consecutive failures:

\[
D(n)=
\begin{cases}
0, & n<k,\\
\min(D_{\max},D_0\cdot 2^{n-k}), & n\geq k.
\end{cases}
\]

Where:

- `n`: number of **verified password mismatches** within the defined policy window or context.
- `k`: failure count where backoff begins.
- `D_0`: initial wait duration, e.g., in seconds.
- `D_max`: upper bound preventing unbounded wait times.
- `D(n)`: wait duration applied after the `n`-th failure.

Illustrative example **for learning the formula only**, using `k=3`, `D_0=2 seconds`, `D_max=60 seconds`:

| Password mismatch count `n` | Wait after that failure | Meaning |
| ---: | ---: | --- |
| 1 | 0 seconds | Below threshold |
| 2 | 0 seconds | Below threshold |
| 3 | 2 seconds | Backoff starts |
| 4 | 4 seconds | Doubled |
| 5 | 8 seconds | Continues growing |
| 6 | 16 seconds | Grows after failure |
| 7 | 32 seconds | Approaching cap |
| 8 | 60 seconds | Reached `D_max` |
| 9 onward | 60 seconds | Does not grow indefinitely |

**Do not copy these numbers directly into production policies.** Thresholds and wait intervals must reflect your threat model, UX, KDF load, legitimate typo rates, and abuse potential. Some products pick slower growth curves, tiered risk thresholds, or rules distinguishing trusted sessions/devices.

### 3.1. Compute Backoff After Verified Failures, Not Every Request

In this model, `n` increments only when **the password was actually checked and returned a mismatch**. A request rejected because it arrived **during the wait period** does not prove another wrong password was submitted. You can count blocked requests in a **separate flood-protection metric/layer**, without incrementing the wrong-password counter every time a client refreshes the page.

Similarly:

- A **DB timeout** does not mean the user typed the wrong password.
- A **corrupted stored hash** or **unsupported algorithm** does not prove a mismatch.
- **Argon2id/scrypt RAM/CPU errors** are verification failures, not wrong passwords.
- **Non-existent accounts** have no record to verify; handle via a dedicated anti-enumeration policy.

Proper error classification prevents an infrastructure outage from imposing extended wait penalties across legitimate accounts.

### 3.2. Why Must `D_max` Exist?

Growing `2^n` without a cap turns just a few extra failures into hours or days of delay—or even integer overflow. Authentication backoff needs an **explicit time ceiling**, a recovery policy, and a safe account-recovery path.

Exponentiation must be **clamped before computation** or computed via bounded multiplication. Never allow a corrupted failure counter to trigger huge-integer arithmetic or write infinite wait timestamps.

## 4. Where Is the Wait Time Enforced?

### 4.1. Never Use `sleep()` to Hold HTTP Workers

A simple yet dangerous implementation:

```python
# DO NOT use inside a synchronous handler:
time.sleep(delay_seconds)
return verify_password(password)
```

If thousands of requests hit backoff simultaneously, they pin thousands of threads, connections, or worker slots while merely "sleeping"—an obvious DoS vector.

A better design:

1. Store a **`not_before` / `next_allowed_at`** timestamp in the backoff state.
2. When a request arrives, check whether the current time has passed that deadline.
3. If still within the wait window, return a throttled response **immediately** without running the KDF or holding a worker.
4. Once the deadline passes and admission control grants a slot, perform verification.
5. After a mismatch, atomically update the failure count and next deadline.

```mermaid
flowchart TD
    A[POST login] --> B[Validate format, size, and rate limits]
    B --> C{Backoff still active?}
    C -->|Yes| D[Return generic throttled response, skip KDF]
    C -->|No| E{KDF admission slot available?}
    E -->|No| F[Temporarily reject or shed load]
    E -->|Yes| G[Load hash and verify using stored scheme]
    G --> H{Outcome}
    H -->|Mismatch| I[Atomically update backoff state]
    H -->|DB or KDF error| J[Classify system error, fail closed]
    H -->|Match| K[Check MFA, account state, session]
    I --> L[Return credential failure response]
```

### 4.2. Should You Include a `Retry-After` Header?

When temporarily throttling, HTTP `429 Too Many Requests` may carry `Retry-After` or a generic retry message. However, publishing an **exact per-account deadline** can help adversaries infer whether an account exists or observe counter state.

Evaluate carefully:

- For **source/actor-based** limits, providing an appropriately rounded retry hint can be helpful.
- For **per-account** limits, never let HTTP status, headers, or wait times create an account-enumeration oracle.
- Never rely on clients obeying `Retry-After`; deadlines must be **enforced server-side**.
- Clients should not aggressively auto-retry on 429/503; provide clear UX without exposing internal state.

Returning 429 for throttled states works well in many systems, though no single mapping suits every threat model. The invariant is **never verifying additional passwords or issuing sessions while a request is restricted**.

## 5. Choosing Backoff Keys: Account, IP, or Session?

Using a single key leaves gaps. For example, IPs rotate or are shared by many users; per-account keys can be exploited by adversaries to slow down victims.

| Key / Signal | What It Blocks | Risks / Limitations |
| --- | --- | --- |
| **Account / login identifier** | Guessing many passwords on one account from many IPs | Abusable to slow/lock victims; must avoid account enumeration |
| **Access source / IP** | High request volume from one origin | NAT, corporate networks, VPNs share IPs; botnets rotate IPs |
| **Session / device token** | Repeated guessing within one session or device | Cookies can be cleared/swapped; device fingerprints have privacy limits |
| **Account + source pair** | Repeated guesses against one account from one specific origin | Distributed botnets can stay under the threshold |
| **Distinct accounts probed from one source** | Password spraying across many identities | Requires memory/cardinality caps and avoiding identity leaks in metrics |
| **Service-wide / KDF workers** | Prevents traffic surges from exhausting RAM/CPU | Cannot distinguish legitimate users cleanly without prioritization/fairness |

Systems commonly combine **mild per-account limits**, **stronger limits on suspicious actors/sources**, spraying detection, and a **service-wide KDF budget**. Policies must minimize disruption to legitimate users after a couple of typos, especially behind shared IPs.

### 5.1. Should Plaintext Emails Be Used as Redis Keys?

Keys like `login:alice@example.com:failures` are easy to debug yet expose identifiers in Redis dumps, dashboards, or ops queries. You can derive an opaque internal key using an **HMAC of the normalized identifier** with a properly managed secret:

```text
normalized_login = normalize_login_per_policy(login)
opaque_key = HMAC-SHA256(server_secret, normalized_login)
redis_key = "auth:acct:" + hex(opaque_key)
```

This **reduces identifier exposure in keys**; it does not replace Redis access controls or encryption where required. Manage HMAC secret lifecycle/rotation appropriately and never store it in the same exposed store as the keys it protects.

For non-existent accounts, derive a similar key from the normalized identifier to avoid glaring differences between existing and non-existent usernames. However, **never create unbounded persistent state** for junk usernames: enforce TTLs, input size caps, and protections against key-store exhaustion.

### 5.2. Identifiers Must Be Normalized Consistently

If your application defines email/username canonicalization rules, the same identity must map to the same limiter key across requests. Never arbitrarily strip dots or `+` suffixes from every email, as providers follow different rules. Never allow `Alice` and `alice` to bypass limits when the identity store treats them as the same account.

## 6. Failure Counters and Time Windows

Backoff requires not only a counter, but also rules for **how long failures count** and **when restrictions relax**.

| Model | How It Works | Notes |
| --- | --- | --- |
| Counter in a **fixed window** | Counts failures within a fixed time window | Failures straddling two windows can burst |
| **Sliding window** counter | Counts failures over the last `W` minutes | More accurate, at higher state or compute cost |
| TTL from last failure | Every failure extends the counter's lifetime | Can sustain penalties indefinitely under continuous attack |
| Decaying score | Risk score drops gradually while no errors occur | Flexible, though harder to reason about and test |
| Risk-combined backoff | Failures + source + MFA + anomalous behavior | Requires careful decision auditing and fairness |

Illustrative example: over a 15-minute window, backoff begins after three mismatches; if no new errors occur during a recovery period, the penalty decays or expires. This is a design illustration only, **not a universally recommended threshold**.

**Distinguish two deadlines:** `window_expires_at` decides when failure history ages out, whereas `next_allowed_at` decides whether the next request can be verified. Never assume clearing the counter right at `next_allowed_at`, or an adversary can guess indefinitely at each short interval.

### 6.1. Should Counters Reset After a Successful Login?

You may reduce or clear per-account mismatch penalties after an **accepted successful login**, provided the policy accounts for:

- **Password match alone** when MFA is still required or the account is disabled: should that clear all restrictions?
- An adversary holding a valid password who logs in repeatedly to wipe traces of other probing.
- **Per-source** counters and service-wide spraying signals generally **should not reset just because one account succeeded**.
- **Audit logs/metrics** of suspicious activity must be preserved even when backoff state resets.

Never wipe all per-account backoff state just because a client claims "login succeeded." Decisions must rest on **server-side authentication outcomes** and explicit policy.

## 7. Python Practice: Capped Backoff Calculation

The example below computes **only the wait duration from verified mismatches**. It does not talk to Redis, a DB, or HTTP, and is not a full production configuration.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class BackoffPolicy:
    start_after_failures: int = 3
    initial_seconds: int = 2
    maximum_seconds: int = 60

    def validate(self) -> None:
        if self.start_after_failures < 1:
            raise ValueError("Invalid backoff threshold")
        if self.initial_seconds < 1:
            raise ValueError("Initial delay must be positive")
        if self.maximum_seconds < self.initial_seconds:
            raise ValueError("Maximum delay must cover initial delay")


def backoff_seconds(
    verified_mismatches: int,
    policy: BackoffPolicy,
) -> int:
    policy.validate()
    if verified_mismatches < 0:
        raise ValueError("Negative mismatch count")
    if verified_mismatches < policy.start_after_failures:
        return 0

    # Clamp exponent early to avoid 2 ** huge_number if the
    # counter is corrupted or unexpectedly manipulated.
    exponent = min(verified_mismatches - policy.start_after_failures, 32)
    delay = policy.initial_seconds * (1 << exponent)
    return min(delay, policy.maximum_seconds)


policy = BackoffPolicy()
assert [backoff_seconds(i, policy) for i in range(1, 10)] == [
    0, 0, 2, 4, 8, 16, 32, 60, 60
]
```

Key points:

- Uses **verified failure counts**; never increments failures on 429 rejections or system errors.
- Uses `maximum_seconds` and exponent clamping to prevent huge integers.
- Uses no `time.sleep`; callers store **`next_allowed_at = now + delay`** and check it before running the KDF.
- State reads/writes/updates must be **atomic across multiple instances**, not kept in local Python variables.
- Values in `BackoffPolicy` are **lesson data**, not recommended operational defaults.

### 7.1. What Is Jitter For?

If many blocked clients retry at the exact same timestamp, the backend can suffer a **synchronized load spike**. *Jitter* adds small random variation to wait intervals to spread returning requests out.

One example approach:

\[
D_{\text{jitter}} = D\cdot U(0.8,1.2),
\]

where `U(a,b)` is a random value drawn uniformly from `[a,b]`. Production code must also **preserve the delay cap**, account for clock resolution, and keep policies testable. Jitter can be used in **client/service retries** or certain server-side backoff schemes, though it is **not mandatory** for every authentication policy.

Note: jitter does not "hide" all side channels. Nor does it replace rate limits, and it should not introduce predictable/evadable delays. For blocked requests, the server must still store and enforce a **persisted deadline**.

### 7.2. Distinguishing Attacker Backoff from Client Retries

At the authentication layer, **the server decides permission to attempt**, while clients only **respect limits** and avoid rapid retries. Adding frontend exponential retries without server-side enforcement **does not stop bots**: adversaries send requests directly using custom tools.

A password-bearing `POST` request **should not be blindly auto-retried** on network errors, as that creates duplicate guesses and noisy signals. On 429/503, UIs should show clear guidance with bounded retries and never store passwords in background queues or logs.

## 8. Redis and Atomicity of Backoff State

In multi-instance systems, keeping `failed_attempts` in per-worker variables creates a load-balancing bypass: requests routed to another instance see a counter of 0. You need a shared state store or distributed mechanism with suitable consistency.

A backoff record might contain:

```text
Key: auth:acct:<opaque-identifier>
Fields:
  mismatch_count       = 5
  next_allowed_at_ms   = <epoch milliseconds>
  window_expires_at_ms = <epoch milliseconds>
  policy_version       = "example-v1"
TTL:
  long enough to retain backoff and window state per policy
```

**Never** store passwords, encoded hashes, reset tokens, or session cookies in backoff Redis keys/values. For account IDs or emails, restrict identifier exposure and configure TTLs and eviction per operational policy.

### 8.1. Two Operations to Guarantee

1. **Gate check:** On request arrival, read the restriction state and decide whether verification may proceed.
2. **Record mismatch:** After the verifier finishes and returns a mismatch, increment the counter and compute the new deadline **in a single atomic operation**.

Pseudocode:

```text
function allow_attempt(scope_key):
    state = shared_store.read_consistently(scope_key)
    now = authoritative_server_time()
    if state is invalid:
        return follow_limiter_failure_policy()
    if now < state.next_allowed_at:
        return DENIED_TEMPORARILY
    return ALLOWED_TO_ATTEMPT

function record_verified_mismatch(scope_key):
    ATOMIC IN SHARED STORE:
        state = load_or_initialize(scope_key)
        now = authoritative_server_time()
        state = apply_window_reset_or_decay(state, now)
        state.mismatch_count += 1
        delay = backoff_seconds(state.mismatch_count, policy)
        state.next_allowed_at = max(state.next_allowed_at, now + delay)
        set_expiry_according_to_window_and_delay(state)
        persist(state)
    return delay
```

In Redis, updating counters and deadlines can be combined in a **Lua script** or suitable atomic primitive; in relational DBs, use transactions with concurrency control. If using Redis `TIME` inside a script, verify version/deployment constraints; never rely on individual app instance clocks that can skew and compute inconsistent deadlines.

### 8.2. Why Is Atomic Increment Alone Not Enough?

If the app calls `INCR failures`, computes the deadline in Python, and sends a separate `SET next_allowed_at`, two concurrent requests can overwrite each other's deadlines. An older request computing a shorter delay could finish after a newer one computing a longer delay, **shortening the restriction**.

Updates on shared state should ensure **deadlines never move backward** except under valid decay/reset rules. When using `max(previous, candidate)`, handle window expiration and valid post-auth resets separately so stale state never holds delays forever.

### 8.3. The Gate Check Also Has a Race

Two requests can simultaneously see `next_allowed_at <= now` and both start verifying before either records a mismatch. Thus, **atomic post-mismatch updates alone do not cap concurrent KDF executions**.

Additional options:

- Atomic **in-flight admission/reservation** capping concurrency per account/actor, with TTL/leases and crash cleanup.
- A **service-wide semaphore/concurrency limit** for Argon2id/scrypt.
- A **token bucket** or rate-limiter layer before calling the KDF.
- Timeouts, request-body limits, connection pools, and queue policies.

Leases must expire and release reliably so a crashed worker never locks an account forever. If per-account reservations add too much complexity, at least enforce strong global/per-source admission to shield the KDF.

## 9. Backoff with Argon2id, bcrypt, scrypt, and PBKDF2

Backoff does not alter the password-hashing algorithm. Verifiers must still use the exact stored encoded hash, salt, and parameters:

| Algorithm | Typical Cost Profile | Consequence for Rate Limiting |
| --- | --- | --- |
| **Argon2id** | Memory `m`, time `t`, parallelism `p` | Requires capping hashing concurrency and monitoring RAM |
| **scrypt** | `N, r, p`; memory-hard | Balance simultaneous verifications against RAM/CPU budgets |
| **bcrypt** | Cost scales rounds structurally | CPU workers can still saturate under heavy login traffic |
| **PBKDF2-HMAC** | PRF and iteration count | CPU-bound; still requires admission/rate limiting |
| **Raw MD5/SHA-256** | Very fast general-purpose hash | **Unsuitable for password storage**, even with endpoint backoff |

Hashes must be generated with a **unique random salt per creation**, store full algorithm/cost metadata for verification, and be rehashed when policy changes. Backoff **only caps online attempts**. If an adversary steals the DB and guesses offline, they never hit the endpoint and incur zero server-imposed delay.

### 9.1. Practical RAM Budgeting

Suppose the app configures Argon2id with `memory_cost = 65536 KiB`, or **64 MiB** parameter working memory. With 20 concurrent verifications, parameter memory alone approaches:

\[
20\times 64\ \text{MiB}=1280\ \text{MiB}\approx1.25\ \text{GiB}.
\]

That excludes runtime, libraries, request buffers, threads, and app components. This is a **sizing example**, not a recommended production configuration. Measure p50/p95/p99, peak RSS, CPU, queues, and active executions to pick safe admission caps.

### 9.2. What About Attempts Before Backoff Kicks In?

Initial requests below threshold `k` still trigger the KDF. Therefore, enforce **source limiters, admission control, and request-size limits right from request #1** rather than waiting until the third failure to protect resources.

### 9.3. Never Lower Work Factors to Handle Peak Load

Lowering Argon2id `m/t`, scrypt `N`, or PBKDF2 iterations to "speed up login" under overload can weaken **newly created** hashes if config is shared and complicates security audits. Handle spikes through concurrency management, infrastructure capacity, queuing, and retry policies—never silently degrade cryptographic protection.

## 10. Avoiding Account Enumeration and Adversary-Induced Lockout

Backoff becomes an **information leak** if applied only to existing accounts. For instance, if a valid username returns 429 after several wrong tries while a non-existent username always returns a fast 401, adversaries can enumerate valid accounts.

### 10.1. Mismatch and Non-Existent Account Differ Internally

`PASSWORD_MISMATCH` can be confirmed only when the verifier runs against a valid record and fails. `ACCOUNT_NOT_FOUND` is a distinct lookup outcome. Externally, both cases should return a **generic failure message** so identities are not revealed.

To minimize observable backoff differences:

- Compute limiter keys from user-entered identifiers using consistent rules, even when no account exists.
- Combine actor/source limiters so restrictions do not depend solely on whether an account exists.
- Audit differences in HTTP status, headers, response times, and state-reset behavior.
- Cap keys created from random/non-existent usernames to prevent memory exhaustion attacks.

**Do not turn `account-not-found` into a fake record that can actually log in.** You may consider running the KDF against a precomputed dummy hash to narrow timing differences, provided RAM and concurrency are capped: dummy verification carries real compute cost and can be abused for DoS.

### 10.2. Stop Adversaries from Trapping Accounts in Backoff

If every mismatch extends a per-account wait and an attacker keeps submitting wrong guesses remotely, the victim may **never be allowed to log in**. Mitigations:

1. **Cap the delay** and limit how far an untrusted actor's failures can escalate restrictions.
2. Focus penalties on **actor / account+source** rather than solely a global per-account lock.
3. Provide **registered step-up/MFA** or strong re-authentication flows for legitimate users where appropriate, without creating trivial anti-abuse bypasses.
4. Track legitimate-user rejection rates, especially on shared IPs, new devices, and mobile networks.
5. Increment the password-mismatch counter only after valid verification; track pre-KDF blocked requests with a separate flood counter.

No design completely removes the trade-off between blocking brute force and preserving availability. Test impact against **targeted victims**, not only raw attack throughput.

## 11. Error Classification When Applying Backoff

An essential operational lesson: **never add every login error into the wrong-password counter**.

| Internal Outcome | Increment `password_mismatch_count`? | Separate Action |
| --- | --- | --- |
| Valid hash verified, wrong password | Usually **yes** | Recompute backoff, monitor brute force |
| Password valid and policy passes | Per policy, may decay/clear penalty | Check MFA, account state, and session before granting access |
| Account not found | **Not a real mismatch** | Apply actor/identifier anti-enumeration policy |
| Malformed hash or unsupported scheme | **No** | Fail closed, alert on data integrity / migration |
| Database timeout / unavailable | **No** | Availability error; do not blame user |
| Argon2id/scrypt out of RAM or verifier error | **No** | KDF capacity incident; cap concurrency |
| Request rejected with 429 before verify | **No** for mismatch counter | Emit separate `RATE_LIMIT_DENIED` metric |
| MFA failed | Do not merge with password mismatch | Track and limit MFA step separately |
| Reset token already used / expired | Not a wrong password | Protect reset flow separately against replay |

**Note:** Resource-consuming requests can still count toward **request-based limiters** even without a password mismatch. The goal is semantic separation: curbing traffic volume is distinct from proving the user typed a wrong password.

### 11.1. When Redis / the Rate Limiter Is Unavailable

If the backoff state store fails, the app must follow an **approved failure policy**:

- For sensitive login flows, **fail closed** or switch to a sufficiently restrictive fallback limiter so brute force is not unlocked.
- A **short-lived local limiter** can curb attacks in some architectures, though it lacks multi-instance consistency and must not be treated as equivalent to Redis.
- Never default to "on Redis error, drop all limits" while allowing unlimited verifications; that turns a limiter outage into an open attack window.
- Implement controlled load shedding, alerts, SLOs, and recovery procedures so an extended outage does not unnecessarily lock out everyone.

Fail-open vs. fail-closed choices must follow threat modeling and real capacity—never a hasty `except: pass`.

### 11.2. When the DB or KDF Fails

Verification errors must never be converted into password mismatches. The example below illustrates **classification**, not copy-paste production endpoint code:

```text
result = verify_password_with_stored_scheme(...)

if result == MATCH:
    continue_account_policy_and_mfa()
elif result == MISMATCH:
    backoff_store.record_verified_mismatch(...)
    return generic_invalid_credentials()
elif result in {INVALID_HASH, DB_UNAVAILABLE, KDF_EXECUTION_ERROR}:
    emit_safe_operational_event(result)
    return temporarily_unavailable_fail_closed()
```

Only when the verifier **completes reliably** and returns a mismatch should the wrong-password counter advance. Public messages must still prevent username enumeration; infrastructure error codes must never leak hashes, hostnames, DB schemas, or stack traces.

## 12. Backoff in Password Change and Reset Flows

Backoff does not apply solely to `POST /login`.

### 12.1. Changing Password While Logged In

Password-change endpoints typically ask for the **current password** to re-authenticate. This is another online password-guessing oracle for the account. Enforce rate limits and backoff on **current password mismatches**, alongside CSRF protection, session checks, MFA/step-up, and request limits.

If verifying the current password hits a DB/KDF error, **never** treat it as a wrong password and lock the account. If the user forgot their current password, direct them to an **independent reset/recovery flow** rather than skipping verification just because they have an active session.

### 12.2. Requesting Password Reset Emails

"Forgot password" endpoints do not verify the current password, so limiters should focus on **recovery request counts, source, target account/email, and spam risk**. Keep responses neutral so account existence is not leaked.

Never let an unauthenticated actor permanently block someone else from receiving reset emails simply by spamming "resend."

### 12.3. Verifying Reset Tokens

Reset tokens must be unpredictable, short-lived, scoped, and **single-use**. Per-actor rate limiting/backoff slows online token guessing, but **does not replace token randomness and atomic consumption**. Invalid/expired tokens are recovery errors, not `PASSWORD_MISMATCH`.

### 12.4. Checking Compromised Passwords

During registration, password change, or reset, systems may check new passwords against breached-password lists. Screening may use offline lists or external services and needs proper rate limits and timeouts. If screening errors out, the status is **UNKNOWN**—never assume the password is "clean." Login backoff and screening failures must have separate metrics/policies and never increment failed-password counts.

## 13. Observing and Evaluating Backoff in Production

Effective backoff curbs attacks **without hurting legitimate users**. Build measurement in from the start.

| Metric Group | Examples | Meaning |
| --- | --- | --- |
| Online guessing defense | 429 rate, mismatch counts, per-actor frequency | Is fast guessing reduced and abuse detected? |
| Performance | Concurrent KDFs, p50/p95/p99 verify, peak RAM, OOMs | Are Argon2id/scrypt protected from overload? |
| Fairness / UX | % users delayed, actual wait durations, login completion after wait | Are false positives excessive? |
| Enumeration | HTTP status/header/latency gaps between existing and missing accounts | Are signals leaking to adversaries? |
| Rate limiter | Redis latency/errors, key counts, memory/evictions, policy version | Is state consistent and available? |
| Attack patterns | Distinct accounts probed per actor, network distribution, bursts | Catch spraying/botnets beyond single-account brute force |
| Recovery | Valid resets/step-ups completed after throttling | Do real users have a safe recovery path? |

**Never** use raw emails/usernames, full identifying IPs, passwords, encoded hashes, or tokens as high-cardinality metric labels. For account investigations, rely on access-controlled event logs with internal/pseudonymous IDs per privacy policy.

### 13.1. Safe Audit Event Example

```json
{
  "event": "authentication_backoff",
  "outcome": "ATTEMPT_DELAYED",
  "scope": "account_and_source",
  "policy_version": "example-v1",
  "wait_bucket": "8-15s",
  "correlation_id": "example-request-18"
}
```

This is **synthetic sample data**, containing no identities, passwords, or hashes. Logging **wait buckets** instead of exact account-bound deadlines avoids unnecessary correlation where not needed. Configure observability pipelines to redact request bodies, sensitive headers, SQL parameters, and reset URLs.

### 13.2. Test Policies Rather Than Guessing

Before increasing delays, evaluate:

- Effective guess rate of abusive traffic and percentage of requests blocked.
- Legitimate users mistyping a couple of times, switching mobile networks, or sharing corporate/campus IPs.
- Latency during initial concurrent requests before backoff triggers.
- Behavior when botnets rotate accounts/IPs or test credential lists with high hit rates.
- Increases in reset requests, support tickets, and unintended lockouts.

Test using synthetic data in authorized environments; never test against real user accounts.

## 14. Common Implementation Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Calling `sleep()` in handlers | Ties up workers/threads, enabling easy DoS | Persist deadlines and respond/throttle non-blockingly |
| Storing counters only in one instance's memory | Requests hitting other instances bypass limits | Shared state / distributed limiter |
| Uncapped exponential delay | Multi-day locks, integer overflow, or resource issues | `D_max`, clamping, and recovery policy |
| Limiting only by IP | NAT harms real users; botnets rotate IPs | Combine account, actor, behavior, and service-wide budget |
| Limiting only by account | Adversaries delay victims at will | Delay caps, actor/source scoring, suitable step-up |
| Incrementing mismatch count on DB/KDF errors | False lockouts and masked backend outages | Separate mismatches from operational failures |
| Incrementing failures on every 429 | Client retries escalate penalties without verification | Separate flood/request counters from verified mismatches |
| Non-atomic `INCR` and `SET deadline` | Races drop failures or overwrite longer deadlines | Atomic updates via transaction/Lua/CAS |
| Atomic post-verify updates without concurrency caps | Many KDFs execute concurrently before state updates | Admission reservation and KDF semaphore |
| Returning 429 only for existing accounts | Creates a username-enumeration oracle | Consistent public responses and key/actor models |
| Using Redis keys with plaintext emails | Exposes identifiers in dashboards/backups | Opaque keys, TTLs, least-privilege access |
| Trusting arbitrary client IP headers | Adversaries spoof `X-Forwarded-For` to bypass limits | Trust only headers set by managed proxies with explicit network rules |
| Allowing unlimited verification on Redis outage | Limiter outage disables abuse protection | Approved failure policy, bounded fallback, alerts |
| Treating backoff as a substitute for strong KDF | Leaked DB hashes remain crackable offline | Argon2id/scrypt/bcrypt/PBKDF2, salts, costs, rehash |
| Aggressive automatic client retries | Causes request storms, extra load, and lockouts | Bounded retry guidance and clear UX |

## 15. Concurrency-Aware Testing for Backoff

A solid test suite verifies **policy behavior and state consistency**, not merely `2^n` arithmetic.

### 15.1. Scenario Matrix

| Scenario | Expectation |
| --- | --- |
| First two mismatches under illustrative `k=3` | Delay = 0 |
| Mismatches 3 / 4 / 5 | Delays of 2 / 4 / 8 seconds respectively per illustrative policy |
| Very large mismatch count | Delay caps at 60 seconds; no integer overflow |
| Request arriving while `next_allowed_at` is active | Skips verifier/KDF; returns safe throttled response |
| Repeated 429-rejected requests | Does not increment `verified_mismatch_count` solely from 429s |
| KDF returns `MATCH` | Does not increment mismatch; proceeds to account/MFA policy |
| Malformed hash, DB timeout, or KDF OOM | Fails closed; emits system error metric without incrementing mismatch |
| Two concurrent mismatches | Atomic state preserves both increments and never moves deadline backward |
| Concurrent requests below threshold | Admission cap stops all from running KDF unboundedly |
| Requests routed across two instances | Shared state enforces one limit instead of resetting per instance |
| Counter TTL expires / decays per policy | Legitimate recovery works; never stuck forever |
| Legitimate users on shared IP | Not mass-locked by other users' traffic |
| Adversary spams wrong guesses on victim | Cap and recovery path exist; no unauthenticated arbitrary unlock |
| Non-existent vs. existing account | No easily exploitable public response difference |
| Redis disconnected | Failure policy activates; no unintended unlimited verification |
| Client sends spoofed `X-Forwarded-For` | Cannot manipulate trusted source identity |
| Changing current password or testing reset token | Separate limiters used; counters never mixed |

### 15.2. Unit Test for Delay Calculation

```python
def test_backoff_calculation() -> None:
    p = BackoffPolicy(
        start_after_failures=3,
        initial_seconds=2,
        maximum_seconds=60,
    )

    assert backoff_seconds(0, p) == 0
    assert backoff_seconds(2, p) == 0
    assert backoff_seconds(3, p) == 2
    assert backoff_seconds(4, p) == 4
    assert backoff_seconds(8, p) == 60
    assert backoff_seconds(1_000_000, p) == 60
```

### 15.3. Fault-Injection Tests for the State Store

```text
GIVEN account A has mismatch_count = 4
AND two wrong-password requests finish verification nearly simultaneously
WHEN both record a mismatch via the shared store
THEN final mismatch_count = 6
AND deadline reflects the policy for the final failure count
AND neither request overwrites a longer deadline with a shorter one

GIVEN Redis times out during gate check
WHEN a login request arrives
THEN the system applies the approved failure policy
AND does not allow unbounded KDF execution by default
AND does not leak Redis details in the response
```

Use a **fake clock** and state-store test doubles rather than calling multi-second `sleep` in unit tests. Integration tests against test Redis/DB instances should verify atomicity and TTLs, while load tests evaluate KDF memory and concurrency with synthetic data.

## 16. Case Studies

### Case A: Uncapped Delay

A system applies `D(n) = 1 × 2^n` seconds with no cap. An adversary keeps sending wrong passwords for a victim's email to push `n` upward.

**Analysis:** Delays grow enormous, creating a DoS for the victim. Add a delay cap, decay/recovery, and actor-based limits to stop an unauthenticated third party from prolonging restrictions indefinitely.

### Case B: Backoff via `sleep`

A login endpoint calls `time.sleep(30)` when an account exceeds the threshold before returning an error. Thousands of similar requests arrive concurrently.

**Analysis:** Workers stay pinned while sleeping, exhausting threads and connections. Replace with `next_allowed_at` in the state store and return a throttled response immediately; execute the KDF only when admitted.

### Case C: Users Sharing an IP

An organization has hundreds of employees behind one public IP. One malware-infected machine sends repeated failed logins, blocking everyone by IP.

**Analysis:** IP-only limits have high false positives. Combine account/source/session and behavioral signals, tune actor-level limits and thresholds, without dropping IP entirely since it remains a useful signal.

### Case D: Redis Error and Fallback

The rate limiter disconnects; the backend executes `except: pass` and keeps verifying Argon2id for every request without limits.

**Analysis:** A Redis outage disables brute-force defense and risks KDF OOM. Enforce a bounded failure policy, keep admission controls active, trigger alerts, and establish recovery procedures.

### Case E: Spoofed IP via Header

An app uses raw client-supplied `X-Forwarded-For` as the limiter key. A bot rotates the header value on every request.

**Analysis:** Rate limiting is bypassed because the source identity is untrusted. Only trust source identities set by **managed reverse proxies** per network configuration; never treat arbitrary Internet headers as truth.

### Case F: Rate Limits Block Online, Database Leaks

A team argues that having exponential backoff lets them store passwords with raw SHA-256 for faster logins.

**Analysis:** Wrong. Backoff affects only online requests; adversaries with a DB dump guess offline with zero limiter interference. Use dedicated password hashing with salts and work factors while keeping online protections.

### Case G: 429 Leaks Accounts

Existing emails receive 429 after several wrong tries, while non-existent emails always return 401 with low latency; both use generic message text.

**Analysis:** HTTP status codes and response times still form an account-enumeration oracle. Evaluate end-to-end behavior, key policies for non-existent identifiers, source limiters, and state cardinality caps.

## 17. Backoff Implementation Checklist

- [ ] Define goals for mitigating brute force, spraying, credential stuffing, and KDF protection; never treat backoff as an offline-cracking solution.
- [ ] Choose a backoff policy with explicit **threshold, initial delay, growth factor, delay cap, and recovery mechanism**.
- [ ] Increment mismatch counters only after **a successful verification returns a password mismatch**; separate DB/KDF/invalid-hash errors and 429 rejections.
- [ ] Never hold workers with `sleep`; store deadlines and return throttled responses non-blockingly.
- [ ] Combine account/actor/source signals and cap KDF concurrency; never limit solely by IP or solely by account.
- [ ] Keep backoff state consistent across instances with atomic count/deadline updates and appropriate TTL/retention.
- [ ] Gate in-flight requests before Argon2id/scrypt to prevent races prior to mismatch updates.
- [ ] Prevent account enumeration across status codes, headers, timing, and differences between existing and non-existent accounts.
- [ ] Provide delay caps, step-up, and recovery so adversaries cannot lock out victims indefinitely.
- [ ] Trust IP/forwarded headers only from trusted proxies; never let clients dictate limiter keys.
- [ ] Define a failure policy when Redis/DB/rate limiter errors occur; never silently drop all limits.
- [ ] Store every hash with Argon2id/scrypt/bcrypt/PBKDF2, a fresh salt, and appropriate cost; never fall back to fast hashes under load.
- [ ] Separate limiters for changing current password, sending reset emails, and verifying reset tokens; never merge unrelated counters.
- [ ] Emit safe metrics/audit logs free of passwords, encoded hashes, tokens, peppers, or unnecessary identifiers.
- [ ] Test formula math, saturation, TTLs, clocks, races, multi-instance consistency, outages, NAT, spraying, account enumeration, and false-positive UX.

**Conclusion:** Backoff is a mechanism for **conditionally slowing online password guessing**, not a password hashing or encryption scheme. An effective design requires **a delay cap, atomic state, multi-signal limiting, non-blocking enforcement, KDF resource controls, and safe recovery for legitimate users**. Paired with **Argon2id/scrypt/bcrypt/PBKDF2**, unique salts, work factors, MFA, and hash-upgrade policies, backoff helps secure the **login flow** without introducing lockout DoS or account-enumeration leaks.
