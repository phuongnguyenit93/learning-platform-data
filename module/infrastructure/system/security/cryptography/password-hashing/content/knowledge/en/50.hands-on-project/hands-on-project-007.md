# Setting Up Rate Limiting

## Project Objective

In this hands-on project, you will build a rate-limiting layer for a login service that uses password hashing. The goal is to restrict online password guessing and reduce the risk of attackers exhausting CPU and memory by flooding Argon2id verification requests, while keeping login accessible for legitimate users.

You will design multi-dimensional limits, store shared counters across instances, return safe responses, record abuse signals, and test under both normal and adversarial load. The project also extends these principles to the password reset request endpoint.

Rate limiting protects online endpoints. It does not slow down offline guessing against a stolen copy of the password hash database. To counter that scenario, the system must still use a dedicated password hashing algorithm with unique salts and appropriate cost, protect the hash store and backups, and respond to incidents upon signs of data exposure.

## Context and Requirements

Suppose you are responsible for an authentication service for an application running multiple instances behind a load balancer. Passwords are verified using an Argon2id library with benchmarked parameters. Each verification can consume substantial CPU and memory, so a bot sending thousands of requests can cause overload even without guessing any password correctly.

The initial version of the application only rate-limited login attempts by IP address. Through testing, the team discovered weaknesses:

- A shared IP can represent many legitimate employees, so an overly low threshold disrupts an entire office.
- Bots can distribute requests across many IPs to evade the limit.
- Limiting solely by account allows an attacker to intentionally exhaust another user's quota and cause denial of service.
- In-memory counters on individual instances do not enforce consistent limits when requests are distributed across multiple machines.
- Counting failed logins only after verification still allows an attacker to force the server to run password hashing repeatedly.
- Returning distinct messages for rate-limited vs. non-existent accounts can leak account information.

The new system must meet these requirements:

1. Enforce limits prior to the resource-intensive password verification operation.
2. Combine multiple dimensions: normalized account identifier, source IP or network, and overall service-wide limits.
3. Use a shared counter store with atomic update operations across multiple instances.
4. Avoid hard-locking accounts solely because of multiple failed login attempts.
5. Do not disclose whether an account exists via response content.
6. Enforce concurrency limits and queue protection to bound Argon2id CPU and memory usage.
7. Maintain metrics, logs, and alerts that contain no passwords, hashes, or tokens.
8. Support threshold tuning based on benchmarks and real traffic.

## Proposed Architecture

Each login request passes through the following steps:

~~~mermaid
flowchart TD
    A[Receive login request] --> B[Validate format and normalize identifier]
    B --> C[Generate pseudonymous identifier key and IP key]
    C --> D[Check shared token buckets]
    D -->|Limited| E[Return generic response and Retry-After]
    D -->|Allowed| F[Check concurrency limit]
    F -->|Overloaded| G[Temporary response without unbounded queuing]
    F -->|Slot available| H[Look up account]
    H --> I[Verify hash or dummy hash]
    I --> J{Credentials valid?}
    J -->|No| K[Record failure and risk signal]
    J -->|Yes| L[Check MFA and account status]
    L --> M[Issue session]
    K --> N[Generic login response]
    M --> O[Success response]
~~~

The rate limiter can be implemented in the authentication service middleware, but counters must reside in a shared store such as Redis or an equivalent quota service. Local per-instance counters should only serve as a fallback protection layer when the shared store is temporarily unavailable.

## Choosing a Limiting Algorithm

A rate limiter must define allowed capacity, recovery rate, and behavior when limits are exceeded.

| Algorithm | How it works | Pros | Cons |
|---|---|---|---|
| Fixed window counter | Counts requests in each fixed time window | Simple to implement, minimal data | Can allow bursts across window boundaries |
| Sliding window log | Stores timestamps of each request within a rolling window | Window-accurate | Higher memory and operation cost under high traffic |
| Sliding window counter | Combines current and previous windows | Approximates sliding window, more memory-efficient than log | Approximation; requires understanding the math |
| Token bucket | Tokens refill over time; each request consumes a token | Permits bounded bursts and controls average rate | Requires time handling and atomic state updates |
| Leaky bucket | Requests are processed at a steady output rate | Smooths traffic | Can increase latency if queue is unbounded |

