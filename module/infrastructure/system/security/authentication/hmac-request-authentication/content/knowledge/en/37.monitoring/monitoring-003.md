# Invalid Signature Metrics in HMAC Authentication Monitoring

## 1. Objectives and Scope

In the **Monitoring** chapter, the topic **Invalid Signature Metrics** explains how to measure and diagnose requests with **mismatched HMAC signatures** in production systems. This metric helps detect misconfigured clients, unintended proxy/gateway mutations, canonicalization bugs, deployment incidents, and forged traffic. To be meaningful, the metric must be recorded at the **exact MAC verification step**, use a clear denominator, and never expose authentication material.

This lesson applies to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: both parties use a **shared secret** to sign an HTTP request based on a **canonical request** consisting of the method, URI, selected headers, and/or body. The server verifies the MAC, checks timestamp/nonce against replay, handles key rotation, tests across gateways/proxies, and separates **authentication** from **authorization**. A signature mismatch can stem from many technical causes, yet the mismatched MAC outcome itself is a **directly observable event**; inferring the root cause requires additional evidence.

After this lesson, learners will be able to:

- Precisely define the `signature_mismatch` event and distinguish it from missing/malformed signatures, nonexistent keys, expired timestamps, replayed nonces, and missing permissions.
- Choose counters, finite labels, and the right denominator to compute the invalid signature ratio.
- Instrument Spring Security verifiers with Micrometer without recording shared secrets, signatures, nonces, raw URIs/queries, bodies, or canonical strings.
- Use Prometheus/PromQL to observe volume, ratios, per-route trends, and construct traffic-gated alerts.
- Place metrics correctly in Spring MVC or Spring WebFlux applications; avoid double counting across filters, exception handlers, retries, and gateways.
- Write unit/integration tests verifying counts, cause classification, cardinality, and sensitive-data leakage.
- Systematically investigate metric spikes without disabling HMAC verification.

**Scope note:** the meter names, code snippets, and alert thresholds below are an **illustrative contract**. Actual Prometheus names depend on the registry and naming conventions; inspect the running exporter output in your environment.

## 2. What Does "Invalid Signature" Mean?

Suppose the client signs requests using `HmacSHA256`:

```text
bodyDigest      = SHA256(bodyBytes)
canonicalBytes  = UTF8(canonicalRequest)
expectedTag     = HMAC_SHA256(sharedSecretForKeyId, canonicalBytes)
receivedTag     = Base64Decode(X-Signature)
signatureMatch  = constantTimeEquals(expectedTag, receivedTag)
```

In this lesson, a **signature comparison** is counted when the verifier has obtained an eligible credential/key, constructed canonical bytes, decoded a properly formatted tag, and performed the MAC comparison. The outcomes of that step are:

- `match`: the server-computed MAC **equals** the tag sent by the client.
- `mismatch`: the server-computed MAC **differs** from the tag sent by the client.

`mismatch` alone does not prove a client is attacking. The same symptom can occur if a client uses an old secret, encodes the URI differently, signs the wrong body, a proxy alters a signed header, or the request was genuinely tampered with. Conversely, **not every authentication failure is a signature mismatch**.

### Pre-Recording Classification Table

| Scenario | Valid MAC Comparison Performed? | Signature Metric | Authentication Metric |
| --- | --- | --- | --- |
| Complete HMAC request, MAC matches, timestamp/nonce/key valid | Yes | `match` | `accepted` |
| Complete HMAC request, wrong MAC | Yes | `mismatch` | `rejected / signature_invalid` |
| Missing `X-Signature` | No | Comparison counter not incremented | `rejected / missing_signature` |
| Signature fails Base64 decode or wrong tag length | No | Comparison counter not incremented | `rejected / malformed_signature` |
| `keyId` does not exist in client/tenant scope | No valid key to compute MAC | Not incremented | `rejected / key_not_accepted` |
| Invalid timestamp format or expired window rejected early | Not yet | Not incremented | `rejected / timestamp_invalid` |
| Valid MAC but nonce already used | Yes | `match` | `rejected / nonce_replay` |
| Valid MAC but replay store failed | Yes | `match` | `error / replay_store_unavailable` |
| HMAC authenticated but lacks required authority | Yes | `match` | Authentication `accepted`; authorization `denied` separately |
| Payload exceeds limit before verification | No | Not incremented | `rejected / body_too_large` or corresponding HTTP metric |
| Gateway rejects request before backend | Backend never sees request | Not incremented on backend | Observed separately at gateway |

**Key invariant:** `signature_mismatch` is recorded only when a validly decoded MAC is actually compared against the expected MAC. Do not infer `mismatch` from HTTP `401`, because many other reasons also produce 401.

A system may choose to check timestamps **after** MAC verification; in that case, an expired request still yields a `match/mismatch` outcome. Document pipeline ordering explicitly. Examples and formulas here assume format, key, and freshness checks may reject early; only requests actually reaching the comparison step enter the MAC comparison denominator.

## 3. Data and Measurement Points in the Pipeline

Conceptual flow:

```mermaid
flowchart TD
    R["HTTP request"] --> V{"Headers, body format/size valid?"}
    V -->|No| F["Auth failure: malformed/missing"]
    V -->|Yes| T{"Timestamp within window?"}
    T -->|No| FT["Auth failure: timestamp_invalid"]
    T -->|Yes| K{"Key valid for client/tenant and active?"}
    K -->|No| FK["Auth failure: key_not_accepted"]
    K -->|Yes| C["Canonicalize method, URI, signed headers, body"]
    C --> H["Compute expected HMAC and compare"]
    H --> M{"MAC match?"}
    M -->|No| MM["Counter result=mismatch + auth rejected"]
    M -->|Yes| CM["Counter result=match"]
    CM --> N{"Fresh nonce in shared replay store?"}
    N -->|Replay| FR["Auth failure: nonce_replay"]
    N -->|Store error| FS["Auth error: replay_store_unavailable"]
    N -->|New| A["Authenticated principal"]
    A --> Z{"Authorization passes?"}
    Z -->|No| D["Authorization denied / 403"]
    Z -->|Yes| B["Handler executes business logic"]
```

In this example, the `format`, `timestamp`, and `key` branches do not increment the signature comparison counter; the `HMAC match/mismatch` branch increments **exacty once** per comparison performed. If a request has a valid MAC but is replayed, the `match` counter still increments because the MAC genuinely matched, while the authentication result remains `rejected`. That is why **two metric layers** are required instead of using a single 401 counter to infer signature failure rates.

Do not use `clientId` from an unverified header to attach identity to metrics or grant access. When multi-client/multi-tenant authentication is needed, the verifier must look up credentials by server-side scope, verify the MAC, and only then grant the principal and authorities. `key rotation` may permit `VERIFY_ONLY` keys during a grace period; revoked keys must be rejected before granting authentication.

## 4. Metric Design: Counters, Denominators, and Labels

To decouple **signature comparison** from **authentication outcomes**, three meter families can be used:

| Suggested Meter (Micrometer) | Type | Finite Labels | Meaning |
| --- | --- | --- | --- |
| `hmac.signature.verifications` | Counter | `route`, `result=match/mismatch` | Number of actual HMAC comparisons; denominator for invalid signature ratio. |
| `hmac.authentication.requests` | Counter | `route`, `outcome`, `reason` | Overall authentication outcomes, including failures before MAC comparison. |
| `hmac.authentication.duration` | Timer | `route`, `outcome` | Authentication processing latency; scope must be defined consistently. |

A system may add:

- `hmac.replay.store.errors` to track nonce store failures that cause fail-closed behavior.
- `hmac.canonicalization.errors` for unsupported input formats/contract versions, without putting arbitrary client-sent values into labels.
- Gateway metrics for requests rejected by WAF/rate limiting and TLS/upstream timings, **unmixed** with requests reaching the backend verifier.
- `http.server.requests`/HTTP server metrics to observe 401, 403, 5xx, and overall traffic, without using them in place of MAC comparison results.

The name `hmac.signature.verifications` is typically normalized by the Micrometer Prometheus registry into a time series like `hmac_signature_verifications_total`. Depending on exporter versions and naming conventions, inspect `/actuator/prometheus` in practice before authoring dashboards/alerts.

### The Denominator Must Be Tightly Defined

Let:

```text
M = number of HMAC comparisons resulting in mismatch
S = number of HMAC comparisons resulting in match

signature_mismatch_ratio = M / (M + S)
```

If over 5 minutes there are 1,400 `match` comparisons and 100 `mismatch` comparisons, the ratio = `100 / 1,500 = 6.67%`. Suppose 200 other requests lacked headers or had nonexistent keys; they **do not belong in this denominator** because no valid MAC comparison occurred.

Alongside the ratio, also track:

- **Mismatch volume:** count of mismatched MAC comparisons per minute / 5 minutes.
- **Authentication rejection ratio:** total rejected attempts divided by total attempts entering the authentication path, broken down by reason.
- **Authorization denied:** authenticated requests lacking permissions, separated from mismatch.
- **HTTP status distribution:** 401/403/429/5xx; helps detect gateway rejections or infrastructure failures before the verifier.
- **Request throughput:** if total requests drop near 0, mismatch ratios fluctuate wildly and should not trigger alerts based on percentage alone.

Do not use total HTTP 401 count as `M`: 401s can stem from expired timestamps, nonce replays, nonexistent credentials, or malformed signatures.

### Labels Must Belong to Small, Server-Controlled Sets

Reasonable labels example:

```text
route   = partner_orders_create | partner_balance_read
result  = match | mismatch
outcome = accepted | rejected | error
reason  = none | signature_invalid | missing_signature |
          malformed_signature | timestamp_invalid |
          key_not_accepted | nonce_replay |
          replay_store_unavailable | body_too_large
```

`route` should be an **internal route ID or template**, not a raw URI `/orders/12345?token=...`. `reason` must be an application enum, never a copied exception message. `canonical_version` should only be labeled if values belong to a small, finite list of server-supported versions.

