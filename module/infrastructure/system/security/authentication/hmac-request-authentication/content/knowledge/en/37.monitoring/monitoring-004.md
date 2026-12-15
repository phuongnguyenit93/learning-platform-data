# Replay Metrics

**Replay metrics** are a set of indicators that observe the detection, rejection, and operational health of **anti-replay** mechanisms in HMAC HTTP request authentication. Good metrics answer: whether a request with an already-valid HMAC is being resent using the same nonce, whether the replay authority is operating reliably, how errors distribute across endpoints/client scopes, and whether the system might inadvertently **let requests pass when Redis/KMS/registry fails**.

This lesson belongs to the **Monitoring** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module designs HTTP request authentication using **shared-secret HMAC** and a canonical request containing method, URI, signed headers, or body per the signing contract. The overall system must verify signatures, timestamps/nonces against replay, key rotation, gateways/proxies, and maintain the boundary between **authentication** and **authorization**.

> **Core distinction:** `REPLAY` is an authoritative finding from an **atomic nonce admission** after HMAC and freshness have been verified; `UNKNOWN` means no reliable conclusion from the replay store, and **must not be treated as NEW or REPLAY**. A `REPLAY` may be a **legitimate retry**, a captured request duplicate, or an orchestration bug—it does not automatically prove an attacker compromised the shared secret. Metrics do not substitute for rejecting requests under security policy.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **replay attacks**, signed nonces, timestamp freshness, and the replay authority in HMAC.
2. Distinguish `NEW`, `REPLAY`, `UNKNOWN`, malformed requests, invalid MACs, and stale timestamps.
3. Identify **metric increment boundaries**: count replay only when an eligible request receives a trustworthy verdict from the nonce store.
4. Propose corresponding metric counters, timers, gauges, and events/logs/traces.
5. Define the right **denominator** for replay rates, and understand why `replay_rate` differs from `authentication_failure_rate`.
6. Design Micrometer/Prometheus metric names and labels without creating **high cardinality** or leaking key IDs, nonces, or signatures.
7. Use `Counter`, `Timer`, and `MeterRegistry` in Java 17/Micrometer with a simple, testable lifecycle.
8. Explain `rate()`, `increase()`, histograms/latency, counter resets, and metric availability.
9. Write PromQL queries for replay volume, replay share, store `UNKNOWN`, store latency, and SLOs.
10. Configure alerts with a **volume gate**, avoiding false alarms from low traffic, scrape failures, or deployment retries.
11. Test concurrent requests across multiple verifier nodes, Redis atomic claims, TTLs, key rotation, and failovers.
12. Distinguish **security evidence**, diagnostic logs, and business idempotency; practice incident runbooks without leaking secrets.

## 2. Why Monitor Replays in HMAC?

An HMAC signature proves the request bytes were signed with the corresponding secret, yet **does not inherently prevent the request from being resent intact**. If an attacker captures a signed HTTP request, they can resend it while the timestamp remains within the valid window.

Example:

~~~http
POST /signed-api/orders HTTP/1.1
Host: orders.example.test
X-Key-Id: partner-a-k3
X-Timestamp: 1800000030
X-Nonce: 0123456789abcdef0123456789abcdef
X-Signature: <Base64URL-HMAC-tag>
Content-Type: application/json

{"orderId":"O42","amount":250000}
~~~

The client signs method, URI, mandatory signed headers, and body digest per the canonical contract. When the request arrives:

1. Server parses metadata strictly.
2. Looks up the **exact key ID** in the trusted credential registry.
3. Checks key status, audience, validity, and algorithm.
4. Constructs canonical bytes from the real HTTP request.
5. Computes expected full HMAC tag and compares with the client's tag.
6. Verifies the signed timestamp against the server clock.
7. Attempts an **atomic claim** on the nonce in the shared replay store.
8. Only when the claim returns `NEW` does it create a trusted principal and proceed to authorization.
9. If the claim returns `REPLAY`, reject the second request.
10. If the claim returns `UNKNOWN`/error, **fail closed**; do not guess that it is new.

Metrics verify that steps 7–10 behave as designed. Without metrics, a system might silently suffer rising 401s from gateway retries, partitioned replay stores, or misconfigured TTLs while operations cannot tell them apart.

### 2.1. Metrics Must Not Become a Second Authentication Path

**Wrong:** skipping nonce checks when `replay_total` is low to save latency. **Right:** nonce admission remains mandatory; metrics only record outcomes **that already occurred**. Do not build a metric-based "risk score" to accept nonces on Redis timeouts unless the entire security model defines an alternative mechanism with equivalent guarantees that has been independently reviewed.

### 2.2. One NEW Claim Does Not Mean Business Success

A request can authenticate with a `NEW` nonce, yet subsequently:

- Principal lacks tenant/resource permission → `403`.
- JSON validation fails → `400`.
- Order ID already exists → business idempotency rejects the duplicate.
- Handler/DB errors after admission → `5xx`.
- Client disconnects and never sees the response.

Hence `nonce_claim_new` is not the count of successfully created orders; do not use it as a business success rate.

## 3. Request State Machine and Replay Metric Increment Points

~~~mermaid
flowchart TD
    A[HTTP signed request] --> B{Parse/canonical contract valid?}
    B -- No --> P[Parse failure metric]
    B -- Yes --> C{Exact key allowed?}
    C -- No or unavailable --> K[Key policy/lookup metric]
    C -- Yes --> D{Full HMAC tag matches?}
    D -- No --> M[Bad MAC metric]
    D -- Yes --> E{Signed timestamp fresh?}
    E -- No --> T[Stale timestamp metric]
    E -- Yes --> F[Atomic nonce claim on shared authority]
    F --> G{Result?}
    G -- NEW --> H[Record nonce NEW]
    G -- REPLAY --> I[Record replay rejection]
    G -- UNKNOWN or error --> J[Record store uncertainty and fail closed]
    H --> L[Trusted authenticated principal]
    L --> Z[Authorization and business policy]
~~~

**Key invariants:**

- A request with an **invalid MAC** must not claim a nonce and **must not be counted as a replay**.
- A timestamp **outside the window** must not generate replay-claim traffic, unless the protocol explicitly specifies and publishes a different ordering.
- Increment `REPLAY` only when the shared authority concludes **duplicate** within the namespace/TTL.
- Store outages, timeouts, ambiguous acknowledgements, `Mono.empty()`, or unexpected nulls are `UNKNOWN`/infrastructure failures, not `REPLAY`.
- `NEW` describes only **nonce admission accepted**, not authorization or business outcomes.
- Counter/Timer instrumentation **must not throw errors causing requests to fail open**. If the metrics backend fails, security handling still depends solely on the verifier and nonce authority.

### 3.1. Easily Confused Events

| Event | Meaning | Count as Replay? |
| --- | --- | --- |
| Missing nonce | Missing mandatory signed field | No |
| Malformed nonce | Nonce violates grammar/entropy policy | No |
| Bad HMAC | Lacks identity proof | No |
| Key revoked | Credential policy denial | No |
| Stale signed timestamp | Timestamp outside accepted window | No |
| Nonce `NEW` | First successful claim in retained namespace | No, count `new` |
| Nonce `REPLAY` | Authoritative atomic duplicate confirmed | Yes |
| Nonce `UNKNOWN` | Claim outcome could not be determined | No, count `unknown` |
| Valid HMAC + tenant denied | Authorization denial after authentication | No, unless nonce was `REPLAY` |
| Business duplicate operation ID | Idempotency domain | Not automatically |
| Gateway retries same signed nonce | New request may be detected as replay | Yes if authority returns `REPLAY` |
| Retry with fresh nonce | A new HMAC admission | No if nonce is `NEW`, though business idempotency still needed |

## 4. What Is a "Replay Attempt"?

In operations, define:

> **Observed replay event** = an HMAC request passing exact-key, MAC, and timestamp freshness checks, where the **atomic nonce claim** in the trust namespace returns `REPLAY`.

This is an **observable** definition. It does not prove malicious intent. Replays can arise from:

- Gateways automatically retrying requests after timeouts.
- Client SDKs retrying with the exact same signed headers, signature, and nonce.
- Service meshes/load balancers sending duplicate requests.
- Attackers capturing a signed request and resending it.
- Client bugs reusing a nonce with a different body/method (when nonce namespace is scoped by credential); the request still carries a valid MAC if the client holds the secret.
- Retry flows spanning multiple pods or regions with a shared nonce authority.

### 4.1. Do Not Claim Metrics Prove All Replays Were Prevented

`replay_detected_total` only counts **replays recognized by the authority**. If a region loses nonce data due to Redis failover or replica lag, the system may admit the same nonce as `NEW` twice without incrementing `REPLAY`. That is a **detection gap** requiring concurrency/failover tests, audits, or stronger consistency models to evaluate; it cannot be inferred from a "low replay" counter alone.

### 4.2. A 401 Event Does Not Equal a Replay

A 401 can also stem from an unknown key ID, bad MAC, stale timestamp, or revoked key. Inferring replay from `http_server_requests_seconds_count{status="401"}` leads to wrong conclusions. Instrument **nonce decisions** with explicit outcomes, and keep HTTP result metrics separate.

## 5. Timestamp Freshness Formula, TTL, and Related Metrics

Suppose a request signs timestamp `t_s` against current server time `t_now`:

\[
t_{\mathrm{now}}-A \le t_s \le t_{\mathrm{now}}+F
\]

Where:

- `A` = maximum past age, e.g., 300 seconds.
- `F` = maximum future clock skew, e.g., 30 seconds.
- Signed timestamp and nonce **must be inside the canonical bytes**.
- The nonce must have sufficiently low collision probability and follow contract length/grammar (e.g., 16 random bytes encoded as 32 lowercase hex characters).

A simple, conservative retention bound when storing the nonce at claim time:

\[
TTL_{\mathrm{nonce}}\ge A+F+M.
\]

With `A=300s`, `F=30s`, `M=30s` ⇒ choose a `360s` TTL in this example. Allowing future skew means a slightly "future-dated" signed timestamp stays fresh for longer than 300 seconds from initial receipt.

### 5.1. Example Replay Gap When TTL Is Insufficient

~~~text
Policy: A=300s, F=30s
TTL configured: 300s  (NOT enough for every case)
Request timestamp: server now + 30s at initial claim
First nonce claim: T0, NEW
Redis expires nonce: T0 + 300s
Timestamp can stay fresh until: T0 + 330s
Retry at T0 + 310s:
  timestamp still fresh
  nonce key already gone
  => wrong second NEW is possible
~~~

The `REPLAY` metric may **not increment** inside this gap. Thus, alongside replay ratios, monitor TTL/window configs, verify Redis expiry behavior, and test bounds; never use a "low" replay metric as proof that TTL is sufficient.

### 5.2. Distinguish Client Clock Skew from Replay

An overly old request timestamp is rejected by the freshness gate **before the nonce claim**. It must increment `timestamp_stale` rather than `replay`. If a client's clock drifts, stale failures rise while replay counts remain flat. Metrically separating clock errors enables accurate partner support instead of suggesting disabling anti-replay.

### 5.3. Never Put Timestamps or Nonces into Metric Labels

Timestamps and nonces change per request, creating **unbounded series** and enabling reconstruction of request patterns; never put raw `nonce`, `X-Signature`, or signed timestamps into labels. If forensic tracing is needed, use server-generated correlation IDs in secure logs with retention/ACLs, not Prometheus labels.

