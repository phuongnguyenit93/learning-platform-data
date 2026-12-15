# Peak Login Benchmarking: Measuring Authentication Capacity Under Peak Traffic

> **Chapter:** Benchmarking
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — mastering how to store and verify passwords securely against offline guessing threats, distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing proper salting, tuning computational cost, upgrading hashes, and protecting the login flow.
>
> **Objective:** Design and execute benchmarks for **peak login traffic** under realistic workloads; measure throughput, p50/p95/p99 latency, CPU/RAM, KDF concurrency, queues, and errors; evaluate Argon2id/bcrypt/scrypt/PBKDF2 under exact active profiles; determine safe capacity during autoscaling or node/region loss; and produce repeatable reports without using production credentials or weakening password-hashing policy.

## 1. What Questions Does Peak Login Benchmarking Answer?

A system might verify a single password in 300 ms for an isolated request, yet that does not mean it can handle hundreds of logins per second. When many KDF operations run concurrently, CPU, RAM, worker pools, database, Redis, session store, and KMS can become bottlenecks.

**Peak login benchmarking** measures login serving capability when traffic reaches its highest projected level, including bursts, unevenly distributed traffic, and partial infrastructure loss scenarios.

The benchmark must answer:

- How many **login attempts/second** and **KDF operations/second** can the system sustain?
- At the target load, what are p95/p99 for the full login flow and for password verification alone?
- How do CPU, RAM, RSS, in-flight KDFs, and queue wait grow?
- How many requests succeed, mismatch, get throttled, get capacity-rejected, or hit dependency errors?
- Do legitimate logins still meet the SLO while many password verifications execute concurrently?
- Does Argon2id memory cost exhaust RAM during bursts or failovers?
- How much does the share of legacy bcrypt/scrypt/PBKDF2 credentials and rehash-on-login inflate total KDF work?
- If a node or region goes down, can the remaining cluster sustain peak load?
- Can capacity scale out by adding nodes while preserving the global KDF budget and rate-limit policy?

**The goal is not finding the fastest KDF configuration at all costs.** The benchmark must confirm the system can sustain the expected workload while keeping the approved password-hash protection intact.

## 2. Distinguish KDF Benchmarks from End-to-End Login Benchmarks

Measure these tiers separately because they answer different questions.

| Scope | Includes | Used For |
| --- | --- | --- |
| **KDF microbenchmark** | Calling hash/verify directly with specific salt, cost, and input profile. | Measuring algorithmic cost, CPU/RAM, and concurrency. |
| **Login component benchmark** | Rate limit, credential lookup, KDF queue, verify, account state, MFA decision, and session store within chosen scope. | Pinpointing bottlenecks inside the auth service. |
| **End-to-end login benchmark** | Gateway, network, auth service, database, KDF, Redis, MFA/session, and relevant dependencies. | Evaluating real login experience and SLOs. |
| **Peak/failover benchmark** | Peak workload during autoscaling, node loss, or region loss. | Determining reserve capacity and N-1 limits. |

A KDF microbenchmark can achieve high throughput while end-to-end login remains slow due to database connection pools or the session store. Conversely, a login endpoint can respond quickly because a rate limiter rejects most requests; high HTTP throughput does not mean the system verifies passwords well.

**Always report request throughput, KDF throughput, and terminal login successes separately.** Never merge them into a single “logins per second” figure.

## 3. Build a Workload Model Before Running

A credible benchmark must mimic the real work distribution. Firing requests against a single account repeatedly can bypass realistic lookup, cache, limiter, legacy hash, MFA, and session issuance behavior.

### Gather Workload Data

Use approved aggregate statistics from telemetry, such as:

- Peak login attempts per minute/second and by hour/day.
- Ratio of valid logins to password mismatches.
- Fraction of accounts with MFA and requests requiring step-up.
- Distribution of active schemes/hash profiles: current Argon2id, legacy Argon2id, bcrypt, scrypt, PBKDF2.
- Rate of rehash-on-login and credentials needing migration.
- Distribution across tenants, regions, client types, and network paths.
- Rates of retries, timeouts, rate limits, and pre-KDF rejections.
- Concurrent load from signups, password changes, resets, and recovery.
- Peaks driven by campaigns, office hours, events, or batch jobs.

Never extract production passwords, emails, usernames, PHC strings, or user-level traces as a dataset. Use **aggregate statistics** to model the workload and synthetic accounts to execute tests.

