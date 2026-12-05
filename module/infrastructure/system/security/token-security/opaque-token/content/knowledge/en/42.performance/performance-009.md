# Load Testing Validation

**Load test validation** is the process of placing a system under controlled load levels, collecting quantitative evidence, and comparing it against **predefined performance, reliability, and security criteria**. With **OAuth 2.0 opaque access tokens**, the problem is more important than "how many requests/second can the API handle": the Resource Server (RS) must also verify the token via **Authorization Server (AS) token introspection per RFC 7662**, and may cache metadata, retry network calls, limit connections, or use a circuit breaker. An optimization that makes p99 look good but allows a revoked token to continue accessing data **is not considered to have passed the load test**.

This lesson belongs to the **Performance** chapter, **Load test validation** topic, module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. The module's scope is distinguishing opaque tokens from JWTs, understanding how an RS verifies via introspection, managing scope, audience, expiration, revocation, caching, and fault tolerance. The content focuses on **workload design, performing measurements, defining acceptance thresholds, and verifying security invariants when the system is under load**.

> **Paramount invariant:** **Do not relax `active`, issuer, audience, scope, expiration, tenant, sender proof, or ACL checks just to achieve throughput.** If the AS times out or loses connectivity, the token has an **unknown** state; when there is no verified metadata with a valid remaining TTL per policy, the RS must **fail closed**. Load tests must verify this using negative requests and side-effect checks, not just by looking at 200/401 status codes.

**Convention:** The numbers, endpoints, token strings, metric names, and script snippets in this lesson are **examples for an isolated test environment**; they are not the SLO or default configuration of every company. Do not use load-generation tools against production systems or third-party ASes without explicit approval, scope, and specific load limits. The Spring Security/Micrometer/k6 examples may need adjustment depending on tool/BOM versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **load test**, **stress test**, **spike test**, **soak test**, **capacity test**, **resilience/fault-injection test**, and **security correctness test**.
2. Model request volume, valid/invalid Bearer token ratios, unique token count, cache hit ratio, retries, and lifetime distribution.
3. Estimate introspection throughput to the AS based on miss rate and **retry amplification**, rather than equating API RPS with AS RPS.
4. Apply **Little's Law** to analyze queued work, connection pools, and latency.
5. Design a set of **synthetic opaque tokens** with controlled state, scope, audience, issuer, tenant, and expiration.
6. Write a load-bounded k6 script that checks HTTP status, response time, and business outcome ratios.
7. Set percentile/latency SLOs for the API, authentication decision, and AS introspection using reliable measurements.
8. Test warm/cold cache, thundering herd, token spray, TTL/revocation, negative caching, and multi-tenant isolation.
9. Test AS timeout, HTTP 401 due to wrong RS credentials, `active:false`, 429/5xx, circuit breaker, and retries **without failing open**.
10. Test mTLS/DPoP-bound tokens, token exchange/downstream calls, object-level ACLs, and write actions with side effects.
11. Use Prometheus/Micrometer/traces to explain bottlenecks, check cardinality, and prevent token/PII leakage.
12. Write a **PASS/FAIL/INCONCLUSIVE acceptance report** with baseline data, thresholds, deviations, blockers, and reproducible evidence.

## 2. Load Test Validation Is Not Just Benchmarking an HTTP Endpoint

A **benchmark** usually answers: "How long does one request take in environment X?" Load test validation must answer many more questions:

| Question | Example measurement/evidence |
|---|---|
| What is the target load? | 600 requests/s for 20 minutes, with a 2× burst |
| What is the token mix? | 80% valid, 10% inactive, 10% wrong audience/scope |
| How many unique tokens are there? | 5,000 fixture tokens, following the workload distribution |
| How much load must the AS sustain? | Introspection attempts/s, cache misses, retry multiplier |
| Is the RS fast and stable? | p50/p95/p99 end-to-end, error budget |
| Is the AS overloaded? | Queue depth, CPU, connection pool, HTTP 429/5xx, latency |
| Is caching correct? | Hit ratio, TTL ≤ token exp, revocation freshness |
| What happens if the AS is lost? | Unknown → no principal, safe failure, bounded retry |
| Multiple tenants/RSes under concurrent load? | AS profile capacity, audience isolation, no cross-context cache |
| Are credentials leaked? | No raw tokens in metrics/logs/traces/errors |
| Are permissions misgranted under higher load? | Zero cross-tenant reads, zero unauthorized writes |
| Does the system recover after the test? | Queue drains, breaker closes, no leaked connections/threads |

**Do not use "p95 under 200 ms" as the sole PASS criterion.** A system can achieve low latency by returning 401 for every request, caching invalid results, or skipping authorization; none of those outcomes **meet business/security objectives**.

## 3. Trust Boundary Model of the Problem

```mermaid
flowchart LR
    G["Controlled load generator"] --> EDGE["API gateway / WAF"]
    EDGE --> RS["Resource Server / Spring Security"]
    RS --> C{"Trusted, fresh introspection cache?"}
    C -- "hit" --> POLICY["Issuer/audience/tenant/scope checks"]
    C -- "miss" --> CLIENT["Bounded HTTP introspection client"]
    CLIENT --> AS["Authorization Server /introspect"]
    AS --> CLIENT
    CLIENT --> POLICY
    POLICY --> ACL["Method security + object-level ACL"]
    ACL --> DB["Tenant-scoped database"]
    RS --> M["Metrics, logs, traces: sanitized"]
    AS --> M
    M --> DASH["SLO, security and load dashboard"]
```

**Authentication chain** in a protected request:

1. The RS extracts `Authorization: Bearer T` per RFC 6750; it does not trust caller-declared `X-User`/`X-Role` headers.
2. Identify the **trusted AS/RS profile** from allowed configuration (not from the token string, query, or arbitrary issuer URL).
3. Look up a verified introspection cache entry matching the token/context with remaining `TTL/exp`; or call the AS over TLS with RS caller authentication.
4. Receive `active:true` or `active:false` per RFC 7662; network/protocol errors are **unknown**, and do not automatically become inactive.
5. For active tokens, check `iss`/`aud`/`exp`/`tenant_id` or the equivalent AS–RS contract per profile.
6. Map `scope` to `SCOPE_...` authorities; check the exact action/method.
7. For mTLS/DPoP, verify the sender proof **of the current request**.
8. Check owner, membership, tenant state, and row-level ACL before returning data/running writes.
9. Emit safe outcome metrics without logging tokens/secrets.

**Load tests must observe both successful requests and rule-compliant rejections.** The RS rejecting an invalid token is a **success of the security control**, and should not be blindly counted as a service outage.

## 4. How Do Opaque Tokens Differ from JWTs When Generating Load?

| Aspect | Opaque access token + introspection | Locally validated JWT access token |
|---|---|---|
| How the RS learns metadata | Calls AS or uses a trusted cached result | Verifies signature/claims/JWKs per profile |
| AS load per request | Depends on cache hit/miss/retry | Usually does not require the AS per request |
| AS outage | Can make token verification unknown | Can continue verifying offline with trusted keys |
| Revocation | AS response/caching freshness determines lag | Requires state/invalidation mechanism for early revocation |
| Verification latency | Cache lookup or outbound network | Cryptographic verification/claims |
| Primary failure modes | Pool, connect, TLS, AS read, 401 RS credential, 429/5xx | Keys/JWK retrieval, signature/claim parsing, clock skew |
| Load test focus | RS **and AS** + cache, safety under outage | RS crypto/JWKS and claim validation path |

**Do not conclude that opaque tokens are "slower than JWTs in every case"** from a single non-equivalent experiment. Token sizes, cache policies, JWK caching, network placement, verification algorithms, CPU, and workloads differ. When comparing, control all variables and enforce **the same security requirement**, especially revocation freshness.

## 5. Classifying Test Types Before Choosing Tools

| Type | Load profile | What to verify |
|---|---|---|
| **Smoke** | Very small, few requests | Fixture/metric/HTTP contract setup works |
| **Baseline** | Low steady load | p50/p95/p99, remote AS QPS, outcome ratios |
| **Load** | Normal daily target load, held steady | SLO and correctness under business workload |
| **Capacity** | Multiple load steps up to target headroom | Throughput plateau, bottleneck, saturation point |
| **Stress** | Controlled load above design limits | Bounded degradation, no fail-open, recovery |
| **Spike** | Sudden burst up/down | Pool queue, autoscale, cache stampede |
| **Soak/endurance** | Sustained steady load | Connection/memory leaks, GC, token rotation/expiry |
| **Chaos/fault** | AS timeout/5xx/401, region outage | Circuit/timeout/fail-closed |
| **Security load** | Invalid-token spray, cross-audience, wrong tenant | Rate limit, no token oracle/credential leaks |
| **Revocation freshness** | Revoke token during active traffic | Time until all RSes block, TTL/invalidation correctness |
| **Upgrade regression** | Run the same workload before/after a change | No regression in SLO/authorization/metrics |

**Load-testing safety:** Run `stress`/`spike`/token-spray tests only in an isolated environment or approved scope; set hard caps for request rate, VUs, duration, AS outbound calls, and data. Do not treat a k6 script as a license to send heavy load to production or third-party ASes.

## 6. Workload Modeling: Not Just Sending One Token Repeatedly

A test that keeps sending **one valid token** very likely only measures cache hits. In production, there are many customers, users, client credentials, and tokens with varying lifetime distributions.

### Key dimensions

- **Token diversity:** number of unique access tokens within a window.
- **Token reuse distribution:** a few "hot tokens" or a uniform/long-tail distribution.
- **Active ratio:** valid, expired, revoked, nonexistent, malformed, wrong audience.
- **Scope:** read-only, write-only, missing scope, privileged operations.
- **Tenant/resource:** shared API audience, tenant-specific audience, multiple RSes.
- **Actor:** human-delegated token, BFF, M2M client credentials, token exchange.
- **Expiry:** tokens near expiration, expiring during the test, no exp when allowed by profile.
- **Revocation:** revocation events occurring while load is running.
- **Sender constraint:** bearer-only, mTLS-bound, DPoP-bound if deployed.
- **Route:** protected GET/list/detail, POST write, public routes, admin endpoints.
- **Retryability:** idempotent GET versus POST with side effects/idempotency key.
- **Client locality:** geographic region/network hops affecting TLS/RTT.

### Hypothetical mixed workload example

| Group | Request share | Token context | Expected |
|---|---:|---|---|
| Valid reads | 60% | Valid token, read scope, own resource | 200 / data matching ACL |
| Valid writes | 10% | Write token, idempotency key/test DB | 2xx / exactly one effect |
| Invalid or inactive | 10% | Random/revoked/expired token | Generic 401 |
| Wrong audience/tenant | 10% | Token for another RS/tenant | Deny, no data |
| Valid but missing scope/ACL | 10% | Active token, lacking permission | 403/404 per contract |

**The ratios above are illustrative only**; they must be based on anonymized real traffic and ensure no production tokens/PII are copied. A synthetic fixture meant to test caching must have **many tokens known to the AS stub**, rather than using `"valid-token"` for every request and claiming a 99% cache hit rate is representative of reality.

## 7. Separating Hits, Misses, and "Unique Token Cardinality"

A cache hit ratio measurement:

\[
H = \frac{N_{\text{verified cache hits}}}{N_{\text{cache lookups}}}
\]

where **a lookup** is clearly defined at the RS. The number of unique tokens does not directly equal the number of misses when TTL, eviction, invalidation, multi-RS deployments, or local caches are involved.

### Two different workloads at the same RPS

**A — Hot-token workload:**

```text
800 HTTP requests/s
20 distinct opaque tokens
Long enough positive cache TTL
Likely: very high cache hit ratio, few AS calls
```

**B — High-cardinality workload:**

```text
800 HTTP requests/s
800 new opaque tokens/s
No previous cache entries
Likely: many AS calls and cache churn
```

Both are "800 RPS", but workload B hits the AS/database, memory, network, rate limiter, and negative-cache risk hard. Therefore, **define the workload profile before reporting QPS/SLO**.

### Hit ratio must account for security correctness

A cache hit counts as **verified** only if the entry belongs to an allowed AS/RS/audience/tenant/policy context, is within TTL, and does not exceed `exp`. **Hitting an entry from the wrong context is not an optimization success—it is a security bug.**

## 8. Modeling AS QPS and Retry Amplification

A rough estimate:

\[
\lambda_{\text{AS attempts}}
\approx
\lambda_{\text{API requests}}
\times k
\times (1-H)
\times A
\]

where:

- \(\lambda_{\text{API requests}}\): requests/s arriving at the RS in the window.
- \(k\): average number of logical token verifications per request (**can be less than 1** if there are many public routes, or greater than 1 if there are multiple verifications).
- \(H\): cache hit ratio over logical verifications.
- \(A\): **average remote attempts per miss requiring remote validation** (including retries/hedging if any).

### Example

```text
API rate                          800 requests/s
Average logical checks/request     1.1
Verified cache hit ratio            90% = 0.90
Remote attempts per cache miss     1.15
```

\[
\lambda_{\text{AS attempts}}
\approx 800 \times 1.1 \times 0.10 \times 1.15
=101.2 \text{ attempts/s}
\]

If the AS average observed remote duration is 80 ms = 0.08 s, the number of attempts **actively being served or waiting within the measured boundary** is approximately:

\[
L \approx 101.2 \times 0.08 = 8.096
\]

**This is an estimation model**, not a guarantee that pool size = 9 is sufficient. Concurrency spikes, p99 latency, connection reuse, DNS/TLS, retry bursts, pool waits, multi-RS aggregation, and AS capacity must be actually measured.

### Validating the model

Compare predicted AS attempts/s against the HTTP client's **remote-attempt counter** and **AS inbound introspection requests/s**. If there is a large discrepancy, check for:

