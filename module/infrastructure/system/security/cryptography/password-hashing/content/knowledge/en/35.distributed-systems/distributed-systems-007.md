# Distributed Limit Synchronization in Password Authentication Systems

## 1. The Problem: One Account, Many Servers, One Protective Limit

**Distributed limit synchronization** is how multiple components of a system jointly enforce **a single limit policy** on a subject or resource, even when requests are handled across many processes, servers, geographic regions, or autoscaled instances.

In an authentication system, this is not merely capping HTTP requests. An account can receive password guesses across many replicas; each guess can invoke CPU/RAM-heavy **Argon2id, bcrypt, scrypt, or PBKDF2**. After a password matches, a short TOTP code can be guessed concurrently across multiple nodes. A recovery code is strictly single-use, yet two requests in two regions may arrive nearly simultaneously. If each node counts or decides independently, limits can **multiply with the node count**.

Example: an organization wants to allow at most **5 password attempts** within a time window under an illustrative policy. With 12 application instances each holding a local counter capped at 5, an adversary can spread requests to attempt **substantially more than 5 guesses**. Every machine reports "within limits", while the account is not protected as intended.

This article, **"Distributed Limit Synchronization"**, belongs to the **Distributed Systems** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on storing and verifying passwords safely against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, using salts, tuning computational cost, upgrading hashes, and protecting login flows. This lesson bridges **KDF cost** with **online attempt limits**, MFA, recovery, consistency, and multi-replica operations.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish **rate limits**, **quotas**, **lockouts**, **KDF concurrency limits**, **single-use enforcement**, and **replay protection**.
- Explain why per-node in-memory counters fail to produce system-wide limits.
- Scope keys by account, source, authenticator, challenge, and policy without leaking sensitive identifiers.
- Implement atomic limiting examples using Redis Lua while understanding TTLs, counting windows, and failover risks.
- Evaluate consistency across Redis, transactional databases, gateways, and multi-region deployments.
- Design limiter outage behavior, anti-lockout DoS defenses, and anti-MFA-bypass safeguards.
- Build test matrices for concurrency, network faults, restarts, failovers, config drift, and rollbacks.

## 2. Which Limits Must Be Synchronized?

| Limit / State Type | Sample Key or Scope | Protected Asset | Risk If Handled Per-Node |
| --- | --- | --- | --- |
| **Password attempts** | Account or canonical login identifier, combined with source. | Online guessing and credential stuffing defense. | Adversary splits requests across replicas to exceed total allowed guesses. |
| **MFA attempts** | Account + authenticator/flow, tailored for TOTP/SMS/push. | Prevents guessing short codes, push spam, and MFA fatigue. | Each node allows its own quota; codes guessed more often than planned. |
| **OTP/challenge sends** | Account, phone/registered factor, source. | Prevents spam, SMS billing abuse, and notification flooding. | Multiple nodes send OTPs/pushes even though none exceeded local cap. |
| **Pending logins** | Account + pending flow. | Bounds live challenges and TTLs. | One account accumulates unbounded pending challenges across nodes. |
| **Recovery/reset** | Account + purpose + token/challenge. | Prevents brute-forcing and reusing recovery proofs. | Two requests consume a one-time token simultaneously. |
| **Used TOTP time-step** | Authenticator + accepted time-step. | Prevents replaying a valid code. | Same code completes two sessions on two nodes. |
| **Rehash/migration** | Account/credential record; system resources. | Avoids CAS conflicts and rehash spikes. | Multiple nodes recompute hashes, race writes, spike CPU/RAM. |
| **In-flight KDFs** | Instance, pool, or whole fleet. | Prevents CPU/RAM exhaustion from Argon2id/scrypt. | Autoscaling pushes total jobs past cluster budget. |
| **Temporary account lock** | Account + reason + expiration time. | Slows attacks after repeated failures. | One node locks while another keeps allowing guesses or unlocks wrongly. |

**Distinguish two requirement classes:** "at most N attempts in T seconds" is a **rate policy**; "a reset code may be consumed only once" is an **exact security-state correctness invariant**. Both do not necessarily use the same datastore or consistency tier.

### Numerical Example

Suppose **8 replicas** each allow 10 attempts per 60 seconds using process-local counters. Under uniform distribution, the system may process nearly **80 attempts** before local counters hit threshold. This figure only illustrates the consequence of the design, not a recommendation to use a threshold of 10.

Adding a reverse proxy or autoscaler does not create a shared limiter by itself. Even when counters live in Redis, **key naming, atomic operations, TTLs, replication, and outage policies** still govern correctness.

## 3. Threat Model: Attackers Ignore Replica Boundaries

An adversary can:

1. Send password guesses across many IPs/ASNs, botnets, IPv6 addresses, or browser sessions.
2. Distribute requests across multiple API gateways, workers, availability zones, and regions.
3. Wait until counters expire at TTL boundaries to resume, exploiting **window-boundary bursts**.
4. Send the same OTP/recovery code twice nearly simultaneously to exploit race conditions.
5. Try degrading or breaking Redis/limiters to test whether the app **fails open**.
6. Alternate uppercase/lowercase, Unicode variants, or email aliases to splinter attempt counters across keys.
7. Intentionally send wrong guesses to a victim's account to trigger **lockout denial of service**.
8. Force expensive KDFs prior to limit checks to exhaust CPU/RAM.

