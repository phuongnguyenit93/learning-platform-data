# Testing rate limiting for password hashing: verifying limits, fairness, and load resilience

> **Chapter:** Security Testing
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — understanding how to store and verify passwords securely against offline guessing threats, distinguishing password hashing from standard encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, cost tuning, hash upgrades, and protecting the login flow.
>
> **Objective:** Design and execute security tests for rate limiting across flows that can trigger a password KDF. Verify limits by IP, identifier, tenant, and global service; token bucket/sliding window algorithms; atomicity across multiple instances; trusted proxy handling, IPv6, Redis failover, clock behavior, and overload handling; ensuring requests are blocked before the KDF, avoiding account-lockout DoS, and preventing account existence disclosure.

## 1. Why test rate limiting for password hashing?

Password hashing is intentionally resource-intensive. A single Argon2id verification can consume substantial RAM and CPU; scrypt is likewise memory-hard; bcrypt and PBKDF2 primarily generate CPU load proportional to cost/iterations. Consequently, an authentication endpoint that allows unauthenticated callers to trigger the KDF without bounds can be abused to cause **Denial of Service (DoS)**.

Rate limiting is a control that restricts the number of requests or operations accepted within a time window. It helps mitigate brute force, password spraying, credential stuffing, and signup/reset abuse. However, merely dropping in a rate-limiting middleware is insufficient. You must prove that:

- Requests are limited **before** invoking the KDF.
- Multiple API instances consistently enforce a single defined quota.
- An attacker rotating IPs or usernames cannot bypass every defense layer.
- Legitimate users behind NAT are not unfairly locked out by overly tight quotas.
- A Redis or limiter backend failure does not cause all limits to vanish.
- Responses never disclose whether an account exists.
- Rate limiting does not replace KDF memory budgets, semaphores, and bounded queues.
- Signup, password change, reset, recovery, and rehash paths are also controlled.

**The purpose of testing** is to verify the limiter's behavior and security invariants under normal conditions as well as under concurrency, distributed execution, and dependency failures. Do not run flood tests against production without an approved plan, bounded blast radius, and a stop runbook.

## 2. Threat model: what can an attacker do?

Before writing tests, identify request sources, consumed resources, and behaviors to block.

| Attack type | Behavior | Resource/risk |
| --- | --- | --- |
| **Online brute force** | Try many passwords against one account. | KDF verification load, victim lockout. |
| **Password spraying** | Try a few common passwords across many accounts. | Evades per-account-only quotas. |
| **Credential stuffing** | Test leaked username/password pairs. | KDF load, account takeover. |
| **Distributed guessing** | Spread requests across many IPs/proxies. | Evades per-IP-only limiters. |
| **Random-identifier flood** | Send random usernames/emails to trigger dummy KDFs. | CPU/RAM exhaustion even for non-existent accounts. |
| **Signup/reset abuse** | Send bursts of account creation or reset requests. | New hashes, email/SMS, database, and queue load. |
| **KDF parameter abuse** | Exploit records with abnormal costs or weak parsers. | Memory/CPU exhaustion. |
| **Retry amplification** | Gateway/client retries when the backend is slow. | One user action triggers multiple KDF runs. |
| **Lockout DoS** | Deliberately trigger lockouts on target accounts. | Legitimate users cannot log in. |
| **Noisy neighbor** | One tenant/route consumes most of the capacity. | Other tenants suffer denial of service. |

Rate limiting primarily governs **online traffic**. It does not make password hashes safer against a stolen database copy; offline guessing resistance still depends on Argon2id/scrypt/bcrypt/PBKDF2, unique salts, adequate parameters, and pepper protection where used.

### Security invariants to verify

1. No rate-limited request reaches the KDF before passing admission control.
2. A rejected request consumes only cheap, bounded resources; it never enters an unbounded KDF queue.
3. A distributed quota is enforced consistently per its documented semantics.
4. Successful requests also consume KDF quota because they still use CPU/RAM.
5. Non-existent accounts remain subject to appropriate policies, especially when dummy verification is used.
6. The limiter does not impose permanent lockouts that an attacker can trigger remotely.
7. When the limiter backend fails, the system enters a bounded degraded mode or fails closed per policy; it never silently bypasses all protection.
8. Public responses never disclose account existence or internal state.
9. Identifiers in limiter keys, metrics, and logs are protected.
10. Changes to rate-limit policies never alter KDF cost or downgrade password storage.

## 3. Identifying measurement points and request order

