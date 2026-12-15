# Detecting Anomalous Load

A password verification system can become overloaded even when an attacker never guesses a single password correctly. Each login typically has to read an account record, run an intentionally resource-intensive password hashing algorithm, and then compare the result. When request volume spikes suddenly, hashing can consume the authentication service's CPU, memory, and workers.

Good monitoring detects these changes early, distinguishes attacks from legitimate traffic or misconfigurations, and guides load-shedding measures while keeping secure password verification intact.

## Learning Objectives

After this lesson, you will be able to:

- Explain why the login flow can become a resource hotspot during heavy password verification volume.
- Select metrics to monitor across HTTP, authentication, password hashing, and infrastructure layers.
- Recognize signs of credential stuffing, online brute force, denial of service, and misconfigurations.
- Set alert thresholds based on baselines, ratios, and latency.
- Investigate an alert and shed load without disabling password hashing.

## Why Does Password Verification Create Significant Load?

When a user logs in, the service typically executes these steps:

1. Receive the request and apply initial traffic controls.
2. Look up the account and retrieve the stored hash string along with algorithm parameters.
3. Run the verification algorithm against the user-submitted password.
4. Compare the result in a manner resistant to timing leaks.
5. Record the outcome and create a session if credentials are valid.

Password hashing algorithms are designed so each verification consumes substantial resources to slow down password guessing. Argon2id and scrypt actively consume memory; bcrypt and PBKDF2 primarily impose CPU cost. High cost helps defend against offline guessing if a hash database is leaked, but it also means the login endpoint must be protected against abnormal online traffic.

For example, if each Argon2id verification requires roughly 64 MiB of memory and the service allows 100 concurrent verifications, the working memory for verifications alone can reach approximately 6.25 GiB. Actual usage also depends on implementation, parallelism, runtime, and memory used by other components. Therefore, raising worker counts or concurrency without limits can exhaust server memory.

Two scenarios must be distinguished:

- **Online guessing:** an attacker sends many requests to the login service. These requests generate load observable via request rate, verification latency, and server resources.
- **Offline guessing:** an attacker has already obtained the hashes and guesses passwords on their own hardware. This activity generates no requests to the authentication service, so login dashboards cannot directly detect offline guessing speed.

Login load monitoring focuses on online scenarios and system health. Protecting stolen hash data still requires access controls, anomalous data-access detection, incident response procedures, and sound hashing policies.

## Common Anomalous Load Patterns

| Activity Pattern | Typical Signs | What to Verify |
|---|---|---|
| Credential stuffing | Many distinct accounts, high login failure rate, distributed traffic sources | Are many accounts targeted in the same window; are there correlated IP clusters, ASNs, devices, or request patterns |
| Online brute force | One or a small group of accounts receives many attempts; sometimes sent continuously from one source | Attempt rate per account and per source; signs of distribution to evade limits |
| Denial of service targeting login | Request rate or concurrent verifications spike sharply; CPU, memory, queues, and latency degrade | Is load concentrated on the password verification endpoint; are requests blocked before running the hash |
| Unexpected hash configuration change | Traffic is steady while verify duration, CPU, or memory rises after a deployment | Did algorithm, profile version, memory cost, time cost, or worker count just change |
| Hash upgrade wave | Rehashes rise as users log in; load rises during migration | Was there a hash policy change or a large pool of accounts on legacy profiles |
| Legitimate traffic surge | Both request rate and successful logins rise; user patterns and sources align with business activity | Does a campaign, launch, Monday morning peak, school term, or product change explain the increase |
| Dependency issue | Login request latency rises while hash execution time stays stable | Are the database, identity service, cache, DNS, or rate-limit service running slowly |

Do not conclude an attack from a single metric. High failure rates can come from users mistyping passwords, an SSO provider outage, or a release breaking the login flow. Conversely, distributed credential stuffing may keep per-server request rates moderate while creating heavy total load across the fleet.

## Building a Monitoring Metric Suite

A useful dashboard should show the relationship between incoming traffic, password verification work, and resource consumption. Measure across multiple layers to pinpoint where load is growing.

### Login Traffic and Outcomes

Monitor at minimum:

- Total login requests per minute or second.
- Successful and failed login counts.
- Requests rate-limited, rejected, or errored before verification.
- Failure ratio over verifications actually processed.
- Distinct accounts and distinct source groups within a time window.

