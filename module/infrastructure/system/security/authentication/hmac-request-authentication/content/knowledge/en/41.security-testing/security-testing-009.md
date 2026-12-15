# Load Abuse Testing for HMAC Request Authentication

## 1. The Problem: Does Authentication Hold Up Under Load Abuse?

An API using **HMAC request authentication** requires the client and server to share a secret, agree on how to build a **canonical request** from the HTTP method, URI, query, headers, and/or body, and verify the MAC before treating the request as authenticated. The system must also validate **timestamp** and **nonce** to prevent replay, manage **key rotation**, operate reliably behind **proxies/gateways**, and enforce **authorization** post-authentication.

Ordinary functional tests only prove a valid request is accepted and a bad-signature request is rejected. They leave a critical question unanswered: what happens when thousands of badly signed requests, fresh nonces, unknown key IDs, or huge bodies arrive in a short burst? A system that faithfully returns `401` for every single one might still burn excessive CPU computing MACs, buffer huge bodies in memory, saturate the Redis nonce store, or starve legitimate customers' requests.

**Load abuse testing** is a controlled test that deliberately generates adverse traffic patterns to confirm the authentication pipeline continues to **reject invalid requests, accept valid ones, avoid fail-open under overload, and prevent unbounded resource exhaustion**. This belongs to the *Security testing* chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. Examples must run only in **authorized test/staging environments** with dedicated test data and secrets at agreed rates; never send load traffic to third-party services or unapproved production systems.

### How Normal Load Testing Differs from Abuse Testing

| Test type | Primary traffic | Question to answer |
| --- | --- | --- |
| Normal load | Valid requests with valid keys and nonces | Does the signing/verification path meet throughput and latency targets? |
| Spike/stress | Rapidly increasing valid load or exceeding provisioned capacity | How does the system apply backpressure, quotas, and queue limits? |
| **Load abuse** | Bad signatures, non-existent key IDs, invalid timestamps, replayed nonces, huge bodies, or malformed requests; often mixed with valid traffic | Does untrusted traffic cause overload/bypass, starve valid customers, or bloat memory or the nonce store? |
| Soak test | Sustained load over an extended duration | Are there memory leaks, growing cache/metric cardinality, leftover nonces, or performance degradation? |

A passing test must prove **both security correctness and resource sustainability**. Simply reporting high requests/second (RPS) without tracking false-accept rates, replay races, valid-request latency, and resource consumption is insufficient.

## 2. Modeling the Authentication Pipeline and Cost-Amplification Points

Example processing flow:

```mermaid
flowchart TD
    A[Client / arbitrary request] --> B[LB, WAF, or API gateway]
    B --> C[Enforce request and size limits before auth]
    C --> D[Parse version, key ID, timestamp, nonce]
    D --> E[Lookup client config/key]
    E --> F[Verify body digest and canonical request]
    F --> G[Constant-time HMAC verification]
    G --> H[Atomic nonce registration within time window]
    H --> I[Create authenticated principal]
    I --> J[Authorization and business execution]
```

Specific ordering may vary by design, yet every path must preserve these properties:

- **Block cheap-to-detect failures early:** cap URL/header/body sizes, header count, unsupported versions, out-of-window timestamps, and invalid encodings. If any check depends on identity, clearly establish where identity is accepted before relying on it.
- **No unbounded cache/secret-store pressure from arbitrary input:** long key IDs, random key IDs, or unknown versions must not cause unbounded cache entries, object allocations, or expensive queries without quotas.
- **Compute MAC over contract-defined bytes:** canonicalization, percent-encoding, and body bytes must match pre- and post-proxy. Never parse and re-serialize JSON differently between client and server.
- **Record nonce only after verifying authenticity:** a bad MAC must never mark a nonce as used, as that lets forged requests exhaust the nonce store or lock out real requests. Nonce writes after MAC must be atomic so parallel replays cannot both succeed.
- **No bypass under infrastructure failures:** if the required nonce store or key store fails, apply the defined fail-closed policy—never let requests pass "because we couldn't check."
- **Separate authorization:** a valid HMAC authenticates the secret holder; tenant/resource access rights must still be enforced and load-tested independently.

### Notable Cost-Amplification Sources

| Stressful input | Vulnerable component | Measurable symptoms |
| --- | --- | --- |
| Large bodies or complex compression/decompression | HTTP body buffering, SHA-256, heap/direct memory | Bytes allocated/request, GC, RSS, latency, oversized rejection rate. |
| Continuous random key IDs | Key lookup, negative cache, secret store/DB | Cache misses, DB QPS, cache entry count, blocked threads/pools. |
| Fresh nonces with bad MACs | Replay store if check ordering is wrong | Nonce entries growing rapidly despite zero authenticated requests. |
| Identical nonces sent in parallel | Locking/transactions/atomic inserts on replay store | Acceptance count, conflicts, Redis/DB latency. |
| Mass invalid signatures | Canonicalization/HMAC CPU, metric/log pipeline | CPU/auth attempt, log rate, 5xx errors, valid requests starved. |
| Huge or many-parameter queries/headers | Parser, canonical query sorting, scratch memory | Canonicalization time, allocations, 4xx due to limits. |
| Unknown or downgraded versions | Version dispatcher and version allowlist policy | Zero requests accepted via out-of-contract fallback. |
| Gateway path/host/encoding rewrites | Signing contract between client and verifier | 401 rate discrepancy via gateway vs direct; never loosen canonicalization arbitrarily. |

Specifically, when query canonicalization sorts pairs, large pair counts can drive processing cost; checking total query string length without capping pair count may be insufficient. For bodies, align limits on both wire bytes received and decompressed bytes (if compression is supported) to prevent small compressed payloads from expanding wildly during processing.

## 3. Designing Workloads and Success Criteria Before Running

There is no universal "standard RPS" threshold across systems. Before running, operations must lock down the target endpoint, request sizes, client/key counts, hardware profile, replica count, Redis/DB tier, gateway limits, timestamp window, quotas, and service SLOs. Results are meaningful only alongside that configuration.

Illustrative **sample schedule (not a general load recommendation)**:

| Phase | Test configuration | Goal |
| --- | --- | --- |
| Baseline | 30s warm-up, then 2 minutes at 20 valid req/s | Capture clean latency/resource baseline without abuse. |
| Mixed load | 2 minutes at 20 valid req/s + 10 wrong-MAC req/s | Observe whether abuse degrades valid traffic. |
| Short burst | 20s stepping bad traffic 10 → 20 → 40 req/s within approved bounds | Observe rate-limit activation, saturation, and backpressure. |
| Replay race | 32 **identical** requests arriving near-simultaneously across replicas | Confirm only one winner registers the nonce. |
| Recovery | Return to baseline for 2 minutes post-burst | Measure recovery, queue drain, heap/cache, and nonce store stability. |

For load tests, use an **arrival rate** model to control incoming traffic. Closed-loop virtual-user loops slow down when the server slows down, hiding overload zones. Record **target RPS, achieved RPS, and dropped iterations due to insufficient VUs**. Monitor generator CPU/network too so client saturation is not mistaken for server limits.

### Combined Pass/Fail Criteria

1. **Security correctness:** zero bad-MAC requests become authenticated; expired or replayed requests are rejected; zero out-of-policy downgrades; valid-MAC requests lacking permissions never enter business execution.
2. **Service continuity:** p95/p99 of valid requests and success rate remain within defined SLO budgets, accounting for delta vs baseline. Measure latency separately per request class and tenant/key-class so averages do not mask starvation.
3. **Bounded resources:** CPU, heap/RSS, thread/goroutine counts, connection pools, key caches, nonce stores, and backlogs do not grow unboundedly; clear caps/reclamation apply.
4. **Predictable overload behavior:** requests exceeding quota fail with the agreed status (often `429`, with `Retry-After` when appropriate), invalid requests still fail auth, and zero `2xx` fail-open occurs. Any `5xx` must be explained and checked against policy rather than counted as a "successful rejection."
5. **Recovery:** post-burst queues, latencies, memory, caches, and nonce store return to steady state within a preset window without needing restarts to serve valid traffic.

Example SLO target *solely to illustrate goal setting*: when mixing 10 bad req/s into baseline, valid-request p99 rises under 20% vs baseline; false acceptance rate for bad MACs is 0; nonce entries written by bad MACs equal 0. Replace these with thresholds approved by the service owner before running.

## 4. Load Abuse Test Matrix by HMAC Characteristic

| Case | Request construction | Mandatory verification |
| --- | --- | --- |
| A01 — valid load | Assigned test key, current timestamp, fresh nonce, valid MAC | Authenticates within SLO; executes business only if authorized. |
| A02 — invalid MAC | Valid format, **existing** key ID, deliberately altered MAC | Auth rejected; measure cost through HMAC step; no principal and no nonce stored. |
| A03 — malformed signature | Missing/invalid Base64url MAC, wrong length; duplicate/CRLF headers | Rejected before expensive work or large allocations. |
| A04 — unknown key ID churn | Fresh/non-tenant key ID per request, bounded length | Does not bloat negative caches or DB queries indefinitely; public response reveals no key existence. |
| A05 — timestamp abuse | Too old/too far future, bad numeric syntax, or at clock-skew edge | Low-cost rejection per policy; use fixed clock for exact boundary tests. |
| A06 — repeated replay | Resend **identical validly signed request** multiple times | First attempt may succeed; all repeats within replay window blocked; no duplicate business runs. |
| A07 — concurrent replay | Fire same signed request at multiple replicas simultaneously | Only one cluster-wide nonce reservation succeeds; conflict/race metrics recorded. |
| A08 — valid unique nonce flood | Validly signed requests, always fresh nonces | Replay store bounded by client, TTL, and budget; auth/business quotas still hold. |
| A09 — body digest mismatch | MAC valid for digest in header, yet transmitted body bytes altered | Verifier detects body-digest mismatch; no principal or nonce write. |
| A10 — oversized/chunked body | Body, headers, or query above threshold; chunked transfer/compression if supported | Early rejection per contract (e.g., `413` for oversized payload), no unbounded buffering. |
| A11 — canonicalization edge | Duplicate query, `%2F`, `%20`, `+`, trailing slash, path rewrite, header casing | Signature checked against exact signed bytes/normalization; never auto-"fixes" requests. |
| A12 — version downgrade | Unsupported version, v2-only client sending valid v1 MAC, version tampered in signed request | Rejected per policy; no fallback to v1 if v2 fails. |
| A13 — key rotation under load | Old/new keys both active, or key revoked mid-load | Only policy-valid keys authenticate; caches do not honor revoked keys indefinitely. |
| A14 — gateway stress | Send same classes through LB/gateway to verifier within test network | No URI/body/header discrepancy causing bypass; limits enforced at right stage. |
| A15 — authorization isolation | Valid MAC for principal A lacking permission on tenant/resource B | Authn succeeds, authz denies even under load. |
| A16 — dependency degraded | Simulate slow/failing Redis nonce store or key provider in staging | Fail-closed, bounded timeouts/circuit breakers, zero 2xx bypasses. |
| A17 — logging/metrics flood | Many failing requests with varying nonces/key IDs | No secret/MAC/sensitive body logged, no labels per nonce/raw key ID, bounded log rate. |

Cases requiring **valid** signatures must use an independent signer or golden-vector-verified fixtures. Using fake MACs for A06/A07 causes the server to reject at MAC check and never reach the nonce store: "replay blocked" becomes a **false positive**. Likewise, A09 must carry a valid MAC for the canonical request declaring the header digest while mutating only the transmitted body, ensuring the test reaches digest verification.

## 5. Example: Running Invalid-MAC Load with k6 in Staging

The script below intentionally sends requests with **valid header structure**, a configured staging key ID, and a 32-zero-byte Base64url signature (invalid MAC). The goal is loading the HMAC verification branch rather than mixing with signature-parsing errors. Requests carry an empty body with a deterministic SHA-256 digest and are capped at **10 RPS for 1 minute** against a default loopback URL.

```javascript
// security-abuse.k6.js — run only in an authorized staging environment.
import http from 'k6/http';
import { Rate } from 'k6/metrics';

const rejectedAsExpected = new Rate('rejected_as_expected');
const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:8080';
const SIGNED_PATH = __ENV.SIGNED_PATH || '/v1/orders';
const KEY_ID = __ENV.TEST_KEY_ID || 'staging-load-key';

export const options = {
  discardResponseBodies: true,
  scenarios: {
    invalid_mac: {
      executor: 'constant-arrival-rate',
      rate: 10,
      timeUnit: '1s',
      duration: '1m',
      preAllocatedVUs: 5,
      maxVUs: 10,
    },
  },
  thresholds: {
    rejected_as_expected: ['rate==1'],
    'http_req_duration{scenario:invalid_mac}': ['p(95)<500'], // Example; align with actual SLO.
  },
};

export default function () {
  const timestamp = Math.floor(Date.now() / 1000).toString();
  const nonce = `invalid-${__VU}-${__ITER}-${Date.now()}`;

  const response = http.get(`${BASE_URL}${SIGNED_PATH}`, {
    headers: {
      'X-HMAC-Version': 'hmac-v1',
      'X-HMAC-Key-Id': KEY_ID,
      'X-HMAC-Timestamp': timestamp,
      'X-HMAC-Nonce': nonce,
      'X-Content-SHA256':
        'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
      'X-HMAC-Signature': 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA',
    },
    timeout: '3s',
    tags: { test_case: 'invalid_mac' },
  });

  // Adjust allowed status set per API/gateway contract; 2xx is a security failure here.
  rejectedAsExpected.add(response.status === 401 || response.status === 429);
}
```

Example command when the endpoint requires HMAC and staging authorizes the run:

```bash
BASE_URL=http://127.0.0.1:8080 \
SIGNED_PATH=/v1/orders \
TEST_KEY_ID=staging-load-key \
k6 run security-abuse.k6.js
```

`401` and `429` are illustrative codes for an assumed contract; lock expectations upfront if the system uses other codes. Some load tools count 4xx into generic HTTP failure metrics, so **never use `http_req_failed` alone to declare a security test failed**; track dedicated metrics verifying invalid requests are rejected as expected without anomalous `2xx`/`5xx`. If `dropped_iterations` rises or the generator saturates, achieved throughput falls below target: do not report the server withstood the configured load.

To measure **valid traffic** and **mixed load**, add a separate scenario using the project's signer SDK or a golden-vector-checked signer library. Each iteration generates an in-window timestamp, a **fresh high-entropy nonce**, canonicalizes the request accurately, and signs with a **test secret** pulled from staging secret management. Avoid hardcoding secrets in scripts or committing production-secret fixtures. Never reuse a fixed signature inside a valid-load loop: after attempt one it only benchmarks replay rejection.

### Run Tagged Scenarios Rather Than Unclassified Traffic

Define scenarios and bounded tags by `test_case` (`valid`, `invalid_mac`, `unknown_key`, `replay`, etc.), `signature_version` (`hmac-v1`, `hmac-v2`), environment, and gateway region. This lets you compare latency, CPU, and responses between valid and rejected traffic. **Never** put nonces, full key IDs, raw URLs containing tokens, signatures, or client secrets into Prometheus labels: they carry high cardinality and leak risk.

## 6. Replay Storm: A Dedicated Verification Case

To test real replay resistance, take one request with a **valid MAC** inside the timestamp window. Launch 32 workers/threads nearly simultaneously, optionally distributed across two or more API replicas, and verify:

```text
given:
  same authenticated client/key scope
  same timestamp + nonce
  same method, URI, signed headers, body bytes, valid MAC
  nonce never previously used in the replay store

when:
  32 verifiers process the request near-simultaneously

expect:
  authenticated_accept_count == 1
  replay_reject_count == 31
  business_side_effect_count <= 1
  nonce_store holds one record with bounded TTL
```

In some systems, the first request might fail due to policy or downstream issues; never assume the replay test passed in that situation. Prepare a fixture known to have permissions and valid clock state, separating authentication decisions from business outcomes.

The replay guard uses an **atomic** primitive like Redis `SET key value NX EX ttl` (or a DB unique constraint) rather than:

```text
if (!exists(nonce)) {
    save(nonce); // Race condition: two threads both observe 'absent'.
}
```

Namespace replay keys by principal/key scope and nonce, with explicit rotation and version rules so a nonce cannot be replayed across profiles within the defined scope. TTL must cover **the entire timestamp acceptance window** plus buffer for jitter and clock skew: e.g., if accepting ±300s, a nonce stamped near the future edge can still arrive more than 300s after initial receipt. A fixed 300s TTL from first use may fall short. When deriving TTL from the signed timestamp, compute TTL through the end of that timestamp's acceptance window. Test both lower and upper edges with a controllable clock.

**Failures to catch:** two replicas accepting the same nonce, a bad-MAC request consuming a nonce, an overly short TTL allowing late-window replays, or local-node-only nonce caches allowing cross-node replay. Beyond correctness, measure store ops/sec, p99 latency, evictions, retries, and memory under valid unique-nonce load. When the store errors, behavior must follow the published fail-closed policy.

## 7. Cost Analysis and Load Isolation Capability

### 7.1. Prioritize Limits by Processing Order

At the pre-authentication gateway layer, enforce request size limits, per-IP/per-route rate limits, concurrent connection caps, and quotas for sensitive endpoints. Once key/client identity is securely verified, apply per-principal/per-tenant quotas and protect shared backends. **Never use an unverified `X-HMAC-Key-Id` as the sole trusted identity for rate limiting**: an attacker can spoof another customer's key ID to exhaust their quota or rotate key IDs to evade limits. If pre-auth key-ID rate limiting is needed, combine it with source/access limits, anti-spoofing rules, and impact analysis for legitimate customers.

Early failures should be cheap and bounded. For example, cap key ID length, query parameter count, header count, total header/body bytes, and body-read timeouts, rejecting invalid inputs before heavy parsing. To prevent **request smuggling / canonicalization disagreement**, gateway and server must align on normalized URIs, transfer encodings, and duplicate headers. Any header stripping or path rewriting must match the contract; never make the verifier "lenient" by accepting ambiguous signing variants.

### 7.2. Measuring Resource Cost per Unit of Work

Beyond success rates, collect at least these metric groups:

| Metric group | Examples | Interpretation |
| --- | --- | --- |
| Traffic | `auth_attempts_total`, admitted/rejected RPS, `rate_limited_total` | Separates arrived, processed, and early-throttled requests. |
| Security outcomes | `auth_reject_total{reason="bad_mac|replay|expired|unknown_key|malformed"}` | Bounded `reason` set tracking exact rejection branches. |
| Latency | `auth_verify_duration_seconds`, `http_server_duration_seconds` p50/p95/p99 by case | Isolates verification time from business and gateway time. |
| Machine resources | CPU, heap/RSS, allocation rate, GC pauses, thread/event-loop lag, connection pools | Reveals saturation, queueing, and memory pressure. |
| Key provider | Key lookup QPS, hits/misses, negative-cache size, timeouts | Catches key-ID churn and backend amplification. |
| Replay store | `nonce_setnx_total`, conflicts, timeouts, Redis ops/sec, TTL/memory | Catches races, resource growth, and fail-closed trips. |
| Quality of service | 2xx/4xx/429/5xx by class, valid-request p99, timeouts, in-flight | Catches starvation of valid requests. |
| Load generator | Sent RPS, achieved RPS, `dropped_iterations`, client CPU | Ensures accuracy of injected load. |

For instance, track `cost_per_authenticated_request` = auth CPU time / processed requests, reported **per request class**: a malformed-header request is cheaper than a well-formed request with a valid key and wrong MAC; lumping them together artificially flatters numbers. Use bounded-label histograms instead of logging raw nonces or MACs, avoiding extra pressure on logging/observability pipelines.

### 7.3. Servlet and WebFlux Have Different Bottlenecks

- **Spring Security Servlet:** test the HMAC `OncePerRequestFilter`/`AuthenticationFilter`; verify the request body is read or cached within limits and replayed accurately downstream. `ContentCachingRequestWrapper` caches only bytes already read, so verify real execution rather than assuming it auto-buffers the full body. Monitor thread pools, request queues, and backend wait times.
- **Spring Security WebFlux:** the body is a `Flux<DataBuffer>` consumable only once; verifying before forwarding must stream/buffer within memory caps and release buffers cleanly. Never use unbounded `.collectList()` or `.cache()` on untrusted bodies; track event-loop lag, direct/heap memory, and any blocking calls to key/nonce stores.
- **API gateway / reverse proxy:** test public endpoints behind TLS termination and the gateway, comparing body bytes / request-target / headers signed by the client against what the verifier receives. Confirm edge limits actually stop abusive traffic before application resources are consumed.

## 8. Anti-Patterns That Skew Test Results

1. **Using a bad signature to "test replay":** the verifier returns `401` before reaching the nonce store, never exercising atomic nonces.
2. **Reusing the same nonce in valid load tests:** traffic silently turns into a replay workload, distorting p99 and throughput for the valid path.
3. **Measuring on a single replica:** misses race conditions when nonces are local or two nodes share a store.
4. **Running only fixed-VU closed loops:** the generator slows as the server slows, failing to apply the intended workload.
5. **Treating `401`, `429`, and `500` identically:** `500` indicates backend failure, while `2xx` on invalid MAC is a critical security flaw; classify accurately.
6. **Raising body/header caps to test "higher load":** removes deployed guards so the test no longer reflects the protected system.
7. **Omitting a valid-traffic control group:** makes it impossible to detect whether abuse starves other tenants.
8. **Testing only direct calls to signing methods:** skips gateways, filter ordering, body caching, distributed nonce stores, and authorization.
9. **Sharing one canonicalization implementation across client/server fixtures:** a shared bug lets tests pass green while violating the formal contract; use independent vectors.
10. **Skipping the recovery phase:** stopping as soon as the burst ends hides caches, heaps, nonce stores, or thread pools that continue growing or fail to recover.

## 9. Execution Workflow and Result Analysis

### Step 1 — Prepare a Repeatable Environment

Lock down HMAC contract version, key set, timestamp window, nonce TTL, gateway configuration, replica count, and body/query/header limits. Provision test secrets, an authorized tenant, and an unauthorized tenant. Enable dashboards for CPU, memory, key lookup, nonce store, security failures, and gateway statuses; sync clocks or inject a test clock for boundary tests. Isolate test traffic for clean metric attribution.

### Step 2 — Run Functional Pass/Fail Checks Before Load

Confirm a request with a valid signature, current timestamp, and unused nonce authenticates. Send a bad MAC with the same key and valid format: must be rejected. Resend the valid request: must be blocked as replay. Send a valid request to a forbidden resource: must authenticate yet fail authorization. Without these functional checks passing, performance data cannot be interpreted.

### Step 3 — Run Baseline, Mixed, Burst, and Recovery

Tag runs with a bounded `run_id` (no secrets), recording phase timestamps and traffic mix ratios. Hold valid traffic steady while injecting each abuse class to quantify individual impact. Step load up within approved limits; abort via pre-agreed guardrails on budget breach, data corruption, backend failures, or spillover beyond the test scope.

### Step 4 — Verify Invariants and Pinpoint Bottlenecks

Cross-check sent/received/rate-limited counts, bad-MAC authentication rate, nonce writes from bad MACs, single winner in replay races, valid-traffic p99, CPU, GC, key provider, and nonce store. For example, if an unknown-key surge spikes secret-provider QPS while HMAC CPU stays low, the bottleneck is **key lookup**, not SHA-256. If large bodies spike RSS in WebFlux, inspect buffering/retention, payload caps, and backpressure. If only one tenant suffers while per-IP quotas look healthy, check per-principal quotas and scheduling fairness.

### Step 5 — Archive a Reproducible Report

A load abuse report should record: server commit/build, contract version, environment, replica/gateway/Redis topology, request path, payload size distribution, case mix ratios, time window, target/achieved RPS, dropped iterations, per-class p95/p99 table, resource metrics, and security invariants. Include sample requests **with secrets/sensitive signatures redacted**, before–during–after burst charts, root causes for threshold failures, remediation decisions, and regression tests. Clearly separate generator issues from server failures.

## 10. Applied Exercise

Assume an HMAC-authenticated API accepting ±5-minute timestamp skew, requiring unique nonces, and storing replay state in shared Redis. There are three replicas, the gateway caps bodies at 1 MiB, and keys map per client. Design a 15-minute staging test session meeting these requirements:

1. Generate 100 valid-MAC requests, each with a fresh nonce; verify baseline authentication and authorization.
2. Run the bounded invalid-MAC script from Section 5; measure CPU increase, key lookups, and latency on concurrent valid traffic. Prove zero invalid requests become authenticated.
3. Send one validly signed request with the same nonce 32 times concurrently across three replicas; prove exactly one authenticates and zero duplicate business side effects occur.
4. Generate 1,000 random key IDs within length limits at system-owner-approved RPS; prove secret-store lookups and negative caches remain bounded.
5. Pick a valid-MAC request lacking tenant permission and ramp load: never misreport authorization `403`s as HMAC verification errors.
6. Simulate a Redis outage during the test window and verify fail-closed policy; after recovery, re-check valid requests and replay risk.

**Review questions:** if 50,000 bad-MAC requests grow Redis nonce count by 50,000, which pipeline step do you suspect? If replays succeed when switching from replica A to B, which test confirms the root cause? If valid-request p99 spikes while total CPU stays low, how do you inspect connection pools, key store, nonce store, and queues?

## 11. Checklist for Concluding Load Abuse Testing

- [ ] Load limits, duration, source, destination, and stop conditions approved for staging.
- [ ] Valid signatures verified against golden vectors; negative cases genuinely exercise target branches.
- [ ] Valid traffic and each abuse group (invalid, replay, unknown-key, oversized, version-mismatch) measured separately.
- [ ] Zero bad-MAC, bad-timestamp, replay, or forbidden-version requests authenticated.
- [ ] Zero nonce writes from bad MACs; parallel replays yield at most one cluster-wide winner.
- [ ] Zero authentication/authorization bypass when key store or nonce store slows or fails.
- [ ] Key/cache/body buffering, CPU, heap, Redis, gateway, and logging all have measured bounds.
- [ ] Achieved RPS, dropped iterations, and p95/p99 per load class fully documented.
- [ ] Post-burst, system recovers and serves valid requests within SLO.
- [ ] Report ties results to HMAC contract version and system config for repeatability.

Load abuse testing is complete when these claims are proven with **reproducible traffic, telemetry, and verification results**. The ultimate goal is ensuring HMAC still protects exact contract bytes, blocks replays, and enforces key controls as designed even when adversarial inputs deliberately attempt to exhaust system resources.