**The threat model is not only password-guessing bots:** legitimate users may sit behind corporate shared NATs, mobile carrier proxies, or public Wi-Fi. An IP-only limiter harms innocent users; an account-only limiter makes targeted account lockouts easy for attackers.

## 4. Three Limit Tiers to Combine

```mermaid
flowchart TD
    A["Login request over TLS"] --> B["Edge: body size, anti-bot, and source budget"]
    B --> C["Shared limiter: account, source, flow"]
    C --> D{"Permitted to proceed?"}
    D -- "No" --> E["Throttled / retry later per policy"]
    D -- "Yes" --> F["Instance KDF semaphore and bounded queue"]
    F --> G{"KDF budget available?"}
    G -- "No" --> H["Reject / retry later; skip KDF"]
    G -- "Yes" --> I["Verify hash using stored salt/cost"]
    I --> J{"Password matched?"}
    J -- "No" --> K["Record failure safely, grant no access"]
    J -- "Yes" --> L["Pending MFA + limiter/anti-replay"]
    L --> M["Required factors satisfied, account state valid"]
    M --> N["Issue full session"]
```

**Tier 1 — Edge/source admission:** validate request size, bot signals, and source caps to curb volumetric DoS before requests consume heavy resources.

**Tier 2 — Shared authentication budgets:** enforce consistent limits across replicas by account/identifier, MFA factor, recovery flow, and rate-limited events.

**Tier 3 — KDF resource admission:** cap concurrent Argon2id/scrypt/bcrypt/PBKDF2 runs and queue depth per instance/fleet. This is an **availability** guard, not a substitute for account attempt counters.

A service needs all three. **Account-only rate limits** do not stop attacks across millions of distinct usernames burning CPU; **CPU semaphores** do not cap how many guesses an adversary makes over time.

## 5. Counting Keys Must Reflect One Subject, Not Arbitrary Strings

Distributed limiting works only if every replica computes the **exact same key** for the protected entity.

| Scope | Example Logical Key | Note |
| --- | --- | --- |
| By resolved account | `account-id + password-attempt` | Do not key on mutable/aliased emails once account is known. |
| By unresolved login name | `canonical-login-identifier` | Must match account system's canonicalization and prevent enumeration. |
| By source | `canonical-ip/network-scope` | IPs may be NAT/proxy/shared; check trusted headers. |
| By account + source | `account-id + source-bucket` | Reduces full-account lockouts without replacing global account caps. |
| By MFA authenticator | `account-id + factor-id + mfa-attempt` | Never let clients pick or swap `factor_id` to reset limits. |
| By pending challenge | `pending-id + attempts` | Random token with TTL; bound to account and allowed method only. |
| By recovery token | `account-id + recovery-purpose + token-id` | Separate from login/MFA; consumed once atomically. |
| By KDF workload | `worker-pool + profile-id` | Resource budget, not keyed by account for aggregate concurrency. |

### Identifier Canonicalization and Privacy Protection

- Once an account lookup succeeds, prefer a **stable internal account ID** so email aliases cannot create separate guess budgets.
- Before knowing whether an account exists, apply the exact login-identifier canonicalization the **account store uses**, while never lowercasing or normalizing passwords. **Password input is not a username.**
- Never trust client-supplied `X-Forwarded-For` directly. Accept source metadata only from trusted reverse proxies/gateways after configured proxy-chain parsing.
- Consider IPv6 prefixes and address grouping against distributed sources; avoid grouping overly broad networks that trap legitimate users.
- Avoid placing raw emails, usernames, or IP addresses in Redis keys, metric labels, or logs without justification. An **HMAC of the canonical identifier under a service key** yields keys harder to invert than plain hashes.
- For non-existent accounts, limit by source and input identifier to resist enumeration; **never return different responses** simply because an account matched.

### Versioned Key Example

```text
auth:rl:v3:password:acct:<opaque-hmac>
auth:rl:v3:password:source:<opaque-hmac>
auth:rl:v3:mfa:factor:<opaque-hmac>
auth:rl:v3:recovery:acct:<opaque-hmac>
```

`v3` is an **illustrative key-policy version**, not a password hashing algorithm version. Plan version transitions carefully: changing prefixes across the board can **reset all active counters simultaneously**, opening an attack window. Major releases may need dual-reads/bridging or controlled timing.

## 6. Choosing a Limiting Algorithm: No Single Type Fits All Needs