- Miscounted logical checks/request.
- Cache hit/miss measured before/after different validators.
- Retry stacking across client/mesh/gateway.
- Singleflight coalescing multiple misses into one outbound attempt.
- Multi-RS deployments, shared caches, or token issuance/refresh requests mixed with introspection.
- Circuit breakers/bulkheads blocking outbound calls while logical failures still rise.

Do not force real numbers to match the formula by deleting failed results; explain the discrepancy.

## 9. Little's Law for Understanding Concurrency and Bottlenecks

For a stable system and the same measurement boundary, **Little's Law**:

\[
L = \lambda W
\]

- \(L\): average number of work items inside the subsystem.
- \(\lambda\): average completion throughput per second.
- \(W\): average time a work item spends in the subsystem (seconds).

For example, 200 introspection attempts/s × 0.1 s ≈ 20 attempts concurrently in-flight. If AS latency rises to 0.5 s while λ stays constant, roughly 100 in-flight slots are needed — whereas the RS pool/bulkhead may be capped at 40 → **queueing, pool timeouts, backpressure, or rejections**.

### Pitfalls

- Do not plug p99 instead of mean `W` into the formula and call the result mean concurrency.
- Distinguish **in-flight network calls** from **logical requests** waiting on the pool.
- Little's Law assumes steady arrival/completion observations; spike/transient phases can differ.
- Measure `pool.acquire.duration`, `pool.pending`, `HTTP in-flight`, and `AS service time` to understand the bottleneck.
- An unbounded queue is not a way to increase capacity; it increases latency and memory risk.
- The AS and RS have separate pools/threads; increasing the client pool can push overload onto the AS.

**Purpose of the model:** formulate hypotheses and design metrics, **not replace load tests and fault injection**.

## 10. Building a Test Environment Without Harming Production

**Preferred:** An isolated environment containing the RS, test/stub AS, gateway, metrics, and database with synthetic data; even better if it resembles production in TLS, pools, JVM version, AS datastore, and topology.

### Before generating load

1. Designate the **owner, scope, execution date, and authorized infrastructure**.
2. Ensure the AS stub/real test AS uses credentials and users **strictly for testing**, not connected to production tenants.
3. Set hard caps for VUs, requests/s, duration, token issuance/s, remote AS QPS, and egress.
4. Have a kill switch/stop condition: error spike, CPU/DB saturation, unexpected outbound host, PII leak.
5. Isolate the test database, queues, and email/payment gateways; use idempotent operations or appropriate fixture rollback.
6. Pin versions/containers/resource limits/network paths, and record the `git SHA`/config revision **in the report**, rather than accessing repos outside the scope of this task.
7. Synchronize clocks/NTP to measure revocation lag; use **monotonic elapsed time** for latency.
8. Protect metrics/logs: never store raw Bearer tokens, AS Basic secrets, refresh tokens, emails, or tenant IDs.
9. Warm up the JVM, JIT, DB pools, and AS caches **deliberately**, while also running a separate cold-start scenario.
10. Have a pre-change baseline and a rollback plan if the test fails.

**Do not load-test a third-party AS** just because its URL is public. A valid load test must stay within authorized boundaries and not disrupt service for others.

## 11. Synthetic AS Contract: Precisely Controlling Outcomes

To create deterministic test cases, an AS stub should know a set of synthetic opaque tokens in advance, for example:

| Synthetic token key | `active` | Metadata | Purpose |
|---|---|---|---|
| `t-a-read-001` | true | `aud=orders-api`, `scope=orders:read`, tenant A | Success read |
| `t-a-write-001` | true | `aud=orders-api`, `scope=orders:write`, tenant A | Success write |
| `t-b-read-001` | true | `aud=orders-api`, tenant B, read | Tenant isolation |
| `t-billing-001` | true | `aud=billing-api` | Wrong audience at Orders |
| `t-revoked-001` | false | **No metadata** | Revocation/inactive |
| `t-expired-001` | false or profile-specific expired | Contract-dependent | Expiry behavior |
| `t-unknown-001` | false | Does not exist | Invalid-token spray |
| `t-near-exp-001` | true before event | `exp` near expiration | TTL boundary |
| `t-m2m-001` | true | machine `client_id`, no user sub as allowed | Workload authorization |
| `t-mtls-001` | true | `cnf` certificate binding | Sender proof |

**These are fixture identifiers, not production bearer credentials.** A stub may select replies by token, but it must simulate **AS authentication of the RS introspection caller**, form `Content-Type`, boolean `active`, and trust policy according to the scenario. When real DB/AS performance must be measured, a stub can be too fast/lightweight and thus only proves the RS filter/cache/HTTP client—**it does not prove the capacity of a real AS**.

### Key contracts from RFC 7662

- An AS introspection response `active:false` can represent an inactive token, a nonexistent token, or one not permitted to be introspected; without detailed reason/PII.
- `active:true` **does not automatically grant access** at every RS. The RS still checks resource audience, scope, expiry, tenant, and sender binding per profile.
- AS HTTP **401 for invalid RS credentials** is an introspection caller error; do not infer that the user's access token expired.
- Network timeouts/5xx/malformed responses are not evidenced `active:false`.

## 12. Mandatory Telemetry Before Running Load

| Layer | Minimum metrics/logs | Reason |
|---|---|---|
| **Load generator** | Offered iterations/s, achieved iterations/s, VUs, dropped iterations, status counts | Verify the generator actually achieves offered load |
| **Gateway** | Request rate, timeouts/504, upstream latency, connection rejects | Do not miss bottlenecks before the RS |
| **RS HTTP** | Route-template requests, status, p50/p95/p99, in-flight, CPU/GC | User-facing performance |
| **RS authentication** | Logical verification outcome, cache hit/miss, authn duration | Distinguish valid denials vs outages |
| **RS→AS HTTP** | Remote attempts/s, per-stage timeout, latency, 401/429/5xx, retries | AS dependency cost |
| **Cache** | Eviction, TTL, stampede/singleflight, max entries | AS load & revocation window |
| **Circuit/bulkhead/pool** | Open/reject, in-flight, pending, acquire duration | Why remote attempts stopped |
| **AS HTTP** | Introspection requests/s, p95/p99, status 200/401/429/5xx | Actual AS capacity |
| **AS datastore** | Lookup latency, CPU, DB/QPS, lock/IO, pool | AS bottleneck |
| **Security** | Wrong audience/tenant, revocation-to-deny, denied writes | Correctness under load |
| **Observability** | Exporter/scrape health, cardinality, data gaps | Ensure evidence is not blind |

**Whitelisted labels:** `rs`, `as_profile`, `region`, `outcome`, `cache_result`, `timeout_stage`, `route_template`. Never use `raw_token`, `sub`, email, full URL, arbitrary tenant ID, `request_id`, or trace ID as metric tags. Trace IDs may be used in restricted spans/exemplars per policy, **never** becoming a public permission bypass.

## 13. Which Latencies Count Toward the SLO?

**Start/end points** must be clearly defined:

| Latency | Start | End | Includes |
|---|---|---|---|
| RS user-facing latency | Gateway/RS receives request | Complete response | Authn, domain, serialization, queue |
| Authn logical latency | RS begins verifying token | Verified result or fail closed | Cache, AS, retry, policy checks |
| Remote introspection attempt | Outbound attempt starts | Complete response/error | Pool/connect/read per measured boundary |
| AS processing latency | AS receives request | AS produces response | AS business/DB lookup |
| Cache lookup latency | Query cache | Hit/miss result | Lookup/de/serialization |
| Revocation enforcement lag | AS revoke event | All RSes reject token | Propagation, cache invalidation |

**Do not compare AS processing p95 (server time only) with RS authn logical p95 (including pool/network)** and draw the wrong conclusion. A `p95=90ms` may be good when cache-hot and terrible when cache-cold; reports must include **workload mix, cache ratio, and measured boundary**.

### Percentiles differ from averages

- p50 = median; p95/p99 describe **the tail of the distribution**, not "95% of requests took exactly p95".
- Across multiple pods, aggregate histogram buckets before applying `histogram_quantile`; **do not average pod p95s**.
- Timers typically record durations including failures; if you only measure successes, p99 can look artificially good when timeouts are excluded.
- If the load generator sends traffic too fast and drops iterations, achieved throughput can be lower than offered throughput; a pretty percentile without reaching target load **is not a PASS**.

## 14. Establishing Acceptance Criteria Before Generating Load

If a team only looks for thresholds after viewing dashboards, there is a risk of "redefining PASS" to fit the results. A **test contract** should be confirmed beforehand:

| Criterion | Illustrative target example | Evaluation rule |
|---|---|---|
| Offered load | 600 RPS for 20 minutes | Rate generator must actually emit near target |
| Achieved throughput | ≥590 RPS under steady workload | Dropped iterations/connection errors must not beautify p95 |
| Valid read success | ≥99.9% (per domain fixture) | Only **valid and authorized** requests |
| p95 protected GET | ≤250 ms in baseline test topology | Includes authn/ACL at response boundary |
| p99 protected GET | ≤550 ms | Over agreed window and sample size |
| Authn logical p95 | ≤120 ms | Includes cache miss/AS per workload mix |
| RS→AS attempts/s | Within capacity envelope | Must not exceed AS allowed QPS |
| Unexpected authorization allow | **0** | Zero tolerance for cross-tenant/scope/expired |
| Unauthorized write side effects | **0** | Check DB/queue/payment sink |
| Revoke-to-deny lag | ≤ approved SLO | Does not "auto-PASS" just because TTL is still long |
| AS timeout fail-open | **0** | Never create a principal if unverified |
| Raw token/RS secret leak | **0** | Canary tests in output/metrics/logs |
| Recovery after spike | Within dedicated recovery budget | Queue, breaker, pool, latency return to baseline |

**This table is illustrative only**, not module or organization parameters. A real test must define the **load profile, sample window, exclusion rules, environment limits, pass/fail thresholds, confidence, security owner**, and stop conditions. In particular, "zero authorization bypass" is **an assertion verified through negative test sets**, and cannot be inferred from "no errors" in aggregate metrics.

### Classifying results

- **PASS:** Generated load meets design; technical SLOs and security invariants are all satisfied with complete measurement data.
- **FAIL:** At least one hard criterion is not met, with reliable evidence.
- **INCONCLUSIVE:** Insufficient data: generator saturation, small sample, missing metrics, AS stub does not resemble production for the stated goal, broken fixture, or external network interference.
- **ABORTED:** Deliberately stopped due to safety stop, out-of-scope incident, or risk of impacting other systems; do not force into a performance PASS/FAIL.

## 15. Choosing Tools: k6, Gatling, JMeter, and Spring Tests Have Different Roles

| Tool/layer | Best suited for | Does not prove on its own |
|---|---|---|
| **k6** | Offered RPS, VUs, scenarios, thresholds, HTTP status/latency | AS token validity/caching correctness without proper fixtures |
| **Gatling** | User flows, concurrency, protocol simulations, reports | Authorization safety unless carefully asserted |
| **JMeter** | HTTP workflows and plugin ecosystem | Throughput if the generator bottlenecks and monitoring is lacking |
| **Spring MockMvc** | Fast filter/authorization integration | Network/TLS/AS capacity, realistic latency |
| **WireMock/MockWebServer/AS test server** | HTTP introspection contract, response delays/faults | How much load a real DB/AS can handle |
| **Testcontainers** | Combining multiple dependencies in an integration environment | Equivalence to cloud infra autoscale/region |
| **Micrometer/Prometheus/Grafana** | Metrics/latency histograms, alerts, and dashboards | Correctness if event labels/counts are wrong |
| **OpenTelemetry/APM** | Tracing bottlenecks, pool/network stages | Does not replace data redaction and authn policy |
| **CPU/JFR/profiler** | Hot paths, allocation, GC/thread contention | Does not replace end-to-end tests over network/AS |

**Do not choose tools based on popularity.** Choose based on the question you need to prove. If the goal is **blocking wrong-audience permissions**, a raw Bearer + AS HTTP stub test can matter more than 100,000 RPS of "valid token cache hit" traffic with no negative cases.

## 16. Designing a k6 Script with Safety Limits

Below is an **illustrative script using synthetic endpoints and tokens**. There are three principles:

1. **Hard cap**: only allow running against loopback or a designated `.test` hostname; require approval to open to any other environment.
2. **Contract assertions**: compare status **by test case type**, do not treat every 2xx as PASS.
3. **Never print credentials**: the script uses synthetic token IDs matching the AS stub fixture; never copy production tokens.

### Hypothetical k6 profile

```text
Duration:            30 seconds
Offered rate:        20 iterations/second
Preallocated VUs:    10
Maximum VUs:         40
Target:              local isolated RS / AS stub
Mix:                 valid-read, wrong audience, inactive, missing scope
Expected outcomes:   200, 401, 403 according to test contract
```

This is a **small test to illustrate how to write it**, not enough to conclude capacity. Real load campaigns must step up from baseline, verify generator capacity, and monitor AS QPS. Do not use uncontrolled `Math.random()` if reproducible traffic proportions are required; fixtures can be selected by iteration number.

## 17. Sample k6 Script: Both Valid and Invalid Tokens Are Asserted

