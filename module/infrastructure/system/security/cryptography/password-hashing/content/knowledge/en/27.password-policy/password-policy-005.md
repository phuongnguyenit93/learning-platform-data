# Account lockout rules: stopping password guessing without locking out legitimate users

In an authentication system, an adversary may send many candidate passwords to the same account to gain unauthorized access. An **account lockout policy** restricts further attempts after a series of failures. For example, a service may temporarily pause password verification for an account for a set duration after repeated wrong entries.

However, locking accounts too aggressively creates a **denial-of-service (DoS) vector**: an attacker who merely knows a victim's email can deliberately enter wrong passwords repeatedly and block the legitimate owner from signing in. If lockout responses differ from non-existent account responses, the policy can also inadvertently assist **account enumeration**.

Within the password hashing module, effective defense combines **unguessable passwords**, unique random salts, purpose-built algorithms such as **Argon2id**, scrypt, bcrypt, or PBKDF2 with tuned costs, **online attempt limits**, MFA, and session protection. Account lockout addresses only the **online login path**; it **cannot** stop an attacker who already obtained a hash dump from guessing offline on their own hardware.

This lesson guides designing time-bounded account lockout rules, choosing counted units and failure events, preventing abuse, handling multiple replicas, integrating with password verification, supporting safe unlocking, and measuring legitimate-user impact.

## 1. How does account lockout differ from rate limiting and administrative locks?

These mechanisms often coexist, so their names must not be conflated:

| Mechanism | Primary target | Example action | Purpose |
| --- | --- | --- | --- |
| **Rate limiting** | IP, source, identifier, device, API route, or global system | Return 429 or delay requests exceeding budget | Limit request rate and processing cost |
| **Temporary account lockout** | Authentication attempt state of one account | Pause further password attempts for a short window | Slow down per-account password guessing |
| **Progressive backoff** | Authentication flow showing anomalies | Increase wait time with consecutive failures | Raise cost of repeated guessing without long hard locks |
| **Step-up authentication** | Risky request or session | Require an additional enrolled factor | Increase assurance before granting access |
| **Administrative/risk suspension** | Account access privileges | Suspend pending investigation | Incident handling or account policy; not mere wrong-password counting |
| **Session revocation** | Sessions, refresh tokens, devices | Invalidate session tokens | Block continued use of older sessions |

**Account lockout is not "locking the password hash".** The password verifier remains stored with its original salt and parameters, while the system declines or defers opportunities to evaluate that verifier. Once cooldown expires or recovery completes, the app must still verify the password properly.

Sound policies combine **per-source and per-identifier rate limits**, bounded KDF queues, abuse detection, and **short cooldowns** rather than a single prolonged hard lock after a few errors.

## 2. Threat model and trade-offs

Practical scenarios:

| Scenario | Benefit of lockout | Risk if poorly designed |
| --- | --- | --- |
| Adversary tries many passwords on one account | Blocks consecutive guess bursts | Adversary intentionally locks out the victim's account |
| Credential stuffing across many accounts | Per-account limits curb repeated tries on one target | Each account sees only one guess, so per-account lockout alone is insufficient |
| Password spraying | Can catch accounts receiving repeated guesses | Each account gets few tries, evading a single counter |
| User forgets their password | Cooldown limits guessing | Legitimate user gets stuck and floods support |
| Users on VPNs or shared networks | Multi-signal correlation limits aggregate load | IP-only limits lock out many unrelated users |
| Bots send many non-existent usernames | Protects lookup and dummy verifier load | Creating unbounded state for arbitrary strings exhausts memory |
| DB or secret manager outage | Not evidence of wrong passwords | Counting outages as wrong passwords locks out masses of users |

**The goal is not "lock for a long time after a few mistakes".** The goal is curbing an adversary's guessing budget while preserving **reasonable availability for legitimate users**, limiting third-party-induced lockouts, and protecting auth service resources.

### Lockout does not protect against offline cracking

Once attackers obtain Argon2id/bcrypt/scrypt/PBKDF2 hashes and salts, they do not call the login API to test guesses; lockout counters never see that traffic. Offline resistance still depends on password strength, **appropriately costed password hashing**, unique salts, and protecting databases and backups.

Conversely, relying solely on slow hashes without login limits leaves servers open to **online brute force and CPU/RAM DoS**. Both defense layers must be engineered together.

## 3. What parameters does an account lockout rule need?

A baseline policy typically defines:

| Parameter | Meaning | Question to settle |
| --- | --- | --- |
| **Failure threshold** | Number of failures before triggering cooldown | How many failures, and at what granularity? |
| **Observation window** | Interval over which failures accumulate | Sliding window or consecutive counter? |
| **Cooldown duration** | Duration further attempts are paused | Long enough to slow attacks without stranding users? |
| **Counting rule** | Which events count as failures | Are wrong passwords, wrong MFA, validation errors, and system errors separated? |
| **Scope/key** | Buckets keyed by account, source, device, or composite | How to reduce shared-IP FPs and attacker-induced lockouts? |
| **Reset/decay** | When counters clear or decay | Does password success clear password failure count? |
| **Unlock path** | How the owner legitimately recovers | Cooldown expiry, MFA, recovery flow, or support? |
| **Concurrency semantics** | How simultaneous requests are counted and checked | Can races exceed the threshold? |
| **Response policy** | HTTP status, error payload, and Retry-After | Does it leak account existence or lockout state? |
| **Observability** | Logs, metrics, and alerts | Can false positives, abuse, and infra outages be distinguished? |