## 6. Designing the Metrics Suite: Counters, Timers, Gauges, Logs, and Traces

No single metric type answers every question. Observing **replay metrics** requires measuring decision counts, authority latency, infrastructure errors, and HTTP outcomes:

| Suggested Micrometer Name | Type | Controlled Tags | When Recorded |
| --- | --- | --- | --- |
| `hmac.replay.claims` | Counter | `outcome=new|replay|unknown`, `route` | An invocation to the shared replay authority concludes or fails |
| `hmac.replay.claim.duration` | Timer | `outcome`, `route` | Latency calling the authority from start to return/throw |
| `hmac.replay.store.errors` | Counter | `reason=timeout|connection|uncertain|other` | Dependency failure, **not** confirmed duplicate |
| `hmac.replay.inflight` | Gauge | Bounded `route` if needed | Pending claims at scrape time |
| `hmac.auth.rejects` | Counter | `stage=syntax|key|mac|freshness|replay|dependency|authorization` | Request rejected at a defined stage |
| `hmac.auth.admissions` | Counter | Bounded `route` | Authentication/admission succeeded, **not** business success |
| `hmac.timestamp.rejects` | Counter | `reason=old|future|malformed` | Timestamp failed policy prior to nonce claim |
| `hmac.replay.config.window` | Gauge/metadata | `kind=past|future|ttl` | Security policy values in seconds from trusted config |
| Framework HTTP server requests | Timer/Counter | Bounded URI template, status | Final HTTP outcome, **does not replace replay decision** |

The names above are an **illustrative observability contract**. Micrometer Counter `hmac.replay.claims` typically exports to Prometheus as `hmac_replay_claims_total`, while Timers emit `_seconds_count`/`_seconds_sum`; check actual output per version/registry.

### 6.1. Three Mutually Exclusive Claim Outcomes

~~~text
NEW      = atomic create-if-absent succeeded
REPLAY   = atomic create-if-absent confirmed nonce already exists
UNKNOWN  = timeout, connection error, ambiguous ack, empty/null
~~~

Within the **same set of requests actually reaching the authority**, if every invocation emits one outcome event:

\[
N_{\mathrm{claim\ attempts}} =
N_{\mathrm{new}} + N_{\mathrm{replay}} + N_{\mathrm{unknown}}.
\]

Do not apply this identity to **total HTTP requests**: many requests are blocked before the nonce store due to wrong keys, bad MACs, or stale timestamps. `UNKNOWN` means the authoritative outcome is unknown, **not** confirmed replay; fail closed.

### 6.2. Claim Duration, Latency, and Saturation

`claim.duration` measures from right before the storage call until completion/failure. It helps differentiate:
- Replay rises while store stays fast → surge in duplicate HTTP requests.
- Unknown rises alongside latency → replay store timeout/partition.
- NEW rises with latency → high load or Redis hot partition.
- HTTP latency rises while claim duration stays flat → registry/body canonicalization/business logic.

`Gauge hmac.replay.inflight` reports pending calls, though scrapes can miss brief spikes. Pair with Timers, throughput, and queue saturation; avoid blindly enabling percentile histograms on every label combination due to time-series cost.

### 6.3. Cumulative Counters and Lifecycle

Counters increment by +1 and never decrement. Upon pod restart, counters reset; PromQL `rate()`/`increase()` handles resets given sufficient scrapes. Never treat `counter.count()` on one pod as cluster historical totals. Retries landing on a different pod count as separate request observations, not necessarily new business operations.

### 6.4. Logs and Traces for Investigation

Structured audit logs can carry a server-generated `trace_id`, route family, trusted credential version post-auth, `decision`, verifier node, and latency. The `nonce.claim` span should only record bounded outcome/error types.

**Do not** log raw secrets, signatures, nonces, sensitive bodies, or full replayable signed requests. Core counters should not be sampled when exact volumes are needed; logs/traces may be sampled per policy.

## 7. Separating Measurement Layers: Avoid Mixing Wrong Denominators

A signed HTTP request passes through:

~~~text
HTTP ingress
  -> strict parser/key-id lookup
  -> HMAC canonical verification
  -> signed timestamp freshness
  -> atomic nonce claim
  -> authenticated principal
  -> tenant/action/resource authorization
  -> business operation
~~~

| Layer | Observation Unit | What Must NOT Be Inferred |
| --- | --- | --- |
| HTTP framework | One response/request | Does not mean nonce was claimed |
| Parser | Syntax reject | Does not mean replay |
| HMAC verifier | Bad MAC | Do not claim nonce or increment replay counter |
| Freshness | Too old/future | Not a confirmed duplicate |
| Nonce NEW | One accepted claim | Not HTTP 2xx or order success |
| Nonce REPLAY | One duplicate decision | Does not prove malicious actor |
| Nonce UNKNOWN | No authority conclusion | Must not be converted to REPLAY |
| Authentication success | One trusted principal admission | Authorization still remains |
| Authorization deny | Missing tenant/action permission | Not an anti-replay failure |
| Domain idempotency duplicate | Operation ID already processed | Not necessarily a nonce replay |

### 7.1. `hmac.replay.claims` Is Not Total Requests

Out of 1,000 HTTP requests:
- 150 malformed/key/mismatch/stale,
- 800 nonce NEW,
- 30 nonce REPLAY,
- 20 nonce UNKNOWN,

then claim total = 850, not 1,000. Replay **share among decided claims** is 30/(800+30), not 30/1000. Both ratios can serve different purposes, provided labels state them clearly.

### 7.2. Distinguishing HTTP Retries from Business Idempotency

A client may time out after a successful order. Retrying with the **same nonce** → while the record exists, `REPLAY`; retrying with a **new nonce** → `NEW`, though the business `operationId` may still be a duplicate. Do not call `orders_idempotency_duplicate_total` an HMAC replay metric.

### 7.3. Do Not Measure Replays Using All HTTP 401s

`http_server_requests_seconds_count{status="401"}` includes bad MACs, unknown keys, stale timestamps, revoked keys, and replays. To monitor the anti-replay gate, measure **claim results**, never infer from response codes.

## 8. Metric Labels: Cardinality and Trust Boundaries

Prometheus creates a series per metric name + label combination. With 8 route families × 3 outcomes × 12 pods ⇒ roughly 288 series before counting histogram buckets. Adding 10,000 client IDs pushes series into the millions; per-nonce labels grow nearly per request.

### 8.1. Acceptable Labels

| Label | Example | Source and Bounds |
| --- | --- | --- |
| `outcome` | `new`, `replay`, `unknown` | Fixed enum |
| `route` | `orders_write`, `signed_webhook`, `other` | Server route registry, not raw URI |
| `reason` | `timeout`, `connection`, `uncertain`, `other` | Fixed enum, not `exception.message` |
| `audience_group` | `orders`, `billing` | Trusted config, bounded |
| `region`, `environment` | `ap-southeast-1`, `prod` | Infrastructure labels, not caller |
| `instance`/`pod` | Scrape target | Infrastructure identity, not per-request |
| `policy_cohort` | Stable bounded release group | Not raw database revision every update |

### 8.2. Labels to Strictly Avoid

- `nonce`, `timestamp`, `signature`, `body_digest`, full canonical request.
- Raw `X-Key-Id`, especially attacker-generated nonexistent IDs.
- Raw `tenantId`/`clientId` if values are numerous or sensitive.
- Raw path/query containing order IDs or unbounded variations.
- `traceId`/`spanId`, `exception.message`, Redis nonce key.
- Caller-provided `X-Role`, `X-Partner`, or source IP as unbounded labels.

### 8.3. Routes Must Be Normalized Server-Side

`POST /v1/orders/9232` and `POST /v1/orders/9233` both map to route family `orders_write`, **not** `request.getURI().toString()`. Use an allowlist/enum. Prior to authentication, callers can spoof `X-Tenant-Id`; never attach it as a trusted label.

When investigating a specific client, use secure audit logs/correlation IDs with retention policies instead of creating public per-client metrics. Even post-auth per-tenant labels carry cardinality and privacy costs.

## 9. Concrete Metric Contract for Micrometer and Prometheus

Standard contract for the example:

~~~text
Micrometer source                        Prometheus name (typical)
hmac.replay.claims         Counter       hmac_replay_claims_total
hmac.replay.claim.duration Timer         hmac_replay_claim_duration_seconds_count
                                        hmac_replay_claim_duration_seconds_sum
hmac.replay.inflight       Gauge         hmac_replay_inflight
hmac.auth.rejects          Counter       hmac_auth_rejects_total
~~~

**Note:** If Micrometer/registry automatically appends `_total`, do not include it in the source Counter name to avoid double suffixes. `Timer` does not emit histogram buckets unless configured; only use `_bucket` in PromQL if the system actually exports buckets.

### 9.1. Lock Down Tag Semantics Before Building Dashboards

~~~text
metric: hmac.replay.claims
tag route: orders_write | signed_webhook | other
tag outcome: new | replay | unknown

metric: hmac.replay.claim.duration
tag route: same bounded set
tag outcome: same bounded set
unit: seconds when Prometheus exports

metric: hmac.replay.inflight
tag: none (single aggregate gauge in demo)
unit: pending claims
~~~

Even `route=other` should be monitored so it does not mask a new HTTP endpoint that accidentally missed matchers. When onboarding new routes, update the route registry, tests, and dashboards.

### 9.2. Counter Increments Once Per Claim Invocation

For a replay-store operation, instrumentation must emit at most **one** of these events:

~~~text
event route=orders_write outcome=new
event route=orders_write outcome=replay
event route=orders_write outcome=unknown
~~~

If the helper is invoked twice (once in the filter, once in the Redis adapter) for the same storage call, it double-counts. Choose **one owner** of replay claim metrics—such as the adapter around the nonce store or the orchestrating service—document ownership, and test it.

### 9.3. Timestamp Freshness Recorded Separately

If a timestamp is too old, the nonce store is not called. `hmac.timestamp.rejects{reason="old"}` increments while `hmac.replay.claims` does not. When a client's clock drifts, freshness spikes appear with normal replay ratios; do not mistake clock drift for an attacker.

### 9.4. Specify the Denominator When Plotting Percentages

There are at least three distinct ratios:

\[
\text{Observed replay share} =
\frac{N_{\mathrm{replay}}}
 {N_{\mathrm{new}}+N_{\mathrm{replay}}}.
\]

\[
\text{Uncertain claim share} =
\frac{N_{\mathrm{unknown}}}
 {N_{\mathrm{new}}+N_{\mathrm{replay}}+N_{\mathrm{unknown}}}.
\]

\[
\text{Observed replay per HTTP request} =
\frac{N_{\mathrm{replay}}}{N_{\mathrm{HTTP\ requests}}}.
\]

Do not reuse the vague label "replay rate" for all three calculations; explicitly specify **ratio vs. events/second** and the sampling window. `NEW` can also rise from signed retries **using new nonces**, so replay share does not capture all duplicate business operations.

## 10. Java 17 + Micrometer: Replay Metric Recorder

Below is a **self-contained API recorder**, assuming the project already includes Micrometer core and appropriate dependency injection. Several types are declared together to clarify the contract; in real projects, split public types into separate files.

### 10.1. Fixed Label Sets via Enums

~~~java
public enum HmacRouteGroupV1 {
    ORDERS_WRITE("orders_write"),
    SIGNED_WEBHOOK("signed_webhook"),
    OTHER("other");