| Algorithm | How It Works | Advantage | Limitation |
| --- | --- | --- | --- |
| **Fixed window** | Counts events per clock interval. | Simple, minimal state, easy to make atomic. | Boundary bursts between adjacent windows. |
| **First-hit anchored window** | Starts TTL on the first attempt of a cycle. | Needs no cross-app clock sync per key. | Can still burst near TTL expiration. |
| **Sliding window log** | Stores timestamp of every attempt and counts entries in range. | More accurate sliding window limits. | Memory and operation heavy; needs cleanup and concurrency care. |
| **Sliding window counter** | Estimates rate from two adjacent buckets. | Less memory and fewer ops than logs. | **Approximate**, unsuitable for strict exact invariants. |
| **Token bucket** | Refills tokens at a steady rate, consumed per request. | Permits bounded bursts, smooth continuous control. | Needs atomic token/refill updates and accurate timing. |
| **Leaky bucket / GCRA** | Uses virtual schedules or queues to smooth rates. | Steady pacing. | More complex; requires careful time and retry handling. |
| **Semaphore / lease** | Caps jobs executing concurrently. | Ideal for protecting KDF RAM/CPU. | Does not limit total attempts over time; leases can expire while jobs still run. |

**Order of decisions:** define the **security invariant** first, then pick the algorithm and store. If "recovery code usable exactly once" is required, use **transactions/CAS or atomic consumption**; **never** use token buckets to enforce single-use.

### Fixed-Window Boundary Bursts

Suppose a limit of 5 attempts/minute aligns to wall-clock minutes. An adversary can send 5 attempts right before a minute ticks over and 5 right after—**10 attempts in a very short span** even though each bucket held 5. If that breaks your threat model, choose sliding windows or stricter token buckets.

The "5 attempts" figure in this lesson illustrates mechanics only; **it is not a universal recommendation**. Real thresholds depend on password policy, MFA, user recovery paths, risk, and applicable standards.

## 7. State Synchronization: Atomicity Differs From Durability and Global Consistency

Separate three concepts:

1. **Operation atomicity:** when two concurrent requests update the same key, do they yield a valid result under a clear linear order?
2. **Post-fault durability:** can recently written counters or state vanish on process/store failover, restart, or backup restore?
3. **Cross-region consistency:** when two regions partition or replication lags, do they enforce the same limit decisions?

Redis provides atomic single-key execution on a primary; that **does not automatically guarantee** all global requests see updates instantly under every replication/failover mode. Even strongly transactional databases require proper isolation levels and deployment design to uphold desired invariants.

| Need | Consistency Level to Consider |
| --- | --- |
| Throttling tolerant of minor failover drift | High-speed shared counter store with accepted residual risk. |
| Used recovery codes/OTPs, strictly single-use | Durable atomic consumption or strong transactions. |
| **Strict** global limits across regions | Consistent authority/quorum/transaction coordination; trades availability under partitions. |
| Post-event metrics/analytics | Asynchronous aggregation; **never** use delayed metrics for auth decisions. |

**You cannot guarantee strict global limits across all partitions while letting every region decide completely independently.** Strict security caps require rejecting or pausing requests when the authority is unreachable.

## 8. Redis Lua: Atomic Single-Key Limiter

The example below uses a **first-hit-anchored window**, not a sliding window. One key represents **one scope**. Replicas direct checks to the Redis authority holding that key; the script checks and increments atomically on the primary.

```lua
-- KEYS[1] : canonical key, e.g. auth:rl:v3:password:acct:<opaque>
-- ARGV[1] : allowed attempts per window, >= 1
-- ARGV[2] : window TTL in seconds, >= 1
--
-- Returns: {allowed 0/1, count, ttl_seconds}
-- Single key => compatible with Redis Cluster slot hashing.

local limit = tonumber(ARGV[1])
local window_seconds = tonumber(ARGV[2])

if limit == nil or window_seconds == nil
    or limit < 1 or window_seconds < 1
    or limit ~= math.floor(limit)
    or window_seconds ~= math.floor(window_seconds) then
    return redis.error_reply("invalid_rate_limit_policy")
end

-- Initial SET NX EX initializes value and TTL together.
local created = redis.call("SET", KEYS[1], "1", "EX", window_seconds, "NX")
local attempts
if created then
    attempts = 1
else
    attempts = redis.call("INCR", KEYS[1])
end

local ttl = redis.call("TTL", KEYS[1])
local allowed = 0
if attempts <= limit then
    allowed = 1
end
return {allowed, attempts, ttl}
```

### Why Use a Script Instead of GET Then SET?

If 10 concurrent requests read `count=4`, all 10 see room left before any writes back. A multi-round-trip `GET -> if count < limit -> SET count+1` pattern is **non-atomic**, losing updates and blowing past limits. The script serializes checks and increments on the same primary/key.

### Understand the Example's Limitations

- The script sets **TTL on the first hit**; once expired, counting resets. It does not enforce a strict sliding window.
- Each **admitted request** counts once per policy; client retries on timeouts when script execution is uncertain can double-count. That fails conservatively yet impacts UX; add idempotency policy if required.
- **No cross-key transaction** exists here across separate keys. Checking account then source sequentially can consume an account slot even if source rejects. Accept this explicitly or co-locate keys in one Redis Cluster slot, noting cluster constraints.
- Validate/bound `ARGV` server-side; never let clients control `limit` or `window_seconds`.
- Under asynchronous Redis replication, failover can drop recent increments. **Primary script atomicity does not equal globally durable limits.**
- Guard memory growth, evictions, key counts, and TTLs. Attackers sending millions of fake usernames can exhaust memory if every input allocates a key.