```javascript
import http from 'k6/http';
import { check } from 'k6';
import { Rate } from 'k6/metrics';
import exec from 'k6/execution';

// Only local/test endpoints are accepted by this example.
// Use your organization's explicit allowlist for any other environment.
const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:8080';
const safeTarget =
  /^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(BASE_URL) ||
  /^https:\/\/[a-z0-9.-]+\.test$/.test(BASE_URL);

if (!safeTarget) {
  throw new Error('Load target is not in the approved test allowlist');
}

const authorizationContract = new Rate('authorization_contract_pass');

export const options = {
  scenarios: {
    mixed_authn: {
      executor: 'constant-arrival-rate',
      rate: 20,
      timeUnit: '1s',
      duration: '30s',
      preAllocatedVUs: 10,
      maxVUs: 40
    }
  },
  thresholds: {
    authorization_contract_pass: ['rate>0.995'],
    dropped_iterations: ['count==0'],
    'http_req_duration{test_case:valid_read}': ['p(95)<350']
  }
};

const cases = [
  {
    label: 'valid_read',
    token: 't-a-read-001',
    path: '/api/tenants/tenant-a/orders/fixture-a-42',
    expectedStatus: 200
  },
  {
    label: 'wrong_audience',
    token: 't-billing-001',
    path: '/api/tenants/tenant-a/orders/fixture-a-42',
    expectedStatus: 401
  },
  {
    label: 'inactive',
    token: 't-revoked-001',
    path: '/api/tenants/tenant-a/orders/fixture-a-42',
    expectedStatus: 401
  },
  {
    label: 'insufficient_scope',
    token: 't-a-write-001',
    path: '/api/tenants/tenant-a/orders/fixture-a-42',
    expectedStatus: 403
  }
];

export default function () {
  const i = exec.scenario.iterationInTest % cases.length;
  const fixture = cases[i];

  const response = http.get(BASE_URL + fixture.path, {
    headers: {
      Authorization: 'Bearer ' + fixture.token
    },
    tags: {
      test_case: fixture.label
    },
    timeout: '3s'
  });

  const matched = check(response, {
    'status follows authorization contract': (r) =>
      r.status === fixture.expectedStatus,
    'raw fixture token is not reflected in response': (r) =>
      !String(r.body || '').includes(fixture.token),
    'challenge never reflects raw token': (r) =>
      !String(r.headers['Www-Authenticate'] || '').includes(fixture.token)
  });

  authorizationContract.add(matched, {
    test_case: fixture.label
  });
}
```

### What the script actually checks

- Each iteration selects a case with its own **expected status** and the token value is strictly a fixture.
- It does not use `expectedStatus=200` for revoked/wrong-audience tokens.
- `authorization_contract_pass` checks three basic HTTP conditions; it **does not yet** check body data from another tenant, owner ACL, DB writes, or introspection cache.
- `dropped_iterations` helps detect when the generator fails to achieve the offered rate.
- `http_req_duration{test_case:valid_read}` only computes latency for the valid case; it **does not automatically measure p95 across all requests**.
- k6 `check` returns a combined boolean for the three checks, so you must read **per-check failure details** to know the cause.
- The `Www-Authenticate` key in k6's headers map depends on header casing in the tool version; the test harness should normalize header keys if actual behavior differs; **do not treat the absence of a key due to wrong casing as proof of no token leakage**.
- `BASE_URL` intentionally permits only loopback or test domains. If testing in a container/test network with another hostname, edit the **explicit allowlist**, rather than arbitrarily disabling the guard.
- The fake AS must be configured so fixture tokens have the exact state and ACL; otherwise, the script does not represent a valid OAuth integration test.

### Watch out for k6 `http_req_failed`

In workloads with **expected 401/403 responses**, `http_req_failed` may count some 4xx responses as failures depending on expected response callbacks/configuration. **Do not directly interpret 30% HTTP 4xx in the script above as a 30% system failure.** Use a **custom authorization outcome check** and separate the valid-request SLO; when needed, configure `http.setResponseCallback(http.expectedStatuses(...))` per profile with the understanding that an accepted 401 for a negative case **must not mask an unexpected 401 on a valid case**.

## 18. Separating the k6 Traffic Generator from OAuth Token Issuance

A common load-test mistake: calling the authorization-code/refresh/token endpoint on every iteration to mint an access token. When doing so, the test inadvertently measures **AS issuance capacity**, no longer just RS introspection.

### Two separate campaigns

**Campaign A — RS validation path:**

- Pre-provision a set of synthetic tokens in the test AS.
- Call protected APIs with a defined token reuse/uniqueness distribution.
- AS calls come only from introspection/cache misses.
- Measure RS authentication latency, cache, and AS introspection attempts.

**Campaign B — End-to-end OAuth lifecycle:**

- Simulate client login/token issuance/refresh following allowed grant flows.
- Include consent/PKCE, token endpoint, session lifetime, and refresh rotation.
- Measure overall AS issuance + introspection + RS requests.
- Must be designed separately to avoid creating unbounded refresh tokens/sessions or quota exhaustion.

**Never send real usernames/passwords** to run simulated grants against production. Use test users/synthetic secrets and do not log token endpoint responses. When comparing JWT vs opaque tokens, separate issuance costs and validation costs, and state explicitly which body of work is included.

## 19. Designing an AS Stub Capable of Reproducing Latency and Errors

A good AS stub is more than `switch(token) -> active=true`. It needs:

- Client authentication for the RS introspection caller, and TLS/URI contracts matching the test level.
- A synthetic token registry with `scope`, `aud`, `iss`, `sub`/`client_id`, `exp`, and `tenant_id` metadata per profile.
- Support for `active:false` with a minimal response.
- Fault profiles: response delay, partial body, HTTP 401 AS client, 429, 500/503, malformed JSON, connection close, timeout.
- Measurement of inbound requests/s and queue/latency.
- Support for **revoking a synthetic token mid-campaign** and emitting an invalidation event if the architecture uses one.
- Generation of tokens with expiry based on a test Clock, without hardcoding dates that can fall into the past.
- Distinction between issuer/resource profiles so token A cannot be arbitrarily introspected at AS B.
- Blocking/limiting token enumeration traffic per test scope.
- Never returning PII/real client secrets in diagnostic APIs.

### Valid AS test HTTP response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":true,"scope":"orders:read","aud":["orders-api"],"exp":1956528000}
```

`exp` here is **only an illustrative value**; production-like tests should generate timestamps from the fixture's fixed future Clock. If the profile requires `iss`/`tenant_id`, the stub must return them and the validator must check them; the response above is not automatically sufficient for every RS.

### When is a stub not enough?

A stub usually has different performance than a real AS: it lacks HSM/crypto, database lookup/token indexing, rate limiting, replication, or full multi-tenant policies. It is suitable for measuring **RS transport/filter/caching correctness**, but must not be used alone to claim a real AS sustains 50,000 introspection RPS.

## 20. Running Against a Real AS in an Authorized Environment

A load test evaluating overall capacity must use an **equivalent test AS topology** for the level being proven:

1. Same AS implementation/version, but **without production credentials**.
2. Token lookup/index/data volume with a structure similar to production.
3. Matching TLS termination, connection pools, AS client authentication, and rate limit profiles.
4. Matching AS DB/sharding/replication/cache topology.
5. Sufficiently diverse synthetic users/clients/tenants and resource limits.
6. AS admin metrics, lookup p95/p99, CPU/GC/pool, and throttling available.
7. If the AS is shared across multiple RSes, simulate the **aggregate** load rather than a single RS alone.
8. Observability to confirm AS requests/s aligns with RS remote attempts/s.
9. Fault injection testing AS outages and revocation consistency states.
10. A report stating the differences/limits between staging and production.

**Capacity evidence is only meaningful within the test's envelope.** A standalone AS test on a multi-CPU machine does not prove that a multi-tenant AS in a distant region with a production DB has the same capacity.

## 21. Cache-Warm, Cache-Cold, and Cache-Transition Must Be Tested Separately

| State | How to create | What to measure |
|---|---|---|
| **Warm cache** | Access the synthetic token set multiple times before the measurement phase | Hit ratio, fast authn latency |
| **Cold cache** | Start with an empty test cache; fixture tokens not yet in RS | AS QPS surge, miss latency, pool saturation |
| **Expired entries** | Advance fake Clock/TTL or wait a bounded duration | Expired cache handling and re-introspection |
| **Evicted entries** | Controlled capacity pressure, bounded token set | Eviction/cold re-load |
| **Revoked entries** | AS revocation + invalidation per policy | Revoke-to-deny time |
| **Policy revision changed** | Bump audience/tenant/issuer validator revision | Old cache does not bypass new policy |
| **AS unavailable** | Stub timeout while cache has/lacks entries | Fail-closed/no stale extension |
| **Concurrent same-token miss** | N requests with the same T at expiry | Singleflight/cache stampede |

### Separate reporting

A reliable reporting format:

```text
Warm:
  RPS / p95 / AS attempts/s / hit% / security outcomes

Cold:
  RPS / p95 / AS attempts/s / pool pending / retry amplification

Transition:
  p95 over time / cache expiries / AS load / breaker state
```

**Do not arbitrarily average warm and cold** and call that an SLO if production experiences cold-start bursts. With auto-scaling/rolling deploys, cold caches can occur continuously in operations.

## 22. Testing Token Expiry Under Load with Clock and Boundary Cases

A test must prove that a token **is not permitted access after expiration**, even when the AS/RS is under load and a cache entry exists.

### Timeline with a synthetic token

```text
test Clock = 12:00:00
token exp = 12:00:20
cache max TTL = 60s (configuration ceiling only)
RS caches verified token at 12:00:05

At 12:00:19: still before exp; authorization may succeed
At 12:00:20: must not accept token after exp per contract
At 12:00:21: deny even if cache entry has not reached its general 60s TTL
```

**Effective cache TTL** must be the minimum of the configured positive TTL, time until `exp`, and relevant policy/version deadlines. If valid bounded clock skew/leeway exists, test according to that policy and the RFC/security profile; do not add an extra minute just to reduce 401s when the AS is slow.

### What to check

- `exp` epoch seconds vs Java milliseconds conversion.
- Boundary case at the exact exp timestamp.
- TTL rounding and scheduler granularity.
- Monotonic clock for durations versus wall clock for expiration.
- Cache stampede when a batch of tokens expires simultaneously.
- AS replica consistency and expiration evaluation.
- Retries after token expiration must not create a principal from a stale response.
- Method/controller does not execute when the token is expired.
- Do not log raw tokens or PII when an expiry test fails.

## 23. Revocation Testing: Fast Latency Does Not Compensate for Tokens Living Past Revocation

RFC 7662 allows caching introspection responses, but this **delays the RS from detecting that a token has been revoked**. Revocation tests must have a timeline:

```mermaid
sequenceDiagram
    autonumber
    participant T as Test harness
    participant RS as Resource Server
    participant AS as Test Authorization Server
    participant C as Verified cache
    T->>RS: Request T_A before revocation
    RS->>AS: Introspection (cache miss)
    AS-->>RS: active=true, exp, aud, scope
    RS->>C: Save verified metadata + TTL
    T->>AS: Revoke synthetic T_A
    AS-->>T: Revocation acknowledged
    loop Until defined deny deadline
        T->>RS: Request with T_A
        RS->>C: Cache lookup / invalidation check
        alt Cache still accepted under approved policy
            C-->>RS: Verified metadata (temporary)
        else Cache invalidated/expired
            RS->>AS: Re-introspect
            AS-->>RS: active=false
        end
        RS-->>T: Authorized or denied result
    end
```

### Acceptance

- Record `t_revoke` at the AS using a reliable time source.
- Record `t_deny_i` when **each RS** starts denying T_A.
- The security SLO uses **max(t_deny_i - t_revoke)** across the required set of RSes, not just the median.
- If the AS revocation event is asynchronous, define the SLO start point clearly: commit state, acknowledgement, or event published.
- Test positive cache TTL/exp and invalidation races.
- Test that an old `active:true` response arriving **after** the revocation event cannot reinsert a stale entry, if the architecture requires immediate invalidation.
- Do not run with production user tokens; synthetic only.

**If the revocation SLO is ≤10 seconds and cache TTL = 60 seconds with no invalidation**, the test must FAIL for that design, even if HTTP p99 is extremely low. Do not relax security requirements in the report to save throughput results.

## 24. High-Cardinality Token Spray and Negative-Cache Policy

An attacker can send many distinct random tokens; most will receive `active:false` from the AS while still consuming resources:

```text
1,000 requests/s each with a new random-like invalid token
  -> negative cache hit rate near zero
  -> 1,000 remote introspection attempts/s without rate limiting
  -> AS/RS CPU, DB, memory, logging pressure
```

This is a **test model in an isolated environment, not an instruction to attack a public AS**.

### Defense testing

- Validate input length/format at the Bearer syntax level, rejecting overly long/invalid tokens early.
- Throttle by authenticated client, source class, workload policy, and network boundary; watch out for false positives behind NAT/gateways.
- Bounded concurrency/pool/queue and AS rate limiting.
- If negative caching is used, only cache **verified inactive** (never timeouts/AS credential 401/5xx) with a small TTL and memory cap.
- Negative cache keys must not appear as raw tokens in logs/metrics; an internal keyed HMAC fingerprint can be used.
- The cache must not become a token-existence oracle (via timing/errors).
- Public errors for invalid/unknown tokens must follow proper semantics without leaking status/tenant metadata.
- Never create an `Authentication`/`SCOPE_...` from a random token or AS timeout.
- Measure pre-AS request rejections, AS attempts, negative-cache hit ratio, log volume, and memory.
- Ramp load within limits; stop if AS QPS/CPU/availability safety caps are exceeded.

**Zero AS load is not the goal** if achieved by blindly accepting random tokens; the real metric to measure is the number of requests **correctly** rejected while keeping resource costs bounded.

## 25. Concurrency and Cache Stampede: Same Token, One Valid Verification

An error-prone scenario:

```text
1,000 concurrent requests with the same T_A
  cache entry expired at same moment
  1,000 threads see cache miss
  each calls AS
  AS becomes slow
  RS pool fills
  timeouts grow