    private final String label;

    HmacRouteGroupV1(String label) {
        this.label = label;
    }

    public String label() { return label; }
}
~~~

~~~java
public enum NonceClaimOutcomeV1 {
    NEW("new"),
    REPLAY("replay"),
    UNKNOWN("unknown");

    private final String label;

    NonceClaimOutcomeV1(String label) {
        this.label = label;
    }

    public String label() { return label; }
}
~~~

Both enums are server-defined; never parse raw key IDs, nonces, or caller-supplied URLs into tags.

### 10.2. Recorder Pre-Registering Counters and Timers

~~~java
import java.time.Duration;
import java.util.EnumMap;
import java.util.concurrent.atomic.AtomicInteger;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class HmacReplayMetricsV1 {
    private final EnumMap<HmacRouteGroupV1,
            EnumMap<NonceClaimOutcomeV1, Counter>> counters =
                    new EnumMap<>(HmacRouteGroupV1.class);

    private final EnumMap<HmacRouteGroupV1,
            EnumMap<NonceClaimOutcomeV1, Timer>> timers =
                    new EnumMap<>(HmacRouteGroupV1.class);

    private final AtomicInteger inFlight = new AtomicInteger();

    public HmacReplayMetricsV1(MeterRegistry registry) {
        for (HmacRouteGroupV1 route : HmacRouteGroupV1.values()) {
            var routeCounters =
                    new EnumMap<NonceClaimOutcomeV1, Counter>(
                            NonceClaimOutcomeV1.class);
            var routeTimers =
                    new EnumMap<NonceClaimOutcomeV1, Timer>(
                            NonceClaimOutcomeV1.class);

            for (NonceClaimOutcomeV1 outcome
                    : NonceClaimOutcomeV1.values()) {

                Counter counter = Counter.builder(
                            "hmac.replay.claims")
                        .description(
                            "HMAC nonce authority decisions")
                        .tag("route", route.label())
                        .tag("outcome", outcome.label())
                        .register(registry);

                Timer timer = Timer.builder(
                            "hmac.replay.claim.duration")
                        .description(
                            "Latency of an HMAC nonce store claim")
                        .tag("route", route.label())
                        .tag("outcome", outcome.label())
                        .register(registry);

                routeCounters.put(outcome, counter);
                routeTimers.put(outcome, timer);
            }

            counters.put(route, routeCounters);
            timers.put(route, routeTimers);
        }

        // Keep a strong reference to inFlight for gauge lifetime.
        Gauge.builder("hmac.replay.inflight",
                    inFlight, AtomicInteger::get)
                .description("Pending HMAC nonce claims")
                .register(registry);
    }

    public void beginClaim() {
        inFlight.incrementAndGet();
    }

    public void endClaim() {
        inFlight.decrementAndGet();
    }

    public void record(
            HmacRouteGroupV1 route,
            NonceClaimOutcomeV1 outcome,
            Duration elapsed) {

        counters.get(route).get(outcome).increment();
        timers.get(route).get(outcome).record(elapsed);
    }
}
~~~

**Why pre-register?** There are exactly `3 route groups × 3 outcomes = 9` Counter series and 9 Timer tag sets for the demo, never creating new meters per request key ID or nonce. `EnumMap` gives fast lookups and controlled labels.

### 10.3. Timer Clock Is Not the Client-Signed Timestamp

Use `System.nanoTime()` to measure **elapsed duration**, not `Instant.now()` minus the client-signed timestamp: the client timestamp is unverified input before MAC checks and suffers clock skew. `System.nanoTime` suits in-process duration measurement.

### 10.4. InFlight Gauge Needs `finally`

If the nonce store throws an exception, `inFlight` must decrement inside `finally`. Do not decrement before the operation finishes, and do not increment/decrement elsewhere causing negative gauge values. This value is the **current instance's gauge**; Prometheus can aggregate across pods.

### 10.5. Instrumentation Must Not Alter Security Decisions

If the metrics registry fails, never `return NEW` or bypass the verifier to proceed. You can design `safeRecord` to catch only nonfatal telemetry exceptions, log via a rate-limited fallback diagnostic logger, while preserving the authority's nonce decision. **Never** catch nonce store exceptions alongside metric recorder exceptions.

## 11. Java 17: Instrumenting the Replay Store at the Exact Boundary

An interface isolating the shared nonce authority:

~~~java
import java.time.Duration;

public interface AtomicNonceStoreV1 {
    enum Claim { NEW, REPLAY, UNKNOWN }

    Claim claimOnce(String nonceStoreKey, Duration ttl);
}
~~~

In production, implementations must use an **atomic create-if-absent + expiry**, such as Redis `SET key value NX EX ttl`. Never use separate `GET` then `SET`, and never reset TTL on repeated requests.

### 11.1. ReplayClaimObserverV1

~~~java
import java.time.Duration;
import java.util.Objects;

public final class ReplayClaimObserverV1 {
    private final AtomicNonceStoreV1 authority;
    private final HmacReplayMetricsV1 metrics;

    public ReplayClaimObserverV1(
            AtomicNonceStoreV1 authority,
            HmacReplayMetricsV1 metrics) {
        this.authority = Objects.requireNonNull(authority);
        this.metrics = Objects.requireNonNull(metrics);
    }

    public AtomicNonceStoreV1.Claim claimOnce(
            HmacRouteGroupV1 route,
            String trustedNonceStoreKey,
            Duration ttl) {

        long startedNanos = System.nanoTime();
        NonceClaimOutcomeV1 recorded =
                NonceClaimOutcomeV1.UNKNOWN;

        metrics.beginClaim();
        try {
            AtomicNonceStoreV1.Claim result =
                    authority.claimOnce(trustedNonceStoreKey, ttl);

            if (result == AtomicNonceStoreV1.Claim.NEW) {
                recorded = NonceClaimOutcomeV1.NEW;
            } else if (result == AtomicNonceStoreV1.Claim.REPLAY) {
                recorded = NonceClaimOutcomeV1.REPLAY;
            }
            // null/UNKNOWN remain UNKNOWN. The caller MUST fail closed.
            return result == null
                    ? AtomicNonceStoreV1.Claim.UNKNOWN
                    : result;

        } finally {
            metrics.endClaim();

            long elapsed = System.nanoTime() - startedNanos;
            Duration duration = Duration.ofNanos(
                    Math.max(elapsed, 0L));

            // A local telemetry error must never rewrite
            // the security decision. Production fallback logs
            // need rate limiting and no secret/nonce disclosure.
            try {
                metrics.record(route, recorded, duration);
            } catch (RuntimeException telemetryUnavailable) {
                // Do not return NEW or call the business handler.
                // Report bounded telemetry failure separately.
            }
        }
    }
}
~~~

One call to `authority.claimOnce` → one `outcome` metric (assuming monitoring does not drop events). If the authority throws a `RuntimeException`, `finally` records `UNKNOWN` and **the exception continues to propagate**, never converted to `NEW`. `metrics.beginClaim()`/`endClaim()` only measure inflight calls; they are not security state.

**Advanced note:** The example catches nonfatal metrics failures around `record`; production should provide an appropriate telemetry-failure indicator and verify runtime handling of unexpected fatal errors. If `beginClaim` fails before entering `try`, no store call happened; that is an instrumentation malfunction and needs separate testing. In production, wrap the whole lifecycle in a hardened adapter.

### 11.2. Where to Call the Observer

~~~java
// Only after verifying:
// 1) HTTP metadata/canonical request valid
// 2) exact key record ACTIVE, right audience
// 3) full HMAC tag matches
// 4) signed timestamp fresh
AtomicNonceStoreV1.Claim claim = observer.claimOnce(
        HmacRouteGroupV1.ORDERS_WRITE,
        trustedReplayKey,
        Duration.ofSeconds(360));

switch (claim) {
    case NEW -> {
        // Create trusted Authentication then authorize.
    }
    case REPLAY -> throw new SecurityException(
            "Signed request replay");
    case UNKNOWN -> throw new IllegalStateException(
            "Replay authority uncertain: deny request");
}
~~~

The `switch` code **illustrates orchestration** and must integrate into the verifier/Spring Security failure mapping per contract. `trustedReplayKey` is built from the trusted audience, exact key ID, and **signed nonce**, never a raw caller tenant ID.

### 11.3. Counters Do Not Belong in Controllers

If `replay` is incremented only inside MVC/WebFlux controllers, requests rejected by the anti-replay filter **before the controller** will never be counted. Place the recorder right at the replay claim decision, separate from business endpoints. Authorization failures after a `NEW` nonce still must not erase `NEW`.

## 12. PromQL: Reading Volume, Replay Share, and Store Uncertainty

These examples assume Prometheus scrapes `hmac_replay_claims_total` with `route` and `outcome` labels. Before use, verify actual exported names/labels from `/actuator/prometheus` (assuming the actuator endpoint is secured/configured), registry version, and scrape config. Do not expose metrics endpoints publicly to the Internet without access controls.

### 12.1. Replay Attempts Over 5 Minutes

~~~promql
sum(increase(hmac_replay_claims_total{outcome="replay"}[5m]))
~~~

`increase` estimates cumulative counter increments over a 5-minute window, handling counter resets given enough samples. Due to scrape alignment/extrapolation, results may **not be exact integers**; do not use it as a sole forensic ledger.

### 12.2. Replay Attempts Per Second

~~~promql
sum(rate(hmac_replay_claims_total{outcome="replay"}[5m]))
~~~

Units here are **observed replay decisions/second**, not percentages. Never label it "replay attack probability."

### 12.3. Replay Ratio by Route

~~~promql
100 *
sum by (route) (
  increase(hmac_replay_claims_total{outcome="replay"}[10m])
)
/
clamp_min(
  sum by (route) (
    increase(hmac_replay_claims_total{outcome=~"new|replay"}[10m])
  ),
  1
)
~~~

This is the **observed replay share (%) among claims with an authoritative decision**. `UNKNOWN` is excluded from the "decided" denominator because the store could not determine the outcome; maintain a separate uncertainty chart.

`clamp_min(...,1)` prevents division by zero, yet at low traffic replay ratios still fluctuate sharply. On dashboards, also show **decided attempts/10m**, and gate percentage alerts on volume. When metrics go completely missing due to scrape failure, never read an empty chart as clean security.

### 12.4. Unknown Count and Unknown Share

~~~promql
sum by (route) (
  increase(hmac_replay_claims_total{outcome="unknown"}[5m])
)
~~~

~~~promql
100 *
sum by (route) (
  increase(hmac_replay_claims_total{outcome="unknown"}[10m])
)
/
clamp_min(
  sum by (route) (
    increase(hmac_replay_claims_total{
      outcome=~"new|replay|unknown"
    }[10m])
  ),
  1
)
~~~

This measures **replay authority uncertainty**: requests must fail closed, so clients may see 5xx/401 per contract while the system loses availability. Never merge unknown into replay. A network timeout can occur **after Redis already wrote the key**; do not rely on a subsequent retry returning `REPLAY` to claim the first event was a replay attack.

### 12.5. Comparing NEW, REPLAY, and UNKNOWN in Grafana

~~~promql
sum by (route, outcome) (
  rate(hmac_replay_claims_total[5m])
)
~~~

A stacked chart reveals trends by route. Supplement with:
- Signed ingress request volume to see if many requests are blocked **before** the nonce gate.
- HMAC failure and timestamp-stale counters.
- HTTP response statuses and business idempotency duplicates.
- Redis latency, evictions, node restarts, replicas/partitions.

### 12.6. Total Claims Across Outcomes

~~~promql
sum(increase(hmac_replay_claims_total[1h]))
~~~

Do not add this total to HTTP request totals without proving identical sampling and stage semantics.

### 12.7. Timer Median/p95 and Histograms

Without histograms enabled, observe total latency / call count:

~~~promql
sum(rate(hmac_replay_claim_duration_seconds_sum[5m]))
/
clamp_min(
  sum(rate(hmac_replay_claim_duration_seconds_count[5m])),
  0.001
)
~~~

This is **mean claim duration (seconds)**, not p95. At low traffic, denominator clamping skews the mean; display count alongside it or filter on sufficient call volume.

Only when the Micrometer Timer has histogram buckets enabled:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(hmac_replay_claim_duration_seconds_bucket[5m])
  )
)
~~~

This formula estimates overall **p95 claim latency** across routes/outcomes, not end-to-end HTTP p95. To break down by route:

~~~promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(hmac_replay_claim_duration_seconds_bucket[5m])
  )
)
~~~

Enabling histograms costs buckets × labels × instances; choose explicit SLO buckets. Do not copy `_bucket` queries onto dashboards if the exporter does not emit that metric.

### 12.8. Inflight Pressure

~~~promql
sum(hmac_replay_inflight)
~~~

An aggregate gauge showing pending claim calls across instances; it misses exact peaks between scrapes and does not replace Redis connection pool/queue metrics.

### 12.9. Missing Metrics Do Not Equal Zero Replays

If `hmac_replay_claims_total` disappears entirely during a scrape outage, panels may go blank, show `NaN`, or render as 0. Monitor scrape health via `up`, target counts, and ingestion/remote-write health. When meters are pre-registered, `absent_over_time(hmac_replay_claims_total[15m])` helps spot missing series, though **if there was zero traffic and meters were never registered**, absence alone does not prove a scrape failure.

## 13. Dashboards: A Single Anti-Replay Operations View

A helpful dashboard should answer at least five questions, rather than merely displaying a single "replays today" number.

| Dashboard Row | Panels | How to Read |
| --- | --- | --- |
| 1 — Security outcomes | NEW/REPLAY/UNKNOWN events/s, replay share and volume | Are duplicate requests occurring? |
| 2 — Replay authority | UNKNOWN count/share, latency p50/p95, inflight | Is the store reliable or slowing down? |
| 3 — Upstream signing | HMAC mismatches, malformed headers, old/future timestamps | Are there client clock, canonicalization, or key rollout bugs? |
| 4 — HTTP effects | 401/403/429/5xx, retry counts, timeouts | How are replay rejections affecting clients? |
| 5 — Infrastructure | Redis health/eviction/memory, failovers, network partitions | Could a detection gap exist? |
| 6 — Cohorts/routes | Route family and controlled region/environment | Is the issue localized or global? |
| 7 — Business | Idempotency duplicates, operation outcomes | Are signed retries causing side effects? |
| 8 — Evidence | Links to secure logs/traces by trace ID | Is there investigative data without leaking secrets? |

### 13.1. What Else to Check When Grafana Shows "0 Replays"

If panels show:
- `REPLAY=0`,
- `NEW=0`,
- `UNKNOWN=0`,

the endpoint may simply have no traffic, metrics ingestion may be down, the security filter may be bypassed, or all requests are blocked before the nonce check. Concluding "there are no attacks" **lacks evidence**.

To trust the dashboard, cross-check HTTP traffic, HMAC admissions, and filter invocation/nonce claim counts. Use a canary signed request on an approved **test credential/route** to verify the pipeline; never intentionally replay sensitive production requests to "test the dashboard."

### 13.2. Dashboards Do Not Need Per-Client Labels

When an incident involves a specific partner, authorized personnel use secure logs / audit references and trace IDs to drill down. Overview dashboards should aggregate by route, region, or small trusted cohorts. A panel displaying raw client/tenant IDs from unauthenticated requests both leaks metadata and creates a cardinality DoS.

## 14. Alerting: Thresholds, Volume Gates, and Concrete Actions

Alerts should clearly state their purpose: detecting a **duplicate spike**, **replay authority uncertainty**, **misconfigured TTLs**, or **loss of observability**. The thresholds below are **illustrative starting points**; calibrate to traffic baselines, gateway retry policies, SLAs, and threat models.

### 14.1. "ReplayDuplicateSurge" Alert — Do Not Automatically Call It an Attack

~~~promql
(
  sum by (route) (
    increase(hmac_replay_claims_total{outcome="replay"}[10m])
  )
  /
  clamp_min(
    sum by (route) (
      increase(hmac_replay_claims_total{
        outcome=~"new|replay"
      }[10m])
    ),
    1
  )
) > 0.15
and on (route)
sum by (route) (
  increase(hmac_replay_claims_total{outcome=~"new|replay"}[10m])
) > 200
~~~

Condition: replay share `>15%` **and** more than 200 decided claims/10 minutes on a route. Do not page on 1 replay out of 2 requests just because the ratio is 50%.

When alerted, inspect retry settings, gateway timeouts, client SDK deploys, and scoped secure audit logs before labeling it malicious activity.

### 14.2. "ReplayAuthorityUncertain" Alert

~~~promql
sum by (route) (
  increase(hmac_replay_claims_total{outcome="unknown"}[5m])
) > 3
~~~

For sensitive routes, any uncertainty may warrant a lower threshold. Crucially, **fail-closed behavior remains intact**; the alert signals impacted availability/reliability, not "temporarily allow requests."

### 14.3. "NonceStoreLatencyHigh" Alert

When histograms are enabled:

~~~promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(hmac_replay_claim_duration_seconds_bucket[5m])
  )
) > 0.2
~~~

Here 0.2 = **200 milliseconds**, as an example only. Before paging, require sufficient samples, confirm histogram buckets are enabled, and compare against actual store SLAs.

### 14.4. Freshness/TTL Configuration Alert

Config telemetry should emit `nonce_ttl_seconds`, `max_past_age_seconds`, and `max_future_skew_seconds` with bounded labels. In principle, a policy mismatch condition is:

\[
TTL_{\mathrm{nonce}} <
A + F + M \Longrightarrow \text{configuration alert}.
\]

Values must come from the same **trusted deployed policy**, never client headers. Do not inspect config on only one pod during multi-version cluster rollouts; verify consistency across nodes.

### 14.5. Illustrative Prometheus Rule Group

~~~yaml
groups:
  - name: hmac-replay-observability
    rules:
      - alert: HmacReplayAuthorityUncertain
        expr: |
          sum(increase(hmac_replay_claims_total{outcome="unknown"}[5m])) > 3
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Replay nonce authority returned uncertain outcomes"
          description: "Keep fail-closed; inspect Redis/network health."

      - alert: HmacReplayDuplicateSurge
        expr: |
          (
            sum(increase(hmac_replay_claims_total{outcome="replay"}[10m]))
            /
            clamp_min(
              sum(increase(hmac_replay_claims_total{outcome=~"new|replay"}[10m])),
              1
            )
          ) > 0.15
          and
          sum(increase(hmac_replay_claims_total{outcome=~"new|replay"}[10m]))
            > 200
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Elevated signed-request duplicates detected"
          description: "Check gateway/client retries; not proof of attack."
~~~

Prometheus rule examples must be validated in a real monitoring environment and tuned to traffic. `for` suppresses brief spikes but can delay incident detection; choose according to operational risk.

### 14.6. Every Alert Needs a Runbook Link and Safe Actions

Never write an alert that merely shouts "Replay attack!!" with no remediation steps. Link documentation covering gateway retries, signed-key policies, Redis failover/eviction, canonical protocols, per-route cohorts, audit access, and client communication. Never use alerts to trigger automatic disabling of anti-replay.

## 15. SLIs/SLOs and Interpretation Limits of Replay Metrics

A suitable operational SLI:

\[
\text{Replay authority decision availability}
= \frac{N_{\mathrm{new}}+N_{\mathrm{replay}}}
{N_{\mathrm{new}}+N_{\mathrm{replay}}+N_{\mathrm{unknown}}}.
\]

An internal target might be **99.99% authoritative decisions**, purely as an example. Choose real SLOs based on service tier, failure budget, redundancy, and data consistency requirements.

### 15.1. Auth Availability Differs from Security Effectiveness

- **Availability SLI**: store returns decisive `NEW` or `REPLAY` (not `UNKNOWN`).
- **Security property**: no two requests with the same signed nonce/namespace are admitted within the freshness window (within consistency guarantees).
- **Latency SLI**: p95/p99 store claim duration below threshold.
- **Observability SLI**: metric scrapes/ingestion suffer no loss.

Availability can look great while the security property breaks due to **eviction/replica failover causing double `NEW`**. Never equate a low `UNKNOWN` rate with guaranteed anti-replay effectiveness.

### 15.2. Error Budgets Are Not a License to Fail Open

When the store SLO is breached, responses may temporarily trade availability to protect integrity. Never convert `UNKNOWN` into `NEW` just because "the error budget is exhausted." Fix the nonce authority's reliability (capacity, durable consistency, timeouts, failover) rather than removing the security gate.

### 15.3. SLO Metrics Must Share the Same Scope

If replay claims are collected in the HMAC filter for signed routes, never use site-wide HTTP traffic (including login/session/public health) as the denominator. Attach route families matching actual request matchers, with tests verifying instrumentation coverage.

## 16. Retries Across Gateways, Client SDKs, and Service Meshes

A `REPLAY` event does not automatically mean an attack. Under automatic retries, merely having the **exact same signed nonce** reappear inside the freshness window makes the store return `REPLAY` even when the original caller is completely legitimate.

### 16.1. Example Timeline

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Verifier Pod A
    participant N as Shared Redis Nonce Store
    participant B as Verifier Pod B

    C->>G: POST /orders (signed nonce N)
    G->>A: First HTTP request
    A->>N: SET N NX EX TTL
    N-->>A: NEW
    A->>A: Metric outcome=new
    Note over G,A: Response delayed or connection lost
    G->>B: Retry same signed request N
    B->>N: SET N NX EX TTL
    N-->>B: REPLAY
    B->>B: Metric outcome=replay
    B-->>G: Generic authentication/replay reject
~~~

If the first operation committed before the response dropped, a retry can be rejected by anti-replay; that **does not prove the order was not created**. Clients need a business operation ID and a status-query endpoint, or must re-sign retries with a fresh nonce and let the idempotency layer return the prior result.

### 16.2. Reading Dashboards Alongside Retry Signals

When replays spike, compare against:
- `upstream_retry_attempts` from gateways/service meshes (if available and configured).
- Timeouts, connection resets, 502/503/504s.
- Client SDK deployments/rollouts.
- Latencies of the verifier, nonce store, and backend handlers.
- `order_idempotency_duplicate_total` or transaction retry metrics (separate layer).
- Unique source cohorts in **secure logs** when authorized to investigate.

Do not conclude "adversarial replay" when every signal aligns with a newly rolled-out gateway retry policy.

### 16.3. Do Not Break Anti-Replay to Fix HTTP Retries

Unsafe workarounds:
- Skipping nonce checks if a caller sends `X-Retry: true`.
- Letting the same nonce pass `N` times to accommodate gateways.
- Setting nonce TTL to 10 seconds so retries after 10 seconds succeed.
- Using a local map per pod to "reduce contention."
- Automatically treating nonces as `NEW` on Redis timeouts.

Safer approaches: clients re-sign every **HTTP attempt** with a new nonce, stable domain idempotency, status lookups, retry budgets/timeouts, and clear gateway retry policies for non-idempotent methods.

### 16.4. Metrics Should Not Label Retries as Certain Security Incidents

Name the alert `ReplayDuplicateSurge` or `SignedRequestDuplicateSpike`, with a description like "check retries and potential abuse." Automatically revoking all keys simply because replay counts rose can cause widespread outages, especially during gateway timeouts.

## 17. Redis Nonce Authority: Atomicity, TTL, Eviction, and Failover

A sound replay store needs atomic claims and proper retention. In Redis, the typical operation is:

~~~redis
SET hmac-replay:v1:orders-api:partner-a-k3:0123456789abcdef0123456789abcdef seen NX EX 360
~~~

Outcomes:
- `SET` succeeds → `NEW`.
- Key already exists and `NX` does not write → `REPLAY`.
- Timeout/connection error/ambiguous response → `UNKNOWN` and **fail closed**.

Never use `GET` followed by `SET`: two concurrent requests can both observe a miss and proceed. Never split `SETNX` and `EXPIRE` into two non-atomic operations, which risks writing a key with no TTL or hitting races.

### 17.1. Java 17 with Spring Data Redis (Servlet/Blocking)

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisAtomicNonceStoreV1
        implements AtomicNonceStoreV1 {

    private final StringRedisTemplate redis;

    public RedisAtomicNonceStoreV1(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public Claim claimOnce(String key, Duration ttl) {
        final Boolean inserted;
        try {
            inserted = redis.opsForValue()
                    .setIfAbsent(key, "seen", ttl);
        } catch (RuntimeException unavailable) {
            // Do not return NEW on an exception.
            return Claim.UNKNOWN;
        }

        if (Boolean.TRUE.equals(inserted)) return Claim.NEW;
        if (Boolean.FALSE.equals(inserted)) return Claim.REPLAY;
        return Claim.UNKNOWN;
    }
}
~~~

This example is for **Spring MVC/Servlet blocking services**. Never call blocking `StringRedisTemplate` on the Netty event loop. In **Spring WebFlux**, use `ReactiveStringRedisTemplate`, compose `Mono<Boolean>` with `flatMap`/`map`, measure duration on reactive completion, and never call `block()` in the request pipeline.

### 17.2. Store Capacity Depends on New Nonce Rate and TTL

An approximation for live keys at steady state:

\[
N_{\mathrm{live}}\approx\lambda_{\mathrm{new}}\times TTL
\]

For example, `2,000 NEW nonces/second` with a 360-second TTL ⇒ roughly **720,000 live nonce records**. This counts keys only, not bytes; actual memory depends on Redis encoding, allocator, key length, replication, and workload.

If Redis uses memory eviction and drops nonce keys before TTL, old requests can be re-accepted as `NEW` while timestamps remain fresh. In that scenario, **the replay metric does not necessarily rise**. Monitor evictions, memory, `maxmemory` policy, key TTL correctness, and replay consistency tests rather than relying solely on `REPLAY`/`UNKNOWN`.

### 17.3. Redis Primary Atomicity Does Not Guarantee Every Failover

A Redis primary may accept a `NEW` claim and return a response, yet fail to replicate the write before failing over. The promoted replica may **lack the nonce**, returning `NEW` for a subsequent duplicate request. This is a **replay detection gap** possible even when individual `SET NX EX` commands are atomic on a primary.

If the security contract demands stronger guarantees, consider a replay authority with matching consistency/durability, retention reconciliation, fencing, or commit protocols. Verify real behavior with failover tests; never assume "Redis cluster" means global exactly-once.

### 17.4. Metrics Help, Yet Cannot Directly Observe False NEWs

A false second `NEW` from a lost key looks identical to a normal `NEW` in counters. Detection requires:
- Cross-node duplicate nonce tests before/after failover.
- Storage health metrics: failovers, replication lag, evictions, persistence.
- Structured audit/operation correlation for security investigations where appropriate.
- Analysis of accepted operations/idempotency anomalies with clear authorization and retention.

Never use `replay count = 0` as proof that the datastore has not lost records.

### 17.5. Timeout After a Successful Write

A tricky edge case:

~~~text
Verifier sends SET NX EX.
Redis applies write.
Network timeout prevents verifier from seeing response.
Verifier records UNKNOWN and fails closed.
Client retries same signed request.
Redis responds REPLAY.
~~~

The first event must not retroactively flip to `NEW` or `REPLAY` based on a later response arriving on another request. The security decision was **UNKNOWN** at the time a decision was needed, and the client response may have been unavailable. A subsequent `REPLAY` does not prove an attacker; it can simply be a retry following an uncertain commit.

## 18. Multi-Node, Multi-Region, Tenants, and Credential Rotation

### 18.1. All Verifiers Must Share a Scoped Nonce Authority

If the same key ID/audience can land on Pod A/B/C, they must claim against one authoritative namespace. Local per-pod `HashSet`s would produce three independent `NEW` decisions for the same nonce. Per-pod metrics would all increment `NEW`, failing to reveal the bug without cross-pod duplicate tests.

### 18.2. Namespaces Need Stable Identity Boundaries

An illustrative key:

~~~text
hmac-replay:v1:orders-api:partner-a-k3:<signed-nonce>
~~~

`v1` and `audience` come from trusted contract/config; `partner-a-k3` must be the **exact key ID** parsed/resolved from the trusted registry, and the nonce is signed. Never take raw `X-Tenant-Id` or `X-Partner` from an unauthenticated caller as the namespace.

If independent keys A and B happen to send the same nonce string, that is **not necessarily** a replay when namespaces are separated by key. If a single shared secret is reused under multiple IDs, isolation is weakened and key management needs review.

### 18.3. Key Rotation Changes the Namespace

When migrating k2→k3, nonces for k2 and k3 sit in distinct scopes. A `REVOKED` k2 must never be accepted just because a nonce on k2 is `NEW` and absent from the store. Key policy must block **before the nonce claim**. Key-policy rejection metrics will rise while replay metrics may remain flat.

If a partner sends key ID k3 but signs with secret k2, the request fails the MAC check; **do not record as REPLAY**, and do not scan old secrets to "help" retries.

### 18.4. Tenant Authorization Remains Independent

An HMAC for k3 with a valid tag and `NEW` nonce whose principal lacks permission on tenant B must be denied by authorization. The replay metric records `NEW` (the claim occurred); the authorization metric records `denied`. Do not delete/revert the nonce merely because authorization later failed: doing so could allow an identical request to be re-admitted and repeat work.

### 18.5. Multi-Region Consistency

If regions run independent, unsynchronized nonce stores, a signed request can get `NEW` in both region A and B. A low `REPLAY` alert does not prove global protection. Architecture must define:
- Is traffic pinned to one region or global active-active?
- Do namespaces/authorities share consistency?
- What is the replica lag/failover window?
- Do partitions make admissions fail closed or allow stale local claims?
- Is there an operational runbook for failovers?

All answers must match **actual security guarantees**; never promise global at-most-once when the backing store is only eventually consistent.

## 19. Spring Security MVC and WebFlux: Placing Instrumentation Correctly

### 19.1. Servlet / Spring MVC

In MVC, an HMAC `AuthenticationFilter` or custom `OncePerRequestFilter` can delegate to the verifier, and the verifier invokes the `ReplayClaimObserverV1` nonce adapter after MAC/freshness. Controllers need no knowledge of replay counters.

~~~text
Servlet filter
  -> strict HTTP metadata/body contract
  -> HMAC/key verifier
  -> freshness
  -> ReplayClaimObserverV1
  -> authenticated SecurityContext
  -> AuthorizationFilter
  -> controller
~~~

**Never** create an authenticated principal solely from a key ID header. If the filter throws an exception before `ExceptionTranslationFilter`, place a proper failure handler/`AuthenticationEntryPoint`; never catch generic `Exception` and let the request proceed.

### 19.2. WebFlux / Reactive

Reactive chain:

~~~text
ServerWebExchange
  -> body capture/replay if required
  -> AuthenticationWebFilter + ServerAuthenticationConverter
  -> ReactiveAuthenticationManager
  -> reactive nonce store
  -> metric observation on Mono termination
  -> ReactiveSecurityContextHolder
  -> authorization and handler
~~~

A major bug is writing:

~~~java
// WRONG: separate subscription can run after the handler.
reactiveNonceStore.claimOnce(key, ttl).subscribe();
return chain.filter(exchange);
~~~

A correct reactive adapter composes the claim before the handler, as shown illustratively:

~~~java
return reactiveNonceStore.claimOnce(key, ttl)
        .switchIfEmpty(Mono.error(
            new IllegalStateException("Replay decision missing")))
        .flatMap(claim -> {
            if (claim == Claim.NEW) {
                return authenticatedNextStep();
            }
            if (claim == Claim.REPLAY) {
                return Mono.error(
                    new BadCredentialsException("Signed request replay"));
            }
            return Mono.error(
                new AuthenticationServiceException(
                    "Replay authority uncertain"));
        });
~~~

**Example illustrates control flow only**: `Claim`, `BadCredentialsException`, `AuthenticationServiceException`, and `authenticatedNextStep()` must be supplied by the project; metrics should be recorded once at the authority adapter when the `Mono` emits its result/error, never calling `subscribe()` outside the chain.

### 19.3. Reactive Metrics Must Not Fire at Mono Assembly Time

`Mono` is a lazy publisher. Putting `counter.increment()` during publisher **construction** can increment metrics even when no HTTP request runs; using `doOnNext` alone records only emitted values and **misses exceptions/empty completions**. Use `Mono.defer`/`doFinally`/`materialize` or a stateful publisher wrapper ensuring:
- `NEW`/`REPLAY` is counted when an authoritative result is emitted.
- `UNKNOWN` is counted when errors/empty/cancellations leave the outcome indeterminate per policy.
- Two events are never emitted for the same claim invocation.
- Nonces are not claimed a second time when clients retry or filters are unexpectedly re-subscribed.

Cancellations require special care: if a client cancels its subscription after Redis wrote the key but before a response returns, the outcome **may be indeterminate**. Do not treat cancellations as `REPLAY`; maintain a separate cancellation metric if needed.

### 19.4. Monitoring Filter Invocation Counts

If an HMAC filter is double-registered in both the Servlet container and the security chain, a single request may verify/claim the nonce twice; the second call creates a self-inflicted `REPLAY`. When replays spike after deployment, inspect filter chain ordering, duplicate registrations, and async/error dispatches—not just Redis.

## 20. Java 17 + JUnit 5: Testing the Recorder with `SimpleMeterRegistry`

Micrometer provides `SimpleMeterRegistry` to test counters/timers in one JVM without running Prometheus. Tests must assert that **each claim invocation produces exactly one outcome**, `NEW` and `REPLAY` are distinct, `UNKNOWN` never becomes `REPLAY`, and gauges do not retain inflight counts after errors.

### 20.1. In-JVM Fake Atomic Store

~~~java
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

public final class FakeAtomicNonceStoreV1
        implements AtomicNonceStoreV1 {

    private final Set<String> seen =
            ConcurrentHashMap.newKeySet();
    private volatile boolean fail;

    public void setFail(boolean value) {
        fail = value;
    }

    @Override
    public Claim claimOnce(String key, Duration ttl) {
        if (fail) {
            throw new IllegalStateException("Fake store outage");
        }
        return seen.add(key) ? Claim.NEW : Claim.REPLAY;
    }
}
~~~

This fake only provides **in-process** atomicity, with no TTL or Redis failover. Do not use these test results as proof of multi-region replay protection.

### 20.2. JUnit Jupiter: NEW → REPLAY

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public final class HmacReplayMetricsV1Test {

    @Test
    void firstClaimNewSecondClaimReplay() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new HmacReplayMetricsV1(registry);
            var store = new FakeAtomicNonceStoreV1();
            var observer = new ReplayClaimObserverV1(
                    store, metrics);

            String key = "test:orders:client-a:nonce-123";
            Duration ttl = Duration.ofSeconds(360);

            assertEquals(AtomicNonceStoreV1.Claim.NEW,
                    observer.claimOnce(
                        HmacRouteGroupV1.ORDERS_WRITE,
                        key, ttl));

            assertEquals(AtomicNonceStoreV1.Claim.REPLAY,
                    observer.claimOnce(
                        HmacRouteGroupV1.ORDERS_WRITE,
                        key, ttl));

            assertEquals(1.0,
                    registry.get("hmac.replay.claims")
                        .tags("route", "orders_write",
                              "outcome", "new")
                        .counter().count());

            assertEquals(1.0,
                    registry.get("hmac.replay.claims")
                        .tags("route", "orders_write",
                              "outcome", "replay")
                        .counter().count());

            assertEquals(0.0,
                    registry.get("hmac.replay.claims")
                        .tags("route", "orders_write",
                              "outcome", "unknown")
                        .counter().count());

            assertEquals(1L,
                    registry.get("hmac.replay.claim.duration")
                        .tags("route", "orders_write",
                              "outcome", "new")
                        .timer().count());

            assertEquals(0.0,
                    registry.get("hmac.replay.inflight")
                        .gauge().value());
        }
    }
}
~~~

**Significance:** This test verifies the instrumentation owner and fixed labels; it does not yet verify that the HMAC verifier places claims after a valid MAC. Add verifier orchestration integration tests ensuring that on `BAD_MAC` or `STALE_TIMESTAMP`, the observer **is never called**.

### 20.3. JUnit: Store Outage Increments UNKNOWN and Never "NEW"

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public final class ReplayUnknownMetricV1Test {
    @Test
    void thrownStoreErrorRecordsUnknownAndPropagates() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new HmacReplayMetricsV1(registry);
            var store = new FakeAtomicNonceStoreV1();
            store.setFail(true);

            var observer = new ReplayClaimObserverV1(
                    store, metrics);

            assertThrows(IllegalStateException.class,
                () -> observer.claimOnce(
                    HmacRouteGroupV1.ORDERS_WRITE,
                    "test:key:nonce",
                    Duration.ofSeconds(360)));

            assertEquals(1.0,
                registry.get("hmac.replay.claims")
                    .tags("route", "orders_write",
                          "outcome", "unknown")
                    .counter().count());

            assertEquals(0.0,
                registry.get("hmac.replay.claims")
                    .tags("route", "orders_write",
                          "outcome", "replay")
                    .counter().count());

            assertEquals(0.0,
                registry.get("hmac.replay.inflight")
                    .gauge().value());
        }
    }
}
~~~

### 20.4. JUnit: Null Response Is Also UNKNOWN

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public final class ReplayEmptyDecisionMetricV1Test {
    @Test
    void missingStoreResultNeverBecomesNew() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new HmacReplayMetricsV1(registry);

            AtomicNonceStoreV1 broken = (key, ttl) -> null;
            var observer = new ReplayClaimObserverV1(
                    broken, metrics);

            assertEquals(AtomicNonceStoreV1.Claim.UNKNOWN,
                observer.claimOnce(
                    HmacRouteGroupV1.OTHER,
                    "test:key:nonce",
                    Duration.ofSeconds(360)));

            assertEquals(1.0,
                registry.get("hmac.replay.claims")
                    .tags("route", "other",
                          "outcome", "unknown")
                    .counter().count());
        }
    }
}
~~~

### 20.5. Tests Still Required Beyond Recorder Unit Tests

- `Invalid HMAC` → nonce observer is never called; replay counters do not increment.
- `Revoked credential` → store is never called; key policy rejections increment.
- `Timestamp stale` → only freshness metric increments; nonce is not claimed.
- `Valid HMAC + nonce NEW + authorization deny` → `NEW` increments, authorization denial increments separately.
- `Unknown replay store result` → no principal created, controller never called.
- `Gateway retry same signed nonce` → second claim is `REPLAY`, business logic does not run twice.
- `Two keys A/B same nonce text` → two differently scoped keys can both return `NEW`.
- `Metrics disabled/backend outage` → security decision still fails closed when authority fails; never permit due to unavailable metrics.
- `Counter tag combinations` remain fixed; no raw key ID/nonce labels exist.
- `Pod restart` does not cause dashboards to interpret counter drops as negative traffic.

## 21. Concurrency, Multi-Pod, and Fault Injection

### 21.1. One Hundred Concurrent Claims with the Same Nonce

A concurrency unit test can use barriers against the fake store:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.ArrayList;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public final class ReplayConcurrentMetricV1Test {
    @Test
    void oneNewNinetyNineReplayForOneJvmAuthority()
            throws Exception {

        try (var registry = new SimpleMeterRegistry()) {
            var store = new FakeAtomicNonceStoreV1();
            var metrics = new HmacReplayMetricsV1(registry);
            var observer = new ReplayClaimObserverV1(
                    store, metrics);

            var pool = Executors.newFixedThreadPool(16);
            var start = new CountDownLatch(1);
            try {
                var tasks =
                    new ArrayList<Callable<AtomicNonceStoreV1.Claim>>();

                for (int i = 0; i < 100; i++) {
                    tasks.add(() -> {
                        start.await();
                        return observer.claimOnce(
                            HmacRouteGroupV1.ORDERS_WRITE,
                            "test:key:same-signed-nonce",
                            Duration.ofSeconds(360));
                    });
                }

                var futures = tasks.stream()
                    .map(pool::submit)
                    .toList();

                start.countDown();

                long newCount = 0;
                long replayCount = 0;
                for (var f : futures) {
                    var result = f.get(10, TimeUnit.SECONDS);
                    if (result == AtomicNonceStoreV1.Claim.NEW)
                        newCount++;
                    if (result == AtomicNonceStoreV1.Claim.REPLAY)
                        replayCount++;
                }

                assertEquals(1, newCount);
                assertEquals(99, replayCount);

                assertEquals(1.0,
                    registry.get("hmac.replay.claims")
                        .tags("route", "orders_write",
                              "outcome", "new")
                        .counter().count());

                assertEquals(99.0,
                    registry.get("hmac.replay.claims")
                        .tags("route", "orders_write",
                              "outcome", "replay")
                        .counter().count());
            } finally {
                pool.shutdownNow();
            }
        }
    }
}
~~~

**Note:** This tests a single-JVM `ConcurrentHashMap`, and does not prove Redis/distributed durability. It also only tests behavior when all claims target one namespace; throughput/latency benchmarks require a dedicated measurement environment.

### 21.2. Integration Across Two or More Pods

A stronger test:

1. Configure the **same test credential** in the trusted registry for two pods A and B.
2. Sign a valid HMAC request with a fresh timestamp and nonce N.
3. Send concurrently to A and B through an ingress/load balancer or trusted direct test channels.
4. Use a real shared replay authority with atomic create-if-absent.
5. Count authoritative decisions: expect **≤1 NEW** within the configured consistency guarantee.
6. Measure aggregate metrics: one `NEW`, the rest `REPLAY` or `UNKNOWN` if timeouts occurred.
7. Verify no duplicate business side effects; business idempotency remains a separate layer.
8. Repeat under network delays, Redis failovers, pod restarts, cache evictions, and cross-region routing.

Do not claim "at most one global NEW" if the authority only guarantees primary-local atomicity or failovers can lose writes. Document test results alongside topology and consistency assumptions.

### 21.3. Fault Injections to Test

| Fault | Expected Metric | Security Invariant |
| --- | --- | --- |
| Redis timeout before result known | `UNKNOWN` increments | No business execution on uncertain claim |
| Redis write applied but response lost | `UNKNOWN` on first request, retry may `REPLAY` | Do not reclassify first request as replay |
| Redis returns existing key | `REPLAY` increments | Current request denied |
| Redis key evicted early | Possible false `NEW` | Must catch via storage health/tests |
| Key registry unavailable | Key dependency metric, no claim | No replay metric since gate not reached |
| Bad HMAC flood | HMAC mismatch increments, replay flat | Do not poison nonce |
| Stale timestamp | Freshness reject increments | Do not claim nonce |
| `REVOKED` key | Credential policy reject increments | No principal |
| Gateway retries same signed headers | `REPLAY` may increment | Domain effects do not double-apply |
| Client re-signs new nonce for same operation | `NEW` increments | Domain idempotency prevents double effect |
| Cross-pod independent nonce maps | `NEW` may increment on multiple pods | Violation; shared authority required |
| Clock drift after signed request | Stale/future rejects increment | No mistaken replay classification |
| Metrics scrape down | Target up/absence alert | Security still enforced |

### 21.4. Testing Non-Blocking Runtimes Separately

In Spring WebFlux, `SimpleMeterRegistry` operations are local in-process, whereas Redis/JDBC/KMS clients may block. Use reactive stores or bounded offloads for blocking dependencies and measure event-loop latency/queue saturation. Never convert `Mono` to blocking with `block()` or detach with `subscribe()`, which can let requests execute business logic before the nonce decision.

## 22. Runbook: When Replay Metrics Spike Unexpectedly

Runbooks must separate **duplicate traffic**, **anti-replay dependency failures**, and **security bypasses**. Never assume every `REPLAY` event is an attack, and never disable the nonce gate because error rates climbed.

### 22.1. Step 1 — Verify Monitoring Is Alive

1. Check `up`, scrape target counts, and Prometheus ingestion lag/remote-write errors.
2. Cross-check `http_server_requests` against `hmac.auth.admissions` and `hmac.replay.claims`.
3. Verify route matchers, feature flags, and whether the security chain is active.
4. Check recent deployments altering instrumentation, metric renaming, or exporter registries.
5. Confirm counter resets from pod restarts are handled by PromQL `increase`/`rate`.
6. If charts are blank, never report "replay = 0."

### 22.2. Step 2 — Classify the Spike

| Observation | Initial Hypothesis | What to Verify |
| --- | --- | --- |
| REPLAY rises, UNKNOWN low | Retries or deliberate duplicates | Gateway retry counts, signed request audit |
| REPLAY rises after gateway deploy | Retry config or filter double registration | Rollout, chain ordering, timeouts |
| UNKNOWN rises, Timer latency rises | Replay authority timeouts | Redis/network/connection pools |
| Sudden UNKNOWN spike without REPLAY | Store outage | Health, partitions, exceptions |
| Low REPLAY, rising NEW after Redis failover | Nonce records may have been lost | Failover, replication lag, idempotency anomalies |
| Key policy rejects rise, REPLAY flat | Credential rotation/revocation | Trusted registry events |
| Freshness rejects rise, REPLAY low | Client clock skew/timestamp protocol | Client SDK time sync, server clock |
| Bad MAC rises, REPLAY low | Client signing mismatch, proxy rewrite, or attack | Golden canonical fixtures, gateway changes |
| Authenticated NEW rises with order duplicates | Idempotency bug | Domain operation IDs/transactions |
| Scattered replays on one route | Client retry bug or intermittent network | Safe cohort analysis via secure logs |

### 22.3. Step 3 — Check Security Invariants

1. Is full-tag HMAC verification still mandatory and **placed before nonce claim**?
2. Are exact key ID lookup and credential status still enforced?
3. Are signed timestamp/nonce inside the canonical request?
4. Is Redis insert-if-absent + expiry executed **atomically**?
5. Does TTL still cover `A+F+margin`?
6. Do unknowns/outages **fail closed**?
7. Are evictions/replica failovers/region partitions causing false `NEW`s?
8. Are all pods sharing the same namespace/authority?
9. Is tenant/resource authorization still enforced after authentication?
10. Does domain idempotency still block duplicate side effects?

If an invariant is violated, prioritize containment, inspect accepted requests, and fix the root cause per incident policy. Never merely adjust alert thresholds to silence warnings.

### 22.4. Step 4 — Inspect HTTP Retries and Gateway Behavior

- Are client retries reusing exact signatures/nonces or re-signing?
- Is the gateway retrying non-idempotent methods like POST?
- Are HTTP 502/503/504s, idle timeouts, or connection resets rising concurrently?
- Does the service mesh have duplicate delivery or restart policies?
- Is a Servlet filter registered in both the container and Spring Security?
- Is a WebFlux authentication publisher being re-subscribed on error/async paths?
- Did a host/URI rewrite cause clients to auto-retry after prior HMAC mismatches?

If retry policies cause duplicates, fix the client/gateway/idempotency layer and test; never weaken the anti-replay contract to accept duplicate nonces.

### 22.5. Step 5 — Investigate Suspicious Activity Safely

If a spike is not explained by retries or rollouts:

- Correlate server-generated trace IDs and **trusted principals** post-MAC (if security/privacy policies allow).
- Review route/action/tenant scopes in authorization logs without logging raw nonces/signatures.
- Assess unusual request rates and geographic/ASN patterns under approved security processes, rather than concluding from single IP addresses.
- Check key compromise indicators (unusual fresh signed requests, scope misuse); replay metrics **alone cannot** prove a secret leak.
- If compromise is suspected, revoke affected keys, issue new secrets/key IDs, and audit accepted side effects.
- Retain evidence in a privileged audit store per retention/consent/company policy.

### 22.6. Step 6 — Close the Incident

1. Document exact UTC start/end times and route/region scope.
2. Classify root cause: client retry, gateway, Redis outage, TTL, failover, rotation, abuse, or unknown.
3. Assess whether **availability** or **security guarantees** were impacted, without conflating the two.
4. Reconcile committed or uncertain business operations.
5. Update thresholds, runbooks, test matrices, and client SDK guidance where appropriate.
6. Keep metric definitions stable to compare pre/post-fix trends.

## 23. Common Mistakes When Monitoring Replays

### 23.1. "Replay count = 0 means the system is safe"

No. An evicted nonce store or replica failover can return `NEW` twice. Low metrics can also result from a bypassed security filter or zero traffic.

### 23.2. "Every 401 is a replay"

No. 401s can stem from unknown key IDs, bad MACs, stale timestamps, or revoked credentials. Only count `REPLAY` when the nonce authority returns an authoritative duplicate.

### 23.3. "A Redis timeout is a replay"

No. Timeouts can happen before or after a write; the current request has **no certain decision**. Count `UNKNOWN` and fail closed.

### 23.4. "Putting the metric inside the controller is enough"

No. Requests denied by the replay filter before the controller never reach the handler. Place it at the replay claim boundary and test invocation counts.

### 23.5. "Using the nonce as a label helps debugging"

No. It causes high cardinality, risks leaking signed metadata, and overloads Prometheus. Use secure correlation logs.

### 23.6. "If a client retries with the same nonce, let the second attempt pass"

No. Anti-replay and business idempotency are independent layers. Fix client re-signing, idempotency, or retry policies without breaking replay guarantees.

### 23.7. "Counter rate 20 means 20%"

No. `rate(counter[5m])` is events/second. Percentages require a numerator and denominator within the same scope and window.

### 23.8. "UNKNOWN can be merged into REPLAY since both fail"

No. For availability and security evidence, they differ. `REPLAY` is a confirmed duplicate; `UNKNOWN` is an inconclusive dependency.

### 23.9. "Just use the full URI for the route tag"

No. Raw paths/queries contain resource IDs and unbounded variations; use only server-defined route families.

### 23.10. "Pod A has 100 replays and Pod B has 0, so something is definitely broken"

Traffic may be unevenly load-balanced, retries may be sticky, or pods may serve different workloads. Aggregate by route/region and check upstream routing before concluding. However, if the same nonce yields `NEW` on both pods, that is a security bug to investigate.

### 23.11. "Observed replay share dropped after failover, which is good"

Nonce records may have been lost and duplicate requests may be getting `NEW`. Inspect failovers, evictions, accepted operation anomalies, and tests—not just shares.

### 23.12. "P95 from sum/count is accurate"

`sum(rate(_sum))/sum(rate(_count))` is the **mean**, not p95. For p95, use properly configured histogram buckets or quantile methods.

### 23.13. "Metrics alone are enough, no need for logs and audits"

Counters lack request identity and causality. Secure logs/traces provide correlation and forensics, provided they never store secrets or full replayable HTTP requests.

### 23.14. "When the metrics exporter fails, disable security verification to cut load"

Instrumentation must never dictate authentication. Fix the monitoring backend while keeping security gates active; prevent telemetry failures from causing false accepts.

### 23.15. "REPLAY always means the secret leaked"

An attacker can replay a captured signed request **without knowing the secret**, and client/gateway retries produce legitimate `REPLAY`s. Conversely, an attacker holding a leaked secret can sign **new nonces**, leaving replay metrics flat. You need a threat model and multiple signals.

### 23.16. "No need to test TTL because we use SET NX"

`NX` only blocks duplicates **while the key exists**. Too-short TTLs, evictions, or failovers still open detection gaps; test freshness, retention, and replication separately.

## 24. Practice Exercises

### Exercise 1 — Define the Replay Metric

Given the pipeline `parse → key → MAC → timestamp → nonce → authorization`, pinpoint the exact spot to increment `outcome=replay`. Explain why bad MAC, stale timestamp, wrong tenant, and nonce store outage **do not** increment the replay counter.

### Exercise 2 — Interpret a Metrics Table

Over 10 minutes, a route records 800 `NEW`, 160 `REPLAY`, and 40 `UNKNOWN`. Compute:
- Total claim attempts.
- Replay share among decided claims.
- Unknown share among all claims.
- Authority decision availability.

Compare against 1,400 total HTTP requests and explain why 1,400 must not be used as the denominator without explicitly stating the purpose.

### Exercise 3 — PromQL with Volume Gate

Write an alert query for replay share >20% **only if decided claims >100/10 minutes**. Use `increase` and `clamp_min`; verify the expression does not confuse events/s with percentages.

### Exercise 4 — Prevent High Cardinality

A developer wants to add `keyId`, `nonce`, `rawPath`, and `clientIP` labels. Assess the cardinality and privacy risks, then replace them with `route`, `outcome`, and `reason` enums. Propose how to drill down via secure audit logs.

### Exercise 5 — Java 17 Recorder

Using `SimpleMeterRegistry` and `HmacReplayMetricsV1`, invoke the observer for 1 `NEW`, 2 `REPLAY`, and 1 `UNKNOWN`. Assert counts and `inflight=0`. Do not use raw key IDs as labels.

### Exercise 6 — Wrong MAC Does Not Poison Nonce

Create a fake verifier returning `BAD_MAC` before the replay stage; assert `hmac.auth.rejects{stage="mac"}` increments, `hmac.replay.claims` does not increment, and the replay store is not called. Next, send a valid MAC with the same nonce and assert `NEW`.

### Exercise 7 — Gateway Retry

Have a gateway automatically retry a POST with the same signed nonce after a timeout. Diagram requests A/B, read `NEW`/`REPLAY` counts, and explain why a 401 on retry does not prove the order failed to commit. Design an operation ID and status lookup.

### Exercise 8 — Clock Skew

Using a fixed server clock with `A=300` and `F=30`, send overly old and overly future timestamps with fresh nonces. Count freshness rejections without claiming nonces. Test exact boundary timestamps.

### Exercise 9 — TTL Replay Gap

Use a 300s TTL with `A=300`, `F=30` to demonstrate nonce expiration before timestamp freshness ends. Change TTL to ≥360s (with margin) and write a test using a fake clock/store expiration.

### Exercise 10 — Redis Eviction

Simulate early eviction of a nonce key. The same request can claim `NEW` a second time. Explain why the replay metric does not rise, identify infrastructure/forensic signals to add, and recommend memory/eviction policy adjustments.

### Exercise 11 — Multi-Pod Concurrency

Send 100 signed requests with the same nonce across two pods sharing a Redis authority. Verify at most one `NEW` per configured guarantee. Repeat with intentionally broken local stores; compare metrics and accepted business operations.

### Exercise 12 — Redis Failover

Insert a barrier after the primary accepts `SET NX` and before replica replication; trigger failover and retry the same nonce. Observe a possible false `NEW`, document consistency assumptions and mitigation paths. Do not claim an atomic primary operation guarantees global durability.

### Exercise 13 — Spring WebFlux

Use `ReactiveAuthenticationManager`/`ReactiveStringRedisTemplate` and `StepVerifier`; ensure metrics record upon publisher subscription/completion, not at `Mono` construction, without manual `subscribe()`. Test timeouts, cancellations, and replays.

### Exercise 14 — Alert Calibration

Starting from a baseline of 500 requests/minute and 2% gateway retries, pick warning thresholds for duplicate surges and `UNKNOWN`. Test a low-traffic route at 1 request/hour and explain why a 100% replay ratio on one sample should not immediately page.

### Exercise 15 — Incident Response

The dashboard shows `REPLAY` climbing after a client SDK release, `UNKNOWN` steady, Redis latency normal, and 504s increasing. Build a runbook to inspect retry code and business idempotency without automatically rotating keys when compromise indicators are absent.

### Exercise 16 — Secret Compromise

An attacker with a stolen secret signs new requests with distinct random nonces. The replay counter may remain low. Design supplementary signals: action rates, scope/tenant anomalies, credential revocation evidence, and secure audit correlation.

## 25. Implementation Checklist for Replay Metrics in HMAC HTTP

### 25.1. Accurate Event Definition

- [ ] A replay event is recorded only when the **shared atomic authority returns REPLAY**.
- [ ] `NEW`, `REPLAY`, and `UNKNOWN` are mutually exclusive for a claim invocation.
- [ ] Bad MACs, revoked/unknown keys, and stale timestamps are never counted as replays.
- [ ] Claims metrics scope only **requests actually reaching the nonce store**, not all HTTP requests.
- [ ] `UNKNOWN` includes timeouts/empty/null/ambiguous commits; never converted into `NEW` or `REPLAY`.
- [ ] Nonces are claimed **only after** exact key lookup, full HMAC tag, and freshness checks.
- [ ] Metric instrumentation is an observer, never replacing security decisions.
- [ ] Business idempotency duplicates have separate metrics rather than using nonce metrics.
- [ ] Calculations for replay share, unknown share, and claims per second are documented with denominators/windows.
- [ ] Metric names, units, and Micrometer→Prometheus exported names are verified on a live runtime.

### 25.2. Anti-Replay Guarantee

- [ ] Key ID, timestamp, and nonce are inside the signed canonical request.
- [ ] Full HMAC tags undergo strict decoding/comparison before nonce admission.
- [ ] Server clock freshness window uses clear max past age and future skew.
- [ ] Replay TTL ≥ `A + F + margin` per contract and boundary-tested.
- [ ] Nonce store uses atomic conditional insert + expiry.
- [ ] A single shared authority or proper topology serves all relevant verifier nodes.
- [ ] Key namespace includes trusted version/audience/exact key ID and signed nonce.
- [ ] Redis failover, replica lag, eviction, and early expiry are evaluated.
- [ ] Replay store errors/`UNKNOWN` fail closed; business logic never runs.
- [ ] `REVOKED` keys are denied even with valid MACs and `NEW` nonces.
- [ ] Tenant/action/resource authorization remains separate after authentication.
- [ ] Multi-node/region tests align with actual consistency guarantees.

### 25.3. Metric Cardinality and Privacy

- [ ] `outcome` and `reason` are closed enums.
- [ ] `route` is a server-defined family/template, never a raw URI.
- [ ] Never label with raw nonces, timestamps, signatures, secrets, or key IDs.
- [ ] Never label with arbitrary client/tenant IDs or unauthenticated user inputs.
- [ ] Never use trace IDs or `exception.message` as labels.
- [ ] `Gauge`/histogram bucket configs fit within memory/series budgets.
- [ ] Metrics endpoints have appropriate network/authz protections.
- [ ] Logs/traces carry correlation IDs without storing replayable signed requests.
- [ ] Forensic client drill-downs use privileged audit access and retention policies.
- [ ] No unbounded negative-cache/metrics state created by random key ID floods.

### 25.4. Dashboards, SLOs, and Alerts

- [ ] Dashboard displays `NEW`, `REPLAY`, and `UNKNOWN` counts/rates.
- [ ] Replay share excludes `UNKNOWN` from the **decided** denominator and labels it clearly.
- [ ] Unknown share separately measures replay authority reliability.
- [ ] Store claim duration and inflight metrics use accurate units.
- [ ] HTTP 401/403/5xx, freshness, MAC mismatch, and key policy metrics are displayed separately.
- [ ] Redis evictions, memory, failovers, and connection/replication health have panels.
- [ ] Gateway retry/timeout signals can be correlated with replay spikes.
- [ ] Business idempotency/operation metrics are not conflated with anti-replay.
- [ ] Replay ratio alerts have volume gates and per-route baselines.
- [ ] `UNKNOWN` alerts prioritize fail-closed availability and include runbooks.
- [ ] Missing metrics/scrape failures have separate alerts rather than rendering as "0 replays, all good."
- [ ] Replay spikes are not interpreted as sole proof of attacks/secret compromise.
- [ ] Availability SLOs and anti-replay security guarantees are clearly distinguished.

### 25.5. Code and Test Coverage

- [ ] Exactly one component owns replay claim metrics.
- [ ] Java 17 Micrometer tests use `SimpleMeterRegistry` for `NEW`/`REPLAY`/`UNKNOWN`.
- [ ] Timers measure monotonic elapsed time; never use client timestamps for duration.
- [ ] Inflight gauge is decremented in `finally`.
- [ ] No new meters generated per request raw key/nonce.
- [ ] Metrics recording failures can never create a security bypass.
- [ ] Tests confirm invalid MACs/stale timestamps do not call the replay store.
- [ ] Tests confirm nonce `NEW` then `REPLAY` for the same namespace.
- [ ] Tests confirm `UNKNOWN`/timeouts create no principal and never enter business logic.
- [ ] Tests cover concurrent requests via fake store and real Redis/multi-pod setups.
- [ ] Tests cover TTL bounds and early expiry/eviction/failover behavior.
- [ ] Tests cover gateway signed retries, client new-nonce retries, and business idempotency.
- [ ] Tests verify Spring MVC filter ordering/duplicate registration or WebFlux subscription lifecycle.
- [ ] Tests verify Prometheus metric names, labels, rule expressions, and scrape health.
- [ ] Incident drills never transmit live production secrets or replay sensitive requests.

## 26. Self-Check Questions

1. **What do replay metrics measure?** Nonce claims determined by the authority to be duplicates, alongside related outcomes/health.
2. **Does a valid HMAC alone prevent replays?** No; freshness and shared nonce admission are required.
3. **When is REPLAY recorded?** After passing full MAC/freshness checks, when the store returns an authoritative duplicate.
4. **Does a bad MAC increment the replay counter?** No; the nonce is never claimed.
5. **Is a stale timestamp treated as a replay?** No; that is a freshness rejection.
6. **What does UNKNOWN mean?** No decisive conclusion from the store; must fail closed.
7. **Can UNKNOWN be treated as NEW to preserve availability?** No.
8. **Does NEW mean the order committed?** No, only nonce admission.
9. **Does replay detected mean an attacker has the secret?** No; replaying a captured signed request requires no secret, and retries also create duplicates.
10. **If a secret leaks and an attacker signs fresh nonces, will REPLAY rise?** Not necessarily.
11. **Why not use all 401s as the replay count?** 401s cover many authentication failures.
12. **What is the decided replay share formula?** `REPLAY / (NEW + REPLAY)` over the same scope and window.
13. **Where does UNKNOWN belong in SLIs?** Under authority decision uncertainty; the availability denominator includes `NEW + REPLAY + UNKNOWN`.
14. **What does `rate` return?** Events/second for a cumulative counter.
15. **What does `increase` return?** Estimated counter increments over a window, accounting for resets.
16. **Why do ratios need a volume gate?** Low traffic causes wide percentage swings.
17. **What is metric cardinality?** The number of series produced by metric name + label combinations.
18. **Should nonces be labels?** No; unbounded and carries security/privacy risks.
19. **Should raw URIs be route labels?** No; use server-defined route templates/families.
20. **Should unknown keyIds be Prometheus labels?** No; attackers can generate infinite IDs.
21. **Is Timer `_sum / _count` the p95?** No, that is the mean.
22. **When is `histogram_quantile` valid?** Only when the exporter actually emits histogram buckets.
23. **Can counters reset after restarts?** Yes; PromQL `rate`/`increase` handles resets via scrape history.
24. **Do completely missing metrics mean zero replays?** No; verify scrape and ingestion health.
25. **What is wrong with two pods having local nonce maps?** The same nonce can return `NEW` on both.
26. **What does `SET NX EX` protect?** Atomic conditional insertion and expiry at an appropriate authority.
27. **What can Redis async failover do?** Lose nonce records and produce a false second `NEW`.
28. **What must TTL cover?** Both past-age acceptance and future-skew windows plus a margin.
29. **How does eviction affect replay metrics?** It can allow false `NEW`s without incrementing `REPLAY`.
30. **Can gateway timeouts raise REPLAY?** Yes, if retries reuse the exact signed nonce.
31. **Is a new-nonce retry with the same orderId a nonce replay?** No, though it may duplicate a business operation.
32. **Should instrumentation sit inside controllers?** No; replay-rejected requests are blocked before controllers.
33. **Should reactive WebFlux manually subscribe to the nonce publisher?** No; compose it into the security pipeline.
34. **How can recorders be tested without running Prometheus?** Micrometer `SimpleMeterRegistry`.
35. **What is expected for 100 calls with the same nonce on an atomic authority?** At most one `NEW`; the rest `REPLAY` or `UNKNOWN` depending on real outcomes.
36. **Can store outages cause an authentication bypass?** No; fail closed.
37. **How is a valid HMAC lacking a tenant grant recorded?** Nonce may be `NEW`, with a separate authorization denial metric.
38. **Should a replay spike trigger immediate key revocation?** No; inspect retries, traffic, and compromise indicators per the runbook first.
39. **Does the decision availability SLO prove anti-replay security?** No; false `NEW`s from failover/eviction can still happen.
40. **What is the most important takeaway?** Measure authoritative nonce decisions accurately, never turn observations into permissions, and correlate replay metrics with infrastructure/retries/business layers before drawing conclusions.

## 27. References and Further Reading

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** HMAC foundations and the difference between message integrity and replay detection.
- **RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors.** Known-answer tests for the cryptographic primitive.
- **RFC 9110 — HTTP Semantics.** HTTP request methods, authentication, and error responses.
- **RFC 9112 / RFC 9113 — HTTP/1.1 and HTTP/2.** Proxies, headers, framing, and retry/conversion behavior.
- **RFC 3986 — Uniform Resource Identifier Generic Syntax.** Canonical URI/path/query signing boundaries.
- **Micrometer Reference — Counters, Timers, Gauges, and MeterRegistry.** In-process measurements and lifecycles.
- **Micrometer Prometheus Registry documentation.** Exported metric names, tags, units, and scraping.
- **Prometheus documentation — Querying, rate/increase, histogram_quantile, recording/alerting rules.** Analyzing cumulative counters and alerts.
- **Prometheus best practices — Metric and label naming, instrumentation, alerting.** Cardinality and operational hygiene.
- **Grafana documentation — Dashboards, variables, and alerts.** Visualization and alerting workflows.
- **Redis command reference — SET NX EX, key expiration, eviction, persistence/replication.** Atomic nonce operations and durable failover limits.
- **Spring Security Reference — Servlet Filters and Reactive WebFlux Authentication.** Placing replay instrumentation at the right security boundary.
- **Reactor Reference — Mono/Flux, cancellation, doFinally, Context, and StepVerifier.** Reactive lifecycles and outcome measurement.
- **Java SE 17 — SecureRandom, Clock, Instant, and System.nanoTime.** Random nonce, time, and latency primitives.
- **OWASP API Security, Authentication, and Secrets Management guidance.** Key rotation, replay threat models, audit/log hygiene, and authorization.

## 28. Conclusion

**Replay metrics are not merely an HTTP 401 counter.** They form an explicit observability contract around **atomic nonce claims** after HMAC verification and timestamp freshness: `NEW` for first-time nonce admission, `REPLAY` for confirmed duplicates, and `UNKNOWN` for indeterminate verdicts when the authority fails. All three must be measured separately using low-cardinality labeled counters/timers without leaking secrets, key IDs, nonces, or replayable requests.

A sound dashboard pairs replay share with **decision volume**, unknown share/latency, HTTP error metrics, clock/credential failures, gateway retries, Redis evictions/failovers, and business idempotency. Replay spikes can represent legitimate retries or abuse; low replay counts do not prove the absence of replay gaps. **Never convert `UNKNOWN` to `NEW` to "preserve availability"**: if the nonce authority cannot decide, the system must fail closed as designed.

With Java 17/Micrometer, place instrumentation right at the replay claim boundary, pre-register bounded labels, verify with `SimpleMeterRegistry`/JUnit 5, and run real multi-node/gateway/failover tests. The ultimate goal is having both **trustworthy security evidence** and operational signals to fix root causes without weakening HMAC authentication, authorization, or business integrity.