Labels **to avoid**: shared secrets, full signatures, expected MACs, nonces, raw timestamps, raw queries/bodies/body hashes, high-cardinality `clientId`/`tenantId`/`keyId`, request IDs, `Forwarded` values, or arbitrary IP addresses. Even when not directly a "secret," they can leak metadata, enable request correlation, or explode time-series counts.

## 5. Micrometer Implementation Example in Spring Boot

This example uses Java 17+, Spring Boot with Micrometer, and a configured `MeterRegistry`. `HmacTelemetry` is an **application-written component**, not a built-in Spring Security HMAC API.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

enum RouteId {
    PARTNER_ORDERS("partner_orders_create"),
    PARTNER_BALANCE("partner_balance_read");

    private final String tag;
    RouteId(String tag) { this.tag = tag; }
    String tag() { return tag; }
}

enum SignatureResult {
    MATCH("match"),
    MISMATCH("mismatch");

    private final String tag;
    SignatureResult(String tag) { this.tag = tag; }
    String tag() { return tag; }
}

enum AuthenticationOutcome {
    ACCEPTED("accepted"),
    REJECTED("rejected"),
    ERROR("error");

    private final String tag;
    AuthenticationOutcome(String tag) { this.tag = tag; }
    String tag() { return tag; }
}

enum AuthenticationReason {
    NONE("none"),
    SIGNATURE_INVALID("signature_invalid"),
    MISSING_SIGNATURE("missing_signature"),
    MALFORMED_SIGNATURE("malformed_signature"),
    TIMESTAMP_INVALID("timestamp_invalid"),
    KEY_NOT_ACCEPTED("key_not_accepted"),
    NONCE_REPLAY("nonce_replay"),
    REPLAY_STORE_UNAVAILABLE("replay_store_unavailable"),
    BODY_TOO_LARGE("body_too_large");

    private final String tag;
    AuthenticationReason(String tag) { this.tag = tag; }
    String tag() { return tag; }
}

final class HmacTelemetry {
    private final MeterRegistry registry;

    HmacTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    void compared(RouteId route, SignatureResult result) {
        Counter.builder("hmac.signature.verifications")
            .description("Number of HMAC tag comparisons")
            .tag("route", route.tag())
            .tag("result", result.tag())
            .register(registry)
            .increment();
    }

    void authenticationFinished(
            RouteId route,
            AuthenticationOutcome outcome,
            AuthenticationReason reason) {

        Counter.builder("hmac.authentication.requests")
            .description("Completed HMAC authentication attempts")
            .tag("route", route.tag())
            .tag("outcome", outcome.tag())
            .tag("reason", reason.tag())
            .register(registry)
            .increment();
    }
}
```

The code intentionally accepts `RouteId` and `SignatureResult` enums, **never raw strings from headers** as tags. The registry caches meters by name/tags, so repeated `register` calls with identical tags retrieve the same meter; at high traffic, counters for all finite combinations can be pre-registered/cached to cut lookup overhead. Ensure `NONE` is only used when authentication succeeds; errors/rejections must carry their appropriate enum reason by convention.

If the system spans multiple services or deployments, `application`/`environment`/`region` tags can be attached via observability configuration; keep their scope controlled. Environment or instance names are infrastructure metadata, not client-provided values.

### 5.1. Recording Exactly Once at the HMAC Comparison

Conceptual verifier example; `lookupCredential`, `canonicalize`, `decodeSignature`, `reserveNonce`, and `authenticatedClient` are application-implemented APIs:

```java
Authentication authenticate(
        SignedHttpRequest request,
        RouteId route) {

    // Parse, enforce size limits, and verify timestamp/key first.
    // Do not record signature comparison if there is no valid MAC
    // to compare.
    Credential key = lookupCredential(request);
    byte[] receivedTag = decodeSignature(request.signature());

    // HmacSHA256 -> 32 bytes. Wrong length/format is
    // MALFORMED_SIGNATURE, distinct from SIGNATURE_INVALID.
    if (receivedTag.length != 32) {
        telemetry.authenticationFinished(route,
            AuthenticationOutcome.REJECTED,
            AuthenticationReason.MALFORMED_SIGNATURE);
        throw new BadCredentialsException("Invalid HMAC request");
    }

    byte[] canonical = canonicalize(request);
    byte[] expectedTag = computeHmacSha256(key.secret(), canonical);

    // Compare bytes with a suitable primitive to limit timing leaks.
    boolean match = MessageDigest.isEqual(expectedTag, receivedTag);

    telemetry.compared(route, match
        ? SignatureResult.MATCH
        : SignatureResult.MISMATCH);

    if (!match) {
        telemetry.authenticationFinished(route,
            AuthenticationOutcome.REJECTED,
            AuthenticationReason.SIGNATURE_INVALID);
        throw new BadCredentialsException("Invalid HMAC request");
    }

    // Check nonce atomically in the shared replay store.
    // If replay -> REJECTED/NONCE_REPLAY;
    // if store error -> ERROR/REPLAY_STORE_UNAVAILABLE,
    // fail closed, do not turn infra failures into bad signatures.
    reserveNonce(request, key);

    telemetry.authenticationFinished(route,
        AuthenticationOutcome.ACCEPTED,
        AuthenticationReason.NONE);

    return authenticatedClient(key);
}
```

This snippet illustrates **metric placement** and cannot run standalone. Production code must account for every failure path accurately, preventing unhandled exceptions from omitting `authentication.requests` or recording success prematurely. A clean design typically:

- Has the verifier return a typed result such as `Success`, `Rejected`, or `InfrastructureError`; **a single orchestrator layer** calls `authenticationFinished` once on the terminal branch.
- Records `compared` for MAC comparison exactly once right where the comparison result is known, never repeating it in `AuthenticationEntryPoint`, `AccessDeniedHandler`, or controllers.
- Lets Spring Security translate `AuthenticationException` to 401; `IOException` or Redis timeouts must map to infrastructure errors per contract and fail closed.
- Creates the authenticated state only after MAC match, valid freshness/nonce, and accepted key state. Authorities come from server-side sources, and authorization runs independently.

### 5.2. Protecting Verification Itself

Accurate metrics do not substitute for security:

- Use the secret bound to `keyId` and the right client/tenant; never iterate through every tenant's secrets looking for a matching MAC.
- Use `Mac.getInstance("HmacSHA256")` or the contract-specified algorithm, hash the body **over raw bytes**, and build canonical URIs/headers consistently with the client.
- Decode Base64/hex strictly per grammar; formatting errors do not count as `mismatch` under this lesson's definition.
- Use constant-time byte comparisons such as `MessageDigest.isEqual` for fixed-length tags, avoiding custom loops that return early on the first differing byte.
- Both timestamp and nonce must be inside the signed string; nonces must be recorded atomically in a shared store with a TTL covering the time window.
- A valid signature lacking `orders:write` is **authorization denied**, not `signature_invalid`.

## 6. Prometheus and PromQL: Checking Volume and Ratio

Suppose the registry exports these counters:

```text
hmac_signature_verifications_total{
  route="partner_orders_create",
  result="match"
} 1400