In this exercise, use a token bucket for identifier and IP limits. Use a separate concurrency limit for the password verification operation because a token bucket controls arrival rate but does not directly cap how many computations are executing simultaneously.

## Designing Limiting Dimensions

No single threshold fits every service. Combine the following dimensions:

| Dimension | Suggested key | Purpose | Misconfiguration risk |
|---|---|---|---|
| Account identifier | HMAC of normalized identifier | Restricts trying many passwords against one account | Can be abused to harass or DoS an account |
| Source IP or network | HMAC of IP or network prefix per policy | Restricts bots from one source | NAT, corporate proxies, or mobile networks can aggregate many users |
| Device or risk signal | Pseudonymous device ID, risk cookie, or anti-bot signal | Adds context when trustworthy | Can affect users switching devices or clearing cookies |
| Service-wide | One or more aggregate buckets | Protects system and provider capacity | Too low a threshold can cause widespread disruption |
| Concurrency | Bounded semaphore or worker pool | Caps concurrent hash verifications | Without proper timeouts and release, slots can leak permanently |

Identifiers used as keys must be normalized according to the system's exact rules. For example, do not arbitrarily strip dots or plus-tags in emails unless the identity rules specify doing so. Do not put plaintext emails or usernames into Redis keys, metric labels, or logs. HMAC-SHA-256 with a dedicated secret can produce stable pseudonymous keys; manage and rotate that secret per procedure.

For IPs, consider IPv4/IPv6 networks and trusted proxies. Extract client addresses only from forwarded headers overwritten by configured trusted proxies; never trust arbitrary client-supplied headers. Limiting by both exact IP and network prefix can help in certain scenarios, provided shared-network impact is tested.

### Two Distinct Counting Layers

To both protect resources and detect password-guessing behavior, separate two signal types:

**Admission control layer:** consumes tokens before account lookup and password verification. This layer counts every structurally valid request regardless of whether the result is right or wrong. It bounds resource-heavy computations and reduces response discrepancies between existing and non-existing accounts.

**Failure signal layer:** after verification, records wrong attempts by identifier and source signals. This layer detects password-guessing patterns, triggers CAPTCHA or additional verification challenges, and feeds events into fraud detection. Do not use this counter to permanently lock accounts simply because someone else repeatedly submits wrong passwords.

Upon successful login, failure counters may be cleared or decremented per policy. However, the admission bucket still follows its token refill rate to protect processing capacity. Success should not automatically clear risk signals from other sources.

### Responses by Dimension

Not every exhausted bucket should trigger the exact same action:

| Exhausted dimension | Recommended response |
|---|---|
| IP or network prefix | Temporarily throttle requests from that source; if many legitimate users share NAT, shift to challenges or tune thresholds using risk signals |
| Service-wide | Load shed or return temporary error responses to keep the service stable; do not attempt extra verifications past budget |
| Concurrency | Fail fast or wait in a very short bounded queue; release slots across all code branches |
| Account identifier | Elevate risk level, require appropriate challenges/MFA, or apply a short recoverable delay; avoid hard lockouts based solely on this bucket |

The identifier bucket still helps detect multi-password attempts against a single target even when bots rotate IPs. However, if merely knowing a victim's username allows exhausting their bucket and blocking login, that bucket becomes a DoS tool. Therefore, treat it as a signal to increase verification and combine it with source, device, login history, and failure signals. Only hard-reject on the account dimension when governed by an approved risk policy with a reliable recovery path for legitimate users.

## Lab 1: Determining Initial Thresholds

Before configuring limits, measure the cost of password verification in a staging environment whose hardware and setup closely match production.

Record:

- Verification p50, p95, and p99 latencies.
- Additional CPU and memory usage under multiple concurrent verifications.
- Maximum concurrent verifications the service can run while maintaining its SLO.
- Normal login traffic per minute and per hour, including peak hours.
- Distribution of users behind a single IP, such as offices or mobile networks.
- Typical rate of user password typos under normal conditions.