Define clearly when each counter is recorded. For instance, a request blocked at the gateway must not be counted as a hash verification. A request reaching verification with the wrong password must still be counted as a failed verification. Consistent definitions enable comparing traffic across the gateway, application, and hash workers.

### Hashing Cost

Measure password hashing work separately so it is not confused with overall endpoint latency:

- Password verification duration, preferably using histograms to calculate p50, p95, and p99.
- Currently running concurrent verifications.
- New hash creations and rehashes.
- Share of verifications by allowlisted algorithm or configuration profile.
- Errors such as timeouts, out-of-memory errors, or killed workers during hashing.

Illustrative metric names:

| Metric | Type | Meaning |
|---|---|---|
| `auth_login_attempts_total` | Counter | Login requests by standardized outcome |
| `password_verify_duration_seconds` | Histogram | Execution time of a single password verification |
| `password_hash_operations_total` | Counter | Counts of verify, create, or rehash operations |
| `password_verifier_inflight` | Gauge | Currently running concurrent verifications |
| `auth_rate_limited_total` | Counter | Requests limited by source, account, or global scope |
| `auth_queue_depth` | Gauge | Requests waiting to be processed |
| `auth_login_errors_total` | Counter | Login flow errors classified by stable error group |

Metric names may vary by system. What matters is keeping definitions and labels consistent across deployments.

### Resources and Dependencies

Also monitor:

- CPU utilization, CPU saturation, and CPU wait/throttling time.
- Memory in use, available memory, garbage collection if applicable, OOM kills, and restarts.
- Active workers, waiting workers, and queue depth.
- Account database query latency and connection error rates.
- Latency of rate limiters, caches, SSO services, or identity providers.
- HTTP 429, 5xx, and timeout rates on login endpoints.

If verify duration rises alongside CPU or memory, investigate the password hashing path. If verify duration stays stable while endpoint latency rises, inspect other steps such as the database or identity provider.

### Logs and Investigative Data

A login event can record timestamp, request ID, endpoint, standardized outcome, processing duration, rate-limit decision, hash profile version, and a pseudonymized account identifier. Network source or device data should be stored and accessed strictly according to organizational security, privacy, and retention policies.

Never log passwords, full hash strings, salts, session tokens, authentication cookies, or secret contents. Never use high-cardinality values like email, username, IP, or request ID as unbounded Prometheus metric labels; doing so inflates cardinality and can overload the monitoring system itself. Use aggregated metrics with finite label sets, and perform per-account or per-source analysis in access-controlled log systems or specialized detection tools.

If events for the same account must be correlated, use a pseudonym created with HMAC and a protected key. Plain hashes of emails or usernames do not adequately anonymize because common values can be reversed via dictionary lookups.

## Establishing Baselines and Alerts

No single request-rate threshold fits every system. An internal service with a few dozen users has a completely different baseline from a platform with millions of accounts. Build baselines from normal operational data, split by time of day, day of week, deployment region, and product tier if those groups behave differently.

Useful comparisons include:

- Current traffic versus the median or high percentiles for the same time slot in prior weeks.
- Current failure rate versus baseline.
- Distinct accounts or source groups within the same window.
- Verify latency p95 and p99 versus SLO.
- CPU, memory, worker, and queue utilization.
- Success rate before and after traffic increases.

Use short windows to detect bursts and longer windows to confirm sustained conditions. A good alert typically combines multiple conditions—such as request rate several times baseline, sharply elevated failure rate, and CPU or verify latency approaching limits. Figures like 80% failure rate or a 3x jump are only starting examples; tune them with real data and check for false positives.

The Prometheus query examples below assume the system exports the metrics shown in the table. Adapt them to actual naming and labels.

Login request rate over five minutes:

~~~promql
sum(rate(auth_login_attempts_total[5m]))
~~~

Failed verification ratio among requests reaching verification:

~~~promql
sum(rate(auth_login_attempts_total{result="failure"}[5m]))
/
clamp_min(
  sum(rate(auth_login_attempts_total{result=~"success|failure"}[5m])),
  1e-9
)
~~~

95th percentile of password verification duration:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(password_verify_duration_seconds_bucket[5m])
  )
)
~~~

Hashing operation rate by operation type:

~~~promql
sum by (operation) (
  rate(password_hash_operations_total[5m])
)
~~~

When designing alerts, separate requests blocked before verification from requests that executed the hashing algorithm. Mixing both into the same denominator distorts the failure rate. Also guard against windows with zero requests to avoid division by zero.

An alert can be escalated when these signals appear together:

1. Abnormally high request rate compared to baseline.
2. Marked increase in failure ratio or attempts per account.
3. Degrading verify p95, CPU, memory, or queues.
4. Source patterns or account distributions differing substantially from normal activity.

Alerts should link to dashboards, specify the time range, affected service cluster, and triggering metrics. Avoid firing separate alerts per account or IP, which can generate thousands of notifications during an attack.

## Investigation Procedure During a Sudden Load Spike

### 1. Confirm Scope and Impact

Check whether the alert affects one instance, one region, or the entire service. Compare request rate, success rate, p95/p99, CPU, memory, active workers, and queues. Determine whether users are experiencing timeouts or unable to log in.

If only one instance is abnormal, inspect that host's health, load balancing, and local deployment events. If all instances show rising load, examine incoming traffic, shared configuration changes, or dependency outages.

### 2. Identify Which Step Carries the Load

Compare account lookup time, hash verify time, and remaining request processing time. If verify dominates latency, check concurrent verifications, algorithm types, and active profiles. If verify is stable while requests are slow, inspect the database, SSO, cache, and rate limiter.

Do not infer that hashing is slow from overall CPU alone. Other workers, background jobs, or a failing dependency can also spike CPU.

### 3. Analyze Request Patterns

In an access-controlled log system, check:

- Is a single account receiving many attempts in a short period?
- Are many accounts being tried from the same source group?
- Are many different sources hitting a set of accounts?
- Are user agents, device patterns, geographies, or timing abnormal?
- Does the success rate shift by source group or account group?

Credential stuffing typically produces many attempts across many accounts and may be distributed across many sources. Brute force may focus on one or a few accounts. However, these patterns are investigative signals; do not automatically label legitimate users as attackers based on a single attribute.

### 4. Correlate with Recent Changes

Check deployment timestamps, hash config changes, worker count changes, rate-limit updates, and product campaigns. If traffic did not increase yet verify p95 jumped right after a release, inspect hash profiles and runtime environments.

With PHC-formatted hash strings, applications can read the stored algorithm and parameters to select the right verification routine. For monitoring, emit only allowlisted profile labels or config versions. Never put full hash strings into metrics or logs.

### 5. Classify Root Cause and Document Evidence

Record start time, affected services, relevant metrics, deployment version, sanitized request samples, and response decisions. Provisionally classify as online attack, legitimate traffic, misconfiguration, dependency incident, or undetermined. If evidence is insufficient, keep status undetermined and continue gathering data.

## Shedding Load While Protecting Password Verification

Once anomalous load is confirmed, mitigations must reduce requests reaching expensive verification while keeping resources bounded.

### Apply Layered Limits

You can combine:

- Overall rate limits at the gateway to protect the service.
- Per-source or network-group limits to curb bursts from one origin.
- Per-account limits to reduce attempts targeting a single identity.
- Concurrency limits on verifications to protect memory and CPU.
- Additional challenges or multi-factor authentication when risk signals rise.

IP-only limits can be bypassed by botnets or distributed proxies. Hard per-account lockouts can be abused to lock out legitimate users by repeatedly sending wrong passwords. Combine multiple signals, apply progressive delays or risk-based challenges, and provide proper recovery flows.

Rate limits should apply before expensive hashing runs, while user-facing messages still avoid disclosing whether an account exists. If the system uses dummy hashes to reduce timing leaks on non-existent accounts, include dummy hash costs in the resource budget and protect that path with appropriate limits.

### Concurrency Limits and Queues

Set concurrent verification caps based on benchmarks and real memory budgets. For instance, if one verification can require 64 MiB, do not allow hundreds to run concurrently inside a container with only a few GiB of available memory. Reserve headroom for runtime, database clients, caches, and other requests.

Queues must have bounded size and wait timeouts. When full, return appropriate temporary responses such as 429 or 503 with `Retry-After` if supported by the architecture. An unbounded queue merely converts overload into extreme latency and can crash the system later.

### Protect Hash Configuration

Do not lower Argon2id, bcrypt, scrypt, or PBKDF2 parameters system-wide just to cut CPU during an incident. Doing so reduces the cost of offline password guessing if hashes are stolen. First control traffic, limit concurrency, manage queues, and scale verified capacity.

If a new configuration unexpectedly raises verify cost, confirm the change and roll back to the approved profile per operational procedures. Every parameter change must be benchmarked, load-tested, rolled out under control, and monitored post-release.