**Purely illustrative** example: "If 5 password failures occur within 15 minutes for the same account, pause further attempts for 5 minutes." The numbers **5/15/5 are not universal security recommendations**. Actual thresholds depend on threat model, applicable requirements, user volume, password KDF cost, support capacity, and testing.

### What counts as a failure?

Counting every HTTP error response as a "wrong login" easily locks out users unnecessarily:

- **Count per policy:** an actual password verification mismatch after passing input validation and admission checks.
- **Do not count as wrong password:** DB timeouts, secret manager failing to supply pepper, corrupted hashes, KDF library failures, or verification overload.
- **Do not mix:** wrong MFA codes into password failure counters when MFA has its own attempt budget.
- **Do not double-count:** network retries, duplicate worker deliveries, or replayed callbacks must not inflate counters beyond policy rules.
- **Do not accumulate forever:** old failures must expire or decay per policy.

Requests rejected **before running the KDF** because the account is already in cooldown are not fresh verified password mismatches. You can record a "lockout-hit" event for abuse tracking without endlessly extending cooldown on every extra incoming request.

## 4. Counting by account, IP, or device?

No single bucket key addresses every attack pattern:

| Limit key | Pros | Cons |
| --- | --- | --- |
| **Internal Account ID** | Tracks attempts aimed at a specific account | Adversary knowing the identifier can deliberately lock the account |
| **Normalized identifier** | Evaluable before DB lookup | Must prevent unbounded state growth and account enumeration |
| **IP / source prefix** | Easy to block high-volume sources | NAT/CGNAT, VPNs, shared proxies cause false positives |
| **Device/session signal** | Partially distinguishes clients behind one source | Spoofable/mutable; devices can be shared |
| **Account × source** | Stops one source hammering one account | Distributed IPs can evade per-pair limits |
| **Global/service quota** | Protects total RAM/CPU and workers | Can degrade availability during legitimate traffic spikes |

**Recommended architectural stance:** never rely on a **single hard per-account lockout threshold** as the sole defense. Combine independent rate-limiting signals, behavioral analysis, and KDF capacity bounds. A single "unknown source" signal should not indefinitely suspend someone else's account.

Before resolving an account ID, keying buckets on raw client-supplied email strings can be abused to allocate millions of state entries. Enforce global quotas, TTLs, and memory caps. When pseudonymizing identifiers, consider keyed HMAC with protected keys and consistent normalization; never store raw emails or passwords casually just for counting.

### One IP does not equal one user

On corporate networks or CGNAT, hundreds of legitimate users share one public IP. If 5 distinct people mistype once and the IP locks, that is a **source false positive**. Measure impact by user cohort and avoid letting one user's typo lock out hundreds of peers.

Never trust client-supplied `X-Forwarded-For` headers directly. Use forwarded metadata only from explicitly configured trusted proxies; otherwise adversaries can spoof their bucket keys freely.

## 5. State model: active, cooldown, and recovery

A clean model:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> ACTIVE: Wrong password below threshold
    ACTIVE --> COOLDOWN: Failure threshold reached in window
    COOLDOWN --> ACTIVE: Cooldown expired
    ACTIVE --> ACTIVE: Valid password, clear password failures
    COOLDOWN --> RECOVERY: Authorized recovery flow
    RECOVERY --> ACTIVE: Recovery verified
    RECOVERY --> COOLDOWN: Insufficient proof