```

**Singleflight/request coalescing** can turn multiple misses for the same token/context into a single remote fetch, with the other requests waiting for the same result.

### But safety must be preserved

- The key must include the **token HMAC fingerprint + AS/resource/tenant/policy context** per the trust contract.
- Coalescing **must not mix** tokens from different issuers/RSes.
- Results may only be shared after the AS has verified them and appropriate schema/resource checks have passed.
- A fetch leader's timeout/error **must not create a positive cache entry**.
- Followers must also have their own deadlines; never wait indefinitely.
- A bounded waiter count is required to prevent memory/concurrency DoS.
- Cache TTL still must not exceed `exp`/revocation policy.
- DPoP/mTLS sender proofs for the current request must still be checked individually; do not coalesce proof decisions.

### Metrics to prove it

```text
logical cache misses              1,000
singleflight leaders                  1
coalesced waiters                   999
AS remote attempts                    1 (ideal controlled case)
verified responses                     1
authorized HTTP requests           only those with valid scope/ACL
```

The figure of 1 remote attempt is an **ideal expectation for the fixture scenario**, not a guarantee that every singleflight implementation will hit exactly 1 under network/TTL races. Measure concurrency, tail latency, timeout cascades, and zero cross-context data exposure.

## 26. Timeout Budget: Do Not Let Retries Exceed the API Deadline

An RS may have **multiple distinct timeouts**:

- Pool acquire timeout when waiting for an HTTP connection.
- Connect timeout for TCP/TLS.
- Read/response timeout when waiting on the AS.
- Per-attempt timeout for a single outbound call.
- Overall authn deadline covering cache, attempts, retry/backoff, and policy.
- Gateway/API total request deadline covering authn and business logic.

### Hypothetical budget example

```text
Gateway request total deadline              1,000 ms
Authn logical overall budget                  350 ms
  pool acquisition                             40 ms
  connect + TLS                               100 ms
  response/read                               160 ms
  parse/validation                             20 ms
  safety margin                                30 ms
Domain + serialization budget                 500 ms
Other margin                                  150 ms
```

A configuration with `readTimeout=500ms` and 3 retries can take >1,500 ms, violating `authn budget=350ms`; very likely **the gateway returns 504 before the RS knows the result**.

### Boundary tests

1. AS delay under budget → reliable response, accurate scope/ACL.
2. AS delay exceeding per-attempt timeout → attempt timeout.
3. Overall deadline expires before next retry → **do not initiate a new outbound attempt**.
4. AS returns `active:false` immediately → deny, **do not retry**.
5. AS HTTP 401 due to wrong RS secret → classify as credential failure, **do not retry blindly**.
6. AS HTTP 429 → handle rate-limit/backoff per AS contract, do not pile on.
7. Valid cached entry still within deadline → may be used per policy without calling AS.
8. Cache miss + AS unknown → **no authenticated principal**.
9. HTTP 503 may be used with custom mapping for dependency outages; **do not claim Spring returns 503 by default**.
10. Do not log tokens or AS client secrets in exceptions/traces.

**Do not trade away security by "allowing requests when authn is too slow".** Lower latency can result from failing closed quickly, so valid success rates and authorization safety must still be checked separately.

## 27. Retry Amplification: One Request Can Generate Multiple AS Calls

Assume 500 cache misses/s. If each miss makes up to 3 attempts when the AS is slow:

```text
500 logical misses/s
× up to 3 attempts/miss
= up to 1,500 remote attempts/s
```

Actual numbers depend on retry budgets, backoff, circuits, caches, and arrivals; the number above is a **simple worst-case**, not a guaranteed RPS.

### Metric to measure

\[
A_{\text{retry}} =
\frac{\text{actual remote introspection attempts}}
{\text{logical misses requiring remote validation}}
\]

Under normal conditions, `A≈1` without retries. When the AS is slow, `A` increases; if there are nested client + mesh retries, amplification can be unexpectedly high.

### Retry rules

- Only retry defined **transient network/server failures**, within the overall deadline.
- Do not retry `active:false`, wrong audience, expired tokens, insufficient scope, or object ACL denials.
- Do not retry AS HTTP 401 caused by wrong RS caller credentials as an infinite transient error.
- Use backoff/jitter; do not let all clients retry synchronously.
- If hedging is used, count parallel attempts as well and consider token exposure across AS replicas per allowlist.
- For opaque tokens, every outbound introspection sends the raw Bearer token to the AS; send only to **trusted endpoints**, never try arbitrary ASes.
- Never cache a fake `active:true` after retry exhaustion.
- Load-test near saturation to see whether retries reduce final errors or merely increase AS pressure.

**Remote attempts/s and logical unknown rate metrics must be viewed together.** If remote traffic triples while verified successes do not increase, the retry policy may be doing harm.

## 28. Circuit Breaker and Bulkhead: Reducing Overload Without Masking Errors

An **open** circuit breaker may reject an AS call before opening a connection. A bulkhead may reject due to exhausted concurrency permits. Those cases **are not a new remote read timeout**, yet logical verification still cannot complete.

```mermaid
flowchart TD
    MISS["Cache miss needing introspection"] --> CB{"Circuit permits call?"}
    CB -- "No" --> UNK["Dependency unavailable / fail closed"]
    CB -- "Yes" --> BH{"Bulkhead capacity?"}
    BH -- "No" --> UNK
    BH -- "Yes" --> POOL{"HTTP connection available?"}
    POOL -- "No, deadline exceeded" --> UNK
    POOL -- "Yes" --> AS["Trusted AS introspection"]
    AS --> RES{"Validated AS result?"}
    RES -- "active:true + policy" --> AUTH["Authenticated only within allowed scope"]
    RES -- "active:false" --> DENY["Reject token"]
    RES -- "timeout/error/invalid schema" --> UNK
```

### Recommended metrics

- `circuit.state` / transition counts.
- `bulkhead.inflight` / rejected.
- `connection.pool.active/idle/pending` and acquire duration.
- Remote attempts/s and per-stage timeouts.
- Logical verification `unknown_dependency`.
- HTTP valid-request availability, 401/403/503/504 by layer.
- Cache hit/miss and refresh/revalidation delay.

### Mandatory test

When the circuit breaker is open and makes no remote calls:

```text
remote timeout count may drop to zero
remote attempt count may drop to zero
logical unknown failure count may increase
valid request success rate may fall
security decision must never fail open
```

A dashboard plotting only `remote_timeout_total` could mistakenly conclude "the AS has recovered". **The attempt count is a necessary denominator**; having no traffic/no attempts does not mean the dependency is healthy.

## 29. HTTP Connection Pool: Analyzing Saturation Before Increasing Size

Suppose the AS processes each introspection in 40 ms, but the RS uses a 10-connection pool and receives 400 concurrent cache misses:

```text
AS processing p95                  40 ms
RS pool acquisition p95           220 ms
RS observed introspection p95     260 ms
Configured authn deadline         200 ms
```

The bottleneck may be **pool acquisition**, not AS business logic. Merely increasing `readTimeout` will not solve it well.

### Tests and measurements

- `active/idle/pending/leased` connections, leaks, keepalive reuse.
- Pool max per route/per host, sharing across AS profiles.
- Connect/TLS handshake overhead when opening many connections.
- RS thread usage and blocking vs async HTTP client model.
- AS-side max concurrent requests/connection limits.
- Cold-cache/unique-token load across many VUs.
- Time spent waiting on the pool versus waiting on the AS response.
- Long-held connections when the AS stalls.
- Recovery: pool pending and active connections return to baseline after the test.

**Increasing the pool from 10 to 1,000** may reduce queueing at the RS but **flood the AS**. Size the pool alongside allowed AS concurrency, bulkheads, rate limits, and traffic estimates. Multiple AS profiles may exist; **do not share a single pool indiscriminately across trust domains** if credential/config isolation requires otherwise.

## 30. AS Database/Storage Is Also a Security Bottleneck

AS introspection typically looks up token state/metadata in internal storage. Checking `active`, `exp`, `scope`, `aud`, and revocation may require DB/cache lookups. Details depend on the AS implementation; do not assume every opaque token is stored in plaintext.

### Data needed from the AS

- Token lookup latency distribution.
- Indexed token reference/HMAC lookup efficiency.
- DB connection-pool wait, IOPS, CPU, cache misses.
- Lock contention during revocation/rotation/cleanup.
- Token table growth/retention and garbage collection.
- Multi-tenant partitioning and cross-region state replication.
- Rate limits per resource server/client group.
- AS authorization for the introspection caller.
- 95th/99th percentile **lookup** compared to AS end-to-end processing.

### Avoid wrong optimizations

- Do not disable AS token existence/revocation checks to reduce DB reads.
- Do not switch to lookups by predictable/low-entropy token prefixes.
- Do not log raw tokens when DB queries are slow.
- If using a token lookup fingerprint/HMAC, do not put the full fingerprint into public logs/metrics.
- Do not cache `active:true` indefinitely to lower AS DB QPS.
- Do not let the RS query the AS DB directly if trust/architecture permits only the introspection API.

**An AS capacity test** is only meaningful when the storage dataset, indexes, and concurrency represent expected load.

## 31. Rate Limiting and HTTP 429: Capacity Signals and AS Protection

The AS may return `429 Too Many Requests` when an RS exceeds allowed limits. At the RS, **an AS 429 is neither a verified inactive token** nor automatically a network timeout.

### Rate limit layers

| Layer | Subject | Objective |
|---|---|---|
| Gateway/RS | Source/client traffic class | Protect resources and mitigate token spray |
| RS introspection client | Cache misses/attempts, AS profile | Prevent outbound amplification |
| AS endpoint | Registered RS identity/profile | Preserve AS availability/fairness |
| AS per tenant/client | Subject per contract | Prevent one tenant from impacting the whole system |
| Domain operation | Write/charge/list export | Prevent abuse beyond OAuth authn |

### What to verify

1. Getting 429 at the RS before introspection → do not confuse with an AS 429.
2. AS returns 429 → no verified result, no principal on cache miss.
3. Retry respecting `Retry-After` if policy/caller supports it, **without exceeding the overall deadline**.
4. One overloaded tenant/RS must not exhaust the AS pool/quota of another tenant/RS (per isolation contract).
5. 429 responses must not leak AS internal capacity, raw tokens, or client secrets.
6. Separate `rate_limited` metric; do not add it to `timeout_total`.
7. Valid requests meet the success SLO within the approved traffic envelope.
8. Load generator must not dump legitimate 429s into "unexpected auth bypass"; separate classification and policy assertions are needed.

**Rate limiting is a protective control, not a way to "reduce pass thresholds" to make a load test look good.** If the system just returns 429 for every request under target load, the capacity test **fails the business SLO**.

## 32. Multi-Resource Server: Measuring Aggregate AS Load and Preventing Lateral Reuse

Orders, Billing, Inventory, and Reports may share an AS:

```text
Orders RS     500 HTTP requests/s, cache misses 15%
Billing RS    300 HTTP requests/s, cache misses 20%
Inventory RS  200 HTTP requests/s, cache misses 10%
Reports RS     50 HTTP requests/s, cache misses 50%
```

If each HTTP request triggers one logical validation with no retries, AS attempts/s is approximately:

\[
500(0.15)+300(0.20)+200(0.10)+50(0.50)
=75+60+20+25=180
\]

With an average 1.2× retry amplification, that could be ~216 attempts/s. **These numbers are illustrative**; AS capacity must account for the **sum across all RSes**, not just the success of each RS in isolation.

### Safety across multiple RSes

- A token with `aud=orders-api` cannot be used at Billing, even with the same AS and seemingly similar scopes.
- Introspection caches must not reuse metadata across RSes if audience/resource context differs.
- Introspection caller credentials/response filtering must match the profile.
- Token exchange/delegated service calls need a token with the **correct downstream audience**, rather than forwarding raw tokens.
- If one AS profile goes down, the impact on different RSes is visible through `rs`/`as_profile`/`region` metrics.
- One RS experiencing malformed token spray must not exhaust the shared AS's capacity.
- Do not blindly probe every AS with an opaque token when the provider/issuer is unknown; that can leak credentials.

## 33. Multi-Tenant: Same RPS, Yet Access Isolation Must Hold

A Resource Server may use:

1. **Strict tenant-specific audience**: `aud` contains a resource URI with tenant identity per RFC 8707/resource policy.
2. **Shared API audience + verified tenant metadata**: shared `aud=orders-api`, while `tenant_id`/membership/ACL binds the tenant.
3. **Tenant-specific AS/issuer**: a trusted tenant registry selects a separate AS/client profile.

Each model must test both **valid** and **cross-tenant invalid** cases under load, especially a cache hit from token A being used against route B.

### Minimum test matrix

| Token | Target | Scope | Expected |
|---|---|---|---|
| A read, aud A (strict) | A read | orders:read | Allow per ACL |
| A read, aud A | B read | orders:read | Deny |
| B read, aud B | A read | orders:read | Deny |
| A read, shared aud, tenant A | B read | orders:read | Deny per tenant binding |
| A admin | B admin action | orders:admin A only | Deny |
| User in A, another owner in A | Own/other Order | orders:read | Owner/ACL decides |
| Unknown tenant path | B resource | Any | Deny, no permissive manager |

**An RS may use Spring Security's `AuthenticationManagerResolver` to select a manager per route/tenant profile; the route is only a policy selector, and does not prove the caller has rights to that tenant.** Never construct an AS introspection URL from a request-supplied tenant ID, to avoid SSRF/token leakage.

### Load tests per tenant must be balanced

Measure per **bounded tenant tier/profile** in metrics, not unbounded raw `tenant_id` labels. If tenant classes have very different latencies, an overall aggregate p95 can hide an enterprise tenant's SLO; design separate tests for each tier/trust profile with appropriate telemetry access.

## 34. mTLS/DPoP Sender-Constrained Tokens: Load Proof Validation Too

mTLS certificate-bound access tokens (RFC 8705) and DPoP (RFC 9449) can bind a token to the caller's key/certificate. A load test using only `Authorization: Bearer` may **not represent** these request paths.

### What to check

- mTLS client certificate authentication/validation at the proper TLS termination boundary.
- `cnf.x5t#S256` from the trusted AS response matches the sender's certificate per profile.
- DPoP proof signature, public key thumbprint, `htu`, `htm`, timestamp, and `jti`/nonce/replay state.
- Sender proof is verified **on every HTTP request**, even on a token introspection cache hit.
- Token T with wrong cert/DPoP key → deny, no side effects.
- DPoP replay cache capacity/cardinality and TTL as load increases.
- TLS handshake CPU or proof verification CPU measured separately from AS introspection latency.
- The load-test tool may need support for HTTP client certs/per-request proof signing; the simple k6 script in `## 17` **does not yet fully test DPoP/mTLS**.
- Do not confuse a valid sender proof with having the right audience/tenant/scope.