If the system upgrades hashes upon user login, track rehash counts and conversion rates separately. Avoid unbounded background rehash bursts that contend with normal logins for resources. Rate-limit background tasks and prioritize interactive authentication requests within the allocated resource budget.

### Maintain Safe Authentication Behavior

During overload incidents, never skip verification, never treat timeouts as successful logins, and never fail open on authentication endpoints. If requests cannot be processed safely, reject temporarily or ask users to retry later. Maintain generic error responses to avoid leaking valid accounts while logging enough operational details for investigation.

## Investigation Example: Multi-Fold Login Traffic Surge

Suppose a service's baseline is 40 login requests/second, roughly 20% failure rate, 120 ms p95 verify latency, 45% CPU, and 55% memory.

Within a short period, the dashboard reports:

- Traffic jumps to 300 requests/second.
- 94% of verifications fail.
- Many distinct accounts are targeted in the same time window.
- Traffic sources are distributed across many network groups.
- Verify p95 rises to 350 ms, CPU approaches saturation, and memory climbs rapidly.
- Successful logins do not increase proportionally.

This combination of signals matches potential credential stuffing or automated password guessing. Operations should inspect account patterns, traffic sources, rate-limit decisions, and load distribution across instances. If confirmed that requests are reaching verification at high rates, enforce gateway and per-account limits, cap concurrent verifications, and verify whether queues and p95 drop.

Another scenario has similar symptoms but a different root cause: request rate stays flat and success rate stays unchanged, yet verify p95 and memory rise immediately after a deployment. In that case, prioritize checking hash parameters, worker counts, and concurrency limits. Tightening rate limits here could block legitimate users without fixing the configuration cause.

Both examples show why traffic, outcomes, verify latency, and resources must be read together. A single metric rarely suffices to determine root cause.

## Preparing Ahead for Rapid Response

Before an incident occurs, operations teams should:

1. Define SLOs for login latency and error rates, including p95 or p99 aligned with user experience.
2. Benchmark every hash profile on the exact machine type, container limits, and target runtime.
3. Load-test at varying concurrency levels to determine safe CPU, memory, and worker bounds.
4. Set caps for queues, concurrent verifications, and background rehash rates.
5. Build dashboards linking request rate, success/failure ratios, verify duration, resources, and dependencies.
6. Test alerts using historical data or controlled load tests to reduce false positives.
7. Rehearse load-shedding, config rollback, and support communication procedures.
8. Review log access permissions, pseudonymized data, and retention periods.

Every hash algorithm or parameter change needs a managed configuration version. Dashboards should show active versions and operation counts by profile so operations can correlate configuration changes with resource shifts.

## Alert Response Checklist

- [ ] Determine start time, affected instances, and impacted users.
- [ ] Compare request rate, failure rate, and distinct account counts against baseline.
- [ ] Check verify p95/p99, concurrent verifications, CPU, memory, and queues.
- [ ] Separate hash execution time from database and dependency latency.
- [ ] Inspect source patterns, account patterns, and recent deployments near alert onset.
- [ ] Apply rate limits and concurrency caps per approved policy.
- [ ] Monitor impact on legitimate logins and tune mitigations.
- [ ] Save sanitized evidence, document decisions, and record incident outcomes.

## Self-Check

**1. Why can an increase in failed logins spike CPU and memory?**

Because each attempt may still run the password verification algorithm before concluding the password is wrong. If requests are not blocked early, many concurrent verifications can consume substantial CPU and memory.

**2. Why should IP addresses not be used as metric labels for every request?**

IPs have high cardinality and change constantly, causing label cardinality to explode. This can make the metric system consume excessive memory and become hard to operate. Per-source analysis belongs in log systems or specialized detection tools with appropriate access controls and retention.

**3. If request rate is unchanged yet verify p95 and memory rise after a deployment, what should be checked first?**

Check changes to the hashing algorithm or profile, memory cost, time cost, parallelism, worker counts, and concurrency caps. Also verify whether benchmarks accurately reflect the deployment environment.

**4. Why should hash cost not be lowered immediately when the service is overloaded?**

Because lower hash cost makes offline password guessing faster if hash data is stolen. Load should instead be shed through request controls, concurrency limits, bounded queues, and rolling back unexpected configuration changes via approved processes.

**5. Can login dashboards directly detect attackers guessing hashes offline?**

No. Offline guessing occurs on the attacker's hardware and sends no requests to the authentication service. Separate protections for stored hashes and anomalous data-access detection are required.