```

This tracks **password-attempt acceptance state**, not the entire account state. An account may simultaneously require MFA, be suspended for fraud investigation, or have revoked sessions. Cooldown expiration **does not clear** other restrictions.

### Notable transition rules

1. In `ACTIVE`, a wrong password is recorded within the counting window.
2. Upon reaching the threshold, transition to `COOLDOWN` until a specific timestamp.
3. During cooldown, disallow attempts on that auth path and **do not extend indefinitely** on new incoming requests.
4. When cooldown ends, allow retries under the fresh budget or configured decay rule.
5. When the password **verifies successfully**, clear **password-step** failure counters; the account must still satisfy MFA and remaining access checks.
6. On system outages, do not increment password failure counts.
7. Recovery flows must never let strangers "unlock" someone else's account merely by submitting an email or clicking an unprotected link.

**Every transition must ensure simultaneous requests cannot race past thresholds.** That requires atomic operations in shared state, not per-replica in-memory variables.

## 6. Counting windows: consecutive, fixed, sliding, and decay

A "lock after 5 failures" rule must specify **which 5 failures**.

| Approach | How it works | Trade-off |
| --- | --- | --- |
| **Consecutive failures** | Counts consecutive wrong tries, typically cleared on match | Simple, but ignores elapsed time; stale mistakes linger |
| **Fixed window** | Counts within fixed calendar buckets | Simple, though boundary bursts can double-spend budget |
| **Sliding window** | Counts failures looking backward from current time | Matches "N times in T minutes" accurately; higher state cost |
| **Leaky/token bucket** | Budget refills gradually over time | Fits attempt pacing; distinct from stateful lockout |
| **Progressive cooldown** | Wait time grows across repeated abuse cycles | Slows persistent attacks, but amplifies DoS if unbounded |

For example, a 15-minute sliding window must prune failures older than 15 minutes relative to evaluation time. A typo from yesterday should not lock a user out today if policy considers only the past 15 minutes.

When using **progressive backoff**, impose a maximum cap, decay severity after quiet periods, and define clear recovery paths. Never allow an adversary to maintain a permanent lock with occasional wrong guesses against a known account.

### Does password success clear MFA failure counters?

**It should not.** Each factor has its own threat model and attempt budget: wrong passwords, wrong OTPs, and recovery code attempts must be bounded independently. A valid password can reset password failure counts, yet **never grants a full session until MFA succeeds** and never automatically resets active MFA limits.

## 7. Soft lockout vs. hard lockout

Options from least to most intrusive:

- **Alert and observe:** log safe metrics/alerts after a few failures without restricting attempts.
- **Short delay or backoff:** slow guessing in a controlled way; avoid blocking synchronous threads/workers with unbounded `sleep()`.
- **Additional challenge:** apply when risk justifies, with anti-abuse controls and accessibility compatibility.
- **Temporary cooldown:** skip password verification for a bounded period.
- **Administrative lock or mandatory recovery:** reserved for severe evidence, never triggered lightly by a few unverified wrong passwords.

An **indefinite hard lock** from mere wrong passwords harms legitimate users and creates an attractive DoS target. High-sensitivity services needing stricter controls must pair them with audited identity verification and support workflows.

**Soft locks still need anti-abuse guards.** If cooldown lasts only seconds, bots can pace guesses to stay under it; evaluate total daily attempt budgets, layered rate limits, and distributed detection.

## 8. Account enumeration: lockout state must not leak externally

Suppose the same wrong password yields:

```text
Non-existent Email A  ->  "Account not found"
Existing Email B      ->  "Wrong password"
Locked Email C        ->  "Account locked for 12 minutes"
```

Adversaries can probe email lists to learn which accounts exist and which are actively targeted. **Wording, HTTP status, JSON structure, headers, cookies, CAPTCHAs, and timing** are all observable signals.

A safer external strategy **keeps unaccepted credential responses uniform**, for instance:

> Unable to sign in. Please check your credentials or try again later.

For requests rate-limited by **source/global rules** that apply equally to valid and invalid identifiers, `429 Too Many Requests` with `Retry-After` can fit. However, if **only real accounts get locked** and return 429 while non-existent ones return 401, HTTP status still leaks existence.

**No single HTTP status choice fits every architecture.** Design a response matrix against the threat model, ensure sensitive branches behave equivalently, and test all side channels.

### Timing differences from skipping KDF during cooldown

Accounts in cooldown are often rejected **before running the KDF** to save resources. Unlocked accounts may run Argon2id and take longer, creating a timing signal about state.

Information leakage can be reduced via uniform paths, dummy verifiers in select cases, and well-designed responses—yet **you cannot simultaneously claim "every request runs identical KDF work" and "cooldown saves resources by skipping KDF"**. Weigh the trade-off, layer rate limits, and test statistically rather than masking differences with fixed `sleep()` calls.

## 9. Password hashing and DoS defense alongside lockout

Password hashing is **intentionally slow**. With Argon2id at an illustrative `memory_cost=65536` KiB, one KDF call uses roughly **64 MiB** of configured memory. Concurrent requests multiply memory demand rapidly.

Illustrative example:

\[
12 \times 64\ \mathrm{MiB} = 768\ \mathrm{MiB}
\]

This is not even the process's **peak RSS**, which also includes runtime, threads, request buffers, libraries, and DB pools. If limits apply solely per account, an adversary can spray guesses across many accounts to trigger massive concurrent KDF calls without tripping any single account's threshold.

Combine:

1. **Pre-KDF admission control:** check request size/format, source rate limits, and global quotas.
2. **Time-bounded account cooldown:** curb repeated guessing against one account.
3. **KDF concurrency limits:** semaphores/bounded worker pools across the deployment.
4. **Bounded queues, timeouts, and overload classification:** never queue waiting slots indefinitely.
5. **Monitor p95/p99, peak RSS, CPU throttling, 429/503:** detect load spikes or misconfigured policies.
6. **Dedicated hashing with unique salts:** regardless of lockout effectiveness, never abandon Argon2id/scrypt/bcrypt/PBKDF2 for fast direct SHA-256.

**Rate limiting and lockout defend online paths; password hashing defends offline paths.** If one layer is bypassed, the other must still hold.

## 10. Multi-replica deployments: accurate counting and atomic transitions

In-memory counters inside individual pods fail: request 1 hits pod A, request 2 hits pod B, and each assumes zero prior errors. Conversely, concurrent failures on one account can read `count=4` simultaneously and both write `count=5`, losing counts.

Multi-server deployments require a **shared state store** or distributed coordinator ensuring required consistency—such as a transactional DB, Redis with atomic ops/scripts, or a dedicated limiter service. Specify clearly:

- **Lockout scope:** per internal account ID or defined bucket key.
- **Atomicity:** checking eligibility, recording failure, and entering cooldown without unintended races.
- **Clocks and TTLs:** use a reliable/consistent time source; never compare monotonic clocks across hosts.
- **Concurrent requests:** multiple verifications could run in parallel before hitting the threshold; bound *in-flight attempts* or reserve per-account slots.
- **Crash recovery:** a reservation must not wedge an account forever; use lease expiry, fencing/versioning, and proper cleanup.
- **State-store outages:** make an explicit risk-assessed fail-open/fail-closed decision rather than silently dropping all limits.

### Two-phase pattern instead of holding DB transactions during Argon2id

An architecture can split into phases:

**Phase A — Reserve:** atomic operation checking cooldown and in-flight attempt budget. If allowed, issue a time-bounded **attempt ID/lease** marking the slot.

**Phase B — Verify:** run the KDF **outside long-held DB lock transactions**; distinguish mismatch from technical errors.

**Phase C — Settle:** atomic operation keyed by attempt ID releasing the slot and recording exactly one outcome. On mismatch, update the failure window and cooldown; on match, clear password failures per policy; on KDF error, do not increment wrong-password counts.

```mermaid
flowchart TD
    A[Login request] --> B[IP/source rate limits and input validation]
    B --> C[Lookup account and select policy]
    C --> D{Atomically reserve slot and check cooldown}
    D -->|Restricted| E[Generic response per policy]
    D -->|Permitted| F[Verify password via KDF outside transaction]
    F --> G{Result}
    G -->|Wrong password| H[Atomic settle: increment failures, maybe cooldown]
    G -->|Valid password| I[Atomic settle: clear password failures]
    G -->|KDF/DB/KMS error| J[Atomic settle: do not count failure, report unavailable]
    H --> E
    I --> K[Continue MFA and session authorization]
    J --> L[503 or generic service error]