Tests must distinguish between **HTTP request**, **rate-limit decision**, **KDF invocation**, and **login flow**. A throttled request is not a failed password verification.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Body size cap / cheap structural validation"]
    B --> C["Extract client IP from trusted proxy"]
    C --> D["Canonicalize identifier"]
    D --> E["IP + identifier + global limiter"]
    E -->|"Denied"| R["Return policy response; KDF not called"]
    E -->|"Allowed"| F["Load credential / inspect record"]
    F --> G["Guard scheme and cost"]
    G --> H["KDF semaphore + bounded queue"]
    H -->|"No capacity"| Q["Controlled rejection; KDF not run"]
    H -->|"Capacity available"| K["Argon2id / bcrypt / scrypt / PBKDF2"]
    K --> L["Account state + MFA + revision/session"]
    L --> M["Login outcome"]
~~~

Some architectures look up credentials before selecting a verifier; that does not mean the KDF must run before the limiter. Place cheap checks and appropriate global/per-IP admission controls before lookups, then guard the record and acquire a KDF slot before executing the algorithm.

### Points to instrument

- **rate_limit_decision:** allow, deny, degraded, backend_error.
- **rate_limit_key_class:** ip, identifier, tenant, global; never log real keys.
- **kdf_invocation:** count of verify/hash-new/rehash operations actually started.
- **kdf_capacity_reject:** requests unable to acquire a slot.
- **kdf_queue_wait:** time spent waiting for a slot.
- **login_terminal_outcome:** final flow outcome.
- **dummy_verify_invocation:** if dummy KDF is used for non-existent accounts.
- **rate_limit_backend_error:** Redis or limiter provider unavailability.

Tests must prove that requests denied at step E **do not increment KDF invocations**. Requests admitted by the limiter but rejected by the parameter guard or semaphore must likewise not be counted as having executed the KDF.

## 4. Rate-limiting algorithms to distinguish

### Fixed window counter

Divides time into fixed windows, such as per minute. Each key has a counter and a TTL for that window.

**Pros:** simple, easy to understand and implement.

**Cons:** can allow boundary bursts. An attacker sends nearly the entire quota in the last second of one window and immediately resumes in the first second of the next, nearly doubling instantaneous traffic above the nominal limit.

### Sliding window log

Stores each request timestamp within a rolling interval; prunes expired entries and counts remaining entries.

**Pros:** enforces limits accurately over a rolling period.

**Cons:** higher storage/operation cost under heavy traffic; requires atomic updates and proper TTL/cleanup.

### Sliding window counter

Combines the current and previous window counters to approximate the request count in a sliding window.

**Pros:** less state than a sliding log while reducing boundary bursts.

**Cons:** an approximation; requires testing the formula and boundary semantics.

### Token bucket

A bucket has capacity \(B\) and refill rate \(r\) tokens/second. Each request consumes one or more tokens. Tokens accumulate up to capacity, allowing finite bursts.

\[
T_{\text{new}} = \min(B,\ T_{\text{old}} + r \cdot \Delta t)
\]

A request is allowed when available tokens cover its cost; the corresponding tokens are then deducted.

**Pros:** controls average rate while permitting bounded bursts.

**Cons:** requires accurate clock handling, concurrent updates, and state expiration.

### Leaky bucket / queue shaping

Places requests into a queue serviced at a fixed rate. The queue has finite capacity; when full, requests are rejected.

**Pros:** smooths bursts and shapes throughput.

**Cons:** long queues add latency; if unbounded, they become backlog DoS.

### Quick comparison

| Algorithm | Boundary burst | State/complexity | Suitability |
| --- | --- | --- | --- |
| Fixed window | Can be high | Low | Simple quotas, less boundary-sensitive. |
| Sliding log | Low, window-accurate | Higher | Sensitive endpoints, moderate traffic. |
| Sliding counter | Significantly reduced | Medium | General-purpose rate limiting. |
| Token bucket | Allows bursts up to B | Medium | Controlling average rate and bursts. |
| Leaky bucket | Smoothed by queue | Queue requires management | Worker/throughput shaping. |

No single algorithm fits every endpoint. Define **quota, burst, refill interval, per-operation cost, and backend-failure semantics**, then test against that exact contract.

## 5. Multi-dimensional rate limiting

An IP-only limiter is easily bypassed by a botnet; an account-only limiter is vulnerable to distributed attacks; a global-only limiter lets a single source starve everyone else.

