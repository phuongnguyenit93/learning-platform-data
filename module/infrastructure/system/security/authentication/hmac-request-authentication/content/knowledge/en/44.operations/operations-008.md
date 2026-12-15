# Handling Replay Spikes: Operational Runbook for Sudden Surges in Replayed HMAC Requests

## 1. Objective, Scope, and Opening Scenario

The **Handling Replay Spikes** lesson belongs to the **Operations** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. This module covers authenticating HTTP requests via **HMAC with a shared secret** over a **canonical request** binding method, URI, headers, or body per signing contract. Beyond signature verification, systems must enforce **timestamps/nonces** against replay, manage key rotation, validate proxy/gateway behavior, and separate **authentication** from **authorization**.

Suppose a dashboard suddenly reports `nonce_replay` spiking from a few dozen to tens of thousands of events in 5 minutes. Many APIs return 401, partners report failed payment calls, SRE sees rising backend p99 latency, and a gateway release just rolled out. This is a **replay spike** demanding investigation, yet it is not sufficient proof that an HMAC secret was compromised: a client SDK might be retrying the **exact same request with the same timestamp, nonce, and signature** after losing a response, or the gateway might be reusing nonces across outbound retries.

In this lesson, a **replay spike** is an abnormal surge in verifications detecting that a nonce was already claimed within the same protocol namespace and verification window. The term must tie to a **concrete measurement unit and verification step**. "Many 401s" is not automatically a replay spike, since 401s can equally stem from bad MACs, revoked keys, expired timestamps, or missing credentials.

After completing this lesson, you will be able to:

1. Define a `nonce_replay` event only when backed by **verified MAC and nonce-state evidence**.
2. Distinguish replay attacks, broken retries, duplicate deliveries, buggy gateway re-signing, clock skew, cache/store inconsistencies, and infrastructure failures.
3. Use dashboards, safe logs, traces, per-hop metrics, and runbooks to triage by impact severity.
4. Handle Redis/nonce store outages **fail-closed** without misreporting them as replays or invalid signatures.
5. Fix SDK retries, request signing, key lifecycles, and business idempotency **without weakening anti-replay**.
6. Write Java/Spring/Redis implementations and concurrency tests proving atomic claim, TTL, namespaces, and time windows.
7. Establish criteria for containment, escalation, recovery, post-fix monitoring, and evidence-backed postmortems.

## 2. Clarifying Terminology Before Acting

### 2.1. What Does HMAC Prove?

A valid HMAC proves that the MAC creator **had access to the corresponding secret** and that the canonical message was not modified after signing, assuming proper contract and algorithm implementation. It **does not** prove the request was sent only once: anyone possessing the full signed request bytes can replay them verbatim for as long as the signature remains valid.

A typical anti-replay design requires the client to send:

```http
POST /partner/orders HTTP/1.1
Host: api.example.test
X-Key-Id: partner-a-k7
X-Timestamp: 1795852800
X-Nonce: 39f6b2e6-84fa-40f5-9bc0-c1a215db6e2b
X-Signature: <HMAC over canonical request and freshness fields>
Content-Type: application/json

{"orderId":"ord-123"}
```

This is an **illustrative** request. A hardcoded timestamp will not stay within a live acceptance window; integration tests must use a fake clock or fresh timestamps. Nonce is a sufficiently collision-resistant random identifier bound into the signed content. Even when formatted like a UUID, SDKs must ensure proper entropy sources, uniqueness scopes, and implementation—never treating UUID syntax alone as an absolute guarantee.

An example canonical contract:

```text
HMAC-REQ-1
<METHOD>
<RAW_PATH>
<RAW_QUERY>
<KEY_ID>
<TIMESTAMP_SECONDS>
<NONCE>
<LOWERCASE_SHA256_OF_EXACT_BODY_BYTES>
```

The server computes the HMAC over canonical bytes **from the actual request received at the verification point**, checks that the credential is active, confirms the timestamp is within the acceptance window, and **atomically claims the nonce** before constructing the authenticated principal.

### 2.2. Going From "Nonce Reused" to "Replay Detected" Requires Evidence

Event classification:

| Event | What Is Known | Should It Be Called Replay? |
|---|---|---|
| Repeated nonce header, **MAC unverified** | Self-declared requester input; key ID could be spoofed | **No.** Merely duplicate claimed nonce; do not attribute to client |
| Bad MAC, same nonce as earlier event | Request may be tampered or forged | **No.** Classify as `invalid_mac` |
| Valid MAC with active credential, valid timestamp, nonce claim returns `false` because key exists | Proof nonce was already claimed in namespace | **Yes**, log `nonce_replay` or `duplicate_signed_attempt` per contract |
| Valid MAC, timestamp outside window, nonce not claimed | Failed freshness due to time | Log `timestamp_window`; **do not infer replay** |
| Redis timeout during claim, outcome unknown | Store might or might not have written | **Do not assert replay.** Log `nonce_store_unavailable`/`indeterminate` |
| Duplicate event from event bus/collector | Two records for one auth decision | **Not** two replayed requests; deduplicate by event ID |
| Two fresh HMAC requests, different nonces, same order | Independent authentication attempts | Not nonce replay; handle via **business idempotency** |

**Warning:** a valid MAC alone does not prove **the legitimate client owner** re-sent the request. An attacker who captured a valid signed request can replay it. Dashboards should read "MAC-verified attempt associated with credential X," never blindly blaming "client X is attacking."

### 2.3. Replay, Retry, and Idempotency Are Three Different Problems

- **Replay attack:** intentionally reusing a signed request/proof to bypass authentication or trigger repeated effects.
- **Transport/application retry:** SDK, proxy, or gateway resending an attempt after timeout/reset/5xx; either broken by keeping the old nonce or protocol-compliant yet still needing idempotency.
- **Business idempotency:** multiple valid requests with different nonces sharing one operation key execute business logic only once per application contract.

For example, `POST /payments` succeeds, yet the response drops. Retrying the exact same nonce gets rejected with `401 nonce_replay`; retrying with a **fresh nonce and fresh HMAC** passes authentication, yet without an `Idempotency-Key` and server-side idempotency, the system risks creating a second payment.

## 3. Standard Processing Flow and Where "Replay Spikes" Arise

```mermaid
flowchart TD
    A["HTTP request reaches verifier"] --> B["Validate header size, route, credential metadata"]
    B --> C{"Credential lookup available?"}
    C -- "No" --> Z["5xx dependency unavailable, fail-closed"]
    C -- "Yes" --> D{"Credential ACTIVE, audience/policy valid?"}
    D -- "No" --> N["401 generic auth failure"]
    D -- "Yes" --> E["Canonicalize actual method/URI/body & verify HMAC"]
    E --> F{"MAC valid?"}
    F -- "No" --> N
    F -- "Yes" --> G{"Timestamp within window?"}
    G -- "No" --> N
    G -- "Yes" --> H["Atomic SET nonce NX with TTL"]
    H --> I{"Claim result"}
    I -- "Already exists" --> R["401 internal nonce_replay"]
    I -- "Store timeout/error" --> Z
    I -- "Claim succeeded" --> J["Create authenticated principal"]
    J --> K{"Authorization"}
    K -- "Insufficient permissions" --> L["403 or policy response"]
    K -- "Authorized" --> M["Business handler + idempotency"]
```

This flow is an **illustrative design contract**, not the only mandatory ordering for every system. Some verifiers check timestamps before computing MAC to shed load; in that case, timestamp rejections **cannot yet be attributed to the client**. Crucially, never infer identity from an unverified `X-Key-Id`, never claim nonces before MAC verification, never fail open, and never grant business permissions solely from a valid MAC.

### 3.1. One Request, Multiple HMAC Hops

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant R as Redis replay store
    participant B as Backend
    C->>G: Request + client HMAC(keyA, nonce C1)
    G->>R: Claim (client-credential, C1)
    R-->>G: Accepted
    G->>G: Verify client, route/rewrite, re-sign gateway HMAC(keyG, nonce G1)
    G->>B: Outbound + gateway HMAC(keyG, G1)
    B->>R: Claim (gateway-credential, G1)
    R-->>B: Accepted
    B-->>G: Response
    G-->>C: Response
```

A gateway may retry when an outbound connection times out. If the gateway reuses **the exact same G1** on a second outbound attempt, the backend reports `nonce_replay` on the **gateway→backend hop** even though the client never replayed anything. Conversely, client ingress retry C1 gets blocked at the gateway and never reaches the backend.

Consequently, every dashboard and runbook must separate **hop, credential kind, and attempt unit**:

| Hop | Secret Checked | Whose Nonce? | Who Can Cause Retries/Duplicates? |
|---|---|---|---|
| `client_to_gateway` | Client shared secret | Client-signed nonce | Client SDK, client mobile network/proxies, request replay |
| `gateway_to_backend` | Internal gateway HMAC secret | Gateway-signer nonce | Gateway retry/re-sign logic, upstream connection pools |
| `service_to_service` | Internal service credential | Service-caller nonce | Message redelivery, service retries, queue consumers |

Never sum `nonce_replay` across all hops and report "client replay count." Track ingress attempts separately from internal outbound attempts. If the backend accepts a gateway-generated `X-Verified-Client` header, that header must be protected by the internal MAC—never trust values supplied directly by Internet clients.

## 4. Common Causes of Replay Spikes

### 4.1. Client Retries the Exact Same Signed Request

Some SDKs construct the HMAC request once and hand it to HTTP retry middleware. On network timeouts, middleware resends identical `X-Timestamp`, `X-Nonce`, and `X-Signature`:

```text
sign(request, nonce=N1) → send attempt 1 → server claimed N1
                              ↘ response lost
retry middleware → send attempt 2 with N1 → 401 nonce_replay
```

**Signs:** spike follows an SDK/retry config release, correlates with 502/504, connection resets, or timeouts; clusters of duplicates on the same route over short intervals. Compare error counts per **verified credential** alongside network signals rather than looking solely at 401s.

**Proper fix:** run signing **inside the retry loop after outbound attempt selection**, generating fresh timestamp/nonce and recomputing MAC over the actual method/raw URI/body sent, while preserving the **business idempotency key** across attempts for that operation. Never disable replay protection to keep broken SDKs working.

### 4.2. Gateway Retries Without Re-Signing Each Outbound Attempt

The gateway verifies the client validly, rewrites the request, re-signs with the gateway secret, and calls the backend. When the backend returns a timeout or connection reset, the gateway resends **the identical outbound HMAC proof**. Because the backend already claimed that nonce on attempt 1, the retry gets blocked.

**Signs:** `nonce_replay` rises primarily on `gateway_to_backend` while ingress verification succeeds; spikes align with gateway releases, backend latency, or pool retries.

**Fix:** ensure outbound canonicalization and nonce generation run on every permitted attempt per re-signing policy, and evaluate whether retrying is safe if the backend may have already executed. Never "keep the old client signature" after the gateway rewrites URIs/bodies. Never conflate replayed gateway keys with compromised client keys.

### 4.3. Nonce Generator Lacks Sufficient Uniqueness

Mistake:

```java
// UNSAFE example: per-second nonce collides under concurrency.
String nonce = Long.toString(System.currentTimeMillis() / 1000);
```

Multiple requests within the same second under the same credential collide. Similar bugs: resetting counters on process restart, fixed RNG seeds, thread-ID-only nonces, mutably cached/reused request objects across parallel workers, or multiple instances generating identical counters without instance prefixes.

**Signs:** spikes occur even without HTTP retries, scale with throughput, and cluster by SDK/runtime version or multi-worker services. Audit client nonce generation using safe fixtures without ever asking partners for plaintext secrets.

**Fix:** generate high-entropy nonces unique within the published namespace/time window (e.g., 128-bit CSPRNG), or use counter schemes guaranteeing cross-process/region uniqueness. Add deterministic unit/concurrency tests and verify parity across dev/staging/prod.

### 4.4. Replay Attacks or Captured Secrets/Requests

A third party may replay signed requests pulled from exposed logs, compromised proxies, or insecure telemetry. The replay guard is doing its job blocking them, yet the spike signals a potential security incident if:

- Valid MACs are replayed from sources/network patterns inconsistent with the legitimate client;
- Traffic targets sensitive routes and fails to match normal retry patterns;
- Indicators point to leaked requests/signatures or compromised credentials;
- A client logs consumed nonces when its legitimate outbound pipeline issued no matching retries.

**Never conclude an attacker from IP, user-agent, or raw key ID alone.** Proxies, NATs, and spoofing distort those signals. Escalate to Security/incident response as evidence builds; never auto-revoke all secrets off a single replay chart.

### 4.5. Clock Skew and Wrong Timestamp Units

Clients sending epoch milliseconds instead of seconds, drifted clocks, or broken NTP normally trigger `timestamp_window`, **not nonce replay**, when classified accurately.

However, clock skew also affects **nonce retention**: if TTL is shorter than the full span of acceptable timestamps, old nonces expire out of the store while requests remain inside the freshness window, defeating anti-replay.

**Keep timestamp rejections separate from duplicate nonces.** When clients retry repeatedly after timestamp rejections, both metrics can rise together, so establish causality via internal reasons and per-hop events.

### 4.6. Misconfigured Namespaces or Inconsistent Verifier State

Dangerous misconfigurations:

- All clients share one global nonce namespace without clear owner/credential scoping → unrelated clients collide needlessly.
- Scope is too narrow (per-node local map) → replays sent to another node succeed, causing **replay bypass** rather than a spike.
- Keying the namespace by raw `X-Key-Id` before MAC verification → attackers can "burn nonces" of other clients.
- Gateway and backend share one namespace without domain separation, risking cross-hop collisions.
- Cross-key rotation: policy expects per-client uniqueness while the store namespaces per credential (or vice versa) without client SDK alignment.
- Redis reconnect changes DB index/cluster key prefix, silently losing existing state.

A spike can result from **over-broadly merged namespaces**; conversely, a sudden drop to zero replays can indicate lost state or broken telemetry. Never assume fewer recorded replays means better security without verifying replay rejection still works.

## 5. Step 0 — Detect and Validate Telemetry Signals

First prove the spike reflects real traffic rather than an observability bug:

1. Identify **which metric** triggered the dashboard/alert and its counting unit: incoming HTTP requests, auth decisions, nonce claims, or security events.
2. Check time window, baseline, minimum sample count, timezone, release markers, and hop scope.
3. Verify the scrape/export pipeline: are exporters up? Is the event bus delivering duplicate `eventId`s? Did `rate()` handle counter resets after restarts properly?
4. Check classification: following a recent deploy, is a Redis timeout misclassified as `nonce_replay`?
5. Check whether the spike hits one region/node, all gateways, or internal backends.
6. Cross-reference HTTP 401/403/429/503/502/504 and client-visible latency; flat 401s do not rule out issues if a proxy swallows or remaps errors.

### 5.1. Essential Metrics

| Metric / Source | Unit | Meaning |
|---|---|---|
| `hmac_auth_decisions_total` by `hop/outcome/reason` | One auth decision | Breaks down success, invalid MAC, replay, dependency error |
| `hmac_nonce_claims_total` by `hop/result` | One atomic claim | `claimed`, `already_exists`, `error`; distinct from auth verdict |
| `hmac_ingress_requests_total` | One ingress request attempt | Denominator for client→gateway load |
| `hmac_gateway_outbound_attempts_total` | Each gateway→backend send | Tracks gateway retries |
| `hmac_timestamp_rejections_total` | One freshness rejection | Separates clock skew from replay |
| `hmac_nonce_store_latency_seconds` | Store I/O duration | Detects Redis latency and timeouts |
| `hmac_nonce_store_errors_total` | Actual store errors | Prevents treating timeouts as duplicates |
| `http_server_requests_seconds` or equivalent | HTTP request latency | Tracks customer impact |
| `http_client_connection_pool_*` | Pool active/pending/timeouts | Pinpoints pool-driven gateway retries |
| `security_auth_event` with `eventId/requestId/hop` | Structured event | Correlates, deduplicates, and enables RBAC credential analysis |
| `hmac_verified_credential_usage` | Successful authenticated credential | Tracks key rotation/revocation |

Metric labels must stay bounded: `hop`, router-allowlisted `route_template`, `region`, `outcome`, `reason`, and `credential_kind`. **Never use** nonces, raw signatures, shared secrets, request IDs, raw paths/queries, or arbitrary client IDs as time-series labels.

With 50,000 clients, per-client analysis belongs in an RBAC-protected event store/aggregator—never slap `clientId` onto every Prometheus metric for dashboard drilldowns.

### 5.2. Illustrative PromQL Queries

Assuming the exporter emits the metrics above:

```promql
# Nonce claims returning already_exists per second over 5m at ingress.
sum(rate(hmac_nonce_claims_total{
  hop="client_to_gateway",result="already_exists"
}[5m]))
```

```promql
# Ratio of nonce replays among categorized auth decisions.
sum(rate(hmac_auth_decisions_total{
  hop="client_to_gateway",reason="nonce_replay"
}[5m]))
/
clamp_min(
  sum(rate(hmac_auth_decisions_total{
    hop="client_to_gateway"
  }[5m])),
  1e-9
)
```

```promql
# Nonce store error rate: never merge into already_exists.
sum(rate(hmac_nonce_store_errors_total[5m]))
```

```promql
# Replays on the gateway→backend hop.
sum(rate(hmac_auth_decisions_total{
  hop="gateway_to_backend",reason="nonce_replay"
}[5m]))
```

**Ratio caveat:** the `all auth decisions` denominator includes invalid MACs, unknown keys, and dependency errors, so the ratio measures **percentage of replay failures among total decisions**, not "x% of authenticated requests were replayed." To estimate replay probability among **MAC-verified claim-eligible candidates**, use a dedicated `eligible_nonce_claims` counter and clearly document pre-claim branches. Never publish KPIs with unexplained denominators.

Avoid concluding from `rate` at very low traffic: one duplicate out of two requests yields 50% yet hardly warrants paging. Alerts need minimum volume thresholds, hourly/daily baselines, sustained duration, and impact weighting.

## 6. Step 1 — Classify Incident Severity and Scope

Classify replay spikes by **business impact and abuse indicators**, not just 401 percentages.

| Response Tier | Illustrative Scenario | Action |
|---|---|---|
| Observe / ticket | Isolated duplicates from staging retries, zero customer impact | Open SDK/QA ticket, confirm cause |
| SRE triage | Notable production replay rise, rising 401s, one partner impacted | Open runbook, engage integration owner |
| Major incident | Multiple tenants/regions impacted, payments blocked, or rising 503s | Incident commander, coordinate SRE/security/business |
| Security incident | Evidence of leaked secrets/requests, forged traffic, or targeted replay | Containment, audits, evaluate revoke/rotate by blast radius |
| Dependency outage | Redis/credential store unavailable, auth failing closed | Restore dependency, communicate availability; do not label replay attack |

Severity labels and quantitative thresholds are set by your organization; this table provides a mental framework. Never blindly "rotate all client keys" for a broken SDK retry, and never delay containment when secret compromise is evidenced.

### 6.1. Assigning Ownership

- **SRE/on-call:** verify metric pipelines, Redis health, gateway pools, deploy/retry configs.
- **Security:** assess request/secret capture, key compromise, attribution, and containment.
- **Client integration/SDK owner:** inspect signing middleware, nonce generators, retry/redirect behavior, and client releases.
- **API/backend owner:** assess operation/idempotency impact and DB/outbox side effects.
- **Incident commander:** coordinate teams, severity, rollback/containment, and partner communications.
- **Support:** supply request IDs and safe re-signing guidance—**never ask partners to send their secret**.

## 7. Step 2 — Separate Root Causes by Hop and Identity Evidence

Suppose a dashboard reports 30,000 `nonce_replay` events:

```text
26,000 at gateway_to_backend: gateway re-sign retries?
 3,000 at client_to_gateway: client SDK retries or replay attack?
 1,000 at service_to_service: queue redelivery/retry?
```

These are **hypothetical** numbers, not data from a live system. Looking only at the grand total might prompt operators to wrongly notify clients "your requests are being replayed" when 26,000 events originated from the gateway itself.

### 7.1. Attribution Levels

| Attribution | What Evidence Exists? | Usage During Spike Triage |
|---|---|---|
| `UNATTRIBUTED` | Key ID/nonce only self-declared; MAC unverified | Aggregate abuse tracking; do not blame a specific client |
| `MAC_VERIFIED_CREDENTIAL` | MAC valid under known credential, may still fail freshness | Link attempted replay to credential for triage; **do not assert actor** |
| `AUTHENTICATED_CLIENT` | MAC, key state, timestamp, and nonce claim all completed | Successful usage, authorization, and business attribution |

**Never treat `X-Key-Id` on an invalid-MAC request as the client principal.** Attackers can spoof key IDs to pollute dashboards or trip another tenant's rate limits. Even events linked after MAC verification must be phrased as "associated with credential," because another party could be replaying a captured request.

### 7.2. Correlating on Event ID, Request ID, and Trace

An internal replay event may carry:

```json
{
  "eventId": "ev-replay-0007",
  "requestId": "req-07ef",
  "observedAt": "2026-11-28T05:05:03.414Z",
  "hop": "client_to_gateway",
  "attribution": "MAC_VERIFIED_CREDENTIAL",
  "verifiedCredentialRef": "cred-a-117",
  "verifiedClientId": null,
  "routeTemplate": "/partner/orders",
  "authDecision": "AUTH_FAILURE",
  "internalReason": "NONCE_REPLAY",
  "nonceClaimResult": "ALREADY_EXISTS",
  "httpStatus": 401,
  "gatewayRelease": "gateway-2026.11.28"
}
```

Never log raw `nonce`, plaintext secrets, received/expected signatures, or full canonical requests containing bodies/PII. `verifiedCredentialRef` here is an internal reference bound via MAC, while `verifiedClientId` remains null because freshness/replay did not complete. To correlate multiple attempts sharing one nonce, use a **keyed HMAC audit token** over the nonce under a separate controlled telemetry key or privacy-safe hash—never reuse authentication keys and never expose those tokens on public dashboards.

### 7.3. Investigating With SQL on the Protected Event Store

Hypothetical PostgreSQL query against a normalized `hmac_auth_event` table with deduplicated events and server-enforced tenant scoping:

```sql
-- Internal SRE/Security: replay breakdown by hop/region/release.
SELECT date_trunc('minute', observed_at) AS minute_utc,
       hop,
       region,
       gateway_release,
       COUNT(*) AS replay_events
FROM hmac_auth_event
WHERE observed_at >= :from_utc
  AND observed_at < :to_utc
  AND internal_reason = 'NONCE_REPLAY'
  AND attribution = 'MAC_VERIFIED_CREDENTIAL'
GROUP BY 1, 2, 3, 4
ORDER BY 1 DESC, replay_events DESC;
```

For partner-facing dashboards, APIs must enforce credential-owner/tenant authorization **server-side**, filter before returning results, and omit unverified events. Never allow clients to pass raw SQL/PromQL or tamper with `clientId` in URLs to view another tenant's data.

## 8. Step 3 — Inspect Redis/Nonce Store Before Changing Retry Logic

A replay spike may simply show the store working **properly** against duplicate nonces. If the store itself is malfunctioning, conclusions change. Check:

1. Is `SET NX` **atomic**? Do all instances within the trust boundary share the same Redis key/namespace?
2. Is TTL aligned with the time window, accounting for future skew allowance and safety margins?
3. Does the key include trusted credential/owner IDs plus audience/hop/domain separation?
4. Is the Redis client hitting timeouts, pool exhaustion, reconnects, cluster failovers/redirections, or queue backlogs?
5. Does `onErrorResume(... -> Mono.just(false))` silently convert a `Redis timeout` into "nonce already used"?
6. Are event consumers/metrics double-counting decisions when reactive pipelines retry/resubscribe?
7. Do DR/regions maintain isolated local nonce stores while traffic spans multiple regions? If so, global anti-replay loses consistency.
8. Did anyone flush the DB, change key prefixes, switch Redis DB indexes, or shrink TTLs to save memory?

**Never delete nonce keys to lower 401 rates.** Doing so lets still-valid requests be replayed, especially when concurrent attempts exist. Never arbitrarily widen the acceptance window without evaluating replay exposure.

### 8.1. Atomic Claim in Redis

Assuming per-credential namespacing:

```text
redisKey = "hmac:nonce:v1:" + credentialId + ":" + nonceToken
SET redisKey "1" NX EX 630
```

Semantics: if absent, create the key with a 630-second TTL and return success; if already present, return false/null depending on client driver without refreshing TTL. This **630-second value is illustrative** and must be derived from your timestamp/clock-skew contract and deployment specifics.

Never use two commands:

```text
GET key
if missing:
    SET key value
```

because two concurrent requests both observe "missing" and both succeed. `SET NX EX` merges the existence check and write into one atomic Redis operation.

### 8.2. Compute TTL From the Acceptance Window Instead of Guessing

Suppose the verifier accepts timestamps when:

```text
now - timestamp <= pastAllowance
timestamp - now <= futureAllowance
```

A request carrying timestamp T can be accepted **earliest** at `T - futureAllowance` and **latest** at `T + pastAllowance`. If the nonce is claimed at the start of that span, retain state for at least:

```text
nonce_ttl >= futureAllowance + pastAllowance + margin
```

Example: `pastAllowance=300 s`, `futureAllowance=300 s`, hypothetical `TTL=630 s` where a 30 s margin covers clock accuracy, rounding, processing/scheduling, and consistency policy. **Do not** treat 630 seconds as a universal default; derive it per API.

If a client sends a timestamp near the future maximum while TTL is only 300 seconds, the nonce expires before the timestamp is rejected—allowing a replayed request to claim it as new and break anti-replay. If storing expiration tied directly to timestamps, compute expiration accurately and ensure consistent clocks/margins across nodes.

### 8.3. Redis Timeouts Do Not Mean "Duplicate Nonce"

A timeout can occur **after Redis wrote the key** yet **before the gateway received the ACK**:

```text
Gateway → Redis: SET NX EX
Redis writes key successfully
Network timeout before response reaches gateway
Gateway cannot tell whether claim succeeded or failed
```

Never log `NONCE_REPLAY` or proceed as `CLAIMED` in this scenario. The system must **fail closed**, return `503/5xx` per error contract, log `NONCE_STORE_UNAVAILABLE/UNKNOWN_RESULT`, and preserve correlation for investigation.

When the client retries, it uses a **fresh timestamp/nonce and re-signs** per policy; if the operation has side effects, business idempotency protects against the backend having already committed before the response dropped. Never delete a potentially claimed nonce to "rescue a request."

## 9. Java/Spring WebFlux Example: Replay Guard Separating Three Outcomes

Below is a `ReactiveStringRedisTemplate` example using a single `NX + TTL` Redis command. It assumes HMAC has **already passed verification**, the credential was resolved from a trusted registry, and the timestamp sits within the acceptance window. **Never** call `claim(...)` directly with unverified key IDs or nonces.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.HexFormat;
import java.util.Objects;

import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import reactor.core.publisher.Mono;

enum ReplayClaimResult {
    CLAIMED,
    ALREADY_EXISTS
}

final class ReplayStoreUnavailableException extends RuntimeException {
    ReplayStoreUnavailableException(Throwable cause) {
        super("Replay store unavailable", cause);
    }
}

final class RedisHmacReplayGuard {
    private final ReactiveStringRedisTemplate redis;
    private final Duration ttl;

    RedisHmacReplayGuard(
            ReactiveStringRedisTemplate redis,
            Duration ttl) {
        this.redis = Objects.requireNonNull(redis);
        if (ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        this.ttl = ttl;
    }

    // credentialId is a verified registry ID, not from an unverified header.
    // Nonce has already passed length/syntax limits.
    Mono<ReplayClaimResult> claim(
            String credentialId,
            String audience,
            String nonce) {
        String key = "hmac:nonce:v1:"
                + safeSegment(credentialId) + ":"
                + safeSegment(audience) + ":"
                + sha256Hex(nonce);

        return redis.opsForValue()
                .setIfAbsent(key, "1", ttl)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException(
                                "Unexpected empty Redis claim result")))
                .map(inserted -> inserted
                        ? ReplayClaimResult.CLAIMED
                        : ReplayClaimResult.ALREADY_EXISTS)
                .onErrorMap(
                        error -> !(error instanceof
                                ReplayStoreUnavailableException),
                        ReplayStoreUnavailableException::new);
    }

    private static String safeSegment(String value) {
        if (value == null || !value.matches("[A-Za-z0-9._-]{1,128}")) {
            throw new IllegalArgumentException(
                    "Invalid trusted namespace segment");
        }
        return value;
    }

    private static String sha256Hex(String value) {
        if (value == null
                || value.length() < 16 || value.length() > 128) {
            throw new IllegalArgumentException("Invalid nonce length");
        }
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(
                    value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(error);
        }
    }
}
```

**Important limitations:**

- This is **illustrative** code for atomic claiming, not a complete HMAC verifier. Production must validate canonical requests, active credentials, timestamps, MACs, body sizes, rate limits, and authorization.
- `setIfAbsent(key, "1", ttl)` represents an atomic `SET NX` with expiration via Spring Data Redis; use an appropriate driver and Redis topology and test real atomicity.
- `ALREADY_EXISTS` should be reported as `NONCE_REPLAY` only once MAC/timestamp/credential policies **have already passed** within the right namespace.
- `Mono.empty()` from a driver must never be treated as success or duplicate; this example maps it to a fail-closed error. Production can separate client protocol errors from dependency unavailability.
- `onErrorMap` above wraps even `IllegalArgumentException` if raised inside the reactive chain; production should classify programming/validation bugs separately from Redis I/O errors so bugs are not masked. None of these exceptions ever allow the request through.
- Hashing the nonce keeps Redis keys bounded and hides raw nonces from key names; it **does not strengthen a weak nonce generator**. If raw nonces must be hidden even from operators reading the Redis keyspace, consider keyed pseudonymization/HMAC with an independent keyspace secret evaluated under your threat model.
- `credentialId` namespaces per credential. If policy mandates uniqueness across key rotation, namespace by **verified owner + audience**, aligned with SDKs and contracts.
- Redis TTL never replaces timestamp checking; timestamps outside the window must still be rejected even with a brand-new nonce.

### 9.1. Handling the Three States in the Authentication Pipeline

Pseudocode:

```text
verify(request):
  credential = registry.lookup(request.keyId)      # trusted lookup
  require credential ACTIVE / audience allowed
  canonical = canonicalize(actualMethod, rawUri, signedHeaders, bodyBytes)
  require constantTimeCompare(
      HMAC(credential.secret, canonical),
      receivedSignature)
  require signedTimestampWithinWindow(now, request.timestamp)

  claimResult = atomicNonceStore.claim(
      credential.id, audience, request.nonce)

  if claimResult == ALREADY_EXISTS:
      record auth_failure(reason=NONCE_REPLAY, attribution=MAC_VERIFIED_CREDENTIAL)
      return 401 AUTHENTICATION_FAILED

  if claimResult == STORE_UNAVAILABLE_OR_UNKNOWN:
      record auth_dependency_error(reason=NONCE_STORE_UNAVAILABLE)
      return 503 SERVICE_UNAVAILABLE

  if claimResult == CLAIMED:
      principal = buildFromVerifiedCredential(credential)
      return authorizationThenHandler(principal, request)
```

Never catch Redis exceptions and turn them into `ALREADY_EXISTS` or `CLAIMED` for simplicity. On `401` authentication failure, `WWW-Authenticate` must use the API's defined HMAC scheme; avoid leaking "nonce already used," key existence, expected MAC, or secrets when the public contract requires generic messages.

### 9.2. Warning on Cancellations and Partially Read Requests

When a request body has not been fully received, do not claim the nonce from headers alone. If the body is part of the canonical request, hash the actual body bytes within memory limits and claim the nonce **only after valid MAC**. If a client disconnects mid-body, do not log `NONCE_REPLAY` without an atomic claim outcome.

If the Redis claim succeeded before the client disconnected ahead of the handler, keeping the nonce reserved is conservative replay protection. **Never delete the nonce so the client can retry the same proof**, because proving the prior request caused zero side effects downstream is difficult.

## 10. Step 4 — Correlate Replay Spikes With Retries and Network Errors

A useful triage matrix:

| Observation | Priority Hypothesis | Required Evidence |
|---|---|---|
| Ingress replays jump right after SDK release | Signer executes outside retry middleware | SDK trace/test fixture, timestamp/nonce lifecycle |
| Backend replays jump after gateway deploy | Gateway reuses signed outbound attempts | Gateway retry/re-sign metrics, hop traces |
| Replays correlate with 502/504/upstream latency | Client/gateway retries on lost responses | HTTP metrics, retry counts, idempotency events |
| Replays scale with throughput, low timeouts | Nonce generator collisions | Concurrency tests, multi-process RNG/state |
| Replays hit one region after failover | Store namespace/replication/routing mismatch | Redis topology, keyspace prefix, node version |
| Replay 401s climb alongside timestamp 401s | Clock skew + retry loops | Verified timestamp histogram, NTP, SDK epoch units |
| Valid-MAC replays mismatch client activity | Potential request capture/credential exposure | Security evidence, trusted client confirmation |
| Replay counter rises while HTTP 401 stays flat | Double emission / metric bug, status mapping | Event ID deduplication, log filters/response path |
| Redis errors and replays rise together | Misclassified store error or two independent faults | Internal reasons, driver outcomes, timeout tests |
| Replays drop abruptly to 0 after restart | Possible lost nonce state or broken telemetry | Synthetic replay test and scrape/Redis health |

Never declare root cause solely because two graphs move together. Establish event order, test hypotheses, and run controlled verifications.

### 10.1. Troubleshooting Client SDKs Without Requesting Secrets

Partner support checklist:

1. Does the SDK generate a **fresh nonce per outbound attempt** or once before entering the retry loop?
2. Does the signer see the **final method and raw URI** (after redirects/URL rewriting)?
3. Do the signed body bytes match the exact bytes transmitted? Does JSON re-serialize on retries?
4. Does the HTTP client retry `POST` requests, under what policy, and how many times?
5. On `401`, does the SDK retry indefinitely with the **same** signature?
6. Is the timestamp sent in seconds while the server expects milliseconds (or vice versa)?
7. Is the nonce generator unique across threads/processes/regions and restarts?
8. Does the business idempotency key stay constant across retries of the same transaction?
9. Does the SDK honor `Retry-After` and exponential backoff for `429/503` per policy?
10. Does keep-alive/HTTP2 multiplexing share mutable header/security contexts across requests?

**Request only test vectors or redacted metadata**—such as request IDs, SDK versions, method/route templates, and authorized server reason codes; never ask partners to send production shared secrets or full raw signatures.

## 11. Step 5 — Choose Containment Without Weakening Anti-Replay

When a replay spike occurs, safe options depend on the verified root cause:

| Verified Root Cause | Appropriate Containment | Forbidden |
|---|---|---|
| SDK retries identical signed request | Disable/reduce unsafe retries, hotfix per-attempt signer, notify owner | Disabling nonce checks, bulk-wiping store |
| Gateway outbound retry reuses nonce | Roll back gateway change / hotfix re-sign, cap retries per idempotency | Forwarding old proof and "allowlisting" at backend |
| Nonce collisions from generator | Halt faulty deployment, fix RNG/counter, roll out SDK | Increasing tolerance for duplicate nonces |
| Redis outage | Restore store, shed load, fail closed 503 | Treating store error as claim success or replay |
| Suspected key/request exposure | Security containment, scope check, revoke/rotate affected credentials | Keeping compromised secret active to avoid 401s |
| Clock skew | Sync NTP/fix epoch format, preserve policy freshness window | Expanding window indefinitely to reduce errors |
| Namespace overlap/collision | Fix key derivation/domain separation with migration plan | Carelessly wiping state causing replay bypass |
| Double-counted metrics | Fix instrumentation / deduplicate event IDs | Claiming "spike resolved" while traffic still fails |

If the API must remain operational during a Redis outage, an **alternative anti-replay mechanism** with equivalent consistency guarantees must be security-reviewed beforehand—never let requests pass unchecked. In most architectures, the default is fail-closed with 503, not "skip nonces for 15 minutes."

### 11.1. Be Careful With Rate Limiting and IP Blocking

Rate limiting by `X-Key-Id` before MAC verification is easy to abuse: an attacker supplies another client's key ID to lock out that client. Pre-authentication layers may only rate-limit by ingress/IP/network/protocol signals per threat model, mindful of NATs/CDNs/proxies.

After MAC verification, limits can apply to the trusted credential/tenant, keeping in mind replayed requests could originate from an attacker holding captured proofs. Do not immediately lock out an entire client for a handful of valid-MAC duplicates. For confirmed abuse, containment policies can disable the credential or route in coordination with owner/security.

### 11.2. When Is Key Rotation Needed?

A replay spike alone **does not prove a secret leaked**; a signed request can be replayed without knowing the secret. If there is evidence of request/secret capture or valid MACs originating from unexplainable sources, open a security incident:

1. Verify trusted control-plane state and affected credential scope.
2. Preserve bounded evidence without copying secrets into tickets.
3. Revoke or suspend compromised credentials per severity/policy.
4. Provision independent secrets/key IDs over authenticated channels.
5. Test old-key rejection and new-key acceptance across all gateways/backends/regions.
6. Ensure key rotation neither bypasses the nonce store nor suffers stale revocation caches.

If the old secret was compromised, do not maintain an old/new overlap solely for availability; follow incident containment rather than routine rotation.

## 12. Step 6 — Handling 401, 403, 429, and 503 Errors

In operations, **public HTTP status** and **internal reason** are distinct layers. APIs normally avoid revealing whether a specific nonce was already used or key state details to avoid creating an oracle.

| Condition | Typical Public Status | Internal Code | Handling |
|---|---:|---|---|
| Bad MAC / unknown / revoked key | 401 | `INVALID_MAC`/`UNKNOWN_KEY`/`REVOKED_KEY` | Check signer/key lifecycle |
| Timestamp outside window | 401 | `TIMESTAMP_WINDOW` | Clock/epoch/contract |
| Valid MAC, nonce already exists | 401 | `NONCE_REPLAY` | Retry/gateway/attack triage |
| Valid MAC, nonce claim fails on Redis error | **503/5xx** | `NONCE_STORE_UNAVAILABLE` | Fail closed, fix infrastructure |
| Valid HMAC, missing resource permission | **403** (or 404 per policy) | `AUTHZ_DENIED` | Check scope/tenant; do not rotate secret |
| Policy rate limit triggered | 429 | `RATE_LIMITED` | Backoff, quota/rate guards |
| Gateway fails getting upstream connection | 502/503/504 by cause | `UPSTREAM_UNAVAILABLE` | Pool/network/backend; do not mislabel replay |
| Oversized body | 413 | `PAYLOAD_TOO_LARGE` | Body-size/streaming policy |

Example generic 401 response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="partner-api"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-2c19

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED",
  "requestId": "req-2c19"
}
```

`HMAC` in the challenge is an API-specific scheme, not universally understood by generic HTTP clients. Document and test the contract. Omitting "nonce already used" from public responses still pairs with accurate **internal logs/metrics** for on-call operators with proper permissions.

**Never return 401 when Redis dies**: that tricks SDKs into assuming signatures/keys are broken, causes partners to rotate keys pointlessly, and blinds availability monitoring. Conversely, never return 503 for invalid MACs just to trigger client retries.

## 13. Step 7 — Fixing Retry Logic While Keeping Business Operations Safe

A clean mental model separates two concepts:

- `request intent`: the business operation desired (e.g., create payment X).
- `HTTP attempt`: one network transmission of that intent, carrying its **own signature/nonce**.

```text
Intent: create-payment(idempotencyKey=PAYMENT-2026-001)
  Attempt 1:
    timestamp=T1, nonce=N1, HMAC1 → server claimed N1
    response may be lost

  Attempt 2 (if retry policy allows):
    timestamp=T2, nonce=N2, HMAC2 → can pass auth
    idempotencyKey=PAYMENT-2026-001 remains unchanged
    business layer checks whether payment already exists
```

Never use HMAC nonces as business idempotency keys: nonces must be fresh per attempt, whereas idempotency keys stay stable across retries of the same logical operation. A payments API may include the idempotency key inside canonical bytes or integrity-protected headers to prevent modification between attempts.

### 13.1. Pseudocode Signer Inside the Retry Boundary

```text
sendWithRetry(intent, policy):
  for attemptNumber in 1..policy.maxAttempts:
      outbound = buildHttpRequestFromIntent(intent)

      # Recompute over the final request for each attempt.
      outbound.timestamp = currentUnixSeconds()
      outbound.nonce = secureUniqueNonce()
      outbound.signature = hmacSign(
          sharedSecret,
          canonicalize(outbound.method,
                       outbound.rawPath,
                       outbound.rawQuery,
                       outbound.signedHeaders,
                       outbound.bodyBytes))

      result = httpSend(outbound)

      if result.isFinalSuccess():
          return result
      if result.status == 401 or result.status == 403:
          return result    # no infinite retries / no key downgrade
      if !policy.mayRetry(result, intent.idempotencyPolicy):
          return result
      backoffWithJitter(attemptNumber)

  return finalFailure
```

This is **pseudocode**, not a full production implementation. `httpSend` can time out after the backend already committed; retry policies must use idempotency/status lookups when operations carry side effects. If an HTTP client follows redirects automatically, the signer must sign the **actual method/raw URI/audience** of the new attempt and never forward signatures to untrusted origins.

### 13.2. Gateway Retries Must Isolate Nonces Per Hop

Once the gateway verifies a client request, it must not arbitrarily transform that request into a different logical operation without authorization/policy. When outbound retries are allowed:

- Generate a fresh nonce/timestamp under the **gateway key** for each attempt.
- Sign over the final rewritten method/raw URI/body.
- Never forward the client's nonce/signature to the backend as gateway proof.
- Protect gateway-asserted `verifiedClient/tenant/audience` claims with internal signatures.
- Retry only when the operation is idempotent or covered by a business idempotency contract.
- Separate `gateway_outbound_attempts` metrics from `client_ingress_attempts` to avoid double-counting.

## 14. Step 8 — Inspect Key Rotation, Revocation, and Algorithms

Replay spikes can coincide with key rotation, though usually with distinct causes. Check:

1. During old/new overlap, did the SDK accidentally reuse the **same nonce** across both credentials?
2. Is the server nonce namespace **per credential** or **per verified client+audience**? Does it match the published policy?
3. Is an old revoked credential still accepted due to stale caches?
4. Does the SDK automatically fall back from a new algorithm to an old algorithm upon receiving 401?
5. Do gateway and backend agree on canonical version, algorithm policy, and key ID/audience at the exact hop?
6. Did the Redis namespace change during key rotation, losing replay visibility within the active window?
7. Are secrets shared across tenants or environments, making replays/collisions harder to classify?

**Crucial rule:** once a key is revoked, the verifier must reject even if the MAC with the old secret is cryptographically valid. Never "try another key" or "accept because the nonce is fresh" to rescue requests. Across `ACTIVE` keys, never carelessly wipe replay state when upgrading algorithms or canonical versions.

### 14.1. Two Namespace Strategies Across Key Rotation

| Namespace | Advantage | Risks / Conditions |
|---|---|---|
| `credentialId + nonce` | Clean separation per key and revocation; avoids cross-credential collisions | Client can reuse the same nonce across old/new keys and claim both |
| `verifiedClientId + audience + nonce` | Enforces uniqueness across a client's credentials | SDK must ensure cross-key nonce uniqueness; identity must come from registry after MAC check |
| `tenantId + audience + nonce` | Protects credential groups in a tenant when policy requires | Broad scope risks collisions across clients in one tenant unless designed upfront |

No single choice fits every service. Security architecture must specify the **unit of uniqueness**, client contract, TTL, storage scaling, key revocation, and multi-region consistency. In all cases, **a raw nonce alone is never an authenticated identity**.

## 15. Step 9 — Verify Recovery With Real Tests

Merely seeing 401s or replay metrics drop is **not sufficient** to declare recovery. Someone might have disabled nonce checks, flushed the Redis keyspace, or broken the exporter, zeroing the charts.

Run **positive and negative canaries** with TEST keys on a production-like path:

```text
Canary A — positive:
  key ACTIVE + valid canonical HMAC + fresh timestamp + fresh nonce
  → authentication succeeds and authorization follows policy

Canary B — replay:
  resend exact signed request from A inside acceptance window
  → 401, internal reason=NONCE_REPLAY, handler does not run a second time

Canary C — invalid MAC:
  sign request validly, then flip one MAC byte
  → 401, internal reason=INVALID_MAC; nonce is not claimed

Canary D — dependency failure:
  Redis unreachable or mock fault injection
  → 503/5xx fail-closed; no principal issued

Canary E — concurrent nonce claim:
  send identical signed request concurrently to two gateway nodes
  → at most one CLAIMED per namespace; other attempts REPLAY

Canary F — rotate/revoke:
  old key revoked, valid old MAC + fresh timestamp/nonce
  → 401; new active key passes if contract-compliant
```

Run canaries in test/staging or on Security-approved **side-effect-free** production probe endpoints. If endpoints produce side effects, use isolated resource/idempotency data and verify zero unintended transactions occur.

### 15.1. Atomic Claim Concurrency Test

An integration test (e.g., JUnit + Testcontainers Redis) can verify:

```java
// Integration test pseudocode: use real Redis or equivalent
// with atomic SET NX semantics and N concurrent tasks.
String credentialId = "cred-test";
String audience = "test-api";
String nonce = "unique-test-nonce-12345678";

List<Mono<ReplayClaimResult>> attempts =
        IntStream.range(0, 50)
                .mapToObj(i -> replayGuard.claim(
                        credentialId, audience, nonce))
                .toList();

List<ReplayClaimResult> results = Flux.merge(attempts)
        .collectList()
        .block(Duration.ofSeconds(5)); // Test code only, never in WebFilter.

long accepted = results.stream()
        .filter(r -> r == ReplayClaimResult.CLAIMED)
        .count();
long duplicates = results.stream()
        .filter(r -> r == ReplayClaimResult.ALREADY_EXISTS)
        .count();

assertEquals(1, accepted);
assertEquals(49, duplicates);
```

This is an illustrative test skeleton, **not a standalone compilable class**; add imports, pre-test Redis namespace cleanup, and fixtures. `block()` belongs strictly in **test harnesses**, never in production reactive filters.

In real clustered/multi-region Redis environments, validate consistency guarantees and failure modes appropriately. Unit testing an in-memory map does not prove atomicity across competing gateway instances.

### 15.2. Negative Test for Nonce TTL

A test must prove state does not expire prematurely:

```text
Given:
  pastAllowance = 300s, futureAllowance = 300s
  ttl = 630s, fake clock
  request timestamp = T, nonce = N

At time T - 300s:
  request A valid in timestamp and MAC → CLAIMED

At time T + 300s (still within window):
  request B identical proof → ALREADY_EXISTS

After end of timestamp window:
  request C identical proof → timestamp rejected
  even if nonce may expire TTL afterward
```

Test inclusive/exclusive boundaries, seconds vs milliseconds rounding, multi-node skew, and Redis TTL behavior. Even when network latency delivers A and B to different nodes at staggered times, the contract guarantee against double business execution for one nonce must hold.

## 16. Step 10 — Incident Closure and Operational Lessons

A replay spike is resolved only when:

1. The **source of the spike** is verified sufficiently to drive action: SDK retry, gateway re-sign, nonce collisions, dependency fault, or security abuse.
2. Replay graphs return to baseline under unchanged metric/hop semantics, not because instrumentation changed.
3. `invalid_mac`, `timestamp_window`, and dependency errors are not misclassified as replays.
4. Positive HMAC canaries, negative replay canaries, and concurrent nonce claims all pass.
5. Redis maintains proper atomicity/TTL/namespaces and fails closed on outages.
6. Client/gateway retries generate fresh nonce/timestamp/signatures per permitted attempt, and business idempotency works.
7. Zero evidence indicates authenticated principals were granted to replayed requests.
8. If keys were revoked, every verifier/region actively rejects old keys; cache policy revisions and DR are confirmed.
9. Error rates, request success rates, backend latency, support tickets, and customer impact remain monitored post-fix.
10. Incident timeline, decisions/approvals, root cause, and preventive actions are documented without attaching secrets.

### 16.1. Auditable Timeline Example

```text
11:00  Alert: replay at gateway_to_backend +600% baseline
11:03  SRE verifies event pipeline and reason mappings are accurate
11:07  Correlates with gateway release and backend timeouts
11:12  Security triage: no evidence of secret compromise
11:18  Canary confirms gateway retry reuses same outbound nonce
11:25  Roll back gateway retry change per approved rollback plan
11:30  Replay and HTTP 401 drop; Redis 503s flat
11:40  Positive/negative HMAC + Redis concurrency canaries PASS
12:05  Stable; open follow-up for per-attempt signing and load tests
```

This is a **hypothetical timeline** for scenario practice—not an SLA, real incident log, or rule always to roll back after a fixed number of minutes.

### 16.2. Questions a Postmortem Should Answer

- Why wasn't the replay spike caught in staging? Did timeout-retry tests simulate the server claiming the nonce while the client lost the response?
- Were there ambiguities in retry middleware, gateway signing stages, or hop semantics?
- Was `nonce_replay` emitted strictly after real MAC validation or from raw nonce headers?
- Were Redis timeouts classified separately, with zero fail-open paths?
- Were TTL, namespaces, and credential caches reviewed against key rotation and region topology?
- Did alerts enforce adequate sample counts, baselines, and customer impact, or cause on-call noise?
- Did client support give safe guidance without requesting secrets or signatures?
- Were compromised-key triggers and Security escalation paths clear?
- Should contract tests be added for HTTP/2, gateway retries, body rewrites, nonce concurrency, and DR failover?

## 17. Acceptance Test Matrix for "Replay Spikes"

| Test ID | Scenario | Passing Evidence |
|---|---|---|
| P01 | Valid HMAC request, fresh nonce, `ACTIVE` key | Authentication succeeds; handler executes per policy |
| P02 | Replay signed request with same nonce inside window | 401 `NONCE_REPLAY`, no new side effects |
| P03 | Bad MAC reusing nonce from P01 | 401 `INVALID_MAC`, no false replay recorded |
| P04 | Spoofed key ID of client B, bad MAC | Not attributed to client B |
| P05 | Expired timestamp with valid MAC | `TIMESTAMP_WINDOW`, not mislabeled `NONCE_REPLAY` |
| P06 | Redis claim command times out / unknown result | 503/5xx, fail-closed, not logged as claim success |
| P07 | Redis returns `false` because nonce already exists | 401 replay, not treated as Redis error |
| P08 | Two gateway nodes concurrently receive identical proof | At most one atomic claim succeeds |
| P09 | Gateway outbound retry keeps old internal nonce | Backend detects replay on exact hop |
| P10 | Gateway outbound retry re-signs valid fresh nonce | HMAC passes if route/idempotency policy allows |
| P11 | SDK retries exact same signed request | Rejected; regression test catches broken SDK |
| P12 | SDK signer runs after retry selection | Fresh nonce/timestamp/HMAC on each permitted attempt |
| P13 | Multi-worker client uses per-second nonces | Test surfaces collisions; generator fixed |
| P14 | Retry `POST` with fresh nonce + same idempotency key | No duplicate business operation created |
| P15 | Same nonce, different credentials (per-key policy) | Outcome matches published namespace |
| P16 | Same nonce, old/new credentials (per-client policy) | Cross-key uniqueness enforced if contract requires |
| P17 | TTL shorter than full freshness interval | Test FAILS; replay acceptance disallowed |
| P18 | TTL covers full window + margin | Replays blocked until timestamp becomes invalid |
| P19 | Redis connection pool exhausted | 503/5xx, never mapped to 401 |
| P20 | Replay metric pipeline double-counts one `eventId` | Aggregator deduplicates and reports accurately |
| P21 | Auth 401 climbs while nonce metric stays flat | Not mislabeled replay; invalid MAC investigated |
| P22 | Replay metric drops to 0 after Redis flush | Canaries verify replay guard is not bypassed |
| P23 | Revoked key with valid old MAC | 401 key state; fresh nonce does not bypass |
| P24 | Stale credential cache on standby/DR | Freshness policy blocks old revoked key |
| P25 | Valid HMAC lacking resource permissions | 403/404, never mixed with replay |
| P26 | HTTP/2 multiplexed requests on one connection | Isolated nonce/principal per request |
| P27 | Proxy alters raw path/body post-signing | MAC fails; never logged as replay if nonce unclaimed |
| P28 | CORS preflight or health route | Dedicated policy; creates no false replay spikes |
| P29 | Alert under tiny sample size | Guardrail avoids paging on 1–2 attempts |
| P30 | Evidence of secret/request exposure | Scoped incident containment; old key denied, new key passes |

### 17.1. Testing a Simulated Client SDK Spike

Fixture:

```text
Client: partner-a, HMAC-SHA256, credential ACTIVE
Route: POST /partner/orders
Business idempotency key: order-2026-test-17

1. Attempt 1:
   nonce=N1, HMAC1, reaches gateway, nonce N1 claimed,
   backend creates order (response to client lost).

2. Attempt 2 (old SDK):
   nonce=N1, same HMAC1.
   Gateway returns 401, reason=NONCE_REPLAY.
   Backend creates no second order.

3. Attempt 3 (fixed SDK):
   nonce=N2, HMAC2 valid canonical, same idempotency key.
   Gateway verification passes; business returns existing order
   instead of creating a duplicate order.

4. Redis outage:
   attempt N3 claim indeterminate.
   System returns 503/5xx, no principal issued.
```

Lesson from fixture: **anti-replay at the authentication layer does not replace idempotency at the business layer**; retry design must satisfy both.

### 17.2. Testing a Gateway Outbound Spike

Second fixture:

```text
Ingress:
  Client sends valid request C1.
  Gateway verifies client → success.

Outbound:
  Gateway signs new request with gateway key, nonce G1.
  Backend receives, claims G1 → success.
  Gateway times out before receiving response.

Bad retry:
  Gateway resends proof G1 → backend NONCE_REPLAY.

Correct protocol retry (if business policy allows):
  Gateway creates nonce G2 and re-signs actual outbound request.
  Backend verifies G2 → authentication succeeds,
  business idempotency prevents duplication.
```

Assert `gateway_to_backend` increments for the outbound hop while `client_to_gateway` does not increment as if the client sent extra requests. If the client also retries ingress, record it as a **separate new attempt** without conflating the two mechanisms.

## 18. Practical Exercise

Exercise architecture:

- Spring Cloud Gateway/WebFlux receives HTTP requests from three clients: `partner-a`, `partner-b`, `partner-c`.
- Canonical HMAC-SHA256 covers method, raw URI/query, key ID, timestamp, nonce, and SHA-256 of body bytes.
- Credential registry holds secrets, active/revoked status, owner, tenant, audience, and policy revision.
- Shared Redis handles atomic nonce claims across multiple gateway nodes.
- Gateway verifies the client, rewrites routes per policy, and re-signs with a dedicated gateway secret before calling the Spring backend.
- Backend verifies gateway HMAC and enforces authorization per verified client/tenant; `POST /partner/payments` supports an idempotency key.

A newly deployed SDK version retries the exact signed request, causing `nonce_replay` charts to surge on both ingress and backend.

**Tasks:**

1. **Define signals:** build a mapping table of `AUTH_SUCCESS`, `INVALID_MAC`, `TIMESTAMP_WINDOW`, `NONCE_REPLAY`, `NONCE_STORE_UNAVAILABLE`, and HTTP 401/403/503 alongside emission points.
2. **Scope metrics:** build metrics/dashboards broken down by `hop`, route template, release, and region. Use only verified credentials for per-client analysis.
3. **Reproduce SDK bug:** sign a request once, send attempt 1 to the gateway simulating a lost response; replay identical nonce/signature. Verify attempt 2 returns `401` replay without calling the handler.
4. **Fix SDK:** move the HMAC signer inside each outbound attempt using fresh CSPRNG nonces. Run 2–3 retries and prove business idempotency blocks duplicate payments.
5. **Reproduce gateway bug:** re-sign an outbound request, time out, then retry the same gateway nonce. Confirm `nonce_replay` climbs on the backend hop without blaming the client.
6. **Fix gateway re-signing:** ensure permitted outbound attempts generate fresh gateway nonce/timestamp/HMAC over the actual URI/body while preserving business idempotency policy.
7. **Test Redis concurrency:** send 50 concurrent requests carrying the same valid HMAC proof across two gateway instances; at most one claim succeeds.
8. **Test Redis outage:** inject timeouts before/after `SET NX`; verify `503/5xx`, no principal granted, and not logged as replay.
9. **Test TTL edge cases:** use a fake clock near future/past boundaries to confirm nonce state persists across the full timestamp acceptance window.
10. **Test key rotation:** run old/new keys active per policy, then revoke old; test namespaces, cache freshness, and rejection of old keys across persistent connections.
11. **Evaluate compromise incident:** simulate signed requests copied from logs; list evidence/criteria Security needs before revoking keys or expanding blast radius.
12. **Write runbook closure:** confirm replays return to baseline, auth/Redis/SDK canaries pass, customer impact drops, and zero fail-open paths exist.

### Self-Assessment Questions

1. Why does a `nonce_replay` event not prove the legitimate client owner resent the request?
2. Why is `X-Key-Id` prior to MAC verification insufficient to blame a client?
3. When HTTP `401`s climb, what causes other than replay must be ruled out?
4. Why do client retries reusing timestamp/nonce/signature create spikes after network timeouts?
5. In gateway-to-backend retries, who must generate the fresh nonce and re-sign?
6. Why is Redis `GET` followed by `SET` inadequate against concurrent replays?
7. Why can a Redis timeout after `SET NX` never be classified definitively as `ALREADY_EXISTS`?
8. How must the TTL formula account for both `pastAllowance` and `futureAllowance`?
9. Why does an existing nonce key not prove malicious client intent?
10. Why are re-enabling revoked keys or wiping the entire nonce store dangerous "fixes" for a spike?
11. Why do retries with fresh nonces still require an idempotency key on `POST /payments`?
12. Why is `403 authorization denied` not a `401 HMAC replay`?
13. When replay metrics drop abruptly to 0 after a deploy, what positive/negative tests are needed?
14. Why should nonce/key ID/raw URI never be used as Prometheus labels?
15. When must an SRE incident escalate to a Security incident considering secret rotation?
16. How do you distinguish a spike on the `client→gateway` hop from the `gateway→backend` hop?
17. What criteria must be met before declaring a replay spike resolved?

**Expected outcome:** learners build an **operational runbook for handling replay spikes** on HMAC authentication systems: accurate detection, triage by hop and attribution level, separating retries/collisions/attacks/Redis faults, maintaining atomic nonce claims and proper TTLs, fixing per-attempt retry signing, preserving business idempotency, classifying 401/403/503 per contract, knowing when containment/rotation is warranted, and verifying recovery with tests rather than disabling anti-replay.