hmac_signature_verifications_total{
  route="partner_orders_create",
  result="mismatch"
} 100
```

These numbers are example data, not from a live environment.

### 6.1. Mismatch Count Over 5 Minutes

```promql
sum by (route) (
  increase(hmac_signature_verifications_total{result="mismatch"}[5m])
)
```

`increase` suits counters, handles resets detectable by Prometheus, and returns the window increment. For per-second rates on dashboards, use `rate(...[5m])`.

### 6.2. Mismatch Ratio Among MAC Comparisons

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

`0.001` only prevents division by zero in this illustrative query. On routes with almost no traffic, ratios remain misleading; dashboards should display `M+S` alongside the ratio and apply an "insufficient data" rule to avoid drawing conclusions from tiny samples.

Depending on goals, you can compute a system-wide ratio instead of per-route. However, if two routes have vastly different traffic volumes, an aggregate ratio can mask severe failures on one route. Monitor both per-route ratios and overall volume together.

### 6.3. Alerting with Minimum Traffic Conditions

Example firing an alert when the mismatch ratio exceeds **5%** over 5 minutes **and** more than **100 MAC comparisons** occurred in the window; requiring the condition to hold for 10 minutes in the alerting rule:

```promql
(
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
) > 0.05
and on (route)
(
  sum by (route) (
    increase(hmac_signature_verifications_total[5m])
  ) > 100
)
```

In Prometheus Alertmanager/Prometheus rules, set `for: 10m` on this expression when policy aims to suppress transient spikes. This is **not an SLO or mandatory threshold for every service**. Choose thresholds based on per-route baselines, risk level, expected client errors, retry traffic, peak hours, and operational cost.

For low-volume routes, a single bad signature can make the ratio 100%; instead of paging high severity on ratio, use count thresholds over longer windows or rely on audit investigation.

### 6.4. Comparing Against Other Error Types

```promql
sum by (route, reason) (
  rate(hmac_authentication_requests_total{outcome="rejected"}[5m])
)
```

This query separates `signature_invalid`, `timestamp_invalid`, `nonce_replay`, `key_not_accepted`, and other failures. If `signature_invalid` rises alongside `key_not_accepted` after rotation, clients are more likely using old keys/secrets; if `signature_invalid` rises right after a gateway path rewrite, inspect canonicalization.

However, **correlation does not prove causation**. A mismatch alone cannot automatically be blamed on "the proxy modified the URI": a bad MAC simply tells the verifier that the tag/bytes/key tuple did not match.

## 7. What Questions Must Dashboards Answer?

A compact yet practical dashboard typically covers these panels:

| Panel | Data | Operational Question |
| --- | --- | --- |
| Signature comparison rate | `match` and `mismatch`/sec | Is the verifier active and how is traffic changing? |
| Signature mismatch ratio | `mismatch / (match + mismatch)` by route | Which routes have MAC mismatch rates above baseline? |
| Authentication failure reasons | `missing_signature`, `malformed_signature`, `key_not_accepted`, `timestamp_invalid`, `nonce_replay` | Are bad signatures the main error source or something else? |
| HTTP status split | 401, 403, 429, 5xx | Are there authorization/gateway or infra issues outside MAC verification? |
| Verifier latency | p50/p95/p99 by route or finite stage | Are key lookups/body hashing/replay store slowing auth? |
| Key rotation health | Usage of `VERIFY_ONLY`/`REVOKED` keys by finite cohort | Are there signs of unsynchronized new key rollouts? |
| Replay store health | Error rate, latency, timeouts | Are we losing anti-replay capability or triggering fail-closed? |
| Gateway/backend comparison | Request counts per layer with matching scope | How many requests are blocked at the gateway before reaching the verifier? |
| Deployment annotations | Deploy times for gateway/client/backend/canonical contract | Does the spike align with a change timestamp? |

You do not need a dashboard with hundreds of metrics to spot HMAC issues. **Clean denominators, measurement boundaries, and reliable labels** matter far more than panel count.

### Alerts That Should Be Separated

- **Signature mismatch spike:** ratio/volume rises with sufficient sample size; prioritize investigating canonicalization, client signers, release regressions, or forged traffic.
- **Replay attack/race:** `nonce_replay` rises; inspect retry policies, atomicity, shared stores, and attack indicators.
- **Replay store unavailable:** infrastructure failure risking anti-replay integrity; requires a dedicated alert, often high priority because policy fails closed.
- **Timestamp skew:** high `timestamp_invalid`; inspect NTP/clocks, gateway latency, and timestamp formats.
- **Key rotation anomaly:** rising `key_not_accepted` after cutover; inspect credential lifecycle and client/tenant mappings.
- **Authorization denial:** rising 403s after permission policy changes; do not call this "bad HMAC."

Do not create a blanket alert for all 4xxs labeled "signature attack," as it obscures operational outages or permission misconfigurations.

## 8. Placing Metrics Properly in Spring MVC and WebFlux

### 8.1. Spring MVC / Servlet

In Spring MVC, a custom HMAC filter typically sits in `SecurityFilterChain` ahead of `AuthorizationFilter`. It can use `OncePerRequestFilter` to perform verification, or delegate to a dedicated `AuthenticationManager`/`AuthenticationProvider`.

Place the MAC comparison metric in the verifier, where the comparison result is actually known. `ExceptionTranslationFilter` can convert `BadCredentialsException` into 401 if the custom filter runs downstream of it; if the filter runs earlier, the application must call `AuthenticationEntryPoint` or an appropriate failure handler directly. **The HTTP response rendering point is not ideal for recomputing signature metrics**, because exception handlers only know the request failed, not reliably whether it was a MAC mismatch.

Watch filter registration: a `Filter` bean auto-registered by Spring Boot in the Servlet container **and** added via `http.addFilterBefore(...)` into the security chain can execute in unintended positions. If the same request is verified twice, metrics double-count and nonces can be flagged as replays. Integration tests must detect double registration and check real filter ordering.

### 8.2. Spring WebFlux / Reactive

In WebFlux, the verifier is typically called from `AuthenticationWebFilter` with a `ReactiveAuthenticationManager`, or a custom `WebFilter`. Authentication lives in Reactor Context; never rely on ThreadLocal `SecurityContextHolder` as the identity source in reactive pipelines.

Notes:

- A `Mono`/`Flux` can be re-subscribed if code accidentally duplicates subscriptions, retries, or misuses operators. A metric `increment()` inside a re-subscribed path can fire multiple times for one logical request.
- Measure at **a single executed verification result**, clearly defining "attempt" and avoiding recording across filter, reactive manager, and error handler simultaneously.
- When bodies are part of the canonical request, `Flux<DataBuffer>` must be read in a bounded manner; caching/decorators must pass exact bytes downstream and release pooled buffers properly.
- Never use `block()` to wait on Redis key/replay stores on the event loop. Measure latency with reactive APIs, handle failures/cancellations, and do not turn timeouts into signature mismatches.
- If a request is cancelled before MAC comparison, **do not** emit a fake mismatch event; maintain a separate cancellation metric if needed.

### 8.3. Gateway Verify and Backend Verify

When both gateway and backend run HMAC verifiers, a single request may have its MAC compared twice. Do not sum `mismatch` across both layers and call it "requests with bad signatures" if the definition intends unique requests.

Instead:

- Define meters at the **authoritative verifier point** for the application and maintain independent supplementary gateway metrics.
- Or split by a `verifier_location=edge/app` label (finite values from config), computing ratios per verification point rather than summing into one denominator.
- If the gateway only terminates TLS and forwards requests while the backend verifies, the backend is the source of signature comparison metrics; 401s emitted at the gateway do not belong in that metric.

If the gateway verifies HMAC and passes a verified principal to the backend, the backend must authenticate the gateway and its assertion across the trust boundary; backend authorization denials must not count as gateway signature mismatches.

## 9. Why Do Signature Mismatches Spike After Proxy Changes?

HMAC depends on **exact signed inputs**. Common transformations inside reverse proxies/API gateways include:

| Transformation | Impact When Field Is in Canonical Request | Safe Investigation Method |
| --- | --- | --- |
| Strip/add prefix: `/public/api` → `/api` | Backend raw path differs from client-signed path. | Compare route/rewrite configs and synthetic golden test vectors. |
| Decode/encode `%2F`, `+`, `%20` | Path/query bytes diverge from contract. | Test fixed URIs through the gateway, verify canonical output on dummy fixtures. |
| Reorder query or alter duplicate params | Query string differs from string client signed. | Test query ordering, duplicate params, and sorting rules. |
| Rewrite `Host` or scheme after TLS termination | Signed header/scheme/authority may change. | Check trusted host mappings, `Forwarded`, and `X-Forwarded-*` policies. |
| Alter `Content-Type` or signed header whitespace | Canonical headers differ downstream of proxy. | Check header normalization contract, test substitutions in staging/dummy env. |
| Compress/decompress or re-serialize JSON | Body SHA-256 differs. | Test raw bytes, gzip, charsets, and semantically identical JSON with different formatting. |
| Unsynchronized key rotation with signer | Server selects a different key or key is inactive. | Check server-side credential state; never print secrets/keys to logs. |
| Change canonical request algorithm/version | Signer and verifier compute over different strings. | Compare golden vectors and allowlisted rollout versions. |

**Do not automatically conclude "the proxy broke signatures" solely from mismatch metrics.** Correlate rollout timing, which routes spiked, signing versions, and tests with known-good signatures. To debug safely, use **dummy** requests and **test** shared secrets instead of enabling logging of full canonical strings/headers/bodies in production.

### Forwarded Headers Are Controlled Inputs

`Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Original-URI` help backends reconstruct public URLs, yet clients can also send these headers. Gateways must strip/overwrite untrusted values, and backends must only consume metadata from authenticated proxies. Otherwise, using forwarded headers as canonical inputs creates interpretation discrepancies or bypasses. Never attach raw forwarded headers to metric labels.

## 10. Metrics and Secret Protection: Never Trade Off Observability

Never log or label:

- Shared secrets, `Mac` keys, TLS private keys, bearer tokens, or secrets manager read outputs.
- Full `X-Signature`, expected tags, canonical requests, signing strings, and body bytes.
- Raw URIs/queries, JSON payloads, `X-Nonce`, raw timestamps, or high-cardinality/metadata-leaking `X-Key-Id`/`X-Client-Id`.
- Arbitrary exception messages, since libraries may embed request values or credentials in messages.
- Uncontrolled client IPs/User-Agents/forwarded headers as labels.

You can use **safe log events** carrying a trusted `request_id`, route ID, outcome/reason enum, and latency to investigate individual requests. Metrics should use low-cardinality labels; request IDs can appear in tracing exemplars when tracing policy permits, but must never become Prometheus time-series labels.

Some engineers want to log hashes of secrets or bodies to diagnose mismatches. Secret hashes **must not be treated as safe to log by default**; hashes of small bodies can be guessed from candidate payloads. When debugging cryptography, use golden vectors and dummy request fixtures in controlled environments.

`TLS termination` does not make data safe to log either: the gateway sees plaintext HTTP after decrypting TLS. Logging policies must cover Spring Security, Spring MVC/WebFlux, NGINX/Envoy access logs, APMs, HTTP wiretaps, and collectors.

## 11. Testing Meters with Micrometer and Integration Tests

### 11.1. Unit Testing with `SimpleMeterRegistry`

With Micrometer and JUnit 5, instantiate an in-memory registry:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

final class HmacTelemetryTest {

    @Test
    void countsComparedTagsWithoutPerRequestLabels() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            HmacTelemetry telemetry = new HmacTelemetry(registry);

            telemetry.compared(
                RouteId.PARTNER_ORDERS, SignatureResult.MATCH);
            telemetry.compared(
                RouteId.PARTNER_ORDERS, SignatureResult.MISMATCH);
            telemetry.compared(
                RouteId.PARTNER_ORDERS, SignatureResult.MISMATCH);

            double matches = registry.get(
                    "hmac.signature.verifications")
                .tags("route", "partner_orders_create",
                      "result", "match")
                .counter()
                .count();

            double mismatches = registry.get(
                    "hmac.signature.verifications")
                .tags("route", "partner_orders_create",
                      "result", "mismatch")
                .counter()
                .count();

            assertThat(matches).isEqualTo(1.0);
            assertThat(mismatches).isEqualTo(2.0);

            registry.getMeters().forEach(meter -> {
                assertThat(meter.getId().getTags())
                    .allSatisfy(tag -> assertThat(tag.getKey())
                        .isIn("route", "result"));
            });
        }
    }
}
```