### Example Workload Profile

The table below is an illustrative example, not default ratios:

| Request Group | Share | KDF Work | Purpose |
| --- | ---: | --- | --- |
| Valid password, current account | 65% | One verify | Normal successful login path. |
| Wrong password, current account | 20% | One verify | Mismatch cost and anti-abuse load. |
| Non-existent account | 5% | Dummy verify if policy uses it | Measure anti-enumeration cost. |
| MFA-enabled account | 7% | One verify + MFA/session steps | Measure post-KDF steps. |
| Legacy hash needing rehash | 3% | Legacy verify + new hash | Measure migration overhead. |

Groups may overlap in real systems; the table depicts a classified sample workload summing to 100%. When building datasets, clearly define group membership so requests are not double-counted.

### Credential Distribution

Do not benchmark all accounts using a single hash cost if production still holds legacy profiles. Create synthetic cohorts:

- Current Argon2id policy.
- Supported legacy Argon2id policy.
- Supported bcrypt costs/versions.
- Supported scrypt N/r/p profiles.
- Supported PBKDF2 PRF/iteration profiles.
- Records with pepper versions if the system uses a pepper.
- Records with different input/Unicode profiles if backward compatibility is maintained.

Cohort ratios should approximate the aggregated inventory, but **never bring real records or identifiers into tests**.

## 4. Arrival Rate, Concurrency, and Coordinated Omission

Two common load-generation approaches exist:

### Closed-Loop / Fixed Virtual Users

A virtual user sends a request, waits for the response, and only then sends the next request. When the server slows down, the load generator automatically slows its request rate.

**Pros:** easy to simulate a fixed pool of waiting clients.

**Cons:** when the server saturates, the generator emits fewer requests. It can hide latency clients would experience if requests continued arriving on an independent schedule. This is a form of **coordinated omission** in load testing.

### Open-Loop / Arrival-Rate

The generator attempts to emit a fixed number of requests per second regardless of whether prior responses have returned, bounded by provisioned VUs/connections.

**Pros:** models independent traffic arrivals, suitable for finding saturation and backlog buildup.

**Cons:** if the generator lacks enough VUs or CPU/network, it may miss the configured arrival rate; you must monitor dropped iterations and generator capacity.

### When to Use Which

- Use **open-loop arrival-rate** to test peak sustainability and behavior when requests arrive faster than service rate.
- Use **closed-loop concurrency** to evaluate UX for a fixed set of waiting concurrent clients.
- Both can be run in separate experiments, but never compare results as though they shared the same workload.
- Always record target arrival rate and **actual achieved rate**.
- If the generator drops iterations or runs out of VUs, the test missed its target; do not interpret low throughput as an auth-service limit when the generator is the bottleneck.

## 5. Calculating Concurrency and the KDF Budget

Little’s Law for a stable system:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of requests/KDF operations in flight.
- \(\lambda\): arrival/completion rate per second.
- \(W\): average processing time in seconds.

For instance, with 100 login attempts/second and each login performing one verify taking an average of 0.25 seconds:

\[
L \approx 100 \times 0.25 = 25
\]

On average, about 25 verify operations are executing. This is a workload estimate; when queues grow or the system becomes unstable, separate queue wait from service time.

### Calculate Per Cohort

If profiles have differing latencies:

\[
L_{\text{KDF}} \approx \sum_i \lambda_i W_i
\]

Where \(\lambda_i\) is operations/second for cohort `i` and \(W_i\) is its corresponding service time.

Illustrative example:

- 90 Argon2id verifications/second, averaging 0.25 s: 22.5 operations in-flight.
- 10 bcrypt verifications/second, averaging 0.08 s: 0.8 operations in-flight.
- Total estimate: 23.3 KDF operations in-flight.

If Argon2id memory cost is 64 MiB, the parameter memory corresponding to 22.5 concurrent operations is approximately:

\[
22.5 \times 64 = 1440 \text{ MiB}
\]

This is not actual RSS. Add overhead for runtime, native allocator, worker stacks, database, Redis, web server, and OS. Measure RSS/peak memory in tests rather than relying solely on multiplication.

### Rehashing Increases KDF Operation Count

If some successful logins verify a legacy hash and then create a new hash, one login request can generate **two KDF operations**. Therefore:

\[
\text{KDF ops/s} \ne \text{login requests/s}
\]