```

**Event replay protection:** each attempt ID may settle only once. If a worker retries sending the same failure event, it must not double-count. Distributed systems must guard both DB writes and async event paths.

**Never hold `SELECT ... FOR UPDATE` open while running Argon2id**, because KDF execution takes significant time and drives lock contention. Reservation/leasing handles concurrency safely without long row locks, provided contention tests and crash-recovery logic exist.

## 11. Python: sliding-window cooldown model

The example below uses the **Python standard library** to model: 5 failures in 15 minutes trigger a 5-minute cooldown. These values are **illustrative data**, not recommended production thresholds. This code is for learning and testing **within a single process**, without distributed state.

To limit races in the demo, each account allows only **one in-flight attempt**. `threading.Lock` protects only brief state updates and is **never held while calling Argon2id**.

```python
from collections import deque
from dataclasses import dataclass, field
from threading import Lock

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60
COOLDOWN_SECONDS = 5 * 60


@dataclass
class LockState:
    failed_at: deque[float] = field(default_factory=deque)
    locked_until: float = 0.0
    in_flight: bool = False


class TemporaryLockout:
    def __init__(self):
        self._mutex = Lock()
        self._states: dict[str, LockState] = {}

    @staticmethod
    def _prune(state: LockState, now: float) -> None:
        while (
            state.failed_at
            and now - state.failed_at[0] >= WINDOW_SECONDS
        ):
            state.failed_at.popleft()

    def begin(self, account_id: str, now: float) -> bool:
        # Call with resolved account ID; never key directly on
        # unverified emails creating unbounded state.
        with self._mutex:
            state = self._states.setdefault(account_id, LockState())
            self._prune(state, now)
            if state.in_flight or now < state.locked_until:
                return False
            state.in_flight = True
            return True

    def finish(
        self,
        account_id: str,
        password_matches: bool | None,
        now: float,
    ) -> None:
        # None = backend error/cancelled attempt; do not count as wrong password.
        with self._mutex:
            state = self._states[account_id]
            if not state.in_flight:
                raise ValueError("Attempt was not reserved")
            state.in_flight = False

            if password_matches is None:
                return
            if password_matches:
                state.failed_at.clear()
                state.locked_until = 0.0
                return

            self._prune(state, now)
            state.failed_at.append(now)
            if len(state.failed_at) >= MAX_FAILURES:
                state.locked_until = now + COOLDOWN_SECONDS
                state.failed_at.clear()