Example initial configuration for the lab:

| Bucket | Capacity (burst) | Refill | Notes |
|---|---:|---:|---|
| Per identifier | 5 tokens | 1 token every 12 seconds | Limits concentrated attempts against one identifier |
| Per IP | 20 tokens | 1 token every 3 seconds | Allows small bursts from one source |
| Per source network | Benchmark-based | Benchmark-based | Improves detection of distributed bots in a network block |
| Service-wide | Based on measured capacity | SLO-based | Prevents total traffic from exceeding budget |
| Verify concurrency | Based on CPU/RAM budget | Released after verify | No unbounded queuing |

The numbers in the table are only starting points for a lab environment. Never copy them verbatim into production. An organization with shared networks, heavy traffic, or high-availability requirements must re-measure, load test, and tune based on actual data.

Set account limits high enough for legitimate users to correct typing mistakes. Upon repeated failures, prefer additional challenges or short recoverable wait times over long-term account lockouts. For shared IPs, avoid letting one user exhaust the entire quota for everyone else.

## Lab 2: Generating Safe Rate-Limit Keys

Generate pseudonymous keys from normalized identifiers. For example:

~~~text
normalized_id = normalize_identifier(input_identifier)
account_key = HMAC_SHA256(rate_limit_secret, normalized_id)

trusted_client_ip = resolve_client_ip_from_trusted_proxy_chain(request)
ip_key = HMAC_SHA256(rate_limit_secret, canonicalize_ip(trusted_client_ip))

keys = [
    "rl:login:account:" + account_key,
    "rl:login:ip:" + ip_key,
    "rl:login:global"
]
~~~

The secret used for HMAC must reside in a secret manager, never in source code or logs. Keep this secret separate from any pepper used in password hashing; the two serve different lifecycles and blast radii.

Non-existent identifiers still generate an account key directly from the user-submitted string. This ensures identical rate-limiting rules apply before account lookup and reduces the risk of leaking accounts via response differences. Never put HMAC keys into high-cardinality metric labels; use aggregated metrics by bucket or event type.

## Lab 3: Implementing a Token Bucket with Redis

A token bucket stores the current token count and the last updated timestamp. When a request arrives, the system refills tokens based on elapsed time, capped at capacity, and consumes one token if sufficient tokens remain.

Pseudocode:

~~~text
function take_token(bucket, now):
    elapsed = max(0, now - bucket.updated_at)
    bucket.tokens = min(
        bucket.capacity,
        bucket.tokens + elapsed * bucket.refill_per_second
    )
    bucket.updated_at = now

    if bucket.tokens >= 1:
        bucket.tokens = bucket.tokens - 1
        return ALLOWED
    else:
        retry_after = (1 - bucket.tokens) / bucket.refill_per_second
        return LIMITED(retry_after)
~~~

In a multi-instance environment, reading, refilling tokens, and writing state back must be atomic. If each instance reads and writes separately, two concurrent requests can see the same token and exceed the limit.

You can use a Redis Lua script to update bucket state on the Redis side. The example below illustrates a single bucket; in multi-dimensional implementations, extend this into a single script checking all buckets atomically or use a quota primitive with equivalent guarantees.

~~~lua
-- KEYS[1] = bucket key
-- ARGV[1] = capacity
-- ARGV[2] = refill tokens per second
-- ARGV[3] = request cost

local capacity = tonumber(ARGV[1])
local refill = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])

local t = redis.call("TIME")
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000
local values = redis.call("HMGET", KEYS[1], "tokens", "updated_at")

local tokens = tonumber(values[1]) or capacity
local updated_at = tonumber(values[2]) or now
if now < updated_at then
    now = updated_at
end

local elapsed = now - updated_at
tokens = math.min(capacity, tokens + elapsed * refill)

local allowed = 0
local retry_after = 0
if tokens >= cost then
    tokens = tokens - cost
    allowed = 1
else
    retry_after = math.ceil((cost - tokens) / refill)
end