This test only proves that the `HmacTelemetry.compared` API works and that meter labels **created in that test** stay within the allowlist. It does not prove the HMAC filter runs once, does not catch secrets in other meters, and does not replace integration tests.

### 11.2. Integration Testing Against a Failure Matrix

| Input / Scenario | MAC Comparison Metric | Authentication Metric | HTTP/Handler |
| --- | --- | --- | --- |
| Valid HMAC, fresh nonce, proper permissions | `match +1` | `accepted +1` | 2xx/handler executes |
| Modify one body byte **after signing** | `mismatch +1` | `rejected/signature_invalid +1` | 401, handler does not run |
| Modify signed URI/header after signing | `mismatch +1` if reaching same verifier | `rejected/signature_invalid +1` | 401 |
| Omit signature entirely | No increment | `rejected/missing_signature +1` | 401 |
| Malformed Base64 signature | No increment | `rejected/malformed_signature +1` | 401 |
| Unrecognized key ID | No increment | `rejected/key_not_accepted +1` | 401 |
| Expired timestamp, verifier checks early | No increment | `rejected/timestamp_invalid +1` | 401 |
| Valid HMAC, nonce used a second time | `match +1` | `rejected/nonce_replay +1` | 401 |
| Valid HMAC, replay store timeout | `match +1` | `error/replay_store_unavailable +1` | fail closed |
| Valid HMAC, missing `orders:write` | `match +1` | `accepted +1`; authorization denied separately | 403 |
| Request blocked by gateway before backend | No increment on backend | No increment on backend | Per gateway policy |
| Body too large and blocked before MAC | No increment | `rejected/body_too_large` per policy | 413 |