| Limiting dimension | Logical key | Purpose | Risk if used alone |
| --- | --- | --- | --- |
| **IP** | Trusted client IP | Slow down rapid request sources | NAT/proxies and botnets cause false positives or bypass. |
| **Identifier** | HMAC of normalized username/email | Limit guesses against one identity | Attackers rotate identifiers or lock out victims. |
| **Tenant** | Tenant ID from trusted mapping | Prevent noisy neighbors | Pre-auth login needs safe tenant resolution. |
| **Endpoint** | login/signup/reset/change/recovery | Separate workloads and abuse policies | Fails to bound total KDF load without a global cap. |
| **Global** | Service/cluster budget | Protect total CPU/RAM/KDF throughput | May reject valid users if quota is too low. |
| **KDF concurrency** | Local semaphore/worker pool | Protect RAM/CPU right before KDF | Does not replace long-horizon rate limits. |

### One request may consume multiple buckets

For instance, login is checked against IP, identifier, and global budgets. Semantics must be explicit:

- Allow only if **all required buckets** have capacity.
- Check and consume atomically so one bucket does not deduct tokens while another denies.
- If cross-bucket atomicity is impossible on current infrastructure, decide whether partial consumption is acceptable and whether safe reconciliation/refund exists.
- Never let callers know which bucket rejected if that leaks account or tenant state.
- Every request admitted into the KDF must count against the global resource budget, even on a password match.

## 6. Identifier keys, normalization, and privacy protection

Rate limiting by username/email must use the exact same canonicalization rules as registration, login, and recovery. If the same identity maps to different keys due to casing or Unicode representations, attackers can bypass quotas.

One way to avoid storing raw identifiers in Redis keys:

~~~text
identifier_key =
    HMAC-SHA-256(limiter_secret, canonical_identifier)
~~~

This is a pseudonymous key, not truly anonymous data. Protect the secret, version it, and limit retention.

### What to test

- Email domains/usernames are normalized per product rules.
- Dots or plus-tags are not stripped according to email-provider conventions unless policy specifies it.
- Composed and decomposed Unicode are handled consistently.
- Username case sensitivity matches the contract.
- HMAC key rotation does not cause unintended quota resets.
- Redis, logs, and metrics contain no raw emails, usernames, passwords, or key material.
- HMAC keys never use a public secret or plain `SHA-256(identifier)`.
- Hash keys cannot be supplied by clients; the server derives them from canonicalized input.

If the HMAC secret changes, limiter keys change and old counters become invisible. Tests should simulate rotation: verify whether there is a dual-read window for old/new key versions, state migration, or an accepted controlled quota reset. Never silently ignore this impact.

## 7. Accurate IP detection behind reverse proxies and IPv6

If an application trusts client-supplied `X-Forwarded-For` headers directly, an attacker can spoof headers on every request to evade per-IP limits.

### Rules

- Trust forwarded headers only from **proxies/load balancers on a trusted proxy list**.
- Parse the chain according to proxy configuration; never blindly take the first element, which clients can prepend.
- If a request arrives directly from an untrusted source, use the peer address observed by the server.
- Normalize IPv4-mapped IPv6 addresses per policy.
- Canonicalize IPv6 consistently; consider prefix grouping based on threat model and shared-network user impact.
- Never read `X-Real-IP`, `Forwarded`, or `X-Forwarded-For` without verifying which proxy is authorized to set them.
- Never allow clients to select network prefixes or subnet quotas.

### Spoofing tests

| Request | What to verify |
| --- | --- |
| Client sends fake `X-Forwarded-For` directly to app | Does not change the client IP bucket. |
| Request arrives via trusted proxy setting header | IP bucket uses the configured client address. |
| Multiple proxies in chain | Selects the exact address per the defined trusted-proxy algorithm. |
| Duplicate, malformed, or oversized headers | Rejected/ignored per policy; no crash or wrong IP selection. |
| IPv4 and IPv4-mapped IPv6 from same source | Canonicalized consistently per policy. |
| IPv6 within same prefix or across prefixes | Behavior matches policy without surprise false positives. |
| Client rotates IPs while keeping identifier | Identifier limiter still applies. |

Botnets cannot be solved purely with IP rate limits. IP limiting is one layer among many, not proof of identity.

## 8. Testing a token bucket with a fake clock

Rate limiter tests should not depend on real `sleep` calls for each case. Use a fake clock to control time and reproduce exact boundary/refill behavior.

Illustrative Python logic:

~~~python
from dataclasses import dataclass


@dataclass
class Bucket:
    tokens: float
    updated_at: float