### Illustrative Python Wrapper

```python
import hashlib
import hmac
from typing import NamedTuple


class Admission(NamedTuple):
    allowed: bool
    count: int
    retry_after_seconds: int


def opaque_scope_id(canonical_subject: str, hmac_key: bytes) -> str:
    # hmac_key comes from secret manager; never log or use passwords as keys.
    if not canonical_subject or not hmac_key:
        raise ValueError("missing_scope_or_key")
    digest = hmac.new(
        hmac_key,
        canonical_subject.encode("utf-8", "strict"),
        hashlib.sha256,
    ).hexdigest()
    return digest  # HMAC alone does not remove correlation/access-pattern risks.


def take_password_attempt(
    redis_client, script: str, account_scope: str, hmac_key: bytes
) -> Admission:
    key = "auth:rl:v3:password:acct:" + opaque_scope_id(
        account_scope, hmac_key
    )
    # 5/60 is an illustrative policy only, not a universal threshold.
    allowed, count, ttl = redis_client.eval(script, 1, key, 5, 60)
    return Admission(bool(allowed), int(count), max(int(ttl), 0))
```

This wrapper **cannot run standalone** because `redis_client` and `script` are injected by callers. Production requires timeouts, pool bounds, retry policies, trusted account scopes, source limiters, consistent configuration, Redis error handling, and recovery for missing/corrupted keys. **Never log raw `account_scope`, passwords, or HMAC keys.**

## 9. Multi-Key Limits: Check Both Account and Source

Policies commonly combine multiple dimensions:

```text
source budget                 (stops one IP/ASN flooding guesses)
    AND
account budget                (stops botnets targeting one account)
    AND
account+source budget         (limits harm to an account from one source)
    AND
global/KDF admission budget   (protects CPU/RAM)
```

**Never rely on a single dimension:**

- Account-only: adversaries knowing a username can deliberately lock out or slow the victim.
- IP-only: botnets or rotating proxies bypass limits easily; shared NAT causes false positives.
- Global-only: a single attack can starve all legitimate users' budgets.
- Session/cookie-only: bots simply start fresh sessions to reset counters.

### When Keys Span Multiple Shards

In Redis Cluster, a Lua script operates safely only on declared keys mapping to the **same hash slot**. Therefore:

1. For **one key**, the script above is atomic within that authority.
2. Across keys in different slots, a script cannot provide **cluster-wide transactions**.
3. Hash tags can co-locate keys into one slot, yet forcing **all accounts** into one slot creates hotspots and hurts scaling.
4. A pragmatic pattern checks scopes sequentially while accepting **over-consumption** when a later scope rejects. This makes limits slightly tighter and requires monitoring false positives.
5. If an invariant demands **all-or-nothing** across scopes, build an appropriate authority/transaction rather than calling disjoint calls "atomic".

**Important:** the application must never let `allowed=true` on **one** key skip remaining keys. On overload or failure in another key, follow approved failure policies.

## 10. Distributed Account Lockouts: Avoid Turning Defense Into DoS

A rule like "5 wrong attempts locks the account for 24 hours" lets adversaries lock out victims just by knowing their usernames. Synchronizing counters accurately is **necessary**, yet rigid lockout rules can still misfire.

A balanced design often combines:

- **Account-scoped** throttling so botnets cannot multiply budgets across IPs.
- **Source** and `account+source` limits to brake obvious abusive origins.
- **Progressive delays or brief cooldowns** rather than permanent lockouts.
- Risk analysis, step-up MFA, or bot challenges without leaking account existence.
- Attack alerts and a safe **recovery/unlock** channel.
- Separating infrastructure/parser errors from `MISMATCH` so DB timeouts do not lock users out.

### When Should Counters Reset?

**Do not wipe all abuse counters merely because the password matched while MFA is still pending.** An adversary holding a leaked password could exploit the password stage to continually refresh MFA/login guess budgets. Define independent behaviors:

| Event | Password Attempt Budget | MFA Attempt Budget |
| --- | --- | --- |
| Wrong password | Record per policy. | No valid MFA proof to evaluate. |
| Valid password, MFA pending | May record password-stage success per policy; **never auto-reset all abuse state**. | Maintain dedicated limiter for factor/pending flow. |
| Wrong MFA | Do not increment "password mismatch" if password was valid. | Record factor failure and curb short-code guessing. |
| Valid MFA and valid account state | May adjust/cool counters per risk policy. | Remember anti-replay for the consumed factor. |
| DB/KMS error | Never count as user wrong password. | Deny access; log infrastructure error safely. |

Synchronized state enables uniform policy enforcement, yet **counting and unlocking semantics** determine lockout-DoS risks and user recoverability.

## 11. Synchronizing MFA, OTPs, and Recovery: Stricter Than Rate Limiting

A six-digit OTP has a small value space. Beyond **account/factor attempt limits**, an accepted TOTP needs **replay protection within its time-step**. Recovery codes must be **strictly single-use**. These are concurrency/consistency requirements, not just rate caps.

### TOTP: Separate Proof Checking From Proof Consumption