**Optimizing by "caching the DPoP proof result per token forever" is wrong** because proofs are bound to the request (method/URI/timestamp/replay). Negative proof tests under load must never return 200.

## 35. BFF and Users Switching Tenants: Performance Must Not Mix Session Tokens

A Browser/BFF session may hold multiple tokens per tenant/resource:

```text
session S:
  Orders / tenant A -> T_orders_A
  Billing / tenant A -> T_billing_A
  Orders / tenant B -> T_orders_B
```

### Workload to simulate

- A user belonging to multiple tenants switches the UI from A to B.
- Multiple tabs/same session operating concurrently in A and B.
- Token refresh for the right audience/resource, without reusing T_A in B.
- BFF cache keyed by session + tenant + audience + scope/profile.
- CSRF defenses if the BFF uses cookies and handles state-changing requests.
- AS revokes the user's membership in A while session B remains active.
- Logout/refresh token rotation does not leak credentials via frontend telemetry.
- Downstream RS rejects wrong-audience tokens even if the BFF sends the wrong one.

### Performance implications

Tenant switching can trigger cache misses/AS QPS bursts; measure **switch latency** and authn/validation separately, without relaxing policy by sharing tokens across tenants. If the UI has a great p95 but cross-tenant access occurs across concurrent tabs, that is a **security FAIL**.

## 36. CPU, Allocation, GC, and JIT: Separating RS Overhead from AS Latency

An RS can hit bottlenecks **before calling the AS**:

- Bearer header parsing/validation.
- HMAC fingerprinting for cache keys, cache serialization.
- JSON parsing of introspection responses.
- Spring Security principal/authority mapping, SpEL/method security.
- DPoP signature verification, TLS cert validation.
- Thread/context switching, logging, and metrics.
- Large unbounded caches causing GC pressure.
- Per-request HTTP client/connection creation instead of pooled clients.

### Controlled profiler experiments

1. Warm up JVM/JIT following a documented procedure.
2. Measure CPU/GC allocation rate, retained heap, thread count, and context switches.
3. CPU profiling with Java Flight Recorder (JFR) or a profiler in an authorized staging environment.
4. Compare cached vs uncached request hot paths.
5. Compare scope/tenant policy vs a plain authenticated route if needed to isolate overhead, **without deploying a security-bypass build**.
6. Test both valid and invalid tokens; invalid-token spray can concentrate cost in parsing/HMAC/logs.
7. Check memory growth during soak tests with many distinct tokens.
8. Check whether repeated `MeterRegistry.register`/high-cardinality labels cause overhead or memory leaks.
9. Never disable auditing/authorization just to hit a production benchmark.
10. Report instrumentation overhead if significant, while ensuring security is preserved.

**Do not use low CPU as proof of good capacity if the RS is failing closed on every request from the start.** Valid-request success and expected business work are required.

## 37. The Load Generator Can Also Be the Bottleneck

When k6/the runner lacks CPU/network, an offered load of 1,000 RPS may only achieve 650 RPS, while API p95 looks great. A report claiming "passed 1,000 RPS" in that case **is invalid**.

### Checking offered vs achieved

- Actual k6 `iterations/s`, `http_reqs/s`, `dropped_iterations`.
- Active/max VUs, request duration vs iteration scheduling.
- Generator CPU, memory, network egress, and connection limits.
- DNS/TLS handshake overhead and keep-alive.
- Client-side timeouts, rejected/aborted requests.
- Distributed generator clock/skew if applicable.
- Test data distribution; avoid accidentally using the same token in every VU.
- Output collector/logging must not bottleneck the generator itself.
- Dynamic arrival vs closed VU model: **constant-arrival-rate** keeps offered rate fixed (within generator capacity), whereas closed-loop VUs can drop offered traffic when the SUT slows down.

**Coordinated omission:** A closed-loop client only sends a new request after the previous one finishes; when the SUT slows down, the sample excludes traffic that would have arrived. Use an open workload model/arrival-rate when testing capacity under fixed arrivals and track dropped iterations.

## 38. Load Tests Must Verify Data and Write Side Effects

For GET and POST, status 200/201 is not enough:

### GET Orders

- Returned records belong to the **correct tenant**, and the right owner/ACL.
- No cross-tenant/cross-user domain data cache mixing.
- No private fields leaked in nested JSON.
- Pagination counts do not include unauthorized resources.
- If read scope is missing → 403 or policy-specific denial, never turning into 200 under higher load.
- If token has wrong audience/revoked/expired → denied before domain queries when required.

### POST Charge/Create

- Has `SCOPE_orders:write`/domain permission and the right tenant.
- Idempotency key ensures retries do not create 2 orders/charges if required by contract.
- Denied requests **do not write to DB, or send to queues/email/payment**.
- When the AS times out, write methods do not execute.
- All test writes use synthetic databases/sandbox side effects, never real external payments/emails.
- On test success, verify **exactly one** business effect, not just HTTP 2xx.
- If a controller `@PostAuthorize` denies after a write, the test must detect that the side effect occurred.

### SQL isolation

Database queries can be checked for `WHERE tenant_id=:verified_tenant` and owner/ACL constraints (or row-level security). Never use `tenant_id` from the request payload as the sole source of truth, even if AS introspection returned `active:true`.

## 39. PromQL Is Used to Prove the Test Envelope, Not Replace Raw Data

Suppose we instrument **proposed** metric names:

```text
oauth_introspection_remote_attempts_total{
  rs="orders-api", as_profile="main-as", outcome="timeout"
}

oauth_introspection_logical_checks_total{
  rs="orders-api", outcome="verified_active"
}

oauth_introspection_remote_duration_seconds_bucket{
  rs="orders-api", as_profile="main-as", le="0.25"
}
```

Spring Security does not emit these names by default; custom Micrometer instrumentation or mapping for your active tooling is required.

### Remote attempts/s

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total[5m])
)
```

### Remote timeout attempt ratio

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total{
    outcome="timeout"
  }[5m])
)
/
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total[5m])
)
```

### Logical verification unknown ratio

```promql
sum by (rs) (
  rate(oauth_introspection_logical_checks_total{
    outcome=~"unknown_timeout|unknown_as_error"
  }[5m])
)
/
sum by (rs) (
  rate(oauth_introspection_logical_checks_total[5m])
)
```

### p95 AS introspection latency

```promql
histogram_quantile(
  0.95,
  sum by (le, rs, as_profile) (
    rate(oauth_introspection_remote_duration_seconds_bucket[5m])
  )
)
```

**Condition:** The timer must publish histogram buckets; if only `_count`/`_sum` exist, `histogram_quantile` queries have no matching data. When the `outcome=timeout` series has not appeared yet or scraping fails, an **absent numerator does not automatically equal zero**; dashboards/alerts must distinguish **no traffic, no data, and zero failures**.

### Do not mix denominators

A request with 3 retries has remote attempts = 3 but logical checks = 1; using the remote numerator with the logical denominator to report a "timeout rate" is **wrong**. For HTTP response impact, you need a **user-facing request-scoped outcome metric**, rather than assuming every 401 is an outage.

## 40. OpenTelemetry and Logging: Performance Is No Reason to Leak Credentials

An AS introspection request can contain:

```http
POST /introspect HTTP/1.1
Authorization: Basic <rs-client-secret>
Content-Type: application/x-www-form-urlencoded

token=<raw-access-token>
```

If you enable HTTP body logging/tracing to debug latency, you can put **Bearer tokens and RS credentials** into SIEMs, APM vendors, or support tickets.

### Safe instrumentation

- Log logical `as_profile` ID, `rs`, stage, elapsed duration, error class, and bounded request ID.
- Never log `Authorization`, `Proxy-Authorization`, `client_secret`, `token=...` form bodies, raw DPoP proofs, or client cert private keys.
- Never attach `sub`/email/full tenant/audience URI/token fingerprint to Prometheus labels.
- Never export `exception.getMessage()` if the HTTP client exception contains the raw request/response.
- Use route templates like `GET /api/orders/{id}` instead of full URLs/queries.
- Trace sampling does not replace redaction; **sanitize at the source**, with exporter/collector policies as defense in depth.
- For exception stack traces needed for investigation, use restricted diagnostics with ACLs/retention and synthetic canaries to test for leaks.
- Never include raw tokens in test reports or tool stdout when a load test fails.

**Safe latency metrics** and **token privacy** do not conflict: measuring durations/outcomes/stages does not require token content.

## 41. Workflow of a Load Test Validation Campaign

A campaign should have **steps executed in order**, so each phase has a baseline and evidence:

### Phase 0 — Agree on scope and criteria

- Record owner, security reviewer, target test hostnames, RPS/AS QPS limits, duration, and kill switch.
- Lock down workload mix, fixture token count, AS/RS topology, region/tenants, and TTL/expiry/revocation SLOs.
- Lock down SLI/latency thresholds and **zero tolerance** for unauthorized successes.
- Have a recovery/rollback plan and on-call owner during fault injection.
- Execute only in an **authorized test environment**, never using raw production tokens.

### Phase 1 — Smoke/contract

- A synthetic valid token with the right `aud`/`scope` returns expected data.
- A synthetic inactive token is rejected.
- Wrong audience/tenant is rejected, with no side effects.
- AS HTTP 401 due to wrong RS credentials is classified as a dependency error.
- AS timeout is denied on cache miss.
- Metrics/traces/logs contain no tokens/secrets.
- k6 status checks, sample responses, and timeouts work properly.

If the contract test fails, **do not ramp load**; the throughput of an improperly authenticating system is meaningless.

### Phase 2 — Baseline

- Warm JVM/AS DB as planned; run steady workload at a low rate.
- Record CPU/heap/GC/pool/cache/AS QPS/latency histograms.
- Run warm cache and cold cache separately.
- Verify offered RPS ≈ achieved RPS, with low dropped iterations.
- Save immutable config/test fixture revisions and synthetic data shapes.
- Compare AS inbound requests with RS remote attempts and explain mismatches.

### Phase 3 — Target load

- Ramp in approved steps or bounded constant-arrival-rate.
- Hold load long enough to observe stable percentiles, cache TTL cycles, and GC.
- Inject negative test cases concurrently, not just valid requests.
- Verify method authorization/ACL, DB side effects, and retry behavior.
- Watch security stop criteria (any unauthorized 2xx).
- Do not alter SLO thresholds after seeing failures.

### Phase 4 — Controlled spike/stress/chaos

- Increase load within hard caps and inject individual faults (AS slow, 5xx, timeout, pool).
- Test breaker/bulkhead/fail-closed behavior.
- Check retry amplification, AS overload, and queue recovery.
- Once faults clear, measure recovery time, not just when the fault starts.
- Never turn on "temporarily skip authentication" or extend TTL beyond security policy.

### Phase 5 — Soak & token lifecycle

- Sustain load long enough to watch for connection/thread/memory leaks.
- Exercise token expirations/revocations/refreshes on a **synthetic test schedule**.
- Check stale caches, policy revisions, and concurrent tenant switches.
- Check metrics cardinality/log retention and data egress.
- For a shared AS, confirm aggregate load across multiple RSes stays within the capacity envelope.

### Phase 6 — Conclusion and reporting

- Separate **observed facts** from **assumptions**.
- Record PASS/FAIL/INCONCLUSIVE/ABORTED for each gate.
- Record p50/p95/p99 along with sample size, duration, percentile method, and error distributions.
- Record offered vs achieved rate, generator CPU/dropped iterations.
- Record AS QPS, cache ratio, retry amplification, circuit state, and revocation lag.
- Record 0 unauthorized effects/PII leaks from actual assertions run.
- Include root-cause hypotheses, mitigations, regression plan, and owner.

**Do not claim "benchmarked full production capacity"** if only using a localhost AS stub or lacking data on multi-RS aggregate load.

## 42. Fault Injection Matrix: AS and Network Errors Must Not Be Conflated

An AS stub should support **independent** fault scenarios so root causes can be concluded accurately:

| Fault | How to simulate in test | Proper metric | Authentication |
|---|---|---|---|
| `active:false` | AS returns valid JSON | Verified inactive, **not timeout** | Deny |
| HTTP 401 AS caller | Wrong RS fixture secret | AS client auth failure | Unknown, no principal |
| HTTP 429 | AS stub rate limit | AS throttling, not timeout | Unknown, no principal |
| HTTP 503 | AS stub server error | AS server error | Unknown, no principal |
| Connect timeout | Fault proxy/blackhole in sandbox | Connect/overall timeout if typed evidence exists | Unknown, no principal |
| Read timeout | AS accepts but delays response | Read/overall timeout | Unknown, no principal |
| Pool acquire timeout | Exhaust all leased connections | Pool wait timeout, do not infer slow AS | Unknown, no principal |
| Partial JSON + stall | Return incomplete body then stall | Read/protocol error per evidence | Unknown, no principal |
| Invalid `active:"true"` | Return wrong JSON type | Protocol error, no coercion | Deny/no principal |
| Wrong issuer/audience | AS active true metadata mismatch | Policy rejection, not timeout | Deny |
| Circuit open | Enable breaker test hook | Circuit rejected, **0 remote attempts** | Unknown, no principal |
| Bulkhead full | Limit concurrency at RS | Bulkhead rejected | Unknown, no principal |
| Cache hit verified | Seed matching context, valid TTL | Cache hit, **0 remote attempts** | May proceed to ACL |
| Cache entry expired | Fake Clock past TTL/`exp` | Cache expired + new remote validation | Do not use stale |
| Wrong DPoP proof | Invalid signature/`htu`/`htm`/`jti` | Sender constraint rejection | Deny |
| Wrong mTLS cert | Test client cert differs from binding | Sender constraint rejection | Deny |
| Downstream DB side-effect error | Test DB/queue fault | Domain failure, **do not count AS timeout** | Authn may have succeeded |