# Logic test with simulated clock; no real wall-clock wait needed.
policy = TemporaryLockout()
for second in (0.0, 1.0, 2.0, 3.0, 4.0):
    assert policy.begin("test-account-1", second)
    policy.finish("test-account-1", False, second)

assert not policy.begin("test-account-1", 5.0)
assert policy.begin("test-account-1", 305.0)
policy.finish("test-account-1", True, 305.0)
assert policy.begin("test-account-1", 306.0)
policy.finish("test-account-1", None, 306.0)

# System errors do not create failed password attempts.
assert policy.begin("test-account-2", 0.0)
policy.finish("test-account-2", None, 0.0)
assert policy.begin("test-account-2", 1.0)
policy.finish("test-account-2", True, 1.0)
```

### Understanding the example's limitations

- `now` shares one timeline **within the test process**. Real single-node apps can use `time.monotonic()` for local state. Distributed or persistent implementations must use consistent time/TTL management fitting the state store; never copy monotonic timestamps across machines.
- The `_states` dictionary **has no TTL or cleanup**, making it suitable only for bounded-account demos. Production needs capacity limits, policy eviction, and monitoring.
- If a worker crashes after `begin()`, `in_flight` stays stuck; production requires **lease expiry** and fenced handling of late responses.
- Allowing only one attempt per account at a time could stall real users if an attacker holds the slot. Pair with admission/rate limits and threat-model prioritization.
- `finish()` records only **password verification** results. MFA, session issuance, disabled accounts, and recovery are separate states.
- The demo omits anti-enumeration protocols, API/DB/KMS, HTTP auth, account recovery, and real password hashes; those belong to the integration layer.

## 12. Python: integrating with Argon2id verification

The next snippet **uses `TemporaryLockout` from Section 11**. It shows distinguishing **password mismatch** from **verification inability** while keeping public unaccepted responses generic.

```python
import secrets
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class Account:
    account_id: str
    stored_hash: str
    login_allowed: bool


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB, e.g. 64 MiB; requires real benchmarking
    time_cost=3,
    parallelism=1,
)

DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))
MAX_PASSWORD_BYTES = 1024