```text
Request A hits node 1: TOTP matches time-step 1001
Request B hits node 2: same TOTP matches time-step 1001

WRONG:
    A checks "step unused" -> true
    B checks "step unused" -> true
    A marks "used"
    B marks "used" -> both issue sessions

RIGHT:
    verify proof -> determine exact matched step
    atomically consume step/factor and pending challenge
    only the winning request per policy completes
```

Bind **account, authenticator ID, exact matched time-step, pending flow, and TTL**. When accepting clock-skew windows (e.g., adjacent steps), record **which step matched**, never defaulting to the node's current step. Synchronize clocks via NTP and monitor skew rather than widening acceptance windows arbitrarily.

### Recovery Tokens: Single-Use Consumption Transaction

Suppose reset tokens live in a DB with `used_at=NULL`, `expires_at`, and `purpose`. An illustrative atomic consumption:

```sql
-- Illustrative PostgreSQL: token_id is a random ID mapped safely
-- from the secret token via digest/lookup.
UPDATE recovery_tokens
SET used_at = CURRENT_TIMESTAMP
WHERE token_id = :token_id
  AND account_id = :account_id
  AND purpose = 'password_reset'
  AND used_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING token_id;

-- Returns 1 row: token claimed for first use.
-- Returns 0 rows: token invalid/expired/already used.
```

**Updating the new password and consuming the reset token must share a transaction or atomic workflow**, preventing consumed tokens without password changes or password changes leaving tokens reusable. Tokens need sufficient entropy, scope, TTL, and rate limits; hashing/digesting **high-entropy tokens** differs from storing user-chosen passwords.

The SQL snippet above is not the entire recovery flow: enforce authorization, CSRF protection if cookies are used, policy MFA, session revocation, and transaction error handling. Never use asynchronously replicated Redis counters as the sole proof that a privileged one-time token was consumed when the threat model demands strong durability.

## 12. KDF Concurrency in Autoscaling Systems

Rate limiters count attempts; **KDF concurrency limiters** cap how many password hashing/verification runs are **executing right now**. Account for every KDF path: login, registration, password change/reset, password history checks, and rehash-on-login.

Suppose Argon2id uses `memory_cost=65536 KiB` (64 MiB nominal) and each replica allows at most 4 concurrent KDF jobs:

\[
\text{KDF memory/replica} \approx 4 \times 64\ \text{MiB}
=256\ \text{MiB}.
\]

Across 20 replicas, total **nominal memory cost for 80 KDF jobs** is about:

\[
20 \times 256\ \text{MiB}=5120\ \text{MiB}=5\ \text{GiB}.
\]

This is **not a complete peak RSS forecast**: runtime overhead, thread stacks, DB buffers, other KDFs, Argon2id internal parallelism `p`, and CPU caps add more. Never multiply `m` by `p` as though `m` were per-lane RAM: `m` is the total memory cost of one Argon2id run.

### Two-Tier Protection

**Instance level:**

- Semaphores/worker pools with fixed max in-flight KDFs matching benchmarked config.
- Bounded queues with timeouts; never keep plaintext passwords queued long-term.
- Rate limits / admission **before** running expensive KDFs.
- Monitor peak RSS, OOMs, p95/p99 verification latency, CPU throttling, and queue wait times.

**Fleet level:**

- Account/source quotas in a shared store so bots cannot multiply attempts by replica count.
- If a hard fleet-wide cap on total KDF jobs is needed, use a **coordination/lease service** or centralized worker pool with tested bounds.
- Autoscaling must account for **`replicas × max KDF jobs`**, not average CPU alone.
- Fleet caps and per-instance limits must handle coordinator failures cleanly, avoiding leaked local slots held alongside unreachable global slots.

### Distributed Semaphore / Lease Pitfalls

Suppose job A acquires a 30-second lease TTL and runs a slow KDF taking 40 seconds. At 30s the lease expires and job B gets the slot. For 10 seconds both A and B execute simultaneously—so **lease TTLs do not strictly guarantee physical execution caps**.

When using leases, use owner tokens, conditional renewals, owner-checked releases, explicit worker timeouts/cancellations, and **fencing** when protecting downstream resources. For pure compute KDFs, fencing only blocks **post-job side effects**, not CPU already consumed by a running job. Instance-level bounds tied to worker lifecycles remain mandatory for RAM safety.

## 13. Multi-Region: Fully Synchronize or Partition Budgets?

When users log in across regions, an account limiter can be:

1. **Routed to the account's authority:** every region queries the same authoritative store/leader. Enforces one clear limit, adding latency and network dependency.
2. **Backed by consistent/quorum datastores:** requires consensus before admitting attempts. Adds latency/capacity costs and may reject during partitions.
3. **Budget-allocated per region:** splits total budget into independent regional shares. Cuts real-time coupling, yet yields uneven utilization and requires care when region counts change.
4. **Asynchronously replicated:** fast locally, yet regions decide against lagging copies; total attempts can exceed policy.

### Illustrative Trade-Offs

| Design | Healthy Network | Partition / Failover | Achievable Guarantee |
| --- | --- | --- | --- |
| Single atomic authority | Requests for same account hit one decision point. | Unreachable regions wait/reject or use approved fallbacks. | Strong limit while authority is up; inspect durability/failover. |
| Per-region async replication | Fast local reads/writes. | Regions admit attempts on unsynced state. | **Cannot** guarantee strict global limits. |
| Regional budget splitting | Each region enforces its quota; total stays capped if static and never mis-reallocated. | One region exhausts quota while others have spare; region hops cause friction. | Capped at allocated sum, provided preconditions and failover preserve it. |
| Consensus transactional store | Strongly consistent decisions by design. | Requests fail when quorum is lost. | Stronger guarantees, trading availability/latency. |

**Principle:** if the true requirement is "a recovery code is usable once globally", never pick an eventually consistent design that can accept it twice. If the goal is "curb bot traffic" with an accepted failover error margin, lighter models can fit.

### Distributed Clocks

- Nodes can experience clock skew; never rely solely on each node's `Date.now()` when identical exact windows are expected.
- For TTL limiters, rely on the authoritative store's clock while understanding expiration and failover semantics.
- For TOTP, maintain **reasonably synchronized clocks** and tight skew policies; persist accepted steps per authenticator.
- Never trust client timestamps to reset counters, TTLs, time-steps, or unlocks.
- Test **clock skew** explicitly rather than simulating network delays alone.

## 14. When the Limiter / Shared Store Fails: Fail-Open or Fail-Closed?

A dangerous bug:

```python
try:
    allowed = shared_limiter.check(request)
except Exception:
    allowed = True  # WRONG without a risk-evaluated policy.
```

Unconditional fail-open lets adversaries use or induce Redis outages/overload to bypass all password/MFA limits. Conversely, failing closed on everything during an outage can cause severe user disruption. The solution is **outage policies tiered by action type and risk appetite**, not a single blanket `except`.

| Operation | When Synchronization Fails | Safe Direction |
| --- | --- | --- |
| **Password login** | Account budget unknown. | Typically temporary rejection or tight edge + instance limits per policy; **never** default to unlimited. |
| **Short-code MFA** | Cannot verify attempt count or replay protection. | **Fail closed** when required proof / anti-replay is missing. |
| **Recovery code / reset token** | Cannot prove unused or execute atomic consume. | **Fail closed**; make no credential changes. |
| **Local KDF semaphore** | Cannot acquire slot or worker overloaded. | Skip KDF; return retry guidance per policy. |
| **Global KDF coordinator** | Fleet lease/quota unavailable. | Use approved local-cap fallback or reject; never allow unlimited jobs. |
| **Metrics/analytics** | Event pipeline slow. | Can degrade observability, yet **never** make metrics an auth source. |

### Separate Error States

Returning `DENY` for exceeding thresholds **differs** from `UNAVAILABLE` due to network errors; both differ from `ERROR` from broken scripts/configs. Mixing them blinds operations to attacks vs. outages and can cause accidental fail-open.

```text
ALLOW       : within policy, proceed to next auth step
THROTTLED   : policy exceeded, skip KDF / new challenges
UNAVAILABLE : cannot prove quota, apply outage policy
INVALID     : broken config/state store, block and investigate
```

**Never issue a full session** merely because a limiter or Redis failed; password verification, MFA, account status, and authorization must still verify per policy.

## 15. Idempotency, Retries, and Post-Timeout State

In distributed systems, clients may not know whether a request ran:

```text
Client -> Redis: consume one attempt
Redis  -> increments counter, response lost
Client -> retries same request
Redis  -> increments counter again
```

An **at-least-once retry** design can double-count one attempt. That is safer than under-counting, though it affects usability; if policy demands exactly-once counting, bind a **tightly scoped idempotency key** to valid requests/flows and store results atomically.

Conversely, **never let attackers supply arbitrary idempotency keys** to fire unlimited password guesses under one key without counting. Replay must be restricted to the **same authentication payload** and context under server-controlled design—preferably without storing/returning plaintext passwords for payload comparison. For ordinary password attempts, counting retries conservative-side and smoothing UX via thresholds/timeout handling is often acceptable.

**One-time tokens** need different idempotency: if a reset committed yet the response was lost, retries must never **re-execute the mutation**. Return the completed transaction outcome safely within context, or require starting a new flow; never grant extra privileges from an already-used token.

## 16. Logging, Metrics, and Alerts Without Leaking Secrets

| Metric or Event | Purpose | Never Include |
| --- | --- | --- |
| `auth_rate_limit_allowed` / `throttled` | Acceptance rates by scope and policy version. | Plaintext username/email/IP or passwords in metric labels. |
| `limiter_latency_p95_p99` | Spot Redis/DB bottlenecks. | User-linked Redis keys or request bodies. |
| `limiter_unavailable` | Report outages, failovers, deadlines/timeouts. | Secret manager keys, session tokens. |
| `auth_fleet_policy_version` | Alert on nodes/regions running differing policies. | Full environment dumps. |
| `mfa_attempt_throttled` | Spot OTP guessing / push fatigue. | OTPs, TOTP seeds, recovery codes. |
| `mfa_replay_rejected` | Spot code/flow reuse. | Raw OTPs or unnecessary assertions. |
| `recovery_consume_conflict` | Monitor one-time tokens and races. | Full reset tokens. |
| `kdf_jobs_inflight` / `kdf_queue_wait` | Protect CPU/RAM. | Candidate passwords or hash records. |
| `kdf_peak_rss` / `oom_count` | Spot overload from memory-hard KDFs. | Heap dumps containing user credentials. |

Avoid high cardinality from putting `account_id` or IP addresses in metric labels. Investigations needing per-account records belong in **access-controlled audit stores with retention and masking**, not open dashboards.

### Recommended Alerts

- Unusual spikes in `THROTTLED` rates by account/source or region.
- Limiter `UNAVAILABLE`, rising latency/timeouts, Redis evictions, or replica lag.
- Rising OTP replay / recovery token consume conflicts.
- Rising in-flight KDF jobs, long queues, rising login p99, or container OOMs.
- Key/policy version drift across instances or regions.
- Rising lockout / false-positive rates on specific NATs or user segments.

## 17. Test Matrix for Distributed Limit Synchronization

| Scenario | Expectation |
| --- | --- |
| 10 concurrent requests to **same account** across 10 replicas | Total admitted respects chosen limiter semantics; no per-node quota multiplication. |
| 8 requests exceeding one key's limit | Only allowed count gets `ALLOW`; rest get `THROTTLED`. |
| Many distinct account keys across cluster | Avoid unnecessary hotspots; verify shard distribution. |
| Account aliases / mixed case | Same canonical identity maps to intended budget. |
| Non-existent accounts with arbitrary names | Source/global budgets and anti-enumeration hold; prevent key explosion. |
| Botnet rotating IPs against one account | Account-level limiter remains effective. |
| Many users behind one shared NAT | Avoid mass lockouts; enforce fairness policy. |
| Concurrent calls to Redis script | Atomic counting; no `GET/SET` lost updates. |
| Request checks two scopes, one denies | No bypassing the denied scope; metrics reflect non-atomic partial consumption. |
| Request times out after counter incremented | Retries handled per policy; no unlimited guesses via timeouts. |
| Key TTL expires | Budget reopens per chosen window model; boundary bursts tested. |
| Redis primary failover / replication lag | Error margin recorded or outage policy triggered; never falsely claim strict durability. |
| Cross-region network partition | Authority/quorum/quota behavior verified; regions do not invent fake global caps. |
| Worker restart or autoscale 2 → 20 pods | Account limit does not multiply; KDF resource budget recalculated. |
| Valid TOTP sent twice concurrently | Only one proof/step consumed per anti-replay policy. |
| Used recovery code | Cannot trigger another reset or grant new access. |
| Valid password, MFA incomplete | Does not wrongly reset MFA limits; no full session issued. |
| DB timeout during verification | Never miscounted as password mismatch or allowed through password check. |
| KDF queue saturated | Never exceeds local semaphore; requests shed per policy. |
| Distributed lease expires mid-job | Never assumes physical hard cap still holds; worker timeouts/fencing tested. |
| Deployment changes policy/version/key format | Never accidentally wipes all active counters or splits limits across node groups. |
| OTP/password leaks in API errors / APM | Canary tests catch and strip secrets from logs/traces. |

## 18. Practical Scenarios

**Scenario A — Each pod holds `failed_login_count` in RAM.** The system has 16 pods; an attacker rotates connections across pods.

*Analysis:* Local counters multiply by pod count. Move account/source budgets to a shared authority using atomic updates, keep local KDF semaphores to protect RAM/CPU, and verify under scaling.

**Scenario B — Redis limiter uses GET and SET.** Two requests both read `count=4` under `limit=5`, then both write `count=5`.

*Analysis:* Lost updates let both pass. Use an atomic script/transaction rather than splitting checks and increments across unprotected round-trips.

**Scenario C — Corporate IP has 3,000 employees.** Low IP limits block everyone when one employee repeatedly mistypes.

*Analysis:* IP-only caps trigger NAT false positives. Combine account, `account+source`, aggregate source, adaptive throttling, and recovery paths—without removing account-level limits due to NAT.

**Scenario D — Attacker rotates IPs on every password guess.** Every IP stays below threshold while one account takes massive guesses.

*Analysis:* Source limits alone fail; enforce stable account/identifier limits, target monitoring, MFA, and avoid permanent lockouts enabling DoS.

**Scenario E — Two requests use the same recovery token.** Nodes A and B both read `used=false` before marking it.

*Analysis:* Token consumption and credential updates need atomic state transitions/transactions. Rate-limit counters do not replace single-use enforcement.

**Scenario F — Redis failover drops un-replicated counters.** Extra logins succeed immediately after the fault.

*Analysis:* Primary atomicity does not guarantee writes survive asynchronous failover. Document residual risk, monitor, pick suitable datastores/replication, or tighten outage policies.

**Scenario G — Redis limiter errors, code returns `allowed=True`.** The app keeps verifying passwords with zero throttling.

*Analysis:* Unapproved fail-open. Separate `THROTTLED`/`UNAVAILABLE` and apply flow-specific failure policies; short-code MFA and recovery must fail closed without replay guarantees.

**Scenario H — Autoscaling jumps from 5 to 30 replicas.** Each pod allows 8 Argon2id jobs at 64 MiB memory cost.

*Analysis:* Max fleet-wide concurrent jobs rise from 40 to 240, or ~2.5 GiB to 15 GiB nominal working memory before overhead. Enforce pool/fleet budgets alongside account/source counters and capacity planning.

**Scenario I — Changing limiter key prefix from v2 to v3.** All active counters vanish because new readers/writers look only at v3.

*Analysis:* Policy migration reset attempt budgets. Plan key/version transitions, dual-read/bridge if needed, canary, and mixed-version tests instead of abrupt fleet-wide cuts.

**Scenario J — Two regions sync counters asynchronously.** Each admits 5 attempts locally before receiving updates from the other.

*Analysis:* No strict global cap of 5 exists; lag windows exceed policy. Choose consistent authorities/quorums, bounded regional splits, or explicitly accept and document the error margin per threat model.

**Scenario K — Valid TOTP submitted twice in the same time-step.** Nodes check the math without marking usage.

*Analysis:* Codes replay to create multiple sessions despite single-use policies. Bind authenticator + matched step + pending flow, record usage atomically, and protect sessions.

**Scenario L — Throttling accounts without throttling KDF jobs.** An attacker tries one password across thousands of non-existent usernames, running a dummy KDF each time.

*Analysis:* Account budgets miss single-attempt usernames. Combine source/edge/global budgets with KDF concurrency limits; dummy verifiers against timing enumeration still cost CPU/RAM and must be load-tested.

## 19. Implementation Checklist

- [ ] Clear policies for **password attempts, MFA attempts, OTP delivery, recovery, and KDF concurrency**, never merged into one counter.
- [ ] Stable keys by account/factor/source; uniform canonicalization across replicas, never altering or normalizing password input.
- [ ] Client IPs verified from trusted proxies; NAT/IPv6 false positives minimized and rotating botnets curbed.
- [ ] Local counters never used as system-wide account limits; atomic check/increment at an appropriate shared authority.
- [ ] Semantics of chosen limiter understood (fixed, first-hit, sliding, token bucket, GCRA), especially TTL boundary bursts.
- [ ] Edge rate limits placed before requests invoke expensive KDFs.
- [ ] Local KDF semaphores/queues bounded; RAM/CPU measured for Argon2id/scrypt cost, concurrency, and autoscaling.
- [ ] Distributed lease TTLs never treated as hard physical KDF caps if jobs outlive leases.
- [ ] Guards against key explosion, memory eviction, hotspots, and broken scripts/configs; bounded timeouts/pools.
- [ ] Redis Cluster multi-key handled safely: never promise cross-slot atomicity; explicit multi-scope consumption policy.
- [ ] Replication/failover/partition behavior and distinctions among atomicity, durability, and global consistency understood.
- [ ] MFA OTPs protected against brute-force and replay per factor/time-step via atomic state updates.
- [ ] Single-use recovery tokens/backup codes use transactions/CAS with strict purpose and TTL enforcement.
- [ ] MFA limiters never reset solely on valid passwords; no full sessions issued before MFA.
- [ ] Explicit `ALLOW/THROTTLED/UNAVAILABLE/INVALID` states; no default fail-open on limiter errors.
- [ ] DB/KMS/verifier errors never counted as wrong passwords and never bypass authentication checks.
- [ ] Idempotency/retries never let attackers reuse one key for infinite guesses or reuse consumed tokens.
- [ ] Limiter/key-format policy rollouts versioned, canaried, region-synced, and designed not to reset active budgets.
- [ ] Metrics/logs emit safe metadata only; never passwords, OTPs, recovery codes, pepper, full PHC hashes, or session tokens.
- [ ] Tested concurrency, scaling, TTL boundaries, network partitions, failovers, clock skew, lockout DoS, and KDF overload using synthetic data.

## 20. Takeaways

**Distributed limit synchronization** protects accounts from attempt budgets multiplying across replicas, regions, or flows. Yet a **shared counter** solves nothing on its own without the right keys, window algorithms, atomicity guarantees, failover policies, KDF resource caps, and single-use consistency.

Within the password hashing module, a balanced architecture combines **salted/work-factored KDFs against offline guessing**, **shared rate limits against online attempts**, **KDF semaphores protecting CPU/RAM**, **MFA and recovery with atomic anti-replay state**, plus clear outage, observability, and rollback policies. Only when these limits coordinate consistently can a multi-node system defend accounts without locking out legitimate users.

### References

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login throttling, anti-enumeration, and reauthentication.
- OWASP, [Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — layered defenses against credential stuffing and botnets.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, work factors, and salts.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA, TOTP, and protecting factor enrollment/recovery.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset tokens, single-use, and rate limits.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — authentication attempt limits and authenticator management.
- Redis, [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/) — script atomicity semantics and deployment limits.
- Redis, [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — hash slots, key placement, and multi-key constraints.
- PostgreSQL, [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — transactions and consistency under concurrent updates.
- RFC 6238, [TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238) — time-steps and one-time code verification.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id memory/time/parallelism costs.