In the "modified body" test, the signer must sign the **original body** and then transmit the **altered body**. If tests use the production verifier to generate signatures, a shared bug between signer and verifier can produce a false green; use an independent signer fixture and golden test vectors.

To confirm no double counting, snapshot `SimpleMeterRegistry` or the test `MeterRegistry` before/after **a single request** and assert a delta of exactly one on the relevant metric. Tests must enable the real `SecurityFilterChain`/`SecurityWebFilterChain`:

- Spring MVC: use `MockMvc` with security filters or HTTP integration tests; catch double filter registration in the Servlet container.
- Spring WebFlux: use `WebTestClient.bindToApplicationContext(...).apply(springSecurity())` or a real server; standalone `bindToController` does not verify the security chain.
- Gateway: run HTTP tests through a real proxy when the signing contract involves paths/queries/headers/bodies that proxies may transform.

### 11.3. Checking Cardinality and Data Leakage

Inject **dummy canary values** into test HMAC client IDs, nonces, URI queries, bodies, signatures, and secrets, then inspect all meter IDs:

```java
String unsafeCanary = "TEST_SECRET_DO_NOT_EXPORT_62D8";

for (var meter : registry.getMeters()) {
    assertThat(meter.getId().getName())
        .doesNotContain(unsafeCanary);

    meter.getId().getTags().forEach(tag -> {
        assertThat(tag.getKey()).doesNotContain(unsafeCanary);
        assertThat(tag.getValue()).doesNotContain(unsafeCanary);
    });
}
```

