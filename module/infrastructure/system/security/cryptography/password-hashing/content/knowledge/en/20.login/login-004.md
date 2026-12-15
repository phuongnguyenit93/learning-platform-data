# Account Lockout After Failed Logins: Design, Limits, and Safe Operation

## 1. What is account lockout after failed attempts?

**Account lockout after failures** (*account lockout*) is a mechanism that temporarily restricts or rejects subsequent authentication attempts when an account has accumulated too many failed logins under policy. For instance, a service may bound wrong entries within an observation window and enforce a waiting period before accepting new attempts.

The primary goal is raising the cost of **online password guessing**, while helping detect anomalies such as credential stuffing and password spraying. However, account lockout introduces a risk: **someone who does not own the account can intentionally enter wrong passwords to block the legitimate user from logging in**. Consequently, hard lockouts are not always the best choice; they must be paired with rate limiting, risk evaluation, delays, or additional verification steps.

The **"Account Lockout After Failed Logins"** lesson belongs to the **Login** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers storing and verifying passwords securely against offline guessing, distinguishing password hashing from standard encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, practicing salts, tuning cost, upgrading hashes, and securing login flows. Lockout after failures belongs to **online login process protection**; it does not replace a password KDF if the hash database is exposed.

After this lesson, you will be able to:

- Distinguish **account lockout**, **rate limiting**, **progressive delay**, and **step-up authentication**.
- Define failure thresholds, observation windows, lock durations, counter scopes, and unlock conditions.
- Design login flows that avoid leaking account existence or creating denial-of-service vectors targeting users.
- Manage failure counters and lock states **atomically** when concurrent requests or multiple instances process traffic.
- Integrate lockouts/throttling with Argon2id, bcrypt, scrypt, PBKDF2, MFA, and resource controls.
- Prototype lockout policy logic, build a test matrix, and handle operational scenarios.

## 2. Threat model: online vs. offline

### Online password guessing

In an online attack, the adversary sends candidate passwords to the login API and waits for responses. The server can observe attempt counts, network addresses, devices, account status, and other signals. This enables the system to:

- Limit attempts per account and request origin.
- Temporarily lock or apply delays after a streak of failures.
- Require additional verification or risk handling.
- Detect patterns probing many passwords on one account or one password across many accounts.

### Offline password guessing

In an offline attack, the adversary already holds the **password hash record** and can test candidates on their own hardware without calling the login API. Here, **API rate limits or lockouts do not directly restrict** offline attempts.

Offline defense requires a **password KDF** such as Argon2id, scrypt, bcrypt, or PBKDF2 with unique salts and an appropriate work factor. Online defense adds throttling, monitoring, MFA, and session policies. Both defensive groups are essential.

| Risk | Password KDF and salt | Account lockout / rate limit |
| --- | --- | --- |
| Adversary tests millions of candidates on stolen hashes | Increases cost per attempt; salt limits cross-record precomputation | Cannot control computation on the adversary's hardware |
| Bots probe many passwords via the login endpoint | Server must compute KDF to verify; cost can be abused for DoS | Reduces frequency or volume of requests reaching the KDF |
| Credential stuffing using passwords leaked elsewhere | Does not prevent a correct password from working on the first try | Slows bulk testing; MFA is a critical defense layer |
| Attacker intentionally locks a victim's account | Does not address directly | Rigid lockout policies can **create** targeted account DoS risk |

## 3. Hard lockout is not the only response

A system can react differently to repeated login failures:

| Control | How it works | Advantages | Limitations / risks |
| --- | --- | --- | --- |
| **Temporary lockout** | Rejects password attempts for an account for a period | Caps guesses on that specific account | Easily abused to lock out other users |
| **Progressive delay** | Increases wait time between failed attempts | Slows bots with less rigidity than long lockouts | Holding synchronous connections while sleeping ties up workers; requires backpressure design |
| **Rate limit** | Caps requests by account, IP, source group, or risk signals | Controls load and large-scale guessing patterns | Shared IPs or distributed origins make single keys insufficient |
| **Step-up authentication** | Requires extra factors or verification when risk rises | Lets legitimate users proceed without hard lockouts | Additional verification must itself be hardened against abuse |
| **Risk-based detection and response** | Combines account behavior, network, device, history, and anomaly signals | Flexible against password spraying and credential stuffing | Prone to false positives; needs monitoring and privacy protection |

**Design recommendation:** use multi-layered rate limiting as the foundation; treat temporary lockout as **a conditional response**, not the sole mechanism. High-value accounts or repeatedly targeted ones may need alternatives such as step-up, bounded delays, or recovery workflows.

Never use CAPTCHA as the **sole protective layer**. CAPTCHAs can assist risk evaluation, but they do not replace rate limiting, MFA, bot defense, or concurrent KDF caps; user accessibility must also be considered.

## 4. Parameters that define a lockout policy

| Parameter | Question to answer | Illustrative example, not a mandatory value |
| --- | --- | --- |
| **Threshold** | After how many failures does enforcement trigger? | 5 failures |
| **Observation window** | Over what interval are failures counted? | 15 minutes from the first failure |
| **Lockout duration** | How long are further attempts rejected? | 10 minutes |
| **Counter scope** | Count by account, IP, account–IP pair, or other signals? | Account counter plus an independent network limit |
| **Reset rule** | When is the failure count cleared? | Window expiry; completed valid login per policy |
| **Escalation** | Does wait time grow across repeated bursts? | Gradually increasing up to a defined ceiling |
| **Recovery path** | What does a legitimate user do if locked? | Wait for expiry or use an authenticated unlock/recovery flow |
| **Failure semantics** | Which errors increment the counter? | Wrong password; never automatically count infra errors or KDF timeouts as wrong passwords |

Example demo policy: **5 failures within 15 minutes → temporarily lock password attempts for 10 minutes**. These numbers only illustrate the algorithm; production applications must rely on their threat model, user base, recovery capability, operational needs, and empirical data. Never copy an example number as a universal standard for every service.

### Counting window is not lockout duration

Suppose the first failure occurs at minute 0, followed by failures at minutes 2, 4, 6, and 8. If policy says "5 failures in a 15-minute window," the account hits the threshold at minute 8; the 10-minute lockout is measured **from the moment the lock triggers**, lasting until minute 18 in this example.

Never confuse a "15-minute counting window" with a "15-minute lockout." Furthermore, windows can be defined in several ways: anchored at the first failure, a true sliding window, or fixed time buckets. Choose one clearly and test boundary timestamps.

### Lock the entire account or just password entry?

A system can **pause new password verifications** while still permitting controlled safe actions, such as contacting support or recovering the account via an independent verified channel. Never turn repeated wrong inputs into **permanent account disabling** triggerable by an outsider.

Specific rules for active sessions, refresh tokens, pending MFA, and admin actions must be defined separately. Entering a wrong password **does not automatically prove account compromise** and does not always require revoking every valid active session.

## 5. Lockout state machine

A simple model has three states:

- **READY:** password attempts are allowed after passing global limits.
- **THROTTLED / LOCKED:** new attempts are temporarily rejected, with a clear expiry timestamp or recovery condition.
- **RECOVERY / STEP-UP:** optional flow allowing the user to proceed via an independent, abuse-resistant verification mechanism.

```mermaid
flowchart TD
    A["READY: allow attempt after rate limit check"] --> B["Verify password via KDF"]
    B --> C{"Password matches?"}
    C -- "No" --> D["Record failure atomically"]
    D --> E{"Policy threshold reached?"}
    E -- "No" --> A
    E -- "Yes" --> F["LOCKED until expiration time"]
    F --> G{"Expired or safely unlocked?"}
    G -- "No" --> H["Reject new attempt; return generic message"]
    H --> F
    G -- "Yes" --> A
    C -- "Yes" --> I["Check account, MFA, and other conditions"]
    I --> J{"Authentication complete?"}
    J -- "Yes" --> K["Issue session; reset counter per policy"]
    J -- "No" --> L["No session issued; handle additional challenge"]
```

This diagram illustrates **policy logic** only; it does not replace bot defenses, missing-account handling, anti-enumeration, concurrency limits, or multi-instance state distribution.

**Critical point:** the `LOCKED` state must come from a unified data source shared across all login servers. You cannot keep a local counter inside one process and expect the lock to hold across all instances.

## 6. Where to place controls in the login flow

A resource-controlled flow can be structured as follows:

```text
HTTPS request
  -> Bound body / schema / UTF-8 / size
  -> Source rate limit and anti-bot policy
  -> Lookup account by canonicalized identifier
  -> Check lockout state + atomic KDF execution reservation
  -> Validate password hash record and cost bounds
  -> Verify password with stored hash's salt/algorithm/params
  -> Record exact failure type or transition to MFA step
  -> Make session decision after full authentication
```

Each layer addresses a distinct problem:

1. **Edge rate limit** reduces request volume before calling expensive hash functions.
2. **Account gate** bounds attempts and lock state per account.
3. **Concurrency budget** caps how many Argon2id/scrypt/bcrypt/PBKDF2 operations truly run in parallel.
4. **Password verifier** uses the record's exact hash, salt, and cost; never generates a fresh hash with a new salt to compare strings.
5. **MFA and session policy** determine access after the password matches.

### Non-existent accounts

When a username is not found, do not create persistent lockout records for every arbitrary identifier sent by bots; doing so can exhaust memory or storage. At the same time, responses must not reveal "does not exist" versus "wrong password" via error text or easily predictable timing gaps.

Some systems use a **dummy password hash** to produce comparable verification cost for missing accounts. However, dummy KDFs still consume CPU/RAM and must stay within rate limits and concurrency budgets. Balance anti-enumeration against DoS risk instead of letting any random name force unbounded KDF work.

## 7. Storing and updating lock state consistently

A state record may contain:

| Field | Meaning | Rules |
| --- | --- | --- |
| `account_id` | Internal account identifier | Use canonical ID, never create from unverified emails |
| `failure_count` | Number of failures in current window | Increment only for failure types specified by policy |
| `window_started_at` | Start timestamp of counting window | Use consistent clocks and timezone-aware timestamps |
| `locked_until` | Temporary lock expiry | Null when unlocked; compare against trusted server time |
| `state_version` | Update version | Supports race control or optimistic locking |
| `in_flight` or reservation | Admitted verification attempts awaiting result | Requires cap/TTL to avoid exceeding thresholds under concurrency |

This is a reference model, not a requirement to name columns identically. State may live in a database, distributed rate-limit store, or dedicated service. What matters is that **every worker sees the same policy and updates are never lost to races**.

### Why simply incrementing a counter is not enough

Suppose the system currently has 4 failures and the lock threshold is 5. Two wrong requests arrive concurrently:

```text
Request A reads failure_count = 4
Request B reads failure_count = 4
Request A writes failure_count = 5
Request B writes failure_count = 5
```

With non-atomic read-modify-write, one failure is lost. Another issue: both requests could enter the KDF **before** either sets the locked state. In a distributed environment, atomic increment upon KDF completion alone cannot enforce an exact attempt cap unless in-flight attempts are also managed.

A robust design requires:

- **Atomic read/check/update** of state and admission reservation in the shared store, via transactions, compare-and-swap, or datastore atomic scripts/primitives.
- **Capping in-flight attempts** per account and system-wide; reservations must carry timeouts to recover when workers crash.
- **Finalizing each reservation exactly once** when the KDF returns; use idempotency tokens if jobs can retry.
- **Never holding database transaction locks across CPU/RAM-heavy KDF execution** if short reservations and separate outcome updates can be used instead.
- **Synchronized time sources and TTL controls**; never treat client-supplied timestamps as trustworthy lock bounds.

## 8. Simulating the policy in Python

The following snippet illustrates **only the state-decision logic**, not production login code. It uses a window anchored at the first failure and reset upon expiration; it is **not a true sliding window**. All numbers are learning examples.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class LockPolicy:
    threshold: int = 5
    observation_window: timedelta = timedelta(minutes=15)
    lock_duration: timedelta = timedelta(minutes=10)


@dataclass(frozen=True)
class LockState:
    failure_count: int = 0
    window_started_at: datetime | None = None
    locked_until: datetime | None = None


def is_locked(state: LockState, now: datetime) -> bool:
    return state.locked_until is not None and now < state.locked_until


def record_password_failure(
    state: LockState, now: datetime, policy: LockPolicy
) -> LockState:
    if is_locked(state, now):
        # Blocked requests do not count as a new failed verification.
        return state

    expired_window = (
        state.window_started_at is None
        or now - state.window_started_at >= policy.observation_window
    )
    if expired_window:
        count = 1
        started_at = now
    else:
        count = state.failure_count + 1
        started_at = state.window_started_at

    if count >= policy.threshold:
        return LockState(
            failure_count=0,
            window_started_at=None,
            locked_until=now + policy.lock_duration,
        )
    return LockState(
        failure_count=count,
        window_started_at=started_at,
        locked_until=None,
    )


def record_completed_authentication() -> LockState:
    # Call only after all authentication conditions per policy are met.
    return LockState()


# Policy test example (no KDF call, no real user data).
policy = LockPolicy()
now = datetime(2026, 1, 1, tzinfo=timezone.utc)
state = LockState()
for i in range(5):
    state = record_password_failure(state, now + timedelta(minutes=i), policy)

assert is_locked(state, now + timedelta(minutes=4))
assert not is_locked(state, now + timedelta(minutes=15))
```

Why is this **not yet** a complete distributed solution?

- The functions are pure state transitions without transactions or reservations; two workers reading `state` concurrently and saving results still race.
- The functions do not sanitize invalid timestamps or handle versioned policy changes; production needs data constraints and consistent time sources.
- `record_completed_authentication` does not decide when login is "complete": for MFA-enabled accounts, that happens **only after MFA succeeds**.
- Lock status checks and attempt finalizations must be atomic to avoid inconsistent handling of timed-out, retried, or concurrently locked attempts.
- The example does not implement rate limiting, monitoring, state-store outage recovery, unlock protocols, or access controls.

In practice, wrap this logic in a login-throttling service backed by a shared store and atomic operations. Test the concurrency behavior of your chosen datastore rather than assuming sequential unit tests suffice.

## 9. Integration pattern with a password verifier

An application flow can be expressed in **pseudocode**:

```text
handle_login(account, candidate, request_context):
    validate_request_shape_and_size()
    if not source_rate_limiter.allow(request_context):
        return generic_rejection()

    user = find_account(account)
    if user does_not_exist:
        apply_anti_enumeration_policy_with_resource_limits()
        return generic_rejection()

    reservation = account_gate.begin_attempt_atomically(user.id)
    if reservation.denied:
        return generic_rejection()

    try:
        if password_record_invalid_or_cost_disallowed(user.password_hash):
            account_gate.abort_attempt(reservation)
            alert_internal_record_error()
            return generic_rejection()

        result = password_verifier.verify(
            stored_hash=user.password_hash,
            candidate=candidate
        )
        if result == WRONG_PASSWORD:
            account_gate.finish_failure_atomically(reservation)
            return generic_rejection()
        if result == RESOURCE_OR_INFRA_ERROR:
            account_gate.abort_attempt(reservation)
            return temporary_unavailable_response()

        account_gate.finish_password_stage_atomically(reservation)
        if user.requires_mfa:
            return start_mfa_challenge_with_separate_throttling()

        verify_account_status_and_policy()
        account_gate.reset_on_full_success_atomically(user.id)
        return issue_session_securely()
    finally:
        account_gate.release_expired_or_unused_reservation_safely(reservation)
```

This is a **separation-of-concerns pattern**, not a ready-made API. `begin_attempt_atomically`, `finish_failure_atomically`, and similar operations must be designed, implemented, and tested cleanly against the datastore. `finally` must not overwrite already-committed states, and real code must ensure **each reservation is finalized once**.

When verifying a hash, never compute a new `hash(password)` to compare strings, because the library will generate a new salt. Use the verifier reading the **stored algorithm, salt, and parameters**. For example, `argon2-cffi` provides `PasswordHasher.verify(stored_hash, candidate)`; bcrypt, scrypt, and PBKDF2 need their respective APIs and formats.

### Should counters reset immediately when the password matches?

It depends on policy, which must be documented explicitly. With MFA, a matching password completes only the **password stage**, not necessarily full login. Resetting all counters and granting access before MFA completes can cause unintended risk-management behavior.

One design records password-stage success and resets state only after MFA and account policies succeed. If MFA fails, apply **separate throttling for the MFA factor**, rather than mixing wrong OTPs into the password counter. Cases where a password succeeds while a lock was triggered by concurrent requests must also be decided under anti-race policy.

## 10. Preventing attackers from weaponizing lockouts for DoS

The biggest risk of hard account lockouts is that **anyone can submit a few wrong passwords for a victim's account**. Legitimate users can then be blocked from signing in despite doing nothing wrong.

For example, if an account locks for 30 minutes after just 5 failures and can be re-locked immediately upon expiry, a bot can repeat that loop to keep the account nearly permanently inaccessible.

Mitigations:

1. **Do not rely solely on per-account counters.** Combine source, network, device, behavioral, and risk signals with appropriate scopes.
2. **Prefer controlled delays or step-up** in lower-risk situations instead of always hard-locking the account.
3. **Cap lockout durations and escalation levels.** Never allow outsiders to trigger permanent locks; enforce ceilings and recovery conditions.
4. **Design an owner-verified recovery path** through trusted factors/flows, not just an easily abused unlock link.
5. **Limit suspicious-activity notifications** rather than sending emails/alerts for every failed try, preventing spam or social engineering.
6. **Avoid overly broad IP blocklists** across NATs, schools, enterprises, or shared networks; use multiple signals and track false positives.
7. **Apply separate limits to unlock/recovery endpoints** so recovery does not become a guessing, spam, or account-takeover channel.

**There is no free lunch:** fewer locks reduce user frustration but leave more room for guessing/KDF cost; unlimited tries raise password guessing risk and KDF load. Policies must measure both protection and the rate of legitimate users impacted.

## 11. Avoiding account existence leaks via responses and timing

If an API returns:

```text
Non-existent user:      "Account does not exist"
Existing user, wrong:   "Incorrect password"
Existing user, locked:  "Account A has been locked for 10 minutes"
```

then outsiders can use the endpoint to **confirm account existence** and lockout status. This is especially dangerous when account lists are valuable for follow-on attacks.

Instead, for public endpoints, consider a generic response that hides internal branches, such as "Unable to sign in with the provided credentials. Please try again later or use official account recovery." HTTP status codes, response times, header differences, and side effects (such as alert emails) must also be evaluated for enumeration risks.

You do not need to make **every request take the exact same latency**. Anti-timing controls may use dummy KDFs or appropriate pacing, yet such additions must never turn arbitrary random usernames into unbounded memory-intensive KDF calls. Protect them with rate limits and resource budgets.

To assist legitimate users, specific status updates can be delivered **through an independently verified private channel**, or recovery instructions can be presented without confirming whether an email exists in the system.

## 12. Operations, observability, and log safety

Logging events helps detect high failure volumes, targeted accounts, and policy issues. However, **never log passwords or password hash records**.

| Event / metric | Appropriate data to record | Data to avoid |
| --- | --- | --- |
| `login_failed` | Event code, trusted request ID, failure category, timestamp | Passwords, request bodies, cookies, tokens, full hashes |
| `login_throttled` | Throttle group, policy code, generic wait duration | Secrets or reasons distinguishing account existence in public logs |
| `account_lock_activated` | Protected internal ID or pseudonymized identifier, lock duration, policy version | Unnecessary raw email/identifier, passwords, hash records |
| `account_lock_recovered` | Recovery method, status code, authorized actor/flow | OTP codes, reset tokens, plaintext recovery factors |
| Aggregate metrics | Failure rate, throttled volume, KDF p95/p99 latency, concurrency count | High-cardinality labels containing passwords/PII |

When using a pseudonymized account code for statistics, protect personal data appropriately; unsalted hashes of emails are not truly anonymous because they can be dictionary-matched. Logs need least-privilege access, retention bounds, and incident-handling policies.

### Useful metrics

- Failure counts and unique accounts affected per time interval.
- Rate of temporarily locked accounts, average lock duration, and legitimate unlock rate.
- Percentage of users completing login after being throttled.
- Failure rates from distributed network origins and request spikes across multiple accounts.
- KDF verify time, peak CPU/RAM, in-flight KDF count, timeouts, and overload errors.
- Rejection-rate disparities across distinct user groups or networks to spot false positives.

## 13. Lockout policy test matrix

| Scenario | Expected behavior |
| --- | --- |
| Below failure threshold | Not locked; continues counting per policy and other rate limits apply |
| Failures equal to threshold | Triggers lock **once** with expiration stored atomically |
| Attempt during lockout | Does not run new KDF if gate rejects; does not tally an unchecked "wrong password" |
| Attempt right at expiration time | Evaluated as unlocked, with other limits still enforced |
| Observation window expires before threshold | Resets failure count per window definition; does not accumulate forever |
| Correct password, MFA incomplete | No session issued; state handled under two-stage policy |
| Wrong MFA | Applies dedicated MFA controls; avoids conflating with password failures |
| Verification request hits KDF/DB/timeout error | Not counted as wrong password; logs internal error and fails safely |
| Two concurrent wrong requests near threshold | Atomic update, no lost counts; admission/reservation limits overshoot |
| Multiple instances handling the same account | Same lock state, shared clock/TTL, no bypass via session affinity |
| Bot repeatedly trying to lock victim account | Policy resists lockout DoS, enforces source limits and safe recovery |
| Non-existent account identifier | No unbounded state created; no account leak via content/timing |
| Worker restart or cache failover | State remains consistent per requirements; no leaked unbounded reservations |
| Authenticated account recovery | Clears/adjusts state per policy, safely audited, no token leaks |

### Boundary logic test example

Using the `LockPolicy` model from section 8:

```python
from datetime import timedelta