def verify_password_step(
    account: Account | None,
    candidate: str,
    lockout: TemporaryLockout,
    now: float,
) -> str:
    # API layer must enforce source rate limits and total KDF
    # concurrency limits before invoking this function.
    if not isinstance(candidate, str):
        return "INVALID_REQUEST"
    if len(candidate.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return "INVALID_REQUEST"

    if account is None:
        # Run a valid dummy verifier so missing accounts don't return
        # instantly; never grant access from dummy verification.
        try:
            hasher.verify(DUMMY_HASH, candidate)
        except VerifyMismatchError:
            pass
        except (InvalidHashError, VerificationError):
            return "AUTH_UNAVAILABLE"
        return "AUTH_FAILED"

    if not lockout.begin(account.account_id, now):
        # Public response does not confirm account existence/lockout.
        return "AUTH_FAILED"

    matched: bool | None = None
    try:
        try:
            matched = hasher.verify(account.stored_hash, candidate)
        except VerifyMismatchError:
            matched = False
        except (InvalidHashError, VerificationError):
            return "AUTH_UNAVAILABLE"

        # Matching password only advances the flow; never issue a session
        # if policy requires MFA or the account is disallowed from signing in.
        if matched and account.login_allowed:
            return "PASSWORD_OK"
        return "AUTH_FAILED"
    finally:
        # None = unexpected library error; never falsely lock out account.
        lockout.finish(account.account_id, matched, now)


test_guard = TemporaryLockout()
test_account = Account(
    account_id="acct-test",
    stored_hash=hasher.hash("Passphrase kiểm thử có dấu"),
    login_allowed=True,
)

assert verify_password_step(
    test_account, "Passphrase kiểm thử có dấu", test_guard, 10.0
) == "PASSWORD_OK"
assert verify_password_step(
    test_account, "Sai mật khẩu", test_guard, 11.0
) == "AUTH_FAILED"
assert verify_password_step(
    None, "Sai mật khẩu", test_guard, 12.0
) == "AUTH_FAILED"
```

**Integration limits:** this is a teaching model, not a production endpoint. `PasswordHasher` handles salts inside the verifier string; Argon2id parameters are illustrative. Production needs Unicode normalization aligned with stored records, account authorization, shared state protection, and worker recovery. Even after `PASSWORD_OK`, MFA/risk checks and session issuance must still execute per policy.

**The missing-account dummy verifier does not guarantee absolute timing-side-channel immunity.** Cooldown accounts in the example skip KDF and thus respond faster. Legacy records also carry varying KDF parameters. Evaluate all response paths, sample under load, and balance timing concealment against resource protection.

In production, never accept `now` from clients, never trust client-chosen account IDs for authorization, and never use `DUMMY_HASH` to lock accounts. KDF error or unavailable-pepper states must trigger safe operational alerts instead of incrementing password-failure counts.

## 13. Recovery when legitimate users get locked out

Policies cannot provide only **locks**; they must provide trustworthy **recovery**:

| Recovery method | When appropriate | What must be controlled |
| --- | --- | --- |
| **Wait for cooldown** | Temporary wrong-password lockout | Never extend infinitely on incoming requests; show generic guidance |
| **Password change/reset** | User forgot password or suspects compromise | CSPRNG short-lived single-use recovery token, anti-enumeration |
| **Registered backup verification** | Account has appropriate assurance level | Never let outsiders use a weak factor to bypass strong ones |
| **Manual support** | Self-service channels unusable | Audited identity verification and authority checks to resist social engineering |
| **Incident response** | Account takeover or fraud detected | Revoke sessions/tokens per policy, restrict privileges, notify owner |

**A "forgot password" request must not clear lockout simply because the sender knows the email.** Otherwise adversaries can endlessly reset counters without proving ownership. Conversely, forcing victims to call support whenever strangers enter wrong passwords turns the policy into a DoS tool.

### Does resetting the password unlock the account?

After a **completed, fully verified reset flow**, the system can reset password failure counters per policy while revoking old sessions as needed and notifying of the security event. However, **never strip MFA, administrative suspensions, or fraud holds** merely because the password changed.

Recovery tokens must be independent of password hashes: high-entropy random tokens can be stored as secure digests, while new passwords still require Argon2id/scrypt/bcrypt/PBKDF2 with unique salts and proper work factors. The two secrets follow different rules.

## 14. API responses and user experience

When a login attempt is rejected, external responses must be **helpful enough without disclosing private account state**.

| Internal reason | Appropriate external response | Operational logging |
| --- | --- | --- |
| Account does not exist | Generic login error | Optional dummy verifier per threat model |
| Password mismatch | **Same** generic login error | Record failed password attempt |
| Account in cooldown | Generic/limited response per non-enumerating API contract | Record lockout-hit; do not extend cooldown |
| Source/service rate limit | 429 and retry guidance per design | Record rule/version, aggregate by source |
| Password KDF or DB unavailable | Temporary service error, e.g. 503 | **Do not count** as wrong password |
| Pepper in secret manager unreachable | Temporary service error, fail-closed | Never drop pepper for "temporary login" |
| Valid password, MFA pending | Advance to restricted MFA step | Never issue full session/token |

Generic JSON response example:

```json
{
  "code": "AUTH_FAILED",
  "message": "Unable to sign in. Please check your credentials or try again later.",
  "request_id": "req_demo_78"
}
```

Example for non-enumerating source rate limits:

```json
{
  "code": "TRY_LATER",
  "message": "Too many requests in a short period. Please try again later.",
  "request_id": "req_demo_79"
}
```

`TRY_LATER` can pair with HTTP `429` and `Retry-After` if applied uniformly; **never return 429 only for existing accounts and 401 for missing ones** if that creates an identity-disclosure channel. JSON shape, HTTP status, headers, cookies, and timing must be tested as one unified contract.

Never expose raw `locked_until`, internal user IDs, password hash algorithm names, stack traces, salts, or technical reasons to unauthenticated callers. Once properly authenticated, support UIs may display additional policy guidance.

## 15. Logging and measuring lockout false positives

Blocking lots of requests does not prove a policy is good if **legitimate users are locked out unfairly**. Measure both anti-abuse effectiveness and UX cost.

| Metric | Meaning |
| --- | --- |
| `password_mismatch_count` | Number of KDF verifications returning mismatch |
| `lockout_activated_count` | Times accounts entered cooldown under policy |
| `lockout_hit_count` | Requests hitting accounts already in cooldown (distinct from new password failures) |
| `unique_legitimate_users_affected` | Legitimate users impacted within a labeled dataset |
| `lockout_false_positive_rate` | False block rate on a labeled **benign** set |
| `time_to_recover` | How long legitimate users wait to finish authenticating |
| `account_unlock_support_tickets` | Support cost and real-world friction |
| `online_abuse_detection_rate` | Coverage against suspicious guessing activity |
| `auth_429_rate`, `auth_503_rate` | Separating rate limits from infrastructure failures |
| `active_kdf_operations`, `kdf_queue_wait_ms` | Detecting hashing overload |

**Never divide 429 responses by total requests and call it a false-positive rate.** Measuring FP requires knowing which requests were **genuinely legitimate**, which cannot be inferred from the block decision itself. Users locked out before entering a password also cannot produce a "login success" to prove they were benign; labeling only successful logins introduces **selection bias**.

Combine pre-labeled test accounts, verified support feedback, synthetic traffic, security reviews, and controlled sampling. Report **UNKNOWN** segments where evidence is lacking; track impact by **users** and **wait time**, not requests alone.

### Do not build a secret store inside observability

Never log entered passwords (even wrong ones), peppers, full password verifiers, session/refresh tokens, reset tokens, or raw login request bodies. Emails, IPs, and device fingerprints require access controls, purpose-bound retention, and proper pseudonymization; never apply a fast unsalted hash to guessable emails and assume complete anonymity.

A technical event may store `policy_version`, `rule_id`, `outcome`, `request_id`, cooldown status, and aggregated algorithm/cost families under appropriate permissions. Never attach individual account hash strings to logs.

## 16. Security and concurrency testing

| Test case | Expected result |
| --- | --- |
| Failures below threshold in window | Further tries allowed; true failures counted accurately |
| Threshold reached in sliding window | Cooldown activates once per rule |
| Very old failure outside window | Pruned from active counter |
| Requests during cooldown | KDF skipped per design, lock not extended endlessly |
| Cooldown expires | Retries permitted under defined budget |
| Valid password when MFA required | Password count cleared if policy allows; full session **not** issued |
| Wrong MFA code | Counted against MFA budget, not mixed into password failures |
| DB/pepper/KDF failure | No false failure recorded, no fail-open |
| Non-existent account | Non-enumerating response, controlled dummy verifier/timing |
| Locked account vs. missing account | Test HTTP status/body/headers/cookies/timing for enumeration |
| Parallel wrong attempts on one account | No race breaching quota; final state accurate |
| Worker crashes after reserving attempt | Lease expires, account does not stay stuck |
| Retried failure event recording | One attempt never increments twice |
| Two replicas sharing state | Observe consistent counts, TTLs, and cooldown status |
| Redis/DB state store unreachable | Fail-safe per policy with operational alerts |
| Shared NAT/CGNAT/VPN IP | Measure cohort false blocks; do not equate one IP = one user |
| Bot intentionally locks victim | Verify mitigation of lockout-induced DoS and recovery paths |
| Fully verified password reset | New verifier saved, counts reset per policy; other MFA stays intact |
| Load with high Argon2id memory cost | RAM and CPU stay bounded; queues, 429/503 classified cleanly |
| Inspect logs on 401/429/503 | Zero passwords, salts, peppers, tokens, or full hashes printed |

### Two test suites that must run separately

**Logic tests:** using simulated clocks and multiple threads, verify thresholds, windows, cooldowns, idempotency, and post-error state.

**Integration/load tests:** against real DB/Redis, multiple replicas, and real KDFs, verify concurrency, leases, TTLs, timing, outages, and actual RAM/CPU. Never rely solely on single-process `TemporaryLockout` unit tests to infer production safety.

When testing timing across existing vs. missing accounts, sample sufficiently in authorized environments using controlled test accounts and traffic. Avoid exposing personal info or running experiments on real customer accounts without proper basis.

## 17. Common design mistakes

| Mistake | Consequence | Better practice |
| --- | --- | --- |
| Permanent hard lock after a few wrong passwords | Attackers can lock out victim accounts | Time-bounded cooldowns, safe recovery, and risk evaluation |
| Extending cooldown on every incoming request | Permanent lock from steady bot traffic | Separate lockout-hits from password mismatches; clear extension rules |
| Treating every 401/503 as "wrong password" | Backend failures cause mass lockouts | Count only verified password mismatches; classify unavailable errors |
| Merging password and OTP counters | Wrong OTP locks password or vice versa | Budget each authentication factor independently |
| Limiting solely by IP | False blocks on NAT/VPN/CGNAT; distributed bots bypass | Layer multiple signals and measure cohort FPs |
| Limiting solely by account | Password spraying across accounts slips through; victim DoS | Combine source/global quotas and abuse detection |
| Trusting client-supplied `X-Forwarded-For` | Bucket spoofing, broken enforcement | Trust only configured proxies |
| Local RAM counters across multiple pods | Each pod counts separately, exceeding limits | Shared atomic state store |
| Holding DB row locks during KDF | Lock contention, queueing, DoS risk | Reserve/settle pattern; run KDF outside long transactions |
| Ignoring worker crashes while `in_flight` | Account wedged indefinitely | Lease TTLs, fencing, and safe cleanup |
| Returning "Account locked" only for real accounts | Account enumeration | Error codes/responses that conceal existence |
| Adding fixed `sleep()` to mask timing | Fails against statistical analysis, ties up connections | Minimize branch divergence and benchmark multi-sample timings |
| Lowering Argon2id cost to ease lock congestion | Weakens offline guessing defense | Capacity planning and KDF concurrency bounds |
| Reset-token email auto-unlocks before verification | Adversary only needs email to clear lockouts | Mutate state only after verified recovery |
| Unlocking strips MFA simultaneously | Removes secondary protection | Separate MFA recovery, no automatic bypass |
| Counting only lock events without measuring affected users | Hides false positives and support pain | Measure benign-user impact, recovery time, and abuse recall |

## 18. Case exercises

### Scenario A — Third-party account lockout

A user with a public email is targeted by bots submitting wrong passwords continuously, locking the account for 24 hours. The next day the bots repeat it.

**Question:** What risk did the policy itself create?

**Suggested answer:** **Attacker-induced lockout DoS**. Enforce per-source limits, bounded/capped cooldowns, no infinite lock extensions, reliable recovery paths, and risk rules not easily manipulated by outsiders.

### Scenario B — Pepper outage triggers mass lockouts

The secret manager fails to supply the pepper. The service returns "wrong password" and increments failed-login counters for every request.

**Question:** What must be fixed?

**Suggested answer:** There is no evidence of a password mismatch; classify this as **AUTH_UNAVAILABLE**, do not increment password failures, never drop the pepper, and never allow logins through.

### Scenario C — Inconsistent counters

Three replicas keep wrong-password counts in local RAM; bots rotate requests across all three and stay under the threshold repeatedly.

**Question:** What is the architectural fix?

**Suggested answer:** Use a shared state store or limiter service supporting atomic operations; validate concurrency and TTLs rather than relying on unsynchronized local counters.

### Scenario D — Password succeeds without MFA

A user enters the correct password after four wrong tries; the system clears the password counter and immediately issues a full access token even though MFA is mandatory.

**Question:** Where is the bug?

**Suggested answer:** Clearing the password counter may satisfy the password-factor rule, but **issuing a session before MFA completes is a critical flaw**. Factors and attempt limits must be enforced separately.

### Scenario E — Responses leak account state

Missing emails return `401`; existing accounts in cooldown return `429` plus the exact remaining lock time. Both display "Login failed" in the text.

**Question:** Is unifying only the message string enough?

**Suggested answer:** No. HTTP status, `Retry-After`, and timing still expose account state. Design a non-distinguishing response matrix and test every side channel.

### Scenario F — Shared network causes false lockouts

Hundreds of employees at an enterprise share one public IP. The IP limiter locks everyone out after typos from a handful of people.

**Question:** How do you reduce FPs without dropping defenses?

**Suggested answer:** Combine account, source, device, and service-quota signals; measure by user and NAT cohort while preserving anti-spraying/brute-force guardrails and KDF resource bounds.

### Scenario G — Retries double-count failures

A worker verifies a wrong password and emits a failure event, misses the acknowledgment, and resends it—incrementing the counter twice.

**Question:** What needs to change?

**Suggested answer:** Use **attempt IDs and idempotent settlement**, ensuring each verification increments at most once. Test network errors, retries, and multi-replica concurrency.

### Scenario H — Lockout cannot defend against a hash dump

The password verifier database leaks. Operations extends lockout duration from minutes to days and claims offline brute force is now blocked.

**Question:** Why is that conclusion wrong?

**Suggested answer:** Adversaries holding hashes test candidates on their own hardware without touching the API; lockout never runs. Defenses require DB/backup protection, purpose-built password KDFs, salts, work factors, strong passwords, and incident response.

## 19. Account lockout implementation checklist

1. **Define the threat model:** stop online brute force, password spraying, and KDF-triggered DoS—never confuse with offline hash defense.
2. **Define countable events:** only genuine password-verification mismatches; exclude 503s, backend timeouts, and pepper errors.
3. **Set thresholds, windows, cooldowns:** document units, boundaries, and decay/reset; benchmark rather than treating arbitrary numbers as standards.
4. **Mitigate attacker-induced lockouts:** avoid infinite locks triggered by outsiders sending wrong passwords; maintain trustworthy recovery paths.
5. **Layer limits:** combine account/source/global quotas; never equate one IP with one user.
6. **Ensure atomic state:** reserve/settle, attempt IDs, idempotency, leases/fencing, and multi-replica synchronization.
7. **Keep DB locks out of KDFs:** bound concurrent Argon2id/scrypt/bcrypt/PBKDF2 runs, queue waits, and RAM.
8. **Prevent identity disclosure:** status/body/headers/timing must not confirm account existence or lockout status to unauthenticated callers.
9. **Isolate factors:** password failures do not clear MFA limits; a matching password does not finish login.
10. **Verified recovery:** secure random tokens, audited support procedures, never automatically disable MFA or admin locks.
11. **Preserve password hashing strength:** maintain unique random salts, proper work factors, and versioned verifiers.
12. **Keep secrets out of logs:** never log passwords, salts, peppers, full verifiers, OTPs, or session/reset tokens.
13. **Measure FPs and blocking effectiveness:** track request-level, user-level, time-to-recover, prevented abuse, and NAT/VPN/CGNAT cohorts.
14. **Test races and failures:** pod crashes, state-store disconnects, event replays, parallel requests, and clock skew.
15. **Staged rollout:** shadow mode where appropriate, canary, watch p95/p99 and 401/429/503, and verify rollback.
16. **Periodic review:** tune for KDF capacity, user behavior, security requirements, and emerging attack patterns.

**A good account lockout policy does not merely count wrong passwords—it knows when to stop counting, how soon retries should resume, and how legitimate users recover.** Prioritize time-bounded cooldowns, layered rate limiting, atomic state, non-enumerating responses, and false-positive monitoring. Pair these controls with **Argon2id or dedicated password hashing using unique salts, suitable costs, MFA, and session protection**, so the service resists online guessing without turning into a lockout weapon against its own users.