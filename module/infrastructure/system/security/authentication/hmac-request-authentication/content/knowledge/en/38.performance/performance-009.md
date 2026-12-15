# Load Testing an HMAC-Authenticated HTTP Request System

## 1. Lesson Objectives

In the **Performance** chapter, the **Load Test** lesson guides load testing of an HTTP API protected by **HMAC with a shared secret**. The goal is not simply finding the highest requests/second: you must prove the system **preserves accurate authentication and anti-replay** as load rises, without trading away request integrity, key management, or authorization for better performance numbers.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. Per the signing contract, the client builds a **canonical request** that may include HTTP method, URI, headers, and/or body, and computes HMAC with the corresponding shared secret. The server verifies the MAC, enforces timestamp bounds, prevents replay via nonces, applies key lifecycle rules, handles proxy/gateway transformations, and builds a principal before authorization. Consequently, a meaningful load test must exercise **all of these steps** on the execution path, rather than benchmarking `Mac.doFinal()` alone and extrapolating API capacity.

After this lesson, learners can:

- Define load scope: signer, gateway/TLS, Spring Security, body hashing, credential lookup, anti-replay store, and business handler.
- Distinguish **open-loop** (controlled arrival rate) from **closed-loop** (virtual users waiting on responses) models, avoiding false conclusions from coordinated omission.
- Generate distinct payloads, timestamps, nonces, signatures, and idempotency keys for every valid request.
- Build load scenarios with tools like k6 covering baseline, ramp, peak, spike, soak, and recovery.
- Measure p50/p95/p99, throughput, error rates, saturation, tail latency, and 401/403/413/429/5xx breakdowns by cause.
- Load-test negative flows: bad signatures, expired/future timestamps, nonce replays, key rotation, multi-client/multi-tenant, and replay store outages.
- Analyze how TLS termination, reverse proxy rewrites, body buffering, CPU/GC, and Redis/network affect authentication capacity.
- Produce a reproducible capacity report with **security correctness** criteria and safe abort conditions.

**Scope:** k6, Java, and Prometheus examples here are reference patterns for authorized, controlled test environments. Never send heavy load at public, partner, or production systems without explicit authorization, quotas, and rollback plans.

## 2. Defining a "Successful Load Test" for HMAC

Standard load tests usually focus on throughput, latency, and HTTP errors. For HMAC, add a security criterion: **accepted requests must carry valid signatures, fresh timestamps, unused nonces, and sufficient permissions**.

Outcomes to distinguish:

| Scenario | HMAC/Authorization Condition | Correct Outcome to Verify |
| --- | --- | --- |
| Valid client signature, fresh nonce, valid timestamp, active key, authorized | Both authentication and authorization pass | Request reaches handler; HTTP succeeds per contract. |
| Signature differs from expected MAC | Authentication fails | Typically `401`; zero side effects. |
| Timestamp too old or too far in the future | Freshness fails | Authentication failure per HMAC scheme, typically `401`. |
| Nonce already accepted previously | Replay guard rejects | Typically `401`; business logic not re-executed. |
| Revoked key or mismatched client/tenant | Invalid credential | `401` or defined auth failure code; no principal granted. |
| Valid HMAC, missing authority | Authentication passes, authorization denies | `403`; handler not invoked. |
| Body exceeds limit | Resource blocked before or during body processing | Typically `413 Content Too Large`. |
| Throttled by rate limiter | Traffic limit | Typically `429 Too Many Requests` per policy. |
| Redis replay store cannot guarantee atomic nonce check | Auth infrastructure failure | **Fail closed**; may return `503` per contract, never let request through. |

**Metric warning:** If you reuse **the exact same signed request** 10,000 times, the first request may succeed while the next 9,999 are blocked by the replay guard. The system may return 401 very quickly, making the test look like it sustained high RPS while actually **failing to measure valid request capacity**.

Load tests must cleanly separate two groups:

- **Valid load:** the bulk of requests use valid signatures, fresh nonces, current timestamps, active keys, and valid permissions, satisfying business checks.
- **Adversarial/negative load:** intentionally invalid requests measuring safe rejection, bounded CPU/I/O, and zero side effects. HTTP 401/403 responses are **expected**, never automatically counted as environment errors.

Never merge both groups into one overall success rate. Otherwise, a bug that disables authentication could dangerously make a dashboard look like "great throughput."

## 3. Map the Request Path Before Applying Load

Example path when the backend verifies HMAC:

```mermaid
flowchart LR
    K["Load generator + HMAC signer"]
    G["TLS gateway / WAF / rate limiter"]
    S["Spring Security HMAC filter / WebFilter"]
    C["Credential lookup / key cache"]
    B["Canonical request + body digest"]
    M["HMAC compare"]
    N["Shared nonce store"]
    A["Authorization"]
    H["Handler + DB/service"]

    K --> G --> S --> C --> B --> M --> N --> A --> H
```

If the **gateway** verifies HMAC, move verifier/key lookup/nonce guard to the gateway in your diagram and confirm the backend trusts only identity propagated across a protected trust boundary. TLS termination alone does not mean the gateway authenticated the request. When multiple verification layers exist, separate metrics per layer so requests are not double-counted.

Define measurement scopes clearly:

1. **Client-side end-to-end:** from HTTP send to response receipt, covering network, TLS, gateway, server, and handler.
2. **Gateway duration:** time spent in ingress, WAF, upstream connect/retry, and TLS re-encryption.
3. **Authentication duration:** start of HMAC pipeline to auth outcome (covering body read/hash, key lookup, and nonce store if inside the pipeline).
4. **Stage timers:** parse/canonicalize, key lookup, body SHA-256, HMAC compare, atomic replay reservation.
5. **Business duration:** authorization, controller, DB/downstream—preventing every request p99 spike from being blamed on HMAC.

Total latency is not necessarily the arithmetic sum of stage timings due to pipeline overlap, queueing, retries, or async execution. Use tracing and timers to identify the **critical path** instead of blindly adding overlapping timers.

## 4. Establishing Workload and Acceptance Criteria

A sound workload models a **traffic profile** representative of real system traffic: method/route shares, body sizes, key cache hit/miss rates, client/tenant counts, concurrency, canonicalization rules, and error mixes.

Hypothetical planning table (not production measurements):

| Traffic Class | Illustrative Share | Characteristics |
| --- | ---: | --- |
| Valid `POST /api/orders` | 55% | JSON body 1–32 KiB, body SHA-256, key cache hit, fresh nonce, handler writes test data. |
| Valid `GET /api/balance` | 25% | Empty body, small response, key lookup and nonce still verified. |
| Medium-body `POST` | 10% | Body 64 KiB–1 MiB, stresses hashing/buffering and gateway limits. |
| Intentional bad signature | 4% | Signature altered or body tampered after signing; expected rejection. |
| Expired/future timestamp | 2% | Expected rejection before business logic per policy. |
| Nonce replay | 2% | Resent identical signed request; tests atomic store and zero side effects. |
| Invalid key or missing authority | 2% | Separates authentication failures from 403s. |

Weights are meaningful only when data and behavior **mirror the test target**. For payment endpoints, run load tests in an isolated environment with synthetic data, idempotency policies, and cleanup. A cached `GET` can exhibit vastly different throughput from a DB-writing `POST`; never use it to extrapolate capacity across all APIs.

### Define Acceptance Criteria Before Running

Example operational test criteria:

- At target load `R_target`, valid requests stay **below agreed SLO p95 and p99 thresholds**, measured on both client and server.
- Unexpected error rate (5xx, timeouts, malformed responses) stays below the error budget, excluding intentional 401/403s from **negative test scenarios**.
- `nonce_replay` count inside valid load is near zero; intentionally replayed requests are rejected.
- Zero bad-signature requests accepted; zero unauthorized requests cause side effects.
- Replay store, key lookup, and gateway do not remain continuously saturated; queues and memory do not grow unboundedly.
- After ramp-down, p99, queue depth, and resources return to baseline; no hung requests or buffer leaks remain.

Never copy p95/p99/RPS targets from a tutorial as default SLOs. Hardware, body sizes, RTT, and business logic differ across systems.

## 5. Open-Loop, Closed-Loop, and Coordinated Omission

### Closed-Loop: Virtual Users Wait for Responses

A virtual user sends a request, **waits for the response**, and then sends the next request. When the server slows down, VUs also slow down. This fits user workflows or concurrency-bounded clients, yet causes load to **drop right when the server saturates**.

For example, 100 VUs each issuing a request and waiting 1 second generate roughly 100 requests/second. When responses slow to 2 seconds, the load generator drops to ~50 requests/second, hiding the server's inability to sustain the target arrival rate.

### Open-Loop: Controlling Incoming Request Rate

With **constant-arrival-rate** or ramping-arrival-rate, the load generator starts requests on a schedule independent of prior response times. It models external traffic arriving at a specified rate and usually works best for finding an API's saturation point.

In k6:

- `constant-vus` / `ramping-vus` are concurrency-driven, useful for modeling steady active clients.
- `constant-arrival-rate` / `ramping-arrival-rate` are arrival-rate-driven, useful for testing scheduled RPS.
- If allocated VUs are insufficient, k6 reports `dropped_iterations`. Actual offered load then fell short of configured RPS; you cannot claim the server sustained the target.

**Coordinated omission** occurs when a test system omits or masks latency spikes during intervals where the load driver slows down alongside the server. Arrival-rate models reduce this risk, though you must still watch `dropped_iterations`, load generator saturation, and schedule accuracy.

### Estimating Concurrency via Little's Law

In a stable system:

```text
concurrent_in_flight ≈ arrival_rate × mean_response_time
```

For example, 500 requests/second at 0.2 s mean latency yields ~100 in-flight requests. If latency rises to 2 s, in-flight requests can climb toward 1,000 unless capped by the gateway/client; requests holding body buffers drive memory pressure upward.

This formula applies to steady state; during queueing, timeouts, or load shedding, inspect actual queues, response distributions, and backlogs.

## 6. Preparing a Safe Load Test Environment

A load test can disrupt systems just like a real traffic spike. Clarify upfront:

1. **Authorized scope:** hostnames, test tenants, test window, peak rate, test coordinator, kill switch, and incident contact channel.
2. **Isolated environment:** prefer staging/pre-production with production-like topology; never send traffic to partners or unauthorized shared resources.
3. **Synthetic credentials:** dedicated test shared secrets, key IDs, and tenants supplied via runner secret manager/env; never hardcode production keys in scripts or repos.
4. **Synthetic data and cleanup:** unique order IDs per request, idempotency keys if business endpoints have side effects, rollback capability, and data growth caps.
5. **Replay store:** test Redis/database isolated from production, configured with target atomicity/TTL/HA; never test with an in-memory set and claim multi-node replay safety.
6. **Clocks:** all nodes clock-synchronized. To test expired/future timestamps, inject a test `Clock` in a dedicated environment; never alter production OS clocks.
7. **TLS and gateway:** test with real hostnames/trust stores and certificate validation; never pass `-k` or disable TLS verification just to turn tests "green."
8. **Observability:** CPU, memory/GC, event-loop/thread saturation, gateway latency, replay store RTT/errors, service timings, and load generator health.
9. **Stop conditions:** 5xx/timeout rate exceeds threshold, OOM/restarts, replay store overload, impact on shared resources, or unexpected side effects.
10. **Generator limits:** monitor CPU, network, sockets/FDs, VU counts, signer CPU, and `dropped_iterations` to ensure the generator itself is not the bottleneck.

When probing maximum sustainable throughput, **ramp stepwise** and stop before affecting systems outside test scope. Staging with a smaller DB or Redis than production may yield lower numbers; document differences explicitly rather than making unsubstantiated linear extrapolations.

## 7. Independent Per-Request Signing: Mandatory for Valid Load

The load generator must behave like a real client. Every successful request must be built with:

- **Deterministic body bytes beforehand.** Never sign string A and let the HTTP client serialize string B.
- **Fresh timestamp** in the published format, e.g., UTC `2026-11-28T03:00:00Z`, generated close to send time so queueing does not expire it.
- **Fresh, sufficiently unique nonce** within the client/key namespace, never reused across VUs, load nodes, or runs.
- **Matching key ID/secret** for the test client/tenant and valid key state.
- **Exact canonical method/target/signed headers/body digest** matching the verifier's contract.
- **Separate idempotency key** if business logic must distinguish retries from new transactions; HMAC nonces do not provide idempotency by themselves.

### Golden Vector Before Load Testing

Before sending load, confirm with an immutable test vector that the client signer and server verifier compute MACs over identical bytes:

```text
protocol:       HMAC-V1 (example)
method:         POST
raw-target:     /api/load/orders?source=synthetic
content-type:   application/json
client-id:      load-client-a
key-id:         key-load-a
timestamp:      2026-11-28T03:00:00Z
nonce:          lab-run-0001-000001
body:           {"clientOrderId":"lab-1","amount":1000}
body-sha256:    hex(SHA256(UTF8(body)))
signature:      base64(HMAC_SHA256(secret, UTF8(canonical)))
```

This is a **fixture description**—there is no "valid" MAC until the application supplies a concrete test secret and exact canonical specification. Maintain golden vectors produced by an **independent** signer, including multi-byte UTF-8 bodies, varied JSON whitespace, percent-encoded paths/queries, and mixed-case signed headers. If the load generator and verifier share a buggy canonicalizer, both may compute the wrong answer while tests still pass.

### Timestamps, Queueing, and Nonce Values

Do not pre-sign an entire batch of requests **hours ahead**, queue them, and fire them later: requests may arrive with `TIMESTAMP_EXPIRED`. Also never use a single static nonce for the whole suite. Across multiple load generators, include a unique `RUN_ID` per run plus runner/iteration identifiers so nonces never collide. If the contract mandates UUID nonces, emit valid UUIDs; the example below uses an opaque ASCII nonce per the **test contract**, without assuming every API permits arbitrary strings.

When testing replay rejections, **intentionally resend the exact same timestamp, nonce, body, method, signed headers, and signature**. Conversely, when measuring valid throughput, **every request** must carry a fresh nonce and MAC. Keep datasets and credential state for the two test types isolated.

## 8. k6 Example: Constant Arrival Rate with Valid HMAC Requests

The following is a **reference k6 script**. It assumes test endpoint `POST /api/load/orders?source=synthetic`, signing contract `HMAC-V1` as shown in this section, ASCII nonces up to 128 characters, and a UTF-8 string test shared secret. Real APIs require matching credentials/routes/bodies/permissions; do not copy and run without mapping the contract.

### 8.1. Canonical Request for This Example

```text
HMAC-V1
POST
/api/load/orders?source=synthetic
content-type:application/json
x-client-id:load-client-a
x-key-id:key-load-a
x-timestamp:<UTC yyyy-MM-ddTHH:mm:ssZ>
x-nonce:<unique nonce>
body-sha256:<lowercase SHA-256 hex of raw UTF-8 body>
```

The tag is `Base64(HMAC_SHA256(testSecret, UTF8(canonicalRequest)))`. Here hostname and scheme are **not in the signing contract**; if your API signs `Host` or scheme, add both consistently to contract and signer.

### 8.2. Reference k6 Script

```javascript
import http from "k6/http";
import crypto from "k6/crypto";
import exec from "k6/execution";
import { check } from "k6";

const TARGET = "/api/load/orders?source=synthetic";
const BASE_URL = __ENV.BASE_URL;
const TEST_SECRET = __ENV.TEST_HMAC_SECRET;
const RUN_ID = __ENV.RUN_ID;

// Fail fast if test config is missing; never silently generate a secret.
// Never print TEST_SECRET in errors, logs, or summaries.
if (!BASE_URL || !TEST_SECRET || !RUN_ID) {
  throw new Error("Missing required test environment config");
}

export const options = {
  scenarios: {
    signed_valid: {
      executor: "constant-arrival-rate",
      rate: 20,
      timeUnit: "1s",
      duration: "2m",
      preAllocatedVUs: 40,
      maxVUs: 120,
    },
  },
  thresholds: {
    // Use only for workloads expected to return 201 for every request.
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500", "p(99)<1000"],
    checks: ["rate>0.99"],
    dropped_iterations: ["count==0"],
  },
};

function utcSecondsNow() {
  return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
}

function sign(method, rawTarget, body, time, nonce) {
  const contentType = "application/json";
  const bodyHash = crypto.sha256(body, "hex");

  const canonical = [
    "HMAC-V1",
    method,
    rawTarget,
    "content-type:" + contentType,
    "x-client-id:load-client-a",
    "x-key-id:key-load-a",
    "x-timestamp:" + time,
    "x-nonce:" + nonce,
    "body-sha256:" + bodyHash,
  ].join("\n");

  // ASCII/UTF-8 fixture secret per this lesson's contract.
  const signature = crypto.hmac(
    "sha256", TEST_SECRET, canonical, "base64"
  );

  return {
    "Content-Type": contentType,
    "X-Client-Id": "load-client-a",
    "X-Key-Id": "key-load-a",
    "X-Timestamp": time,
    "X-Nonce": nonce,
    "X-Signature": signature,
  };
}

export default function () {
  // iterationInTest is unique within a scenario of a single test run.
  // RUN_ID must be fresh per run; test tenant/replay store must be isolated.
  const index = exec.scenario.iterationInTest;
  const nonce = RUN_ID + "-" + String(index);
  const orderId = RUN_ID + "-order-" + String(index);

  // This exact string provides the UTF-8 bytes k6 will send.
  const body = JSON.stringify({
    clientOrderId: orderId,
    amount: 1000,
  });

  const time = utcSecondsNow();
  const headers = sign("POST", TARGET, body, time, nonce);

  const response = http.post(
    BASE_URL + TARGET,
    body,
    { headers, tags: { test_route: "load_orders" } }
  );

  check(response, {
    "status is 201": (r) => r.status === 201,
  });
}
```

### Adjustments Required Before Running

- `TEST_HMAC_SECRET` is strictly a test key; supply it from a secret manager or secure config channel. Avoid env dumps, full request headers, or secrets in CI artifacts. Restrict access to load runner machines.
- `RUN_ID` must **differ across runs** and stay short enough to respect nonce limits. Across distributed k6 processes, `RUN_ID` must also distinguish process/shard or use a globally unique ID. `iterationInTest` is unique only within a scenario of one test run, not globally.
- `BASE_URL` should point only to an authorized test HTTPS hostname; verify TLS certificates like a real client rather than disabling verification.
- `body` is a JSON string signed and sent **verbatim**. If switching serializers or if an HTTP client modifies content, ensure the wire bytes still match.
- `crypto.sha256`/`crypto.hmac` illustrate k6 crypto APIs; check your k6 version and verify golden vectors before running load. Do not blame a `401` caused by a buggy signer on "the server could not handle load."
- The test endpoint is assumed to return `201` and persist distinct `clientOrderId` values; add quotas/cleanup to avoid unbounded DB growth. Adjust assertions if your endpoint returns another status.
- Thresholds in the script are **purely illustrative**, not standard SLOs. `http_req_duration` measures k6 request duration, excluding pre-call signature preparation time. Measure signer CPU separately if needed.
- When mixing valid and invalid scenarios in one file, never apply a blanket `http_req_failed` threshold across negative workloads where intentional 401/403s may count as failures.

### 8.3. Why Measure Signer Cost Separately?

In some tests, the load generator spends heavy CPU on JSON serialization, SHA-256, and HMAC. An underpowered signer cannot sustain the target arrival rate, yielding misleading conclusions about backend capacity.

Track load generator CPU, `dropped_iterations`, network throughput, and signing time. Distribute signers across multiple runners if needed while keeping nonces globally unique; if pre-signing in batches, ensure timestamps do not expire before dispatch. Never skip per-request signing just to inflate RPS when measuring valid HMAC APIs.

## 9. Running Phased Load and Interpreting Results

Do not start with a massive spike and treat a single p99 number as "capacity." A repeatable sequence includes:

| Phase | Characteristics | Purpose |
| --- | --- | --- |
| **Smoke / correctness** | Very low traffic, known signed vectors | Confirm TLS, signer, canonical bytes, credentials, nonces, permissions, and handlers work. |
| **Warm-up** | Enough traffic to warm JIT/connection pools/caches | Separate cold start from steady state; observe cache/key lookups. |
| **Baseline** | Low, steady load | Measure baseline latency, CPU, memory, Redis RTT, and expected statuses. |
| **Ramp-up** | Controlled arrival-rate increase | Find where p99 begins climbing and which resources saturate. |
| **Steady/target** | Hold target RPS long enough | Confirm ability to sustain SLOs and error budgets. |
| **Peak / stress** | Exceed target within safe bounds | Locate saturation point, 429/503 policies, and recovery. |
| **Spike** | Sudden surge followed by drop | Test autoscaling, connection pools, backpressure, and queue draining. |
| **Soak** | Moderate or high load over extended duration | Detect heap/direct memory leaks, replay key growth, GC issues, pool leaks. |
| **Recovery** | Drop back to baseline and observe | Verify queues, p99, CPU, memory, Redis TTLs, and in-flight requests normalize. |

Phases can run inside one script or as separate runs. Infrastructure fault scenarios (such as dropping the replay store) belong in **controlled, prepared environments**, never inducing outages where real users operate.

For steady-state metrics, exclude or report the warm-up window separately. Always record start/end timestamps, configuration changes between runs, application/gateway versions, and environment conditions.

## 10. Workload Matrix: Valid and Negative

A high-quality load test suite exercises diverse scenarios without muddying metric semantics.

| Workload | Data Construction | Metrics/Assertions Needed |
| --- | --- | --- |
| **Valid HMAC** | Fresh timestamp, fresh nonce, valid signature and authority | 2xx, business success, p95/p99, accepted RPS, zero nonce collisions. |
| **Body tampering** | Sign body A, send body B | 401, zero side effects, `signature_mismatch` metric rises. |
| **Header/URI mutation** | Sign target/header A, send B; route still resolves to handler | 401 if field is in signing contract; handler never invoked. |
| **Malformed signature** | Invalid Base64 or wrong tag length | 401; classified under parse/format, not necessarily compare mismatch. |
| **Expired/future timestamp** | Validly signed with out-of-window timestamp | 401; never conflate with reusing an old signature while editing the timestamp. |
| **Nonce replay** | Resend the exact same signed request | Only the first request passes the nonce guard; subsequent ones fail. |
| **Concurrent nonce race** | Send same nonce/signature near-simultaneously across nodes | **At most one** request accepted in that namespace/window. |
| **Key rotation** | Active, verify-only, and revoked keys per fixture | Accepted/rejected per policy, no cross-tenant key misuse. |
| **Cross-tenant key** | Claim tenant A using credential B | No principal A granted, zero side effects. |
| **Authorization denied** | Valid HMAC for a read-only client | 403, distinct from authentication 401. |
| **Body too large** | Exceed real body limit | 413, no OOM; verify memory and gateway/body limits. |
| **Rate limited** | Exceed test quota | 429/contract, no crash, no side effects past quota. |
| **Replay store unavailable** | Inject timeout/error in test environment | Fail closed, proper infrastructure status, never accept request. |
| **Client cancellation** | Disconnect mid-body upload | Body buffer cleaned up, no auth granted, zero resource leaks. |
| **Proxy rewrite** | Path/query/header/body through production-like gateway | MAC passes/fails per contract, no header-forwarding bypass. |

**Failure classification:** 401/403 in negative workloads can mean *test passed*. In valid load, 401/replay/403 indicates a serious fixture or system bug. Reports must track expected outcomes by scenario rather than aggregating one overall 2xx percentage.

### Concurrency Anti-Replay Tests Must Be Truly Concurrent

Sending two requests with the same nonce **sequentially** proves only that the store detects replays after a successful write—not race safety. Use synchronized launch barriers across multiple runners/nodes hitting multiple instances sharing the replay store concurrently, and assert at most one passes the guard. If code uses non-atomic `EXISTS` then `SET`, two verifiers can both observe "absent."

When both requests could plausibly reach the handler, verify **side effects** (created records, executed transactions), not just HTTP status. A gateway rate limiter could block one request before the verifier; to prove nonce atomicity, ensure both requests **actually hit the anti-replay policy**.

## 11. Metrics, Tracing, and Result Definitions

### Key Metric Groups

| Layer | Metrics | Interpretation |
| --- | --- | --- |
| Load generator | Scheduled iterations, completed iterations, `dropped_iterations`, active VUs, CPU/network | Did the generator sustain the configured arrival rate? |
| Client HTTP | Success/failure by scenario, p50/p95/p99, timeouts, connection/TLS issues | External caller experience. |
| Gateway | RPS, status split, WAF/rate-limit decisions, upstream time, TLS handshake, queues | Were requests rejected or delayed before the backend? |
| Authentication | `accepted/rejected/error` by reason, total duration/stage timers | How many attempts hit the verifier and where did they fail? |
| HMAC compare | `match/mismatch` counts, SHA-256/HMAC duration | Are canonical/signature errors occurring and is crypto CPU a bottleneck? |
| Credentials | Key cache hit/miss, key lookup latency, verify-only/revoked states | Do key rotation/caching affect p99? |
| Replay store | Atomic reserve success/duplicate/error, RTT p95/p99, Redis CPU/memory/key count/evictions | Is anti-replay intact and is the store saturated? |
| Runtime | CPU usage/throttling, JVM heap/direct memory, allocations, GC, thread/event-loop queues | Is there saturation or a memory leak? |
| Business | Handler latency, DB pool, transaction rate, idempotency conflicts | Is the bottleneck outside authentication? |

### Key Ratios

Let `N_valid` be valid HMAC requests actually sent and `N_success` valid requests handled properly:

```text
valid_success_ratio = N_success / N_valid

signature_mismatch_ratio =
    compare_mismatch / (compare_match + compare_mismatch)

replay_rejection_ratio =
    nonce_replay_rejected / nonce_guard_attempts
```

**Denominators must match the scope.** `compare_match + compare_mismatch` includes only requests reaching MAC comparison. Missing headers, malformed signatures, unknown keys, or expired timestamps blocked early do not belong in it. `nonce_guard_attempts` includes only requests reaching reservation—never divide by total gateway requests.

A breakdown can display:

```text
offered_RPS      = iterations scheduled per second
started_RPS      = HTTP requests actually initiated
completed_RPS    = HTTP responses completed per second
accepted_RPS     = HMAC-authenticated requests accepted per second
business_RPS     = successful business actions per second
```

In steady state, these rates converge; as queues/tail latency grow, they diverge. Never cite `http_reqs` alone as capacity if `dropped_iterations` climbed or the load generator saturated.

## 12. Measuring Each Stage in Micrometer and Prometheus

Example application meters:

```text
hmac_authentication_duration_seconds_bucket{route="load_orders",le="..."}
hmac_authentication_requests_total{route="load_orders",outcome="accepted"}
hmac_signature_verifications_total{route="load_orders",result="mismatch"}
hmac_replay_reservation_total{route="load_orders",result="duplicate"}
hmac_replay_store_errors_total{route="load_orders",reason="timeout"}
```

These names illustrate Prometheus exporter output; final names depend on Micrometer config and registry version. Timers need histograms enabled to emit `_bucket`; p99 cannot be computed from `sum/count` alone.

PromQL for authentication p99 once histograms are enabled:

```promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(hmac_authentication_duration_seconds_bucket[5m])
  )
)
```

MAC mismatch ratio among comparisons:

```promql
sum by (route) (
  rate(hmac_signature_verifications_total{result="mismatch"}[5m])
)
/
clamp_min(
  sum by (route) (
    rate(hmac_signature_verifications_total[5m])
  ),
  0.001
)
```

When a route has low volume, ratios are noisy. Display volume/denominator alongside and enforce minimum thresholds before alerting. Acceptable labels belong to server-controlled bounded sets: route ID, stage, outcome, reason enum. **Never** use shared secrets, key IDs, raw nonces, signatures, body digests, URIs/queries, unbounded tenant/client IDs, or request IDs as metric labels.

Safe correlation logs may include ingress-generated `request_id`, route ID, outcome, and reason enum. Never print full canonical strings, secrets, raw bodies, `X-Signature`, or request headers to debug load tests.

## 13. Diagnosing Bottlenecks from Real Symptoms

Under rising load, the HMAC primitive may not be the first bottleneck. Use stage timers, runtime metrics, and controlled environments to distinguish:

| Symptom | Causes to Investigate | How to Verify |
| --- | --- | --- |
| CPU scales with body size, `body_digest` rises | Body SHA-256, deserialization, buffer copying | CPU and allocation profiling; compare input sizes. |
| CPU rises even at 0-byte bodies | Canonicalization, `Mac.getInstance/init`, regex/header parse, framework overhead | JMH microbenchmarks and CPU profiler. |
| Heap/GC climbs with concurrency and body size | Repeated body buffering, JSON object graphs, caches, excessive in-flight requests | Measure allocation/GC, size caps, and concurrency. |
| Direct memory climbs on WebFlux | Unreleased pooled `DataBuffer`s or unbounded caches | Check cancel/error paths and lab leak detection. |
| High p99 despite low CPU | Redis/network/key store RTT, connection queues | Stage latencies, pool metrics, network tracing. |
| 401 signatures spike after gateway deploy | URI/query/header/body rewrite broke contract | Run golden vectors through gateway with synthetic requests. |
| 401 replays spike in **valid load** | Nonce collisions across VUs/runs, test retries reusing nonces, wrong store namespace | Check `RUN_ID`, nonce generator, accepted counts. |
| Key rejections rise during rotation | Cache staleness/revocation, mismatched key ID/tenant | Check active/verify-only fixtures and cache invalidation. |
| 403s rise | Authority mapping or policy changed | Separate authorization from MAC and key lookup. |
| `dropped_iterations` rises while server CPU is moderate | Generator lacks VUs/CPU, heavy signer, network sender bottleneck | Scale authorized generators and monitor client resources. |
| 429s rise | Pre-verifier rate limiter/quota | Check quota scope; separate rate-limit tests from valid capacity. |
| Timeouts/503s on Redis errors | Replay store saturated, pool timeouts, or fault injection | Confirm fail closed; never accept requests. |

**Never turn on a "skip HMAC verify" mode and publish those numbers as the security system's capacity.** You may run a non-HMAC baseline endpoint in the lab to measure relative overhead, provided it is labeled explicitly and never substituted for valid authenticated throughput.

## 14. Spring MVC vs. WebFlux Under Load

### Spring MVC / Servlet

- `OncePerRequestFilter` can verify HMAC before `AuthorizationFilter`. Check filter order in `SecurityFilterChain` and ensure it is not also auto-registered as a Servlet filter causing double execution.
- `ServletInputStream` bodies are consumed on read. When signing the body, the verifier needs a bounded replayable wrapper if the controller still reads `@RequestBody`; `ContentCachingRequestWrapper` does not automatically turn a consumed stream into a replayable stream.
- Thread-per-request or blocking pools can saturate if the replay store or credential lookup slows down. Watch request threads, connection pools, queues, and timeouts.
- `MockMvc` tests security chains/correctness, yet cannot replace HTTP load tests through a real Servlet container and gateway.

### Spring WebFlux / Reactive

- Body is `Flux<DataBuffer>`. When the verifier reads the body, apply a bounded cache/decorator and manage reference-counted pooled buffers; never assume `Flux` can be re-subscribed to read the same bytes.
- `ReactiveSecurityContextHolder` uses Reactor Context—never use Servlet's `ThreadLocal` `SecurityContextHolder` to authenticate reactive principals.
- Calling **blocking** Redis or credential DBs on the event loop spikes p99 and stalls many concurrent requests at once; use reactive drivers or intentionally bounded schedulers.
- With reactive operators, stop `Timer.Sample` on stream completion/error/cancellation, not only upon `Mono` creation. Check retry/resubscription behavior so metrics are not double-counted.
- `WebTestClient.bindToApplicationContext(...)` verifies integration correctness but skips TLS/gateway network paths. Use real HTTP clients for full load tests.

**Never conclude WebFlux is always faster than MVC.** Performance depends on body size, blocking downstreams, Redis RTT, GC, event loop/thread pools, and gateway. Platform decisions belong to architecture and real measurements.

## 15. TLS Termination, Proxies, and Canonical Requests Under Load

A gateway can break signatures even while TLS works smoothly:

- Stripping `/public` prefixes, reordering queries, decoding `%2F`, or turning `+` into `%20`.
- Rewriting `Host`, downgrading `https` to `http` upstream, or passing `Forwarded`/`X-Forwarded-*`.
- Normalizing signed headers, altering `Content-Type`, coalescing duplicate headers, or altering body encoding.
- Compressing/decompressing, buffering, or translating client HTTP/2 to upstream HTTP/1.1.
- Retrying side-effecting requests after upstream timeouts, re-sending an already-consumed nonce.

Load tests must verify whether the verifier checks the **public canonical target** or the backend-observed target. If the gateway verifies before rewriting, the backend must authenticate the gateway and its identity assertions; never trust an arbitrary client-sent "authenticated" header.

### Testing Both Paths

1. **Direct backend (lab):** confirms the verifier/canonicalizer works on backend request-targets and measures non-gateway overhead.
2. **Gateway end-to-end:** sends the exact public URL over real TLS/mTLS through active rewrite/forwarding configs, keeping contract body bytes intact and verifying signatures.

If outcomes differ, inspect path contracts: direct backend and gateway may see different URIs; build golden vectors tailored to each vantage point. **Never strip signed URI/headers/body** just to lower 401 rates behind a proxy.

When testing TLS, clients must validate server certificates/hostnames and the gateway should validate upstream certificates; never fall back from HTTPS/mTLS to plaintext HTTP to "boost throughput" when risk policy mandates encrypted internal hops.

## 16. Key Rotation, Multi-Client, and Multi-Tenant Under Load