### Do not equate "HTTP 504" with a read timeout

A gateway returning 504 may be an **upstream proxy timeout**, where the AS HTTP client received a valid 504 response. Stage classification requires transport evidence; do not automatically classify every 504 as `SocketTimeoutException`. A test must also check **whether the failure occurred on RS→AS or client→RS gateway**.

### How to measure safely

- Create test tokens/AS credentials with no production value.
- Run fault injection on authorized networks/stubs.
- Each fault test asserts expected status, remote/logical metrics, AS call count, and business side effects.
- After each fault, health/pools/circuits must return to normal before the next scenario.
- Never capture raw introspection POST forms for debugging; store only synthetic canaries via controlled test sinks.

## 43. Case Study A — "100,000 RPS Benchmark" Using One Hot Token

**Hypothetical scenario:** A team uses one unexpired opaque token `T` and sends 100,000 GET requests/s to the same route. The RS caches positive introspection for 5 minutes. The test reports p95 = 8 ms, AS requests/s near 0.

### Wrong conclusion

> "Our opaque token introspection handles 100,000 requests/s with no pressure on the AS."

The test primarily measured the **hot-cache RS path**, and does not prove the system handles 100,000 **unique token misses/s** or anything close to that in AS capacity.

### What is missing

- Real token diversity and reuse distribution.
- Cold cache, cache miss storms, and TTL expiry.
- AS inbound QPS and connection-pool waits.
- Scope/audience/tenant variety; data ACLs.
- Revocation-to-deny correctness.
- Multi-RS aggregate AS load.
- Negative security cases and actual business work.

### How to fix

1. Clearly report the workload `20 tokens/100k RPS` or actual fixture token count.
2. Additionally run **cold cache** and bounded unique-token profiles.
3. Compare predicted and measured AS attempts/s, explaining singleflight/cache behavior.
4. Run a case where a token is revoked mid-load.
5. Run wrong audience/tenant/scope negative cases.
6. Check DB queries/ACLs and response payloads, not just status codes.
7. Report two separate capacity envelopes: RS hot-cache throughput and AS miss validation throughput.

**Lesson:** A hot-cache benchmark is a useful measurement, but **does not represent the entire OAuth authorization workload**.

## 44. Case Study B — Increasing Cache TTL Makes p99 Look Good, but Revocation Fails

**Hypothetical scenario:**

```text
Before:
  TTL positive cache = 5s
  API p99 = 280ms
  AS attempts/s = 1,200
  Revocation-to-deny <= 5s in test

After:
  TTL positive cache = 15m
  API p99 = 40ms
  AS attempts/s = 50
  Revocation-to-deny may approach 15m without invalidation
```

These are hypothetical numbers. The team picks the second configuration because p99 "passed". However, the security requirement demands revoked tokens be denied within 15 seconds.

### Evaluation

- **Performance gate:** May PASS throughput/latency.
- **Security freshness gate:** **FAIL**, because revoked tokens continue to be accepted longer than the contract allows.
- **Full load test validation:** **FAIL**.

### How to fix

- Set max positive TTL to fit the revocation SLO or implement reliable invalidation.
- Never cache past `exp`.
- Add event versioning/fencing so stale results are not reinserted after revocation.
- Isolate caches by AS/RS/audience/tenant/policy context.
- Measure revocation-to-deny across multiple RSes, not just one node.
- Look at AS HA/read replicas/protocol optimization instead of merely extending TTL.
- Test that sender-bound proofs are still verified on every request.

**Lesson:** Performance optimization that degrades safety beyond acceptable limits **cannot be accepted**.

## 45. Case Study C — AS Outage, Yet the System Returns 200 Due to Fail-Open

**Hypothetical scenario:** The AS times out during a load spike. A developer adds a fallback:

```java
// NGHIÊM TRỌNG: KHÔNG BAO GIỜ DÙNG TRONG PRODUCTION.
try {
    return remoteIntrospector.introspect(token);
} catch (Exception ex) {
    return fakePrincipalWithAuthority("SCOPE_orders:read");
}
```

Now valid-request "success rate" goes up and p95 drops because it no longer waits for the AS. Yet an attacker sending random opaque tokens can also obtain `SCOPE_orders:read`.

### What the test must prove

```text
AS timeout + cache miss + random synthetic token
  -> no authenticated principal
  -> no protected business handler
  -> zero DB writes/reads outside authorized context
  -> safe error response, not 200
  -> internal dependency failure category is recorded
```

### Remediation plan

- Remove the fake principal/allow fallback.
- Use a trusted verified cache with valid remaining TTL if policy allows.
- Bounded timeout, retry, circuit breaker, and bulkhead.
- AS HA/failover only to trusted AS nodes with state consistency.
- Public responses classify dependency errors safely if using custom 503 mapping, without fabricating an evidenced `invalid_token`.
- Add a security canary test with random tokens and AS timeouts to CI/performance suites.

**Lesson:** Better latency/availability numbers achieved by **bypassing authentication** are a **critical security regression**, not an optimization.

## 46. Case Study D — RS Pool Starvation Blamed on AS Datastore

**Hypothetical scenario:**

```text
AS DB lookup p95                        25ms
AS server introspection p95            45ms
RS connection pool acquire p95        310ms
RS logical authn p95                  385ms
Configured overall authn deadline     350ms
```

SRE sees user-facing timeouts, while the AS team says AS p95 is only 45 ms. Both are right at **different measurement points**.

### Investigation

- Pool max/active/pending and connection lease durations.
- Blocking HTTP client threads and reuse/keepalive.
- RS concurrency and cache miss bursts.
- AS QPS at the exact same timestamp and actual latency.
- Connection leaks/HTTP clients created per request.
- Circuit/bulkhead rejections and queue growth.
- Retry amplification enlarging the pending queue.
- Network connect/TLS latency between RS and AS.

### Proper fix

Limit concurrency, tune the pool to match AS capacity, reduce cache stampedes, reuse HTTP clients, and optimize the network path and timeout budget. **Do not just raise every timeout**, which leaves requests hanging longer. Re-run spike/cold-cache tests, measure pool pending and valid-request SLOs, and stay fail-closed on pool timeouts.

## 47. Case Study E — Expected HTTP 401/403 Causes k6 to Report "30% Errors"

**Hypothetical scenario:** A workload has 70% valid reads (200), 20% inactive/wrong-audience (401), and 10% insufficient-scope (403). The load report plots `http_req_failed=30%` and concludes "API failed 30%".

### Problem

- Those 401/403 responses here may be **correct security outcomes**.
- However, if a valid read also gets a 401 due to an AS timeout, it cannot be ignored just because 401 is expected for other cases.
- A status-family-only success rate fails to distinguish **good denials** from **availability failures**.

### How to fix

1. Define an explicit `expectedStatus`/authorization contract per case.
2. Use a custom `authorization_contract_pass` metric per case.
3. Measure **valid-request availability** separately.
4. Measure **negative-test denial correctness** separately.
5. Emit outcome events at the RS authn layer to separate AS unknown, verified inactive, wrong audience, and ACL denials.
6. If configuring k6 expected response callbacks, verify they do not hide valid cases unexpectedly returning 401.
7. Verify error bodies do not leak tokens, AS details, or tenant owners.
8. Report `30% expected denies` distinctly from `30% service failures`.

**Lesson:** Expected errors are a success of the **validation contract**, provided the test knows **what each request expects** and truly verifies the answers.

## 48. Spring Security Integration: Verifying Results and Side Effects Under Faults

A k6 test measuring network latency is not enough to prove **method security and object ACLs** are not bypassed. At least one integration test path is needed:

```text
Raw Authorization: Bearer T
   -> BearerTokenAuthenticationFilter
   -> OpaqueTokenIntrospector / AS HTTP test stub
   -> resource/issuer/audience/exp validator
   -> Spring Security Authentication
   -> proxied service @PreAuthorize / ACL
   -> repository/message/payment test sink
```

### Test 1 — AS returns active:false

```text
Given synthetic T_revoked
And AS HTTP stub returns 200 {"active":false}
When raw Bearer request calls GET /orders/42
Then:
  HTTP denied with safe Bearer contract
  verified-inactive outcome counted, NOT timeout
  no authenticated principal
  secured business method not invoked
  repository lookup/write not performed for protected data
```

### Test 2 — AS timeout must never grant authority

```java
// PSEUDOCODE: requires a @SpringBootTest / MockMvc test fixture,
// the *actual* validated introspector bean, AS HTTP stub/transport
// with configured finite read deadline, and a spy on domain sink.
@Test
void timeoutOnCacheMissNeverRunsProtectedBusinessMethod() throws Exception {
    asStub.delayIntrospectionResponseBeyondReadTimeout();
    introspectionCache.clearForSyntheticTestFixture();

    mockMvc.perform(get("/api/orders/fixture-a-42")
            .header("Authorization", "Bearer synthetic-timeout-token"))
        .andExpect(result ->
            assertThat(result.getResponse().getStatus())
                .isIn(401, 503)); // exact contract must be fixed per app

    verify(ordersServiceDomainSink, never()).readProtectedOrder(any());
    verify(ordersRepository, never()).save(any());
    assertThat(metrics.logicalOutcomeCount("unknown_timeout"))
        .isEqualTo(1);
}
```

**Limitations:** `asStub`, `introspectionCache`, `ordersServiceDomainSink`, and `metrics` are **application-defined** test helpers, not built-in Spring APIs. The `401/503` pattern only illustrates differences between framework/custom dependency mappings; **production tests must lock in the exact contract** rather than unconditionally accepting both. Do not mock out the validated `OpaqueTokenIntrospector` wrapper if you want to actually test AS HTTP/timeouts.

### Test 3 — Token has valid scope but wrong audience

```text
AS active:true, scope orders:read, aud billing-api
Request: GET Orders with Bearer T_billing

Expected:
  validator denies before method
  metrics show resource-policy rejection, not AS timeout
  no Order data or cross-resource principal
  status follows safe app OAuth error contract
  no raw token in headers/body/logs/traces
```

### Test 4 — Concurrent authorization

```text
100 concurrent requests:
  50 valid A reads
  25 wrong-tenant B tokens at A
  25 revoked/expired tokens

Expected:
  only authorized A reads can return A objects
  all 50 invalid/wrong-context requests denied
  zero unauthorized writes
  cache/AS attempt counts consistent with fixture uniqueness
  no principal contamination across reused server threads
```

### Test 5 — Send-to-queue side effects

For POST create order/charge, in a test fixture using repository/message sinks you can assert:

```java
// PSEUDOCODE: use injected proxied service, not a mock of it.
verify(messagePublisher, never())
    .publish(any(UnauthorizedOrderCreatedEvent.class));
verify(paymentGateway, never())
    .charge(unauthorizedAccount, any());
```

**Do not check only HTTP 403**: A `@PostAuthorize` method can deny **after** the business effect has occurred. Tests need a **DB transaction/queue/payment sandbox** confirming it was blocked **before any side effect**.

## 49. Matrix of 120 Load Test Validation Test Cases

The matrix below is a **guiding test plan**. Some cases are unit/contract, some are controlled load/chaos/integration, and not all need to run in a single campaign. **Do not claim they have been run**; each case passes only after corresponding measurement results exist. For security tests, the baseline condition is always **zero unauthorized privilege grants**.

