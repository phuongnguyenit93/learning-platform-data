# Measuring Rate Limits

Rate limiting restricts how many requests a user, network address, or system can send within a given time window. In the login flow, its goal is to slow online password guessing and protect the resources used to verify passwords. Measuring rate limits confirms that limits are properly enforced, detects when legitimate users are blocked, and reveals when password verification load approaches serving capacity.

Rate limiting protects only the online authentication flow. If an attacker already obtained the database of password hashes, they can guess passwords offline without going through the login endpoint. Therefore, rate limiting must be paired with an appropriate password hashing algorithm, unique per-password salts, tuned cost parameters, and a hash upgrade process.

## 1. Defining What to Limit

A login request and a password verification operation are two distinct quantities. A request can be rejected before the system looks up the account or runs the password verification function. This is crucial: hashing algorithms like Argon2id, bcrypt, scrypt, or PBKDF2 consume CPU and potentially significant memory. If every request runs hashing before limits are checked, rate limiting will not protect the most expensive resource.

A policy typically combines multiple scopes:

- **Per account:** limits failed authentication attempts for the same login identifier. The limit key should be built from a canonicalized identifier; an HMAC with a service secret key can be used to avoid storing raw emails or usernames in the counter store.
- **Per source:** limits requests from an IP or network range over a short period. This scope helps block a single source sending too many requests, while accounting for NAT, corporate networks, and mobile networks where many users share an IP.
- **Per device or session:** adds signal when the system has a trusted device identifier. Cookies or device fingerprints should not be treated as absolute proof of identity.
- **Service-wide:** limits total concurrent verifications or requests allowed into the queue. This layer protects CPU, memory, and workers during traffic spikes or attacks distributed across many IPs.

Accounts should not simply be hard-locked after a few wrong attempts. Attackers can intentionally submit wrong passwords to lock out other users. Combining per-account limits with per-source limits, progressive delays, or additional verification steps reduces this risk. Specific policies must balance system protection with legitimate users' ability to log in.

## 2. Choosing How Limits Are Calculated

Before measuring, document the components of the policy: scope of application, maximum count, time window, handling of requests exceeding the threshold, and how counters reset.

| Mechanism | How It Works | What to Measure |
|---|---|---|
| Fixed window | Counts requests in fixed intervals, such as per minute | May allow a burst at the end of one window and another burst right at the start of the next |
| Sliding window | Counts requests over a rolling interval from the current timestamp | Measure accuracy at time boundaries and counter storage cost |
| Token bucket | Tokens refill at a configured rate; each request consumes a token | Measure sustained rate, burst capacity, and recovery time after bursts |

For example, an illustrative policy might allow at most 5 failed authentications per account in 10 minutes, while also limiting requests per IP and capping concurrent password verifications. These numbers only illustrate testing methods; production thresholds must be chosen from real load data and product requirements.

When a request exceeds the limit, the service usually returns HTTP `429 Too Many Requests` and may include `Retry-After` to indicate when to retry. Login response contents should avoid revealing whether an account exists. The system must also trust the right edge proxy when determining IP; do not read `X-Forwarded-For` blindly from arbitrary clients, as clients can spoof this header to bypass limits.

## 3. Collecting Useful Metrics

Record the rate limiter's decision at the moment it allows or rejects a request, prior to running password hash verification. At minimum, collect the following metrics:

| Metric | Meaning | How It Is Used |
|---|---|---|
| Total login requests | Incoming traffic to the endpoint | Denominator for calculating rate-limited ratio |
| Allowed and rate-limited requests | Limiter decision outcomes | Verify thresholds are enforced and detect spikes |
| Actual password verifications executed | KDF workload performed | Confirm blocked requests do not consume hashing resources |
| Password verification duration p50, p95, p99 | Verify function latency distribution | Detect latency growth from KDF parameters, CPU load, or memory pressure |
| Concurrent verifications and queue depth | Processing capacity utilization | Detect risk of worker saturation |
| Successful, failed, and rate-limited logins | Impact on users and anomaly signals | Monitor both protection effectiveness and impact on legitimate logins |
| `Retry-After` and time until retry allowed | Wait time experienced by users | Verify recovery behavior after hitting thresholds |

From these metrics, several operational indicators can be computed:

\[
\text{Rate-limited ratio} = \frac{\text{Rate-limited requests}}{\text{Total login requests}} \times 100\%
\]

\[
\text{KDF execution ratio} = \frac{\text{Password verifications executed}}{\text{Total login requests}} \times 100\%
\]

\[
\text{Limit enforcement lag} = t_{\text{first blocked request}} - t_{\text{threshold reached}}
\]

Limit enforcement lag should be near zero within the measurement system's resolution. If request $N+1$ is still allowed after $N$ requests have reached the threshold, inspect window calculation, counter atomicity, and state synchronization across instances.

Do not put passwords, password hashes, session tokens, emails, usernames, or raw IPs into metric labels. Labels with continuously varying values like `user_id` inflate cardinality and can overload the monitoring system. Use low-cardinality labels such as `scope`, `decision`, `policy`, and `reason`; to investigate a specific event, use logs with appropriate access controls, retention periods, and redaction rules.

## 4. Measurement Procedure in Test Environments

Perform measurements in staging or an authorized test environment using test accounts and synthetic data. Never generate password-guessing load against real user accounts.

1. **Document configuration:** record limit scopes, thresholds, windows, counting algorithm, reset rules, and over-limit responses. Separately record KDF configuration such as algorithm, memory cost, time cost, and parallelism to correlate with verify times.
2. **Measure baseline:** send low request volume similar to expected legitimate traffic. Record throughput, endpoint latency, verify latency, CPU, memory, and concurrent verifications.
3. **Test boundaries:** send the exact threshold number of requests, then send one more. Confirm allowed count, blocked request, status code, and `Retry-After` match the policy.
4. **Test recovery time:** wait past the window expiration or token refill period and resend. Confirm the limiter reopens on time and does not hold blocks longer than configured.
5. **Test multiple dimensions:** test multiple IPs against one account, multiple accounts from one IP, and concurrent requests hitting different instances. This uncovers limits enforced only locally on one host or bypassed by distributing sources.
6. **Test KDF load:** generate controlled test load to observe concurrent verifications, queues, p95/p99, CPU, and memory. Confirm global limits or semaphores prevent concurrent hashes from exceeding configured capacity.
7. **Test failure scenarios:** simulate counter store unavailability, timeouts, or connection errors. Confirm fail-open/fail-closed behavior matches the design decision and triggers operational alerts.
8. **Reconcile and archive results:** compare requests sent against allowed, blocked, and actual verifications executed. Save configuration, timestamp, results, and service version so future runs can be compared.

Sample test matrix:

| Scenario | Expected Result |
|---|---|
| Valid requests below threshold | Processed; latency within baseline |
| Request N+1 after exhausting N attempts | Blocked per policy; KDF does not run if limiter precedes verify |
| Retry after window expires | Evaluated against fresh counter or refilled tokens |
| Multiple IPs trying one account | Per-account limit remains effective |
| One IP trying multiple accounts | Per-IP limit remains effective |
| Concurrent requests across multiple instances | Threshold not exceeded due to non-atomic counter updates |
| Many legitimate requests sharing NAT | Monitor false-positive block rate and user impact |
| Counter store fails | Behavior matches fallback policy; errors logged and alerted |

## 5. Interpreting Results and Tuning

A sudden jump in the rate-limited ratio can indicate a password-guessing wave, but it can also result from a burst of legitimate logins, user network changes, or overly tight configurations. Cross-check metrics over time against login success rate, traffic sources, latency, and support feedback before changing thresholds.

Common diagnostic patterns:

- **Low rate-limited ratio while KDF queue grows:** the limiter may lack sufficient scope, count only by IP, or check too late. Inspect per-account limits, global limits, and limiter placement relative to verification.
- **High rate-limited ratio alongside falling login success rate:** legitimate users may be getting blocked. Check shared NAT populations, overly short windows, overly low thresholds, and counter reset logic.
- **CPU or memory rises despite many blocked requests:** check whether rejected requests ran the KDF first, whether a secondary login path bypasses the limiter, and whether concurrent verifications are capped.
- **Single instance blocks properly but fleet exceeds threshold:** counters may be stored in local memory or read-modify-write updates are non-atomic. Use a shared state store and atomic update operations suited to the window mechanism.
- **Users remain blocked longer than expected:** inspect TTLs, system clocks, time rounding, and `Retry-After` calculation logic.

Do not tune Argon2id, bcrypt, scrypt, or PBKDF2 parameters solely to make rate-limit metrics look better. The two measurements serve different goals: rate limiting controls request velocity; KDF benchmarking determines password verification cost and server capacity. Whenever KDF parameters change, re-benchmark on deployment hardware and review concurrent verification caps to avoid higher latency or memory exhaustion.

## 6. Example of Reading a Measurement Result

Suppose staging is configured with an illustrative limit of 5 failed authentications in 10 minutes per account. A test suite sends 6 wrong logins within the same window. Results record 5 requests allowed by the limiter, the sixth receiving `429`, and the verify function call counter incrementing by exactly 5.

This shows per-account limiting is enforced before password verification in a simple case. However, you cannot yet conclude the system resists distributed attacks. You must still test the same account from multiple IPs, multiple accounts from one IP, concurrent requests across multiple instances, and aggregate load on KDF workers. You must also check whether legitimate users behind shared NAT face false blocks.

Illustrative flow:

```text
Receive login request
        |
        v
Normalize identifier and resolve IP from trusted proxy
        |
        v
Check per-account, per-source, and service-wide limits
        |
        +---- Over threshold ----> Record safe metric/log -> Return 429
        |
        v
Check KDF worker capacity
        |
        v
Lookup credential record and run password hash verification
        |
        v
Record success/failure, duration, and update counters
```

In real deployments, ensure non-existent account paths still return appropriate responses to avoid account enumeration, while keeping rate-limited requests from consuming KDF resources. Shared counter increments must be safe under concurrent requests. Fallback behavior during counter store failures must be explicitly decided, measurable, and alerted.

## 7. Measurement Completion Criteria

A measurement cycle can be considered complete when the operations team can demonstrate:

- Thresholds and limit scopes are documented, with owners and rationale.
- Over-limit requests are blocked on time; responses and retry times follow policy.
- Blocked requests do not execute password hash verification when the limiter is designed to protect that step.
- Counters remain accurate under concurrent requests and multi-instance traffic.
- Metrics capture blocked ratio, verify latency, concurrent verifications, and impact on legitimate logins.
- Logs and metrics do not expose passwords, hashes, tokens, or personal identifiers as high-cardinality labels.
- Tests exist for counter store failures, along with appropriate alerts and data-driven threshold tuning procedures.

Measuring rate limits is an ongoing activity whenever traffic, infrastructure, login policies, or KDF parameters change. Monitoring both the effectiveness of blocking anomalous requests and the rate of legitimate users affected helps the system defend against online guessing while keeping logins reliable.