In integration tests, the canary must **actually flow through the request and verifier**; creating an `unsafeCanary` variable without passing it as input proves nothing. Also inspect JSON/Prometheus exposition from the exporter endpoint and log/tracing sinks (in separate test suites), since not all data lives in meter tags.

Also assert cardinality bounds: with N fixed routes and 2 comparison outcomes, total series for `hmac.signature.verifications` should be at most about `2N` before multiplying by finite infrastructure labels. If time-series counts grow with client count, nonces, or key IDs, the labeling policy is broken.

## 12. Operational Scenario: Mismatch Ratio Jumps After Gateway Deploy

Suppose a service normally runs around a 0.2% mismatch ratio, and after deploying a new route rewrite, the rate climbs to 12% on `partner_orders_create`. A sound investigation workflow:

1. **Check sample size:** inspect `match`, `mismatch` counters, and throughput; confirm the ratio did not rise merely because traffic on the route dried up.
2. **Isolate failure type:** compare `signature_invalid` against `missing_signature`, `key_not_accepted`, `timestamp_invalid`, `nonce_replay`, and `replay_store_unavailable`. This confirms whether the fault lies in MAC comparison or another step.
3. **Pinpoint timing:** compare deployment markers across gateway, backend, client signers, canonical contract, key rotation, and TLS/forwarded header configs.
4. **Narrow scope:** which routes, environments, and verifier locations spiked; avoid querying by raw client ID/nonce in metrics.
5. **Reproduce with dummy data:** send a test HMAC request with known method, URI/query, headers, and body bytes through the real gateway and compare against a golden vector.
6. **Check canonicalization-breaking changes:** prefix rewrites, host/scheme after TLS termination, percent-encoding, signed headers, body compression/JSON reformatting.
7. **Fix root cause:** adjust the contract/route deployment under control and add regression integration tests. Do not disable signature checks or widen timestamp windows to "lower the metric."
8. **Monitor recovery:** mismatch ratio, volume, 401/403, replay guard, and latency return to baseline thresholds; confirm no side-effect regressions appear.

If no rollout aligns with the timing and mismatches spike across unusual sources, evaluate API scanning/spoofing behavior. Gateway rate limiting and safe observation can shed load, though metrics alone do not confirm an attack. Never automatically revoke all credentials just because `mismatch` rose; require concrete evidence and follow proper incident procedures.

## 13. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Counting all 401s as `signature_invalid` | 401 can stem from keys, timestamps, nonces, or missing headers. | Record at MAC comparison, classify auth failures separately. |
| Computing signature mismatch ratio over all HTTP requests | Non-HMAC requests or pre-verifier blocks skew the denominator. | Denominator = `match + mismatch` at the same verifier. |
| Recording `mismatch` when key is missing | Expected MAC cannot be computed with an eligible credential. | `key_not_accepted` belongs to authentication rejection. |
| Recording `mismatch` when signature fails to decode | No valid tag bytes exist to compare. | Track `malformed_signature` separately. |
| Recording in both verifier and entry point | One failure gets counted twice. | One authoritative recording point for MAC comparison. |
| Summing MAC comparisons from gateway and backend | One request may be verified twice. | Split by verifier location or pick an authoritative source. |
| Using raw path/query as labels | High cardinality, leaks query tokens/PII. | Route ID/template from server allowlist. |
| Putting key ID/client ID/nonce/signature in tags | Leaks metadata and creates millions of time series. | Finite labels by route/outcome/reason. |
| Alerting on ratio over a handful of requests | A single mismatch can read 100%. | Add minimum traffic and sustained duration gates. |
| Testing signing and verifying with the same bug | Both are wrong yet integration tests pass. | Independent signer and golden vectors. |
| Debugging by logging live secrets/canonical requests | Can leak credentials and sensitive bodies. | Reproduce with dummy data; safe event logging. |
| Calling replay store timeouts `signature_invalid` | Masks severe infrastructure failure, wrong response. | `replay_store_unavailable` and fail closed. |
| Treating MAC match as authorized | Authentication differs from authorization. | Track authorization denied separately. |
| Skipping proxy/gateway testing | Live canonical requests can differ from direct backend tests. | HTTP integration tests through a production-like route. |

## 14. Pre-Production Checklist for the Metric

- [ ] Documented definition: `mismatch` occurs only on actual MAC comparison; `match` and `mismatch` are two outcomes of the same measurement.
- [ ] All pre-MAC failures are classified separately without inflating the signature denominator.
- [ ] Separate metric families exist for overall authentication outcomes and authorization decisions.
- [ ] Meter counters do not reset from application logic outside normal process lifecycle; dashboards use `rate/increase` rather than raw cumulative totals as traffic.
- [ ] Labels accept only server-controlled enums/route IDs; no client ID, key ID, nonce, raw header/query/body/secret.
- [ ] Micrometer Prometheus config is verified against real `/actuator/prometheus` output; metrics endpoints have proper access restrictions.
- [ ] Exactly one recording point per MAC comparison verification; tested against double filter registration, reactive resubscribe, and gateway/backend duplication.
- [ ] Tests cover valid HMAC, tampered body/URI/header, malformed signature, missing signature, expired timestamp, nonce replay, key rotation, 403, and replay store failure.
- [ ] Canary tests verify no leakage into meter tags, exposition, logs, and tracing.
- [ ] Dashboards include volume + ratio by route, failure reasons, 401/403, replay store health, and deployment markers.
- [ ] Alerts include traffic and duration gates; thresholds are tuned against real baselines.
- [ ] Runbook exists for diagnosing canonical mismatches across TLS termination/proxies without logging raw credentials.
- [ ] Anti-replay and authorization remain enforced even when metrics/collectors are unavailable.

## 15. Self-Check Questions

1. Why cannot HTTP 401 be used directly as a signature mismatch counter?
2. If the MAC matches but the nonce was already used, should the `match` counter increment? What is the authentication outcome?
3. If a signature has invalid Base64 and the verifier cannot decode it into a tag, should it count as `mismatch` or `malformed_signature`?
4. Why does a nonexistent `keyId` not automatically count as a MAC mismatch?
5. Should the mismatch ratio divide by all HTTP requests or only executed MAC comparisons? Why?
6. Design a metric with `route` and `result` labels without recording client ID, key ID, or nonce.
7. Why can an alert for "mismatch ratio > 5%" misfire when only one request arrives in five minutes?
8. A request is checked at both gateway and backend: how do you avoid double counting in reports?
9. Why can Spring WebFlux retries/resubscriptions cause a metric to increment multiple times?
10. After a gateway rewrites `/public/api/orders` to `/api/orders`, what test verifies canonical bytes without logging entire live requests?
11. If the HMAC is valid but the principal lacks `orders:write`, should you record a signature event or an authorization event?
12. Why must canary metric tests pass the actual canary through requests/test fixtures before inspecting the exporter?
13. If the replay store is unavailable, why should errors not be pushed into `signature_invalid`?
14. Does a sudden spike in mismatch metrics prove the system is under attack? What causes must be considered?

**Key takeaway:** Invalid signature metrics must be measured directly at **HMAC comparison**, using the actual `match + mismatch` comparisons performed as the denominator. Separating format/key/timestamp/replay/infrastructure errors from authorization failures keeps dashboards accurate, while finite labels and allowlist-based logging protect shared secrets and signed payloads. Traffic-gated ratio alerts, combined with gateway/proxy tests and safe runbooks, enable reliable detection and resolution of HMAC authentication incidents.