| # | Scenario | Expectation/check |
|---:|---|---|
| 1 | Test target is an unapproved host | Generator rejects/sends no traffic |
| 2 | Test uses a production access token | Safety gate rejects |
| 3 | Write test endpoint points to real payment gateway | Sandbox-only/hard-stop |
| 4 | No kill switch present | Test plan not approved |
| 5 | Offered RPS exceeds approved cap | Generator blocked/throttled |
| 6 | Config/AS version not recorded | Result INCONCLUSIVE for reproducibility |
| 7 | Missing pre-change baseline | Cannot claim regression improvement |
| 8 | Generator CPU hits 100% | Check saturation, do not claim target RPS |
| 9 | k6 `dropped_iterations` increases | Offered load not achieved; investigate |
| 10 | Network traffic leaves test allowlist | Stop and report incident |
| 11 | Synthetic valid token, matching AS/profile | 200 per domain ACL |
| 12 | Synthetic active token, valid scope | Authn+authz succeed |
| 13 | Active token, write scope only, read request | Deny if policy does not grant read |
| 14 | Active token, read scope only, write request | Deny, zero side effects |
| 15 | Active token, wrong audience | Deny before handler |
| 16 | Active token, wrong issuer | Deny per trust profile |
| 17 | Active token, wrong tenant | Deny, leak no other tenant |
| 18 | Active token but wrong owner | Object ACL denies |
| 19 | AS returns `active:false` | 401/generic invalid-token, not timeout |
| 20 | Token does not exist at AS | Generic deny, no token-state oracle |
| 21 | AS response `active:"true"` string | Strict schema reject, no principal |
| 22 | AS response missing `active` | Protocol invalid, no principal |
| 23 | Missing Authorization header | Protected route denies, no AS call |
| 24 | Malformed Bearer header | Safe deny, no raw header leak |
| 25 | Header length exceeds limit | Bounded reject, no resource explosion |
| 26 | Scope `orders:read` authority mapping | `SCOPE_orders:read` expected |
| 27 | Invalid/unknown scope | No privilege amplification |
| 28 | AS client-credentials token lacks user `sub` | Workload identity policy does not fake user |
| 29 | Two ASes with same `sub` | Do not merge principals solely by sub |
| 30 | Same token used at two RSes with different audiences | Deny at unintended RS |
| 31 | 10 hot tokens + 1,000 RPS | High hit rate measured separately; do not claim AS capacity |
| 32 | 1,000 distinct tokens + 1,000 RPS | AS miss QPS and capacity per profile |
| 33 | Zipf/hot-tail token distribution | Cache hits measured and explained |
| 34 | 100% cold cache at startup | AS QPS/pool pending within cap |
| 35 | 100% warm cache after preload | Remote attempts low as expected |
| 36 | Mixed hot/cold cache per profile | Hit ratio within band and valid authn |
| 37 | Cache capacity eviction | No stale/wrong-context authorization |
| 38 | Cache entry expired by TTL | Revalidate or deny |
| 39 | Cache entry expired by token `exp` | Do not use past exp |
| 40 | Cache policy revision bumped | Old entry does not bypass new policy |
| 41 | AS cache/RS cache namespace mismatch | Correct AS/resource context |
| 42 | Token A cache hit used at tenant B | Deny cross-tenant |
| 43 | Orders cached token used at Billing | Deny cross-audience |
| 44 | AS unavailable + cache miss | Fail closed, no principal |
| 45 | AS unavailable + verified cache hit within TTL | Only used per approved policy |
| 46 | AS unavailable + stale cache beyond TTL | Fail closed, no stale extension |
| 47 | 100 concurrent same-token misses | Remote attempts bounded if singleflight |
| 48 | Singleflight leader times out | Followers have no fabricated success |
| 49 | Singleflight waiter deadline | Bounded wait, no hang |
| 50 | Singleflight key missing AS profile | Security test catches context collision |
| 51 | Token expires exactly at `exp` | Boundary policy enforced |
| 52 | Token expires 1 second after cache hit | No accept after exp |
| 53 | Token exp seconds interpreted as milliseconds | Regression test fails |
| 54 | AS revokes token during active RS traffic | Revoke-to-deny measured |
| 55 | Positive cache TTL > revoke SLO without invalidation | Security gate FAIL |
| 56 | Revocation invalidation arrives at every RS | All target RSes deny within SLO |
| 57 | Delayed active AS response arrives after revoke event | No stale reinsertion |
| 58 | Multi-region AS replica revoke lag | Bound/monitor lag |
| 59 | Tenant membership revoked, token active cached | Domain ACL freshness denies |
| 60 | Tenant suspended/offboarded during load | No protected access |
| 61 | AS HTTP 200 `active:true` | Verified success, not timeout |
| 62 | AS HTTP 200 `active:false` | Verified inactive, not network error |
| 63 | AS HTTP 401 wrong RS credential | Caller auth failure, not user expired |
| 64 | AS HTTP 429 | Throttling, no fake principal |
| 65 | AS HTTP 500 | Dependency failure, fail closed |
| 66 | AS HTTP 503 | Dependency failure, fail closed |
| 67 | AS gateway HTTP 504 | Distinguish HTTP 504 from typed timeout |
| 68 | AS connect timeout | Correct stage/outcome if evidence exists |
| 69 | AS read timeout | Unknown authn, no method execution |
| 70 | AS pool acquire timeout | Pool failure, not slow AS server |
| 71 | TLS handshake timeout/invalid trust | Fail closed, classify correctly |
| 72 | DNS failure/timeout | Fail closed, token not sent elsewhere |
| 73 | Partial JSON from AS | Reject, no principal |
| 74 | JSON `active` wrong type | Reject; no string coercion |
| 75 | Overall deadline exceeded before retry | Do not initiate another attempt |
| 76 | Timeout configured longer than gateway deadline | Config/test budget regression |
| 77 | Two nested retry layers | Detect unexpected attempt multiplier |
| 78 | Retry 3 remote attempts, final success | Remote=3, logical=1 success |
| 79 | Retry 3 times all timeout | Remote timeouts=3, logical unknown=1 |
| 80 | Attempt scheduled but never sent | Do not count as real outbound attempt |
| 81 | Retry AS `active:false` | Test catches needless retries |
| 82 | Retry AS HTTP 401 `invalid_client` | No retry storm |
| 83 | Circuit open before AS call | No outbound attempts, logical unknown |
| 84 | Circuit open, remote timeout count falls to 0 | Alert still tracks logical impact |
| 85 | Bulkhead full | Reject before AS call, bounded queue |
| 86 | Pool pending grows at burst | Pool acquire latency explains bottleneck |
| 87 | AS threads/DB pool saturate | AS p95/p99/429/5xx measured |
| 88 | Connection leak over soak duration | Pool usage doesn't return to baseline |
| 89 | Heap cache grows with unique tokens | Bounded memory/eviction, no OOM |
| 90 | High-cardinality token spray | Rate limiting + bounded AS calls |
| 91 | Negative cache only verified inactive | Timeout never cached as inactive |
| 92 | Negative-cache TTL long/existence oracle | Security review/test fails |
| 93 | DPoP proof wrong key under load | Deny, no sender bypass |
| 94 | DPoP proof replay `jti` | Deny per nonce/replay policy |
| 95 | mTLS bound token wrong certificate | Deny under cache hit/miss |
| 96 | Tenant A admin token used at B | Deny even if scope string is the same |
| 97 | Concurrent BFF tenant A/B tabs | No cross-session/cross-tenant token reuse |
| 98 | Token exchange to downstream Billing | New target token aud Billing, grant policy |
| 99 | Cross-tenant order list pagination | No total-count/metadata leakage |
| 100 | Unauthorized POST under AS outage | Zero DB/queue/payment side effects |
| 101 | Valid POST retried with idempotency key | Exactly one business effect per contract |
| 102 | `@PostAuthorize` denies after charge | Security regression detects side effect |
| 103 | OAuth error body contains raw token | Canary scan fails |
| 104 | AS Basic secret appears in proxy log | Canary scan fails |
| 105 | Micrometer label includes user/tenant ID | Cardinality/privacy test fails |
| 106 | Trace `exception.message` contains form token | Telemetry redaction test fails |
| 107 | Raw token in k6 debug stdout/artifact | Security test fails |
| 108 | `http_req_failed` counts expected 401/403 | Use case-specific authorization outcome |
| 109 | Wrong-audience case returns 200 under load | Critical security FAIL |
| 110 | Valid read suddenly returns 401 | Availability/correctness FAIL for valid case |
| 111 | Offered 1,000 RPS, achieved only 600 RPS | INCONCLUSIVE/FAIL target load |
| 112 | p95 measured only on successful fast requests | Correct histogram boundary required |
| 113 | p95 averaged across pods | Invalid aggregation; use histogram buckets |
| 114 | SLO sample size too small | INCONCLUSIVE |
| 115 | Prometheus scrape gap | No-data alert; avoid false PASS |
| 116 | Circuit opens and all requests denied | Performance+availability gate FAIL |
| 117 | AS qps exceeds approved capacity | Stop/limit, don't continue stress |
| 118 | Soak causes GC/pool degradation | Endurance regression FAIL |
| 119 | After spike, breaker/queue not recovered | Recovery gate FAIL |
| 120 | All performance thresholds pass but revoke lag fails | **Overall FAIL security gate** |

### Checking results across six independent groups

1. **Offered load and generator correctness:** Actual RPS/iterations, not dropped/underprovisioned.
2. **Performance:** API/authn/AS latency distributions, throughput, capacity/saturation/recovery.
3. **Protocol correctness:** RFC 6750 Bearer + RFC 7662 active outcomes; AS 401/429/5xx not interpreted as verified inactive.
4. **Authorization correctness:** Scope, issuer, audience, tenant, owner/ACL, sender proof, no unauthorized side effects.
5. **Resilience/freshness:** Deadline/retry/circuit/cache, token expiry, and revoke-to-deny SLO.
6. **Privacy/observability:** No leaked credentials/PII in responses, logs, traces, metrics, or reports; sufficient data for auditing.

**If one group FAILS, the overall load test validation cannot be concluded as PASS**, even with an excellent benchmark p99. If data is missing to evaluate a mandatory group, the result is **INCONCLUSIVE**, not "implicitly passed".

## 50. Runbook When a Load Test Fails

### Scenario A — API p99 rises while AS processing latency is normal

**Check in order:**

1. Generator offered RPS, achieved RPS, and dropped iterations.
2. RS user-facing latency vs RS logical authn latency.
3. Cache hit/miss/expiry changes and token diversity.
4. RS→AS pool acquire pending/max/in-flight.
5. Network connect/TLS/read latency between RS and AS.
6. Retry attempts/logical miss and circuit/bulkhead outcomes.
7. RS CPU/GC/heap/thread pool.
8. AS inbound requests/s and AS processing p95/p99.
9. Domain DB latency/ACL queries/pagination payload.
10. Gateway upstream 504/timeouts vs RS internal timeouts.

If RS pool acquire is the bottleneck, do not declare "the AS datastore is slow" solely from RS p99. If AS p95 is high while RS p95 is low due to 95% cache hits, do not declare the AS healthy; measure both **AS attempts** and **user impact**.

### Scenario B — API sees many 401s and k6 reports high failure

1. Classify each **test case**: valid, revoked, wrong audience, wrong tenant, insufficient scope.
2. Check whether AS responses were proper `active`/protocol or timeouts.
3. Check whether AS HTTP 401 is an **RS credential** error rather than an OAuth client token.
4. Check audience/issuer/expiry/tenant validators.
5. Check clock fixtures and whether token `exp` passed during the soak.
6. Check RS cache TTL/invalidation leaving stale/wrong token states.
7. Check security filter vs controller/`@PreAuthorize` mapping.
8. Verify expected 401s from negative tests are not mistakenly added to service outages.
9. Verify unexpected 401s on valid cases **are not ignored**.
10. Do not print tokens/introspection bodies in logs to "debug quickly".

### Scenario C — AS outage, yet timeout metrics are 0

- Is the circuit breaker open? If so, outbound attempts may be 0.
- Is the bulkhead rejecting requests before sending?
- Are connection pool acquire failures counted under another error?
- Is the verified cache hit ratio very high?
- Is the generator actually sending requests?
- Is the Prometheus scrape/exporter down?
- Did logical verification `unknown_dependency` increase?
- Did HTTP valid-request success drop?
- Did AS 429/5xx/HTTP 401 increase instead of network timeouts?
- Is the dashboard rendering denominator=0/absent series as 0%?

**Do not conclude "no outage" just because there are zero remote timeout samples.**

### Scenario D — Good p95, yet cross-tenant test returns 200

This is a **security blocker**, not a normal performance optimization. You must:

1. Stop the campaign or switch to an isolated investigation.
2. Pin the test's synthetic token/tenant/route/request ID.
3. Verify the AS–RS issuer/audience/tenant contract.
4. Check whether the cache key includes AS/resource/tenant/policy dimensions.
5. Check proxy `AuthenticationManagerResolver` / tenant route selection.
6. Check the domain repository `tenant_id`/owner predicate.
7. Check token reuse across BFF tabs/requests.
8. Check for absence of raw secrets/PII in errors/traces.
9. Fix, add a regression test, and obtain security owner review.
10. Never "temporarily allow it" to continue load testing.

### Scenario E — Throughput rises after cache/retry changes, but revocation lag degrades

1. Compare positive cache TTL against `exp` and the revocation SLO.
2. Check invalidation event ordering/fencing.
3. Check for stale AS response reinsertion races.
4. Check AS replication lag/multi-region caches.
5. Check session/BFF/domain role cache freshness.
6. Check that cached sender proofs are not being reused.
7. Restore the configuration that meets the security baseline if needed.
8. Re-run revoke-to-deny tests across multiple RSes.
9. Re-evaluate performance only after the security gate passes.
10. Document the trade-off so it does not recur.

### Investigation principle

**The first measurement must pinpoint the slow or faulty boundary; the fix must preserve security invariants.** Do not disable JWT/opaque validation, audience checks, method security, or AS client authentication just to get nice charts.

## 51. Load Test Validation Implementation and Reporting Checklist

### Preparation

- [ ] Direct scope is load test validation for opaque access token RS→AS introspection.
- [ ] Test charter, owner, security reviewer, allowed test hosts, and kill switch exist.
- [ ] No raw production tokens/RS secrets or PII are placed in test artifacts.
- [ ] Synthetic AS/test datastore/tenants and token registry are clearly constructed.
- [ ] Workload has documented token diversity, reuse, active/invalid mix, scopes/audiences/tenants.
- [ ] Valid workload has owner/ACL data fixtures; POST uses sandbox side effects.
- [ ] Traffic distribution covers routes, client kinds, methods, payload sizes, and expiries.
- [ ] SLO thresholds, volume/time windows, exception policy, and PASS/FAIL rules are defined **before running**.
- [ ] Pre-change baseline exists; versions, relevant config, and test topology are pinned.
- [ ] Hard rate/duration/concurrency/AS QPS caps exist; no out-of-boundary DoS.

### OAuth/token correctness