For example, 100 login attempts/second with 10% needing rehash-on-login:

- 100 verify operations/second.
- 10 hash-new operations/second.
- Total 110 KDF operations/second, excluding retries or other endpoints.

Measure by `operation=verify/hash_new/rehash` and by scheme. Never estimate capacity from HTTP RPS alone.

## 6. RAM Budget for Argon2id and scrypt

With Argon2id `memory_cost` 65536 KiB, one verify has a parameter-defined memory region of roughly 64 MiB.

| Concurrent Argon2id Verifications | Estimated KDF Memory |
| ---: | ---: |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 16 | 1 GiB |
| 24 | 1.5 GiB |
| 32 | 2 GiB |
| 48 | 3 GiB |

For scrypt, core memory is commonly estimated as:

\[
M \approx 128 \times N \times r \text{ bytes}
\]

For instance, `N=32768`, `r=8` yields roughly 32 MiB core memory, excluding overhead and provider constraints.

### Choosing the KDF Concurrency Ceiling

Do not set the semaphore by dividing total container RAM by `memory_cost`. Follow these steps:

1. Measure baseline RSS with no KDF running.
2. Measure peak RSS with one KDF operation on a production-like runtime.
3. Ramp concurrency incrementally and measure peak RSS/CPU.
4. Subtract memory reserved for heap, DB pools, web server, native allocator, and OS.
5. Keep a safety margin for bursts, GC, allocator fragmentation, and concurrent workloads.
6. Confirm nodes do not swap/OOM during soak and failover tests.
7. Set the local semaphore below the empirical limit, then verify the global cluster budget.

**A single verify can consume more memory than `m` indicates.** Runtime, implementation, allocator, and concurrency all contribute.

## 7. Benchmarking Argon2id, bcrypt, scrypt, and PBKDF2 Properly

Algorithm comparisons must keep the objective clear: evaluate **approved profiles** on specific infrastructure—never choose a weaker profile simply because it is fast.

| KDF | Parameters to Record | Resources to Monitor |
| --- | --- | --- |
| **Argon2id** | `m` (KiB), `t`, `p`, salt length, digest length, version. | RSS/peak RAM, CPU, verify latency, in-flight. |
| **bcrypt** | Prefix/version, cost, input byte behavior. | CPU, verify latency, saturation; check library input limits. |
| **scrypt** | `N`, `r`, `p`, `dkLen`, `maxmem`/provider. | RAM, CPU, allocation errors, verify latency. |
| **PBKDF2-HMAC** | PRF, iterations, salt length, `dkLen`. | CPU, verify latency, throughput. |

### Comparison Principles

- Use the exact active parameters or security-reviewed target policy.
- Record library/runtime versions, compiler/native backend, OS, CPU model, RAM, and container limits.
- Measure hash-new and verify separately; they may have different latencies/behaviors.
- Measure both single-operation latency and concurrent throughput.
- Never compare 64 MiB Argon2id against an arbitrary bcrypt cost and declare one “more secure” based solely on elapsed time.
- Measure both current and legacy cohorts while they remain supported.
- Never let clients pass parameters into the benchmarked service; datasets are provisioned by the test harness.
- Explicitly document bcrypt input byte behavior, especially with long inputs and Unicode.
- If using a pepper, measure the real key-retrieval/cache path; never strip out the pepper just to speed up benchmarks.

### Separate Benchmark Runs

Include at least these runs:

1. Argon2id verify on the current profile.
2. Argon2id hash-new on the current profile.
3. Legacy bcrypt/scrypt/PBKDF2 verify matching inventory.
4. Rehash flow: legacy verify + new Argon2id hash.
5. Full login flow with DB, limiter, MFA decision, and session.
6. Full peak workload with the synthetic cohort distribution.

## 8. Preparing a Repeatable Benchmark Environment

Before running, pin and document:

- Auth service commit/build/container image.
- Runtime, KDF library, and native provider versions.
- CPU model, core count, memory, and NUMA topology if relevant.
- Container CPU quota, memory limit, worker count, and thread settings.
- Instance count, regions, autoscaling min/max, and global KDF budget.
- Database version, schema, connection pools, indexes, and cache state.
- Redis/rate limiter configuration, TTLs, and cluster topology.
- KMS/pepper provider, cache TTL, and network path if used.
- TLS/gateway/load balancer settings.
- KDF profiles, input profiles, salt/digest lengths, and policy version.
- Synthetic dataset and per-cohort request ratios.
- Load generator host capacity, network, and script version.