start = datetime(2026, 1, 1, tzinfo=timezone.utc)
policy = LockPolicy(
    threshold=3,
    observation_window=timedelta(minutes=5),
    lock_duration=timedelta(minutes=7),
)

state = LockState()
state = record_password_failure(state, start, policy)
state = record_password_failure(state, start + timedelta(minutes=2), policy)
assert not is_locked(state, start + timedelta(minutes=2))

state = record_password_failure(state, start + timedelta(minutes=4), policy)
assert is_locked(state, start + timedelta(minutes=4))
assert is_locked(state, start + timedelta(minutes=10))
assert not is_locked(state, start + timedelta(minutes=11))

# After expiration, a new failure starts a new window.
state = record_password_failure(state, start + timedelta(minutes=12), policy)
assert state.failure_count == 1
assert state.locked_until is None
```

This test only verifies sequential logic and boundary timestamps. Real tests must cover atomicity, retries, cache outages, lockout DoS, and confirming the verifier is not called when a request is rejected.

## 14. Common mistakes

| Mistake | Consequence | Proper approach |
| --- | --- | --- |
| Permanent lockout after 3 wrong tries from any source | Outsiders can permanently lock others' accounts | Prefer temporary locks, risk-based limits, and owner-verified recovery |
| Rate limiting solely by IP | Distributed bots evade limits; shared NAT users get blocked | Combine account, network, device, and risk signals |
| Counting via in-memory variables in a single instance | State lost on restart, bypassed across multiple instances | Use a shared store with atomic operations/TTLs |
| Incrementing `failure_count` with unlocked read-then-write | Lost updates under concurrent requests | Atomic increment/transaction/CAS and reservations as needed |
| Counting system errors, timeouts, or parser errors as wrong passwords | Users get locked out by service bugs, not failed auth | Classify error types and count strictly per policy |
| Using a fresh `hash(password)` to compare old strings | Fresh salt causes verification mismatch | Use KDF verifier with stored salt and parameters |
| Returning "this account is locked" only for real accounts | Reveals account existence and lock status | Generic public responses and safe private support channels |
| Resetting all counters as soon as password matches before MFA | Breaks "login succeeded" semantics, confuses risk logic | Separate password-stage and full-auth-stage, throttle MFA independently |
| Holding DB transaction locks across hundreds of ms of KDF | Causes contention, latency, and throughput drops | Use short admission/reservations, run KDF outside long transactions |
| Escalating lockouts indefinitely without a cap | Few bad requests can cause prolonged outages | Enforce duration caps, safe recovery, and false-positive monitoring |
| Allowing self-unlock solely via email with no extra check | Unlock or recovery flow abused for account takeover | Use well-designed recovery mechanisms with dedicated rate limits |
| Assuming lockout protects DB hashes if leaked | Adversary cracks hashes offline without touching the API | Use Argon2id/scrypt/bcrypt/PBKDF2 with salts, proper cost, strong passwords, and leak controls |

## 15. Practical scenarios

**Scenario A — Attacker locks an executive's account.** A service locks for 24 hours immediately after 5 failures regardless of source. A bot makes 5 wrong guesses daily.

*Analysis:* The policy enables targeted account DoS. Re-evaluate hard locks, add source rate limits, backoff/step-up, duration caps, monitoring, and safe recovery; do not try to solve this simply by increasing the password KDF work factor.

**Scenario B — Password spraying across many accounts.** A bot tries one common password across thousands of usernames; each account sees only one failure and never hits the lock threshold.

*Analysis:* Per-account counters are insufficient. Detect cross-account probing, enforce source limits and risk signals; MFA, breached-password checks, and unique passwords remain vital.

**Scenario C — Two instances process concurrently near the threshold.** A and B both read `failure_count=4`, both invoke Argon2id, and both write `5`.

*Analysis:* Handle lost updates and in-flight requests with shared state, atomic updates/reservations, timeouts, and concurrency caps. KDFs must be budgeted for RAM since concurrent invocations multiply memory consumption.

**Scenario D — Lockout has not expired, yet the user requests a password reset.** Password reset clears all lock state via a link with unlimited retries.

*Analysis:* Reset/unlock flows must verify ownership, secure tokens, enforce rate limits, and audit events. How counters/locks clear after recovery must follow explicit policy; never let unverified emails or weak links become a bypass.

**Scenario E — A login fails due to database timeout.** Code catches all exceptions as wrong passwords, increments the counter, and locks the user out.

*Analysis:* Infrastructure outages do not prove wrong passwords. Classify `WRONG_PASSWORD`, `INVALID_RECORD`, `INFRA_FAILURE`, `RATE_LIMITED`, define which increment thresholds, return generic public responses, and observe internally.

**Scenario F — Distinguishing existing users via lock status.** The API returns 429 with lock duration for valid accounts, whereas non-existent usernames always return 401 immediately.

*Analysis:* These differences enable account enumeration. Design consistent responses and timing within your threat model, remembering resource budgets if using dummy KDFs.

### Account lockout implementation checklist

- [ ] Distinguish offline guessing from online guessing; lockout does not replace password KDFs.
- [ ] Enforce multi-layered rate limits, not just a single account counter or single IP address.
- [ ] Clearly define threshold, observation window, lock duration, reset rules, and recovery conditions.
- [ ] Assess **targeted lockout DoS** risk before adopting hard or permanent locks.
- [ ] Count only authentication failures per policy; never count parser, database, or KDF errors as wrong passwords.
- [ ] Store state in a shared store; make check/increment/lock and KDF reservations concurrency-safe.
- [ ] Cap concurrent KDFs, timeouts, and queues; avoid holding DB transactions open across KDF execution.
- [ ] Verify with stored hash/salt/cost; rehash with a new salt only after password match.
- [ ] Manage password stage, MFA, and session issuance separately.
- [ ] Mitigate account enumeration via response text, HTTP status, timing, and side effects.
- [ ] Unlock/recover through authenticated mechanisms with rate limits and audits; avoid notification spam.
- [ ] Never log passwords, hash records, OTPs, reset tokens, or other secrets.
- [ ] Monitor false positives, lock rates, login latency, and targeted accounts.
- [ ] Test boundary timestamps, race conditions, distributed nodes, store outages, password spraying, and lockout DoS.

## 16. Key takeaways

**Account lockout after failed logins** slows down password guessing **through the login system**, yet can be abused to deny access to legitimate users. Good design therefore defines precisely **which failures count, over what window, how long locks last, how state updates, and how unlocking works**, while combining rate limits, delays, step-up authentication, and distributed-behavior detection.

Password hashing and account lockout protect different surfaces: **Argon2id, scrypt, bcrypt, and PBKDF2** with salts and proper work factors raise attack costs on exposed hashes; **rate limits, lockouts, and MFA** protect the online login path. Combining them with atomic state, concurrent KDF bounds, non-enumerating responses, monitoring, and secure session management produces a resilient login system.

### References

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login throttling, account lockout, generic error responses, and related risks.
- OWASP, [Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — multi-layered defense against credential stuffing and password spraying.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, Argon2id, bcrypt, scrypt, PBKDF2, and hash upgrades.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — throttling authentication attempts, secret protection, and authenticator management.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — logging security events and avoiding sensitive data leaks.