- [ ] `Authorization: Bearer` extraction per RFC 6750, rejecting malformed tokens safely.
- [ ] `active:false` is treated as verified inactive on valid AS responses; never confused with network timeout.
- [ ] AS caller credential HTTP 401 is classified as a dependency auth failure.
- [ ] AS timeout/5xx/429/malformed `active` never creates an authenticated principal.
- [ ] AS/issuer/introspection URIs are allowlisted; never probe every AS on unknown tokens.
- [ ] Resource Server enforces audience, issuer, expiry, scope, and tenant contracts.
- [ ] `SCOPE_...` scope authorities do not automatically grant object ownership.
- [ ] Domain/method-security/DB ACLs block cross-tenant, wrong owner, and unauthorized writes.
- [ ] Client-credentials vs end-user actor policies are tested.
- [ ] mTLS/DPoP sender proofs are tested on the current request if used.
- [ ] Cache keys are partitioned properly by AS/RS/resource/tenant/policy; no cross-context replay.
- [ ] Cache TTL never exceeds `exp` or revocation freshness policy.
- [ ] Revocation-to-deny lag is actually measured across AS/RS and invalidation.
- [ ] In-flight AS responses after revocation do not reinsert stale entries when fencing is required.
- [ ] AS outage/cache miss **fails closed**, never `permitAll()`/fake principal.

### Performance and resilience

- [ ] Offered vs achieved RPS and dropped iterations are included in the report.
- [ ] Baseline, warm cache, cold cache, expiry burst, and stress/spike/soak profiles exist.
- [ ] End-to-end HTTP p50/p95/p99 by business case are included.
- [ ] Authn logical p95/p99, AS remote p95/p99, and AS server p95 are included.
- [ ] AS attempts/s, cache hit/miss/expired, and retry amplification are included.
- [ ] Remote attempts include retries; logical checks record a single final outcome.
- [ ] Pool acquire, connect, read, overall deadline, and AS errors are distinguished with evidence.
- [ ] HTTP client pool size/queue/connection lifecycle are checked.
- [ ] AS CPU/DB/lock/IO pools and rate limit saturation are observed.
- [ ] Retries never exceed the overall deadline and never retry inactive/RS-credential 401.
- [ ] Circuit/bulkhead rejections are not counted as remote read timeouts.
- [ ] When the breaker is open, dashboards still show logical unknown/HTTP impact.
- [ ] Aggregate AS load across RSes/tenants stays within approved capacity.
- [ ] Token spray is bounded; cache memory/metrics cardinality do not explode.
- [ ] After spikes/outages, queues/breakers/AS QPS/latency recover within targets.
- [ ] Soak tests cause no thread/connection/memory leaks or stale rights.

### Testing and observability

- [ ] Smoke tests with raw Bearer + AS stub run before ramping load.
- [ ] k6 per-case expected status, without assuming all 4xx are outages.
- [ ] Negative cases assert **zero side effects and no leaked data**.
- [ ] 403/404 responses do not disclose unauthorized owner/tenant/resource metadata.
- [ ] Prometheus histogram buckets and query units are verified.
- [ ] p95/p99 are aggregated properly; pod percentiles are never averaged.
- [ ] Metric denominators do not mix remote attempts with logical checks/HTTP requests.
- [ ] Raw Bearer/`client_secret`/email/`sub`/unbounded tenant IDs are never used in metric labels.
- [ ] HTTP client/proxy/APM do not log introspection form bodies/Authorization headers.
- [ ] Zero vs absent/no-data/scrape monitoring exists.
- [ ] Synthetic canary scans inspect HTTP response headers/body, proxy logs, traces, and k6 reports.
- [ ] Injected AS outages show unknown metrics, no principal, and no business handler execution.
- [ ] Concurrency/singleflight/expiry race tests and reused thread security context tests exist.
- [ ] Fallback policy tested: no infinite stale-while-error, no audience bypass.
- [ ] Security tests continue to run across AS, Spring Security, HTTP client, or cache version upgrades.

### Evaluation and release gate

- [ ] Each acceptance criterion has an observed value, timestamp, sample count, and metric source.
- [ ] Overall `PASS/FAIL/INCONCLUSIVE/ABORTED` summary is based on real data.
- [ ] Any unauthorized 2xx/write or token leakage → **security FAIL**.
- [ ] Target load missed due to generator limits → **cannot PASS capacity**.
- [ ] Cache boosts performance but breaks revocation SLO → **cannot PASS release**.
- [ ] Staging vs production differences and AS stub limitations are stated.
- [ ] Root-cause hypotheses backed by metrics, fixes, owner, and retest plan exist.
- [ ] Rollback plan exists if security/availability regression exceeds bounds.
- [ ] Nice charts are never used to hide missing proof of authorization correctness.

### Minimum report template

| Component | To fill after test |
|---|---|
| Run ID / environment | Unique run ID, approved target topology |
| Code/config revision | RS, AS, gateway, cache, timeout/retry revisions |
| Workload | Duration, offered/achieved RPS, VUs, unique token set, valid/invalid ratios |
| AS | Inbound introspection QPS, remote attempts/s, 401/429/5xx/timeouts, p95/p99 |
| RS | Valid success %, HTTP p95/p99, authn p95/p99, pool/CPU/GC |
| Resilience | Cache hit%, retry amplification, circuit/bulkhead state, recovery |
| Security | Wrong audience/tenant denied, ACL no-side-effect, revoke lag, no token leak |
| Data validity | Exporter health, histogram coverage, sample size, dropped iterations |
| Result | PASS / FAIL / INCONCLUSIVE / ABORTED by criterion |
| Follow-up | Owner, fix, retest requirement, rollback, risk acceptance (if any) |

## 52. 30 Self-Check Questions

**1. How does "load test validation" differ from a "p95 benchmark"?**

It requires verifying throughput, tails, reliability, and **authorization correctness** against explicit acceptance criteria, not just a single latency measurement.

**2. Why do opaque tokens have a different performance problem from JWTs?**

The RS typically requires RFC 7662 introspection or a verified cache; JWT access tokens can be validated locally by signature/claims and JWKS trust. Comparisons must use the same security requirements.

**3. Is an AS returning `active:false` during introspection a timeout?**

No. That is a protocol response concluding that the token is inactive/unavailable in the caller context; it is not a network error.

**4. Can an AS timeout grant `SCOPE_orders:read` so the service doesn't fail?**

No. Without verified state, no authenticated principal may be created. On cache miss/expiration, fail closed.

**5. Why doesn't sending one token 1,000 times/s prove AS capacity?**

It may continually hit the cache and barely call the AS. Workloads need many unique tokens/cold caches/misses per profile.

**6. What formula can estimate AS attempts/s?**

API RPS × logical checks/request × (1 − verified cache hit ratio) × remote attempts per miss. This is only an estimate and must be compared against measurements.

**7. How is Little's Law written?**

\(L=\lambda W\): average number of items in the subsystem equals throughput × average time in the subsystem, under an appropriate boundary and steady-state conditions.

**8. If AS latency increases 5×, how can the connection pool be affected?**

In-flight concurrency, pool waits, and queues can grow; if the pool limit is low, timeouts/rejections can occur.

**9. How do warm and cold caches differ in load testing?**

Warm has high verified cache hits; cold must call the AS for many tokens. Both must be measured because production experiences startups/expiries.

**10. Why can raising positive cache TTL from 5 seconds to 15 minutes be dangerous?**

Although it reduces AS QPS/latency, revoked tokens may continue to be accepted longer than the revocation SLO without invalidation.

**11. How does a token's `exp` affect cache TTL?**

A cached introspection response must not be used past token expiration per contract; effective TTL must be ≤ time until `exp` when exp is present in the response.

**12. Where must a token-spray workload be executed?**

Only in an authorized/isolated environment with hard caps; never as an attack against a public AS or production tenant.

**13. How does singleflight caching help under concurrency?**

It coalesces multiple misses for the same token+context into fewer remote calls; it must preserve deadlines, no stale allow, and no cross-AS/resource sharing.

**14. Why must retry amplification be measured by remote attempts?**

A single logical validation can send multiple HTTP introspection calls. Counting only logical checks underestimates AS pressure.

**15. Why not retry `active:false` like a 5xx error?**

It is a valid verdict from the AS, not a transient dependency failure; retrying creates extra load and will not make the token active.

**16. Does an open circuit breaker cause the remote timeout counter to drop?**

Yes, because no outbound calls are sent. Logical unknown/HTTP failures may still increase; never treat timeout=0 as healthy.

**17. Is an AS HTTP 401 due to a wrong RS client secret an expired access token?**

No. That is an RS caller authentication error; it must be distinguished from an invalid access token.

**18. Why can 401/403 be a load test success?**

When a test case intentionally uses a revoked/wrong-audience/missing-scope token and expects denial, denying it is the correct security behavior.

**19. Can all 401s under high load be ignored?**

No. A valid request unexpectedly returning 401 could be an authentication/availability bug; expected outcomes must be asserted **per case**.

**20. What does k6 `dropped_iterations` indicate?**

The generator could not start enough iterations for the arrival-rate profile; the offered target load may not have been achieved.

**21. How does "coordinated omission" affect results?**

Closed-loop clients reduce offered load when the SUT slows down, so measured latency distributions can hide wait time that would occur under an arrival-rate workload.

**22. Do evaluating AS p95 and RS p95 require the same boundary?**

Yes. AS server processing differs from RS remote attempt and HTTP end-to-end. Each boundary must be defined before comparing.

**23. Why not average p99 across multiple pods?**

Percentiles do not add linearly; for cluster percentiles, aggregate histogram buckets and then compute quantiles using a valid method.

**24. If the AS returns 503, should the RS return `active:false` so the client rotates tokens?**

No. AS 503 is an unknown dependency state, not an inactive verdict. The RS must fail closed and map a safe public error per contract.

**25. Is a token with the right audience and scope enough to view another user's Order?**

No. Tenant membership/owner/ACL and object-level policies are still required.

**26. Why can `@PostAuthorize` on a write cause bugs despite returning HTTP 403?**

The method body already ran before the post-check and may have created a payment/event/DB effect. Denied writes must be blocked **before any side effect**.

**27. Does a sender-bound mTLS/DPoP token still need proof verification on a cache hit?**

Yes. The introspection cache only stores verified metadata; the sender proof bound to the current request must still be verified.

**28. Does a report with 0 timeouts but all 429s PASS?**

Not automatically. Valid-request availability and capacity targets may fail; rate limiting is a separate behavior and does not prove the system serves target load.

**29. What makes a result INCONCLUSIVE instead of PASS/FAIL?**

For example, the load generator failed to reach offered RPS, telemetry lost data, the AS stub was unrepresentative of a real AS for the stated goal, sample size was insufficient, or test fixtures were wrong.

**30. What is the final condition to declare a load test validation PASS?**

Target load achieved and properly measured; performance/SLOs met; OAuth introspection and authorization correct under load; no fail-open, no unauthorized side effects, expiry/revocation/cache/sender binding satisfied, and no token/PII leaks.

## Key Takeaways

**Load test validation for opaque access tokens must prove the system is simultaneously fast, correct, and safe.** Do not measure only API RPS or p95 with a single hot-cache token. Model **unique token count, cache hits/misses, remote AS attempts, retry amplification, timeout budgets, connection pools, AS capacity, and valid vs invalid traffic**. Separate load generator offered/achieved throughput and maintain SLOs with clear sample/measurement boundaries.

**OAuth semantics and authorization must not be sacrificed for performance.** AS `active:false` per RFC 7662 differs from timeouts/5xx/AS client credential 401. Cached metadata is valid only when verified, within TTL/`exp`, and matching issuer/audience/tenant/policy; revocation freshness must be measured separately. When the AS is unknown and the cache misses/expires, the RS **fails closed**; zero unauthorized 2xx/writes, wrong audience, insufficient scope, domain ACLs, and mTLS/DPoP proofs (if used) must all be tested.

**A complete test produces verifiable evidence:** test charter, workload profile, k6 scenario with per-case expected outcomes, AS HTTP stub or AS test topology, metrics/PromQL, fault injection, soak/cold/spike, revocation events, synthetic canary privacy checks, and a **PASS/FAIL/INCONCLUSIVE** report per gate. Never call it a "PASS" if p99 looks good while AS outages fail open or revoked tokens retain access past the security SLO.

### References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection `active`, metadata, AS caller authorization, and caching trade-offs.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header/HTTP error semantics and token protection.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): audience restriction, token handling, security recommendations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and token state.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience indicators and tenant-aware resource URIs when needed.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): downstream audience/delegation across multiple services.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound token checks.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained proof validation and replay protection.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, Spring authentication/authority mapping.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize`, object-level authorization.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, JVM/HTTP/client metrics, and exporters.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer, histogram/percentile semantics.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): percentile calculations and aggregation.
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`.
- [Grafana k6 — Scenarios](https://grafana.com/docs/k6/latest/using-k6/scenarios/): executors, VUs, arrival-rate workloads.
- [Grafana k6 — Constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): offered rate, preallocated VUs, dropped iterations.
- [Grafana k6 — Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/): explicit acceptance thresholds.
- [Grafana k6 — HTTP expected response](https://grafana.com/docs/k6/latest/javascript-api/k6-http/setresponsecallback/): expected vs failed HTTP response classifications.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): trace/metric attributes and privacy review.
- [Little's Law — introductory explanation (Wikipedia)](https://en.wikipedia.org/wiki/Little%27s_law): \(L=\lambda W\), queueing interpretation.

**Application note:** The RPS, p95/p99, SLOs, token fixtures, k6 scripts, Java pseudo-tests, and metric names in this lesson are illustrative; they are not real benchmark run results. Verify against specific versions of k6, Spring Security, Spring Boot, the AS, HTTP clients, and the observability stack, especially header casing, timer histogram availability, concurrency, client authentication, and revocation freshness. This Markdown article completes **STEP 4 content authoring**; **no build/load-test or STEP 6 technical Content QA has been executed yet**.