Do not change multiple factors simultaneously between two benchmark runs. Changing KDF parameters, worker count, and instance type at once makes it hard to tell what caused the difference.

### Test Data

- Provision synthetic users in a dedicated tenant/test environment.
- Use fake, random passwords never reused from production.
- Generate encoded hashes using the exact policy under test.
- Provision enough accounts so requests do not all hit a single limiter key.
- Include groups for valid passwords, wrong passwords, MFA-enabled accounts, and legacy credentials.
- Have a cleanup/reset strategy for sessions, audit events, lockout counters, and test accounts.
- Never log passwords, PHC strings, peppers, or tokens in reports.

## 9. Phases of a Peak Benchmark

A benchmark run should be cleanly divided into phases:

| Phase | Purpose | What to Observe |
| --- | --- | --- |
| **Preflight** | Verify health, config, dataset, and telemetry. | No config errors; limiter active. |
| **Smoke** | Send a few requests to verify flow. | Correct responses, KDF invocation, and session behavior. |
| **Warm-up** | Warm runtime, connection pools, and caches per scenario. | JIT/GC, cache warm-up, TLS setup. |
| **Baseline** | Measure low load to establish normal latency/resources. | p50/p95/p99, RSS, CPU, KDF duration. |
| **Ramp-up** | Step arrival rate up incrementally. | Inflection point where queues/latency grow. |
| **Peak steady-state** | Hold projected peak load long enough. | SLO, throughput, errors/rejections, resource headroom. |
| **Burst** | Simulate concentrated login surges over short windows. | Queueing, admission, post-burst recovery. |
| **Soak** | Hold moderate/peak load over an extended duration. | Memory leaks, queue drift, GC, pool exhaustion. |
| **N-1/failover** | Lose a node/region while under load. | Remaining capacity, p99, OOM, rate-limit consistency. |
| **Recovery** | Drop load and observe recovery. | Queue drain, latency, autoscaling scale-in. |

Phase durations depend on environment and SLO. There is no universal number of minutes. Peak steady-state must outlast short-term jitter; soak must be long enough to expose cumulative issues.

## 10. k6 Example: Generating Load by Arrival Rate

The example below uses k6 with the `ramping-arrival-rate` executor. The dataset consists of synthetic accounts provisioned separately in staging; environment variables point to the test endpoint and dataset.

~~~javascript
import http from "k6/http";
import { check } from "k6";
import { SharedArray } from "k6/data";

// This scenario uses synthetic accounts with valid credentials only.
// 401/429/5xx must count as failures in the login-success capacity test.
http.setResponseCallback(http.expectedStatuses(200, 202));

const users = new SharedArray("synthetic-login-users", function () {
  return JSON.parse(open("./synthetic-users.json"));
});

export const options = {
  scenarios: {
    login_peak: {
      executor: "ramping-arrival-rate",
      startRate: 5,
      timeUnit: "1s",
      preAllocatedVUs: 100,
      maxVUs: 500,
      stages: [
        { target: 20, duration: "2m" },
        { target: 50, duration: "3m" },
        { target: 100, duration: "5m" },
        { target: 100, duration: "5m" },
        { target: 0, duration: "2m" }
      ],
      gracefulStop: "30s"
    }
  },
  thresholds: {
    // Replace with the agreed SLO for the benchmark environment.
    http_req_failed: ["rate<0.02"],
    http_req_duration: ["p(95)<1500", "p(99)<3000"]
  }
};

export default function () {
  const user = users[(__VU + __ITER) % users.length];

  const response = http.post(
    __ENV.BASE_URL + "/login",
    JSON.stringify({
      email: user.email,
      password: user.password
    }),
    {
      headers: { "Content-Type": "application/json" },
      tags: { scenario: "login_peak" }
    }
  );

  check(response, {
    "login flow reached an expected success step":
      (r) => r.status === 200 || r.status === 202
  });
}
~~~

**Notes on using this example:**