redis.call("HSET", KEYS[1], "tokens", tokens, "updated_at", now)
local ttl_ms = math.ceil((capacity / refill) * 2000)
redis.call("PEXPIRE", KEYS[1], ttl_ms)

return {allowed, math.floor(tokens * 100) / 100, retry_after}
~~~

This Lua snippet illustrates a single bucket and assumes valid `capacity`, `refill`, and `cost` with `refill > 0`. Before production use, add parameter validation, Redis error handling, TTL bounds, and concurrency tests. If checking multiple buckets via separate independent commands, a request could consume a token from the first bucket and then be rejected by the second. That approach is conservative but causes uneven quota consumption; a multi-key script can check all buckets first and deduct tokens only when every bucket allows the request.

With Redis Cluster, keys handled in the same Lua script must satisfy cluster hash-slot rules. Hash tags can be used for keys in a control group, or a quota service supporting multi-dimensional limits can be chosen. Consider single-shard load if every request routes through the same global key.

Do not use individual instances' local clocks as the time source for shared buckets. The Lua example fetches time from Redis to minimize drift across machines. When Redis is unavailable, whether to fail-open or fail-closed must be decided based on risk and availability requirements; for resource-intensive password verification endpoints, maintain local rate limits and concurrency guards as a fallback layer while alerting immediately.

## Lab 4: Combining Buckets and Concurrency Limits

After admission buckets allow a request, the service must acquire a slot from a worker pool or semaphore dedicated to password verification.

Logic example:

~~~text
if not distributed_rate_limit_allows(account_key, ip_key, global_key):
    return generic_limited_response()

slot = verify_semaphore.try_acquire(timeout = short_timeout)
if slot is unavailable:
    record_overload_signal()
    return temporary_overload_response()

try:
    account = lookup_account(normalized_identifier)
    if account exists:
        valid = password_hash_library.verify(
            submitted_password,
            account.password_hash
        )
    else:
        valid = verify_against_precomputed_dummy_hash(submitted_password)

    record_authentication_outcome(valid)
finally:
    verify_semaphore.release(slot)
~~~

Dummy hashes reduce timing differences between existing and non-existent accounts, but dummy verification also consumes resources. Execute it only after admission control and within the concurrency budget. The dummy hash must use the same algorithm and comparable cost to the active configuration; never use a weak hash or a noticeably cheaper computation.

The semaphore must be released in a `finally` block or equivalent construct so slots do not leak on exceptions or timeouts. Any queue waiting for a slot must be bounded with a short timeout. An unbounded queue merely converts a request-flood attack into a memory-exhaustion attack.

If the service supports multiple hash types with differing costs, workers or budgets may be partitioned by algorithm class so legacy records cannot monopolize capacity. Measure under realistic load before applying.

## Lab 5: Handling Failures Without Locking Accounts

After verification returns false, record a failure signal against the pseudonymous identifier and source. This signal can trigger:

- Raising the risk level for subsequent requests.
- Requiring CAPTCHA or additional challenges when automation signals appear.
- Requiring MFA or step-up verification if policy allows and the user is enrolled.
- Short, automatically recovering progressive delays.
- Security alerts when many identifiers are tried from one source or one identifier is targeted from many sources.

Never hard-lock accounts based solely on failed attempt counts. Attackers can intentionally submit wrong passwords to lock out victims. If disabling an account is ever needed, it must be driven by strong risk signals or a governed security workflow.

User-facing responses should avoid disclosing sensitive reasons. For instance, a generic message like "Unable to sign in with the provided credentials. Please check your input or try another verification method" reveals less than "This account is locked due to 5 failed attempts."

For rate-limited requests, return HTTP 429 and a `Retry-After` header where appropriate. If a response could be used to probe account status, keep response content and structure consistent. During global service overload, HTTP 503 may better indicate temporary service unavailability. Never return remaining attempt counts or per-account bucket details to the client.

## Lab 6: Protecting the Password Reset Endpoint

Rate limiting does not apply only to login. The password reset request endpoint can also be abused for mass mailing, account enumeration, or resource exhaustion.

Configure separate buckets for:

- Normalized identifier: limits reset requests for the same address, even if no account exists.
- Source IP or network: curtails bots issuing requests from one source.
- Service-wide and email provider: protects queues, mail quotas, and costs.
- Reset completion endpoint: limits token guessing attempts, especially if short codes are used.

Long, random reset tokens (such as 32 bytes from a CSPRNG) have high entropy. For such tokens, rate limiting remains helpful for load reduction and abuse detection, though it does not replace randomness and expiration. If short OTPs are used, stricter attempt limits are required due to the smaller guessing space.

Do not lock accounts upon repeated reset requests. Return the same message for both existing and non-existent identifiers. Send links only to verified email addresses. Opening the reset page via GET must not consume the token; the completion POST verifies the token and updates the password hash inside a transaction.

## Lab 7: Observability and Alerting

Build a dashboard covering these metrics:

| Metric | Labels or breakdown dimensions | Purpose |
|---|---|---|
| `auth_requests_total` | outcome, environment, service | Track total login requests |
| `auth_rate_limited_total` | dimension: account/ip/global | Identify which limit is firing |
| `password_verify_duration_seconds` | algorithm, result | Measure verification latency |
| `password_verify_inflight` | service, instance | Monitor active concurrent verifications |
| `password_verify_queue_depth` | service | Detect abnormal queue growth |
| `auth_failures_total` | reason category, service | Detect failed-login trends |
| `password_reset_requests_total` | outcome | Track reset requests |
| `rate_limiter_backend_errors_total` | backend, operation | Detect Redis or quota service errors |

Never use emails, usernames, full IPs, tokens, or hashes as metric labels due to high cardinality and data exposure risks. Controlled security logs can support incident investigations; logs must still exclude passwords, hashes, tokens, and secrets.

Configure alerts when:

- Rate-limited request ratios spike above baseline.
- One source targets many identifiers or one identifier is targeted from many sources.
- CPU, memory, concurrent verifications, or queue depth approach thresholds.
- Verification p95/p99 latency breaches SLO.
- Redis or quota backend errors, timeouts, or latencies climb.
- Login failure rates surge simultaneously with reset request volume.

Each alert must specify verification steps, recipients, and mitigation actions. Never bulk-lock accounts automatically based solely on a rate-limit metric.

## Lab 8: Testing

Write unit tests for the token bucket and integration tests against shared Redis. Then run load tests in staging using synthetic accounts.

| Test case | Execution | Expected result |
|---|---|---|
| Burst within capacity | Send requests faster than refill without exceeding capacity | Requests within burst are allowed |
| Exceeding capacity | Send more requests after bucket empties | Requests are limited with an appropriate retry time |
| Token refill | Wait a known interval and send again | Tokens recover per refill rate, capped at capacity |
| Two instances sharing Redis | Distribute concurrent requests across multiple instances | Total allowed requests match a single shared bucket |
| Account bucket | Submit multiple passwords for one identifier from many IPs | Account dimension triggers limit |
| IP bucket | Submit multiple identifiers from one source | IP dimension triggers limit |
| Non-existent account | Submit an identifier absent from the database | Response does not leak account status; admission limits still apply |
| Shared network | Many legitimate users log in from the same IP | Limits do not cause widespread disruption; tuned to traffic |
| Distributed bot | Send requests from multiple sources to one identifier | Account bucket and failure signals detect activity |
| Concurrency saturation | Generate many concurrent verify requests | Active verifications stay within budget; queue remains bounded |
| Redis timeout | Slow down or drop quota backend connectivity in staging | Fallback matches policy, alerts fire, no unbounded load |
| Reset flood | Send many reset requests for one identifier and across IPs | Delivery throttled; account not locked; generic response |
| Token replay | Resubmit the same reset token | Only one completion succeeds |
| Success after failures | Fail attempts then log in correctly | Failure signal handled per policy; admission bucket refills normally |
| Clock skew | Simulate skewed client clocks | Bucket uses shared time source, no abnormal token refills |

### Load Testing

Run at least three load profiles:

1. **Normal load:** simulate peak hours with realistic success/failure ratios. Confirm p95/p99 and limit rates do not hinder legitimate users.
2. **Burst load:** send short-term bursts exceeding normal rates. Confirm token buckets absorb bursts up to capacity and throttle excess traffic.
3. **Adversarial load:** try many passwords against one account, many accounts from one IP, and one account from many IPs. Confirm limiting dimensions coordinate and concurrency keeps CPU/RAM within budget.

Never run load tests against production without approval, a testing window, and blast-radius controls. Use controlled accounts, data, and load generators.

## Lab 9: Rate Limiter Incident Troubleshooting

**Scenario A — Legitimate users are being rate-limited**

1. Check which dimension triggered: account, IP, network, global, or concurrency.
2. Verify whether the IP is a shared NAT/proxy and whether forwarded headers originate from trusted proxies.
3. Compare thresholds against baseline traffic and normal typo rates.
4. Tune buckets or apply appropriate challenges per approval; do not disable the entire rate limiter.
5. Monitor login success rates and throttled request counts after adjustment.

**Scenario B — Distributed bots bypass IP limits**

1. Identify targeted identifiers across multiple sources using controlled pseudonymous data.
2. Inspect account buckets, failure signals, device/risk signals, and total traffic.
3. Strengthen challenges or tighten identifier-level limits temporarily if justified.
4. Protect verification capacity using global rate limits and concurrency caps.
5. Preserve evidence and review thresholds after the event ends.

**Scenario C — Redis rate limiter is unavailable**

1. Check health, latency, connection pool, memory, and script errors.
2. Determine whether the system is configured to fail-open or fail-closed per approved policy.
3. Activate local limits and concurrency caps when the shared backend is down.
4. Shed load or temporarily throttle traffic if verification capacity approaches budget.
5. Restore the backend, inspect bucket states, and ensure no queued backlog releases all at once.
6. Document impact duration, rejected requests, and configuration changes.

**Scenario D — CPU or memory spikes**

1. Compare admitted requests, in-flight verifications, queue depth, and Argon2id latency.
2. Verify whether the limiter was placed after the verify step; if so, fix processing order.
3. Reduce admission rate or concurrency per the approved operations runbook.
4. Check whether repeated requests, non-existent accounts, or dummy verifications are exceeding budget.
5. Modify Argon2id parameters only after benchmarking and security review; never arbitrarily lower hash cost to handle a load incident.

## Project Acceptance Criteria

You complete the project when you can demonstrate:

- Requests are limited prior to executing password verification.
- Account, IP, and global buckets behave consistently across at least two instances.
- Token bucket updates are free of race conditions.
- Verification concurrency and queues have explicit bounds.
- Responses do not disclose whether an account exists.
- Legitimate users behind NAT are not unduly impacted under normal load.
- Rotating across multiple IPs cannot easily bypass identifier limits.
- Repeated failures generate risk signals without automatically locking accounts long-term.
- Reset endpoints have dedicated rate limits and do not leak tokens.
- Metrics, logs, and alerts contain no passwords, password hashes, tokens, or secrets.
- Runbooks exist for Redis failures, distributed bots, false positives, and Argon2id overload.
- Final thresholds are justified by benchmarks and load tests, not merely sample numbers.

## Deliverables

Save the following outputs in the hands-on project workspace:

1. Architecture diagram showing the rate limiter and placement of admission control, password verification, and failure signals.
2. Bucket configuration table detailing capacity, refill rate, scope, and threshold rationale.
3. Rate-limiting middleware or module backed by a shared counter store.
4. Concurrency cap and queue-limit configuration for password verification.
5. Unit tests, multi-instance integration tests, and staging load tests.
6. Dashboard or specification of metrics, alerts, and operational thresholds.
7. Runbook for Redis failures, false positives, distributed bots, and hash verification overload.
8. Acceptance report documenting benchmark figures, p95/p99, CPU/RAM usage, and remaining limitations.

Do not include real identifiers, passwords, password hashes, or secrets in deliverables. Use synthetic accounts and data, and clearly mark any illustrative thresholds that must be tuned before production use.