In systems with multiple shared secrets, the goal is not only throughput but **zero credential-scope leakage** when many tenants/clients run concurrently and some keys rotate.

| Scenario | Fixture Design | Invariant to Prove |
| --- | --- | --- |
| Single client, one active key | Many valid requests with distinct nonces | No false rejections from concurrency or caching. |
| Multiple clients/tenants | Dedicated secrets and authorities per tenant | Zero principal/authority leakage across parallel requests. |
| Key rotation overlap | Current key and verify-only key valid in window | Verification follows policy; caching causes zero false 401s. |
| Key revocation under load | Stop accepting key within agreed revocation SLA | Never retain stale keys indefinitely in cache; never fail open. |
| Unknown key burst | Many nonexistent key IDs generated in lab | Bounded lookups/negative cache; avoid DB/KMS overload. |
| Cross-tenant key claim | Client claims tenant A using tenant B's key | Principal A never granted even if lookup scope misfired. |
| Authorization policy change | Valid HMAC, authority changed in fixture | Exact 403 response, zero side effects. |

**Credential caching** improves performance but requires bounded caches, TTL/invalidation, and staleness bounds matching revocation SLAs. Never share a `Mac` object across threads/requests: JCA `Mac` is stateful and not thread-safe by default; holding state too long also risks retaining old keys past rotation.

During multi-tenant simulations, never put raw client/tenant/key IDs in Prometheus labels due to cardinality and exposure risks. To debug a specific tenant incident, use access-controlled audits/tracing instead of unbounded time series.

## 17. Nonce Store, TTL, and Failure Injection

Anti-replay systems typically record nonces after MAC/freshness verification via an atomic operation like:

```text
SET replay:<tenant>:<client>:<keyId>:<nonce> 1 NX PX <ttlMillis>
```

This is an example Redis syntax; exact key scoping and TTL are application-defined. Checking `EXISTS` separately before `SET` introduces races across multiple nodes.

Include these cases in load tests:

- **Healthy:** 100% fresh nonces in valid load, successful reserves, accurate TTLs.
- **Concurrent replay:** two nodes receive the same nonce, at most one accepted; verify downstream side effects.
- **Store latency injection:** elevated RTT; observe authentication p95/p99, concurrency, and connection pools.
- **Timeout/unavailable:** verifier fails closed, never switching to "allow request" or unsynchronized local caches.
- **Failover/reconnect:** maintain atomicity and replay-state semantics across Redis node/cluster failovers.
- **Large TTL/key cardinality:** monitor Redis memory, eviction policy, key counts, and cleanup.
- **Clock skew:** timestamps at window boundaries across nodes with clock drift; check false rejections and TTLs.

If timestamps are allowed **5 minutes in the past and 30 seconds in the future**, a fixed 5-minute TTL from first receipt can be too short. Compute minimum TTL covering the full acceptance window (plus policy margin/clock skew) so nonces are never evicted while the request remains valid.

**Important:** Redis eviction from memory exhaustion can break anti-replay correctness if valid nonces get evicted early. Capacity planning must include key count, TTL, memory overhead, and eviction policy—not just average latency.

## 18. Example of a Responsible Test Conclusion

Suppose a staging run against a test endpoint observes:

| Metric | Illustrative Data |
| --- | ---: |
| Offered rate | 300 requests/second |
| HTTP requests actually initiated | 300 requests/second |
| Dropped iterations | 0 |
| Completed valid requests | 299 requests/second |
| Client p95 | 180 ms |
| Client p99 | 420 ms |
| 5xx | 0.2% |
| Unexpected 401s in valid workload | 0 |
| Redis nonce reservation p99 | 35 ms |
| JVM CPU | 65% (within allocated quota) |
| Replay guard correctness | Passed concurrent replay cases in test environment |

**These numbers are completely hypothetical**, not real measurements from this module. Real reports must also include duration, percentile method, sample count, body mix, topology, instance sizing, key-cache policy, retry policy, gateway setup, and warm-up conditions.

From this hypothetical table you **cannot** conclude the system "handles 300 RPS for all workloads." You can only state that within the tested environment and workload, the system **met or missed** published acceptance criteria, without extrapolating blindly to production.

### Complete Report Template

A load test report should cover:

1. **Test ID and scope:** app/gateway versions, region, route names, test credential types, timestamps, and sign-off.
2. **Workload:** scenarios, valid/negative shares, body sizes, target arrival rate, concurrency, duration, key cache hit/miss.
3. **Security assertions:** 401/403 per test, nonce atomicity, key rotation, multi-tenant isolation, replay store fail-closed.
4. **Performance results:** offered/started/completed RPS, p50/p95/p99, timeout/error split, CPU/memory/GC, gateway and Redis timings.
5. **Load generator health:** CPU, sockets, `dropped_iterations`, signer overhead, and VU limits.
6. **Bottlenecks and evidence:** stage timers, metrics, safe tracing/logs, and comparison against baseline.
7. **Risks/limitations:** test vs production differences, missing data, unmodeled gateway or Redis traits.
8. **Conclusion:** which SLOs passed, verified sustainable load, saturation point, stop conditions, optimization recommendations, and regression tests.

**Never** attach shared secrets, full signatures, raw canonical requests, customer data, or real body dumps. To reproduce bugs, save synthetic test vectors and sanitized configs.

## 19. Common Mistakes and Fixes

| Mistake | Consequence | Right Practice |
| --- | --- | --- |
| Load testing with one repeated signed request | Most blocked by nonce replay; fake high throughput. | Fresh nonce, timestamp, MAC for every valid request. |
| Pre-signing requests too early before sending | Timestamps expire by arrival time. | Sign near send time; watch queues and clock skew. |
| Raising VU count without controlling arrival rate | When server slows, traffic drops and hides overload. | Pair open-loop arrival rates with VU tests where appropriate. |
| Ignoring `dropped_iterations` | Real RPS below target yet reported as "passed load." | Monitor generator, provision enough VUs/CPU, separate offered vs started. |
| Counting all 401s as system failures | Expected 401s in negative tests miscounted. | Per-scenario expected outcomes; report valid and negative separately. |
| Not checking side effects | Replayed/tampered requests may still create transactions despite status tweaks. | Assert DB/service actions, idempotency, and auth guards. |
| Disabling anti-replay for higher performance | Breaks core HMAC API security invariant. | Optimize atomic store, RTT, pools, and capacity; fail closed. |
| Using in-memory nonce store in multi-node benchmarks | Does not test atomic shared replay protection. | Use production-like distributed store with TTL and failover. |
| Benchmarking only `Mac.doFinal()` | Misses body buffers, Redis, credential lookup, TLS, business logic. | Combine microbenchmarks and full-path load tests. |
| Putting production keys in k6 scripts | Credentials copied into repos, CI, and load runners. | Dedicated test keys, secret manager, cleanup/rotation. |
| Disabling TLS verify or bypassing the gateway | Results misrepresent secure deployment path. | Test via real TLS/gateway hostnames and trust policies. |
| Load testing endpoints that write real data | Unintended damage/side effects out of scope. | Fixtures/test tenants, quotas, and rollback plans. |
| Confusing 403 with invalid signature | Misclassifies authentication vs authorization. | Correlate HTTP outcomes with internal reasons. |
| Using raw nonces/keys/client IDs as metric labels | High cardinality, potential data leaks, observability overhead. | Bounded enum/route-template labels. |
| Raising body limits unboundedly to reduce 413s | OOM, GC, direct memory exhaustion risk. | Bound bytes/concurrency, use suitable spool/streaming. |
| Skipping recovery checks after spike/soak | Misses lingering queues, leaks, or stale state. | Verify post-ramp-down baseline and resource cleanup. |

## 20. Pre-Signoff Load Test Checklist

- [ ] Explicit authorization and target scope defined; zero impact on out-of-scope production/partners.
- [ ] Golden test vectors verified so the k6 signer builds identical canonical bytes to the backend.
- [ ] Every valid request uses a fresh timestamp/nonce/signature; `RUN_ID` is unique across runners/runs.
- [ ] Test data contains no real secrets; business side effects have quotas, idempotency, and cleanup.
- [ ] Traffic traverses the exact TLS termination, gateway, Spring Security chain, and replay store under evaluation.
- [ ] Valid workloads are separated from negative workloads; exact expected responses asserted per scenario.
- [ ] Arrival rate, VU counts, `dropped_iterations`, and load generator health recorded.
- [ ] Collected p50/p95/p99, RPS by type, error statuses, CPU/heap/GC, key lookup, body digest, and replay store RTT.
- [ ] Mutating signed method/URI/header/body fails HMAC with zero side effects.
- [ ] Expired/future timestamps, nonce replays, and cross-tenant keys are rejected accurately.
- [ ] Concurrent multi-node replays tested against shared atomic store, not only sequentially.
- [ ] Key rotation/revocation remains accurate under high load with active caching.
- [ ] Replay store timeouts/evictions do not fail open; alerts and error semantics are accurate.
- [ ] Zero logging of secrets, signatures, canonical strings, raw bodies, nonces, or sensitive queries.
- [ ] Executed baseline, peak/stress, recovery, and at least one steady-state phase long enough for measurement goals.
- [ ] Report documents environment limits and avoids extrapolating beyond tested workloads.

## 21. Self-Assessment Questions

1. Why does resending the same signed request 10,000 times fail to measure valid HMAC path throughput?
2. To sustain 500 RPS of valid requests, which fresh values must the load generator produce for every request?
3. Compare how `constant-vus` and `constant-arrival-rate` behave when the server slows down.
4. What does `dropped_iterations` in k6 mean, and why does it matter when assessing load capacity?
5. Why measure offered/started/completed RPS instead of only total HTTP responses?
6. A request with a valid HMAC but missing authority returns 403. Should that count as a signature mismatch?
7. If you sign JSON first and the HTTP serializer later alters field order/whitespace, how can MAC verification fail?
8. Why must timestamps be generated near send time rather than hours before warm-up?
9. When two requests with the same nonce hit two nodes simultaneously, what must you verify beyond HTTP status?
10. When the Redis replay store temporarily disconnects under high load, can you skip nonce checks to preserve availability?
11. Why must key rotation and revocation be tested under load rather than only in unit tests?
12. When a TLS gateway rewrites path/query/headers, which failures does direct-to-backend testing miss?
13. If p99 climbs while CPU is only 30%, which dependencies and resources should you inspect first?
14. How can a generator running out of CPU for HMAC computation produce false conclusions about the backend?
15. When can body buffering cause OOM even though HMAC-SHA256 itself executes fast?
16. Which details must a report include to make "300 RPS meets SLO" reproducible?
17. Why separate intentional 401s in negative tests from unexpected 401s in valid load?
18. Which metrics should a soak test monitor to catch replay-key accumulation and direct-memory leaks?
19. Why is turning on debug logs of raw canonical strings to fix signature errors during a load test risky?
20. Under what conditions can you conclude a new version has better performance **while remaining security-correct**?

**Takeaway:** An HTTP HMAC load test has value only when it measures the **real authentication path** using validly signed requests with **fresh nonces/timestamps**, preserving anti-replay, key lifecycle, and authorization. RPS or p99 numbers are meaningless if they ignore `dropped_iterations`, signer bottlenecks, gateways, nonce stores, body buffering, and security assertions. Define workloads and acceptance criteria upfront, ramp load safely, verify saturation and recovery, and accept only optimizations that leave the canonical contract and security correctness intact.