- Rates, VUs, and thresholds are illustrative only; adapt them to peak forecasts, SLOs, and staging capacity.
- `synthetic-users.json` contains test credentials only; never commit secrets or real user data.
- The dataset must be large enough to prevent a single account from triggering limiters/lockouts and skewing results.
- If testing MFA, model the challenge and session continuation; do not treat an “MFA pending” response as a completed login.
- In this login-success scenario, only 200/202 are expected statuses. For intentional mismatch scenarios, configure separate expected statuses/metrics (e.g., 401) so `http_req_failed` stays accurate; never mark 429/503 as capacity-test passes.
- Monitor dropped iterations, VU saturation, generator CPU, and network; an under-provisioned generator renders results meaningless.
- Never tag email/username onto k6 metrics; tags must use low-cardinality cohort/scenario labels only.
- The script checks status classes to illustrate response tracking; add scenario-specific assertions for expected outcomes so a 503 never counts as a pass.
- Run against staging or an approved environment; never use the script to flood production.

## 11. Separate Scenarios to Pinpoint Bottlenecks

A mixed workload approximates production but is hard to diagnose. Run isolated scenarios as well:

| Scenario | Content | Objective |
| --- | --- | --- |
| **Verify-only current** | Synthetic accounts, current hash, alternating right/wrong passwords. | Measure KDF capacity without session/MFA dominance. |
| **Login success** | Correct password, active account, session issuance. | Measure full success path. |
| **Login mismatch** | Wrong password, valid credential. | Measure verify mismatch path. |
| **Unknown identifier** | Non-existent account, dummy KDF if policy uses it. | Measure anti-enumeration cost and global budget. |
| **MFA step-up** | Password match, MFA challenge/verify. | Measure post-KDF dependencies and session path. |
| **Legacy verify** | Legacy bcrypt/scrypt/PBKDF2/Argon2id. | Measure profile distribution and compatibility. |
| **Rehash-on-login** | Verify legacy then hash new. | Measure dual KDF ops and CAS/storage overhead. |
| **Signup/reset/change** | New hash or old verify + new hash. | Measure total KDF load from other endpoints. |
| **Limiter pressure** | IP/identifier/global buckets hit thresholds. | Measure requests blocked before KDF. |
| **Dependency degradation** | Slow or unavailable Redis/KMS/DB/session store. | Verify fail-closed/degraded behavior. |

Do not run all scenarios simultaneously from the start. Isolate each path first to understand its baseline; then run the modeled mixed workload.

## 12. Metrics That Must Be Collected

### Requests and Authentication

- Offered arrival rate and actual achieved request rate.
- Request throughput by route/scenario.
- Terminal login outcomes: session issued, invalid credentials, MFA pending, rate limited, capacity rejected, dependency error.
- HTTP 429/503 and timeout rates.
- KDF invocation count by operation/scheme/result.
- Rehash attempts/commits/conflicts/failures.

### Latency

- End-to-end login p50/p95/p99.
- KDF verify duration p50/p95/p99.
- KDF hash-new/rehash duration.
- KDF queue wait p50/p95/p99.
- DB lookup/query latency.
- Redis limiter latency.
- KMS/pepper provider latency if applicable.
- MFA/session store latency.

### Resources

- CPU utilization/throttling.
- RSS/working set/peak memory.
- Container memory limit and headroom.
- KDF in-flight per process/cluster.
- Worker pool utilization.
- Queue depth and oldest queued age.
- Thread counts, file descriptors, and connection pools.
- GC pauses/heap if the runtime uses GC.
- OOM kills/restarts and node pressure.

### Cardinality and Privacy

Metric labels must only use bounded enums/allowlists such as scheme, operation, result, or region/service. Never use emails, usernames, full IPs, passwords, PHC strings, salts, peppers, session IDs, or request IDs as labels.

**Never log passwords or encoded hashes in benchmark output.** The load generator only needs synthetic credentials to submit requests; reports should store scenario names, policy versions, and aggregate statistics.

## 13. Illustrative PromQL for Benchmark Dashboards

The following queries illustrate metric naming patterns; adapt them to actual instrumentation.

### KDF Operations per Second

~~~promql
sum by (scheme, operation) (
  rate(auth_kdf_operations_total[5m])
)
~~~

### p95 Verify Duration by Scheme

~~~promql
histogram_quantile(
  0.95,
  sum by (le, scheme) (
    rate(auth_password_verify_duration_seconds_bucket[5m])
  )
)
~~~

### Total In-Flight KDFs

~~~promql
sum(auth_kdf_inflight)
~~~

### Capacity Rejection Ratio