class TokenBucket:
    def __init__(self, capacity, refill_per_second, clock):
        self.capacity = capacity
        self.refill_rate = refill_per_second
        self.clock = clock
        self.state = Bucket(capacity, clock())

    def allow(self, cost=1):
        # Clock rollbacks must not push updated_at backward, otherwise
        # the next forward jump could over-grant tokens.
        now = max(self.clock(), self.state.updated_at)
        elapsed = now - self.state.updated_at

        available = min(
            self.capacity,
            self.state.tokens + elapsed * self.refill_rate,
        )

        if cost <= 0 or cost > self.capacity:
            return False

        if available < cost:
            self.state.tokens = available
            self.state.updated_at = now
            return False

        self.state.tokens = available - cost
        self.state.updated_at = now
        return True


class FakeClock:
    def __init__(self, start=1000.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds
~~~

This illustrates **a single bucket in a single process**, not a distributed production implementation. In production, state updates must be atomic across concurrent threads/requests, and clocks must align with the backend or defined semantics.

### Basic test cases

~~~python
def test_token_bucket_allows_burst_then_rejects():
    clock = FakeClock()
    limiter = TokenBucket(
        capacity=3,
        refill_per_second=1,
        clock=clock,
    )

    assert limiter.allow()
    assert limiter.allow()
    assert limiter.allow()
    assert not limiter.allow()


def test_token_bucket_refills_over_time():
    clock = FakeClock()
    limiter = TokenBucket(
        capacity=2,
        refill_per_second=1,
        clock=clock,
    )

    assert limiter.allow()
    assert limiter.allow()
    assert not limiter.allow()

    clock.advance(1.0)
    assert limiter.allow()
    assert not limiter.allow()


def test_clock_rollback_does_not_create_tokens():
    clock = FakeClock(start=100.0)
    limiter = TokenBucket(
        capacity=1,
        refill_per_second=1,
        clock=clock,
    )

    assert limiter.allow()
    clock.now = 99.0
    assert not limiter.allow()
    assert limiter.state.updated_at == 100.0

    clock.now = 101.0
    assert limiter.allow()
~~~

In a real test suite, isolate clock and state fixtures per test. Add tests for `cost > 1`, `cost <= 0`, negative elapsed time, refill capping at capacity, stationary clocks, exact boundaries, and state expiration. Do not casually use floats if production uses integer tokens/microseconds; tests must match real representation to avoid rounding bugs.

## 9. Testing quota boundaries and semantics

Example token bucket with capacity 5, refill 1 token/second:

| Time | Action | Expected result |
| --- | --- | --- |
| t=0 | 5 consecutive requests | 5 allowed. |
| t=0 | 6th request | Denied. |
| t=0.5 | 1 request | Denied because refill < 1 token. |
| t=1.0 | 1 request | Allowed. |
| t=5.0 | Wait for bucket to refill full | Capped at capacity 5, never exceeds 5. |
| t=5.0 | Burst of 6 requests | 5 allowed, 1 denied. |

Cases to verify:

- Exact boundary: token count equals cost.
- Immediately before and after the boundary.
- Refill never exceeds capacity.
- Backward time adjustments from NTP do not mint extra tokens.
- Future timestamps or malformed state are handled safely.
- Key TTL does not expire before the bucket refills per semantics.
- Process restarts do not accidentally reset quotas when state is expected to be shared.
- Configured burst and refill rates match actual behavior.
- Denied requests never drive tokens negative or corrupt timestamps.
- `Retry-After` is non-negative, bounded, and never reveals identifier state.

**Fixed window** requires boundary burst testing; **sliding window** requires exact cutoff pruning tests; **token bucket** requires refill/burst tests; **leaky bucket** requires queue capacity and service-order tests.

## 10. Atomicity across multiple instances

Suppose two auth instances share a quota with one token left. If each instance reads the state, decides to allow, and then writes a decrement, both may admit the request. That is a **race condition**.

### Concurrency tests

~~~text
Given:
    limiter bucket has exactly 1 token remaining
    instances A and B both connect to the shared limiter

When:
    A and B submit concurrent requests

Expect:
    exactly one request is allowed
    the other request is denied
    tokens never go negative
    no corrupt partial updates
~~~

For distributed limiters, **read-refill-check-consume** must be atomic, such as via Redis Lua scripts, backend atomic primitives/transactions, or a dedicated rate-limit service.

### Redis multi-key and cluster

If a decision must check IP, identifier, and global buckets inside a single Lua script, Redis Cluster requires all keys in a multi-key script to map to compatible hash slots per deployment design. Never assume arbitrary keys are atomic across shards.

Design options include:

- Using hash tags so related buckets share a hash slot, if hotspot concentration is acceptable.
- Using a rate-limit service with native multi-dimensional atomic primitives.
- Separating global admission from other quotas with documented semantics.
- Accepting bounded partial consumption and testing exact effects; never assume automatic rollback.

**Never run tests against a single instance only** and declare a distributed limiter safe. Run at least two processes/workers against the real shared backend and test races, failovers, restarts, and key expiration.

## 11. Testing IP, identifier, and global limiters together

A request can be blocked by multiple dimensions. Tests must verify both the **final decision** and token consumption.

| IP bucket | Identifier bucket | Global budget | Result |
| --- | --- | --- | --- |
| Has quota | Has quota | Has quota | Allowed to next stage. |
| Exhausted | Has quota | Has quota | Denied; KDF not run. |
| Has quota | Exhausted | Has quota | Denied; KDF not run. |
| Has quota | Has quota | Exhausted | Denied/overloaded; KDF not run. |
| Exhausted | Exhausted | Exhausted | Denied once; no corrupt partial update. |
| Redis limiter error | Unknown | Local/global fallback | Behavior matches defined degraded policy. |

Whether an IP-denied request should consume identifier/global tokens must be specified beforehand. One option is **check all, then consume all atomically**; another is partial consumption to hinder probing. Both have tradeoffs, so tests should verify the chosen semantics rather than assuming one universal rule.

### Fairness tests

- One IP trying many identifiers cannot exceed the global KDF budget.
- Many IPs trying one identifier still hit the identifier quota.
- One tenant cannot starve other tenants' capacity.
- Legitimate users behind NAT retain usable quota per policy.
- Background rehashing does not starve interactive login slots.
- Successful logins still consume KDF capacity.
- Requests for non-existent accounts using dummy hashes still consume KDF budget when dummy verification actually runs.

## 12. Rate limiting must precede the KDF and pair with a KDF budget

Requests-per-second limits alone do not guarantee RAM safety. One request per second can still strain resources if KDF cost is high; many IPs staying below individual quotas can collectively overwhelm total concurrency.

### Two distinct control layers

| Control | Unit | Protects |
| --- | --- | --- |
| **Rate limit** | Requests/operations over time | Throttles sustained rates and long-term abuse. |
| **Concurrency semaphore** | Simultaneously executing KDFs | Bounds concurrent RAM/CPU usage. |
| **Bounded queue** | Requests waiting for a slot | Prevents unbounded backlogs. |
| **Admission budget** | Work accepted into service/cluster | Keeps throughput within capacity. |

Example with Argon2id `memory_cost` of 64 MiB:

| Concurrent verifications | Estimated KDF memory |
| ---: | ---: |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 16 | 1 GiB |
| 32 | 2 GiB |

This reflects only raw KDF memory cost, excluding runtime/native overhead and other services. Tests must measure actual RSS, queues, CPU, and OOM behavior in production-like containers.

### Invariant to test

~~~text
rate_limit_allow
    AND parameter_guard_pass
    AND kdf_semaphore_acquired
    -> KDF may start

otherwise
    -> KDF invocation count remains unchanged
~~~

If a request passes the limiter but fails to acquire the semaphore, it has not run the KDF. Do not count it as a password mismatch; record capacity rejections separately.

## 13. Protecting signup, reset, password change, and rehash

Login is not the only endpoint consuming KDF resources.

| Endpoint | KDF work | Rate-limit tests |
| --- | --- | --- |
| **Login** | Verify hash; optional dummy verify. | IP + identifier + global + concurrency. |
| **Signup** | Hash new password. | IP/identifier/global quotas, email abuse control, KDF budget. |
| **Password reset** | Hash new password after token validation. | Token verification, recipient/IP quota, KDF budget. |
| **Password change** | Verify old password and hash new password. | Cost approaches two KDFs; test operation-weighted budgets. |
| **Account recovery** | May hash new password or verify credential. | Recovery-specific limits, anti-spam and replay protection. |
| **Rehash-on-login** | Verify legacy then hash new. | Prevent unbounded batch runs; measure total KDF per flow. |
| **Admin reset** | Hash new password. | Admin permissions, audit, and dedicated quota. |

Password change may execute **one verify + one new hash**; rehash-on-login may also execute **verify + new hash**. Thus a successful request can consume nearly double the work of a mismatch. Dashboards should track **KDF operations per flow** and tag `operation=verify/hash_new/rehash`.

### Work prioritization

- **Interactive login verify:** sufficient priority so legitimate users do not wait indefinitely.
- **Password change/reset:** important, with explicit quotas and queues.
- **Background migration/rehash:** lower priority, pauseable when interactive auth traffic spikes.
- **Synthetic health checks:** low frequency and capped.

Never let background migrations exhaust RAM during login spikes, nor let one high-priority endpoint consume the entire KDF pool.

## 14. Account lockout can become a DoS vector

A policy like "lock account permanently after 5 failures" lets an attacker lock out any victim merely by knowing their email. That is **account-lockout DoS**.

### Design elements to test

- Progressive delays/cooldowns instead of easily triggered permanent lockouts.
- Coordinated per-IP, per-identifier, and global limits.
- Identifier limiter applied identically to existing and non-existent accounts.
- Safe recovery/unlock path that does not leak state.
- Prevent attackers from resetting lockouts simply by rotating IPs.
- Avoid locking an account solely because a shared IP/NAT serves many users.
- Tighter policies for privileged accounts, while safeguarding recovery and emergency access.
- MFA step-up reduces risk, but push notifications must not be sent unboundedly.

### Testing account-lockout DoS

1. Create a synthetic account.
2. Send wrong-password requests from one IP for that identifier.
3. Verify progressive throttling/cooldown matches policy.
4. Send requests from a different IP targeting the same identifier.
5. Verify the identifier quota remains in effect.
6. Verify the legitimate user still has a working recovery path.
7. Verify the account is not permanently locked solely by unauthenticated requests.
8. Repeat with a non-existent identifier and compare response behavior.

Never use real employee or customer accounts as test targets.

## 15. Redis outages, failovers, and degraded modes

If Redis holds rate-limit state, a failover can drop unreplicated counters or bucket updates. If the app fails completely open, attackers can exploit that window to trigger unbounded KDF runs.

### Modes to define

| Mode | Behavior | Risk to control |
| --- | --- | --- |
| **Normal** | Shared limiter operational. | Verify atomicity and latency. |
| **Degraded-local** | Per-process limiter + edge/global guard. | Cluster-wide quota scales with instance count. |
| **Fail-closed** | Reject sensitive operations when quota cannot be verified. | Reduced availability; return generic service error. |
| **Recovery** | Reconcile state, restore backend, ramp traffic gradually. | Avoid immediate bursts after counter reset. |

### Testing failovers

- Redis timeout before a decision is made.
- Redis timeout after the script may have committed, with response lost.
- Primary failover losing recent updates.
- Two API instances falling back to local limiters simultaneously.
- Redis returning with inconsistent old/new counters.
- Limiter keys expiring early or getting evicted.
- Network partition between app and Redis.
- Rate-limit backend returning malformed state.
- App restarts while in degraded mode.
- Global KDF admission still enforcing a local ceiling when Redis is down.

**Do not assume local fallback preserves the cluster-wide quota.** If 10 instances each enforce 10 req/s locally, the cluster total can reach 100 req/s. Set conservative local ceilings, edge protections, or an independent global budget.

### Atomicity and ambiguous timeouts

If a Redis script consumed a token but the response was lost, a retry may consume another token. If it had not committed, the retry is the first attempt. Tests must define semantics and accept **bounded over-consumption** if exactly-once delivery is impossible. Never let timeouts automatically bypass the limiter.

## 16. HTTP behavior, Retry-After, and account enumeration

Rate-limit responses themselves can become a side channel. For instance, if only existing accounts receive HTTP 429 while non-existent accounts always return 401, an attacker can infer account existence.

### What to test

- Consistent response policy across invalid-login failure states.
- Identifier quotas applied to both registered and unregistered identifiers.
- Never return `account_locked`, `user_not_found`, or `mfa_enabled` before the caller is authorized to know.
- 429/503 responses reflect limiter/capacity policies unrelated to whether an account exists.
- `Retry-After` is non-negative, bounded, and discloses no internal details.
- Responses contain no Redis keys, remaining per-account quotas, or debug headers.
- Do not cache sensitive auth responses in shared proxies.
- Never return a fake HTTP 200 to mask a pre-KDF rejection or misclassify it as a password mismatch.

### Timing

A generic body is not enough. Test timing distributions across:

- Existing account, wrong password.
- Non-existent account with dummy verification.
- Disabled/locked accounts.
- Legacy bcrypt/PBKDF2 accounts vs. current Argon2id accounts.
- Limiter-rejected requests.
- Redis/KMS/DB dependency failures.

Branches do not need identical nanosecond timings; focus on suppressing account-existence signals and ensuring overload rejections happen **before credential-specific branching** when policy requires.

## 17. Time-based testing, clock skew, and TTL

Rate limiters depend on time. Clock bugs can cause rapid refills, overly long lockouts, or bursts.

### Mandatory tests

- Normal forward clock progression.
- Stationary clock.
- Backward clock jumps from NTP adjustments.
- Forward clock jumps.
- Clock skew between two app instances.
- Backend relying on server time or a consistent clock source.
- Bucket TTL long enough to preserve state until full refill/expiration per semantics.
- Key expiry never resetting quotas prematurely.
- Redis restarts/restores not defaulting token counts to full admission.
- Malformed, future, or negative timestamps handled safely.

For distributed token buckets, use **time managed by the limiter backend** or an architecture-appropriate monotonic source; never trust client-supplied timestamps. Per-process monotonic clocks cannot be compared directly across hosts.

## 18. Property-based and concurrency testing

Rate limiting involves many states and edge cases, making it well suited for property-based testing.

### Properties

- Token count always remains within \([0, B]\).
- Requests are allowed only when tokens satisfy policy cost.
- Refill never exceeds capacity.
- Negative elapsed time never creates tokens.
- After sufficient idle time, the bucket reaches capacity.
- Denied requests never make tokens negative.
- Concurrent updates never admit more requests than defined semantics allow.
- Pre-KDF denials never increment KDF invocations.
- Identifier quotas apply identically whether or not an account exists.
- Key rotation does not silently reset quotas unintentionally.
- Limiter backend errors never default to allow-all.
- Queue depth never exceeds configured bounds.

### Property test pseudocode

~~~python
def property_token_count_never_exceeds_capacity(
    limiter, generated_requests_and_times
):
    for now, cost in generated_requests_and_times:
        limiter.clock.set(now)
        limiter.allow(cost=cost)

        state = limiter.inspect_test_state()
        assert 0 <= state.tokens <= limiter.capacity


def property_rejected_request_never_invokes_kdf(
    auth_service, kdf_spy, rate_limiter
):
    rate_limiter.force_deny()

    response = auth_service.login(
        identifier="synthetic-user@example.test",
        password="synthetic-password-only",
    )

    assert response.is_rate_limited
    assert kdf_spy.invocation_count == 0
~~~

This is **pseudocode**; methods like `set`, `inspect_test_state`, `force_deny`, and `kdf_spy` must be built in the test harness. Never expose test-state APIs in production.

### Concurrency testing

- Launch multiple concurrent workers against a small-quota bucket.
- Use a barrier so requests arrive simultaneously.
- Record allow/deny outcomes and final state.
- Compare outcomes against defined semantics.
- Run across multiple processes/containers against the real backend.
- Repeat around boundaries and during backend timeouts.
- Confirm KDF invocations never exceed admitted requests.

Do not test threads inside a single process only; shared Redis/database races emerge when multiple clients/processes contend concurrently.

## 19. Controlled load and chaos testing

A good load test does more than find peak throughput; it verifies that **when capacity is exceeded, the system rejects cleanly**.

### Load scenarios

1. Baseline with valid and invalid logins at low concurrency.
2. Ramp up requests/sec from a single IP.
3. Ramp up the number of IPs targeting a single identifier.
4. Send many random identifiers to stress dummy KDF handling.
5. Run signup/reset/password change concurrently with login.
6. Increase KDF memory cost in staging to measure headroom.
7. Generate bursts at fixed/sliding window boundaries.
8. Run multiple instances sharing one limiter.
9. Kill Redis or inject network latency/partitions.
10. Terminate a subset of auth nodes to simulate failover.
11. Trigger gateway retries in the test environment.
12. Reconcile request counts, limiter decisions, KDF invocations, queues, and RSS.

### Metrics to record

| Metric | What to observe |
| --- | --- |
| Allow/deny rate | Are quotas enforced accurately? |
| KDF invocation count | Did any blocked requests still execute KDF? |
| KDF p50/p95/p99 | Is latency from KDF cost or queueing? |
| Queue depth/wait | Is the queue bounded? |
| RSS/peak memory/OOM | Does memory-hard load stay within budget? |
| CPU utilization | Does CPU saturation precede RAM limits? |
| Redis latency/errors | Is the limiter dependency a bottleneck? |
| 429/503 distribution | Does overload match the error contract? |
| Successful login rate | Are legitimate users served at target load? |
| False-positive rate | Are NAT/busy-tenant users blocked excessively? |

### Chaos tests

- Redis primary failover.
- Network partition between auth service and limiter.
- Auth node crash with in-flight KDFs.
- Global quota service slow or unavailable.
- Clock skew across nodes.
- Autoscaling replica scale-up/scale-down.
- HMAC limiter secret rotation.
- Key eviction or storage pressure.
- KMS/pepper unavailability.
- Metrics exporter outage.

Never run these tests on production without explicit approval and rapid rollback/kill mechanisms. Use synthetic accounts, bounded traffic generators, and production-like staging environments.

## 20. Practical scenario: many IPs fill the KDF pool before any single IP hits its quota

A service sets a per-IP quota of 10 login attempts/minute. An attacker uses 1,000 IPs, each sending 5 requests/minute. Every IP passes the per-IP limiter, yet total traffic reaches 5,000 requests/minute. With an Argon2id `memory_cost` of 64 MiB, just 32 concurrent verifications represent roughly 2 GiB of estimated KDF memory.

### Investigation

1. Inspect total KDF operations and in-flight counts by service/region.
2. Check IP distribution; never put raw IPs in metric labels.
3. Verify whether per-identifier and global budgets are functioning.
4. Determine how much workload comes from dummy verification.
5. Cross-check queue wait, capacity rejections, RSS, CPU, and OOM events.
6. Verify whether the Redis limiter suffered key fragmentation or failover counter loss.
7. Confirm trusted-proxy parsing prevents IP spoofing.
8. Check whether gateway retries are amplifying requests.

### Actions

- Retain per-IP quotas while adding **identifier and global KDF admission**.
- Cap in-flight KDFs via a local semaphore and bounded queue.
- Decouple background rehashing from interactive login.
- Enable edge/WAF or bot mitigation per policy.
- Apply progressive challenges/risk policies without disclosing account existence.
- Return 429/503 when capacity saturates; never slash Argon2id cost.
- Monitor false positives for legitimate users behind NAT.

### Recovery criteria

- In-flight KDFs remain within budget.
- Queue depth returns to normal levels.
- Zero OOMs or crash loops.
- Valid logins meet SLOs under target load.
- Zero MFA, rate-limit, or KDF bypasses.
- Limiter state and degraded mode remain clearly observable.
- No identifiers or secrets leak via telemetry.

## 21. Production checklist

1. **Define threat models and quota semantics** per endpoint before deploying limiters.
2. **Multi-dimensional rate limiting:** trusted IP, normalized identifier, tenant/route, and global.
3. **Apply quotas to both existing and non-existent identifiers** to prevent enumeration.
4. **Use token bucket/sliding window/fixed window with clear burst and boundary behavior**, not just algorithm names.
5. **Atomic updates** for distributed state; test two or more instances contending for quotas.
6. **Trusted proxy parsing** and IPv4/IPv6 canonicalization tested against spoofing.
7. **Privacy-preserving limiter keys**, versioned HMAC identifier keys with a rotation plan.
8. **Denied requests never invoke the KDF**; assert with test spies/counters.
9. **Local semaphore + bounded queue** protect memory-hard KDFs even when Redis is down.
10. **Parameter guards** reject out-of-policy PHC/cost values before KDF allocation.
11. **Account for operation costs** across verify, hash-new, password change, and rehash; never let clients choose weights.
12. **Avoid permanent account lockouts** that attackers can exploit to DoS victims.
13. **Budget dummy verification** through the same limiters/semaphores; measure dummy load separately.
14. **Redis failover/degraded modes** have documented behavior; never fail completely open.
15. **Clock/TTL semantics** tested for clock skew, boundaries, restarts, and key expiration.
16. **Bounded retries and circuit breakers** never multiply KDF runs or create unbounded queues.
17. **Consistent 429/503/Retry-After** responses without leaking account existence or limiter keys.
18. **Metrics and logs** track allow/deny, KDF invocations, queues, RSS, false positives, and backend errors without PII or secrets.
19. **Load/chaos tests** exercised with synthetic accounts, many IPs, multiple processes, Redis outages, and node losses.
20. **Never lower Argon2id/bcrypt/scrypt/PBKDF2 costs** to fix DoS; handle overload via admission control, capacity, and graceful rejection.

**Key takeaway:** Rate limiting for password hashing must prove two things: **unauthorized requests never trigger the KDF**, and **total admitted requests never exceed safe serving capacity**. Per-IP limits alone cannot stop botnets; hard per-account lockouts enable victim DoS; single Redis limiters can lose state on failover. Combine IP, identifier, tenant, and global quotas with atomic updates, local KDF semaphores, bounded queues, trusted proxies, privacy-safe telemetry, and concurrency/load/chaos testing. Under overload, reject cleanly and preserve KDF policy rather than silently weakening password storage.

**References:** [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html), [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [Redis Programmability / Lua scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/), [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/), [Prometheus Metric Types](https://prometheus.io/docs/concepts/metric_types/), [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Quotas and capacity numbers in this lesson are illustrative only; benchmark, threat-model, and test on real infrastructure before applying.