~~~promql
sum(rate(auth_kdf_capacity_rejected_total[5m]))
/
clamp_min(
  sum(rate(auth_kdf_operations_total[5m]))
  + sum(rate(auth_kdf_capacity_rejected_total[5m])),
  1
)
~~~

### Login Terminal Success Rate

~~~promql
sum(rate(auth_login_terminal_total{result="session_issued"}[5m]))
/
clamp_min(
  sum(rate(auth_login_terminal_total[5m])),
  1
)
~~~

The success-rate query is only accurate if `auth_login_terminal_total` increments **exactly once per completed logical flow** and its `result` values cover all terminal outcomes. Do not divide verify matches by `verify_total` and call that the login success rate.

With classic histograms, percentiles are interpolated across buckets; p95/p99 are approximations. Design buckets to match realistic latencies and SLOs. If traffic is absent or scrapes fail, dashboards must display no-data/N/A rather than reporting 0% errors.

## 14. Interpreting Results: Throughput, Latency, and Saturation

These three quantities must be read together:

- **Throughput:** actual requests/KDF operations completed per second.
- **Latency:** time users wait, including queueing and processing.
- **Saturation:** resource/queue utilization relative to limits.

A system may show rising throughput while latency stays within SLO; past a certain point, queues begin building, p99 climbs sharply, and completed throughput stops growing. That is typically the saturation zone.

### Diagnosis Guide

| Observation | Likely Interpretation | Further Investigation |
| --- | --- | --- |
| Throughput rises, p99 stable, RSS/CPU have headroom | Spare capacity remains. | Step load up further. |
| Throughput flatlines, p99 and queue wait climb | Worker/KDF capacity saturated. | KDF slots, CPU/RAM, queues, throttling. |
| High CPU, RAM has headroom | CPU-bound KDF or thread contention. | KDF duration, CPU quota, parallelism. |
| High RAM/OOM, moderate CPU | Memory-hard concurrency too high or overhead. | Argon2id/scrypt in-flight, RSS, allocator. |
| Login endpoint slow but KDF duration steady | Bottleneck outside KDF. | DB, Redis, MFA, session, network. |
| 429/503 climb, KDF in-flight low | Admission/rate limiter or dependency rejecting early. | Limiter backend, global budget, circuit breaker. |
| Verify matches steady, session issued drops | Post-verify failure. | MFA, account policy, revision guard, session store. |
| Generator achieved rate below target | Load generator or network saturated. | VU allocation, CPU, NIC, dropped iterations. |

### Safe Capacity Point

Do not choose capacity solely at peak observed throughput. Select the level where:

- p95/p99 remain inside SLO.
- Errors and capacity rejections stay within budget.
- Queues do not grow unboundedly.
- RSS/CPU retain safety headroom.
- Zero OOM/restart loops occur.
- Valid logins are not over-rate-limited.
- Dependencies are not pushed to saturation.
- The system still meets goals upon node/region loss per resilience requirements.

**Sustainable capacity** is the load maintainable over the measurement window with SLO compliance and safety margins; **maximum observed throughput** may merely be a brief spike right before collapse.

## 15. Peak Bursts, Soak, and N-1 Capacity

### Burst Test

Real peaks rarely arrive smoothly. For example, after recovering from an outage, many clients retry simultaneously; at the start of the workday, employees log in together; or an app refreshes sessions post-deploy.

Burst tests must determine:

- How fast arrival rate spikes.
- How much burst the bucket limiter permits.
- Whether queues are bounded.
- Whether KDF in-flight exceeds the memory budget.
- Whether legitimate requests are served or rejected.
- How long queues take to drain post-burst.
- Whether client retries prolong the burst.

### Soak Test

Hold load long enough to uncover:

- Memory leaks or native allocators failing to return memory.
- Gradually creeping queue depth.
- Connection pool exhaustion.
- Abnormal rate-limit key cardinality growth.
- GC pauses/heap growth.
- KMS/Redis connection churn.
- Session store or audit/outbox backlogs.

### N-1 / Failover Benchmark

If a cluster has `N` nodes, measure when only `N-1` nodes remain or when a region fails, matching chosen availability targets.

- Keep the peak forecast workload or designated failover workload unchanged.
- Re-measure per-node KDF concurrency on surviving nodes.
- Verify the global KDF budget reallocates safely.
- Check Redis limiter state, rate-limit consistency, and local semaphores.
- Observe autoscaling delay/cold start.
- Verify KMS/pepper and session store in the backup region.
- Ensure no session is issued from a stale credential revision.
- Measure p95/p99, errors, queues, and OOM during both failover and recovery.

Do not use the aggregate capacity of a healthy cluster to claim peak readiness if operational requirements include surviving node/region loss.

## 16. Testing Rate Limiters and Overload During Benchmarks

Peak benchmarks must confirm the rate limiter protects the service, while also ensuring the limiter does not skew the capacity measurement itself.

Maintain two separate test types:

1. **Authorized-workload capacity benchmark:** configure appropriate test quotas/allowlists to measure serving capacity for legitimate requests within approved bounds.
2. **Abuse/overload benchmark:** verify IP, identifier, tenant, and global limiters block properly; denied requests must not invoke the KDF.

Do not disable the entire rate limiter in an end-to-end test and claim production capacity. Likewise, do not set quotas so low that most requests receive 429 and declare peak reached.

### Invariants

- Requests denied by the limiter do not increment KDF invocations.
- Requests allowed by the limiter that fail to acquire the KDF semaphore do not increment verify counts.
- Dummy verification, if enabled, draws from the same KDF budget.
- Successful logins and mismatches both consume KDF resources.
- Rehash/hash-new adds its operation cost.
- A degraded limiter backend never fails open to allow-all.
- 429/503 responses do not reveal account existence.
- Automatic retries do not multiply KDF operations.

## 17. Test Data Design and Blast-Radius Control

Use synthetic users and isolated tenants. Datasets must be large enough to spread requests and prevent one account from tripping lockouts/rate limits and distorting results. Test passwords should be synthetic strings, never resembling or reusing real passwords.

### Data Safety

- Never export production databases to build benchmark datasets.
- Never store production credentials in k6 scripts, notebooks, or CI artifacts.
- Never log login request bodies.
- Never log encoded hashes, salts, digests, peppers, or reset/session tokens.
- Never put emails/usernames/IPs into metric labels.
- Ensure synthetic accounts have no access to real data or production tenants.
- Implement post-test cleanup for sessions, tokens, audit events, and rate-limit counters.
- Protect benchmark endpoints with network access policies and narrowly scoped test credentials.

### Resource Isolation

- Use staging or a performance environment matching production specs.
- Set quotas and stop conditions on load generators.
- Enforce CPU/RAM caps and maximum request counts.
- Have an operator watch dashboards/alerts during tests.
- Provide a kill switch to halt traffic generators.
- Never run benchmarks concurrently with deployments or other migrations unless explicitly part of the scenario.
- Never run production flood tests without formal authorization and a blast-radius plan.

## 18. Practical Scenario: Peak RPS Met, Yet p99 Exceeds SLO

An authentication service reaches 120 login requests/second in a benchmark. However, p99 climbs to several seconds, queue wait spikes, several pods hit memory limits, and 503 rates rise.

### Analysis

1. Confirm the load generator actually sustained 120 arrivals/s; inspect dropped iterations and VU saturation.
2. Separate request throughput from KDF operations/s; login rehashing may generate additional hash-new work.
3. Compare KDF p95/p99 and queue wait p95/p99 to determine whether slowness occurs inside or before KDF.
4. Check Argon2id `in-flight × memory_cost` against actual RSS.
5. Check CPU throttling and native allocator overhead.
6. Check the proportion of legacy bcrypt/PBKDF2/scrypt records and cost profiles.
7. Check DB, Redis limiter, KMS/pepper, MFA, and session store.
8. Inspect rate-limit decisions and capacity rejections; 503s may happen prior to KDF.
9. Re-run isolated scenarios to pinpoint the bottleneck.
10. Evaluate N-1 capacity; healthy pod counts may hide failover overload.

### Remediation

- Bound in-flight KDFs to the RAM/CPU budget.
- Separate queue wait from KDF duration and enforce bounded queues.
- Pause background rehashing during interactive login peaks.
- Increase compute/memory or tune connection pools per benchmark findings.
- Tune global admission and bounded autoscaling.
- Fix DB/Redis/MFA/session bottlenecks if KDF is not the cause.
- Keep the approved KDF cost intact; any policy change requires review and re-benchmarking.

**120 RPS is not usable capacity if p99 violates the SLO and the system continually rejects valid requests.**

## 19. Benchmark Report Template

Every run must generate a comparable report:

| Field | Values to Record |
| --- | --- |
| Test ID / timestamp | Unique ID, time, and environment. |
| Build/image | Commit, image digest, release. |
| Infrastructure | CPU, RAM, container limits, node/region count. |
| KDF policy | Scheme/profile/version; no passwords/hashes. |
| Workload | Mix of valid/mismatch/MFA/legacy/rehash, arrival pattern. |
| Target vs. actual rate | Configured vs. achieved arrival rate. |
| Throughput | Requests/s, KDF operations/s, terminal sessions/s. |
| Latency | End-to-end, verify, and queue wait p50/p95/p99. |
| Errors | 401/429/503, timeouts, provider errors, capacity rejections. |
| Resources | CPU, RSS/peak RAM, in-flight, queue, OOM. |
| Limiter | Normal/degraded, quota behavior, backend latency. |
| Resilience | Healthy, N-1, region failover, recovery. |
| SLO result | Pass/fail and evaluation window. |
| Bottleneck | KDF, CPU, RAM, DB, Redis, KMS, MFA, session, or generator. |
| Decision | Safe capacity, headroom, and follow-up actions. |

### Comparing Two Runs

When comparing build A and build B:

- Hold hardware, dataset size, workload mix, and arrival schedule identical if comparing code/libraries.
- Document every difference in KDF parameters, runtime, worker count, and container limits.
- Compare percentiles and error rates, not averages alone.
- Verify the load generator is not the bottleneck.
- Repeat enough times to assess variance.
- Never claim an improvement if throughput rose while p99, error rates, or resource headroom worsened.

## 20. Production and Peak Benchmark Acceptance Checklist

1. **Workload model ready** from aggregate peak telemetry and forecasts, never production credential lists.
2. **KDF scheme/cost profile distribution** matching current/legacy inventory.
3. **Separated KDF microbenchmark, component benchmark, and end-to-end login benchmark.**
4. **Defined open-loop arrival rate and closed-loop concurrency**; actual achieved rate and dropped iterations recorded.
5. **KDF operations/s tracked separately from login requests/s**, including rehash and hash-new.
6. **Concurrency estimated via Little’s Law**, verified against in-flight metrics.
7. **Memory budget calculated** for Argon2id/scrypt, with measured RSS and safety headroom.
8. **p50/p95/p99 measured** for login, verify, queue, DB, Redis, KMS, and session.
9. **CPU/RAM/queue/worker/connection pools/OOM monitored**, not just throughput.
10. **Warm-up, baseline, ramp, peak steady-state, burst, soak, and recovery executed.**
11. **N-1/failover executed** according to resilience objectives.
12. **Rate limiter/admission verified:** deny before KDF, global budget, local semaphore, and bounded queue.
13. **Synthetic accounts/credentials used**, no passwords/hashes/tokens stored in logs or artifacts.
14. **Valid, mismatch, unknown/dummy, MFA, legacy, and rehash scenarios separated.**
15. **Dependency errors and terminal session issuance measured**; password match is not conflated with login success.
16. **Load generator capacity verified** with no unrecognized coordinated omission.
17. **Stop conditions/kill switch configured** and blast radius bounded.
18. **Sustainable capacity selected by SLO and headroom**, not short-lived maximum throughput.
19. **Argon2id/bcrypt/scrypt/PBKDF2 cost never lowered arbitrarily** to hit a throughput target.
20. **Report, config, and test script versions archived** so benchmarks remain repeatable post-deploy.

**Remember:** Peak login benchmarking must faithfully model incoming request volume, credential distribution, KDF work, MFA, and the session path. Use open-loop to measure capacity under target arrival rates and closed-loop to evaluate client concurrency; separate request throughput from KDF operations/s and terminal login successes. With Argon2id/scrypt, concurrency directly drives RAM; estimate with Little’s Law and confirm via RSS, queue, and in-flight metrics. Accept capacity based on p95/p99, error budgets, safety headroom, and N-1 resilience. When hitting limits, manage admission and scale capacity—never downgrade password hashing to make benchmarks look good.

**References:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [k6 arrival-rate executors](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/), [k6 Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/), [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/), [Prometheus Metric Types](https://prometheus.io/docs/concepts/metric_types/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). All rates, latency thresholds, and capacity figures in examples are illustrative only; benchmark against the hardware, runtime, KDF policy, workload, and SLO of your actual system.
