# Valid Request Metrics in HMAC HTTP Authentication Systems

## 1. Why Must "Valid Request" Be Defined Before Measuring?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, an HTTP client signs a **canonical request** using a shared secret. Depending on the contract, the canonical request may include the method, URI, signed headers, and body digest. The server verifies the key ID/secret, credential state, timestamp, and anti-replay nonce, and then creates an authenticated identity. An authenticated request must still pass through **authorization** before accessing a tenant, resource, or performing business logic.

The topic **Valid Request Metrics** in the **Monitoring** chapter poses the question: when a dashboard reports "98% valid requests," **98% of which set, at which step, and what does it guarantee?**

There are many easily misunderstood interpretations:

- An HTTP `200 OK` response does not guarantee that HMAC was checked; an endpoint might be configured with a bypass.
- An HTTP `403 Forbidden` response may be a **valid HMAC** that lacks tenant permissions.
- An HTTP `400 Bad Request` response may be a **valid HMAC** that failed JSON/validation after authentication.
- An HTTP `401 Unauthorized` response may be due to an invalid HMAC, a `REVOKED` key, an expired timestamp, or a reused nonce.
- An HTTP `503 Service Unavailable` response may be due to a secret manager or replay store outage, meaning the verifier **cannot conclude** whether the HMAC is valid or not.
- A gateway may return `413`, `429`, or `502` **before** the request reaches the application, so backend metrics do not reflect total traffic.

Therefore, it is necessary to **define the metric semantics first, and then add instrumentation**. A metric without clear measurement boundaries easily produces pretty dashboards while masking security flaws.

### Learning Objectives

After this lesson, learners will be able to design meaningful HMAC metrics, place measurement points accurately in Spring Security, implement them using Micrometer, observe them with Prometheus, calculate valid request rates, build dashboards/alerts, and write tests to ensure metrics are not double-counted, do not confuse infrastructure errors with forged requests, and do not leak credential information.

## 2. Standard Definition: What Is a Valid HMAC Request?

In this lesson, a **valid HMAC request** is a request that has passed all mandatory authentication conditions of the signing contract:

1. Entered the **HMAC authentication chain** for the correct endpoint/route.
2. Header/key ID, timestamp, nonce, and components to be signed are parsed in an unambiguous format; the body is within supported limits.
3. The registry locates the **exact credential version** and verifies that the credential, client (and related tenant state) are still permitted to authenticate under policy.
4. The verifier constructs the exact **canonical bytes** from the actual request, uses the right shared secret, and verifies the HMAC with a timing-safe comparison.
5. The timestamp falls within the accepted time window.
6. The nonce is **atomically claimed successfully** in the anti-replay domain for the defined scope; the request is not replayed.
7. The authenticator can create a **trusted principal**. The `valid` measurement point sits right after this step and before authorization.

We denote:

\[
V(r)=H(r)\land C(r)\land T(r)\land N(r)
\]

Where:

- `H(r)`: valid HMAC over the canonical request.
- `C(r)`: credential/client and authentication constraints are eligible.
- `T(r)`: valid timestamp.
- `N(r)`: nonce accepted for the first time via an atomic operation.

For simplicity, request formatting and limits are checked prior to the conditions above.

**`V(r)=true` does not imply authorization allowed or business success.** For example, client `partner-a` properly signs a request to `tenant-b` with a fresh nonce, but lacks a delegated grant. The request is recorded as **HMAC valid**, and then **authorization denied**. This is not a contradiction.

### State Boundaries

| Point in Pipeline | Metric / Conclusion | Can It Be Called "HMAC valid"? |
| --- | --- | --- |
| Gateway receives TCP/HTTP request | Request received | Not yet |
| Header contains `X-Signature` | Signature provided | Not yet |
| Key looked up and MAC matches | Signature verified | Not enough if timestamp/nonce/state not checked |
| Valid timestamp | Freshness passed | Not enough |
| Nonce claimed successfully and credential ACTIVE | **Authentication valid** | **Yes** |
| Tenant/action/resource authorization succeeds | Authorization allowed | HMAC is already valid, plus permission |
| Controller returns 2xx | Business/API success | Does not substitute for HMAC evidence |
| DB transaction commits | Business effect committed | Does not substitute for security steps |

Do not name a metric `hmac_valid_requests` for **merely matching a signature** if replay or key state has not yet been checked.

## 3. Defining the Unit of Count: One Authentication Attempt

An `authentication attempt` is counted **once** when a request enters the monitored HMAC authentication boundary, even if rejected due to a missing header or signature. Only routes that **require HMAC authentication** belong in that set.

Example scope:

~~~text
/api/hmac/payments/**  → route=payments
/api/hmac/orders/**    → route=orders
/api/hmac/webhooks/**  → route=webhooks
other routes           → not part of HMAC attempt metric
~~~

Do not use the full URI string as a metric label. Both `/api/hmac/payments/1` and `/api/hmac/payments/999999` must fall into the `payments` bucket if they share the same policy.

**Count-once rules:**

- Emit one terminal outcome event per attempt at the **final authentication decision point**.
- First request passing HMAC/replay → record `valid` **once**.
- Replayed request → record `invalid` **once**, **do not** also record `valid` just because the cryptographic HMAC was correct.
- Secret manager/nonce store errors where outcome is unknown → record `unavailable` or `error`, **do not guess** `valid/invalid`.
- Body exceeding limits before verification completes → may record `not_evaluated` if the request already entered the boundary; do not force it to be signature invalid.
- Requests blocked by ingress/gateway **before the boundary** do not appear in this application counter. They belong in gateway metrics.
- If a filter runs twice on the same HTTP request, that is a configuration bug; detect and fix it rather than treating filter invocation count as actual request count.

### Illustrative Example

`partner-a` sends a valid HMAC request, receives principal A, but lacks tenant B permission:

~~~text
hmac.authentication.attempts{result="valid"}       +1
hmac.authorization.decisions{decision="deny"}      +1
http.server.requests{status="403"}                 +1
~~~

If a dashboard only looks at 403, it will conclude "invalid requests" even though **authentication actually succeeded**. Therefore, at a minimum, **authentication, authorization, and HTTP outcomes must be observed in separate metrics**.

## 4. Accurate Outcome Classification

A metric contract can define a finite set of values for the `result` label:

| `result` | Condition | Counted as a Valid Request? |
| --- | --- | --- |
| `valid` | Credential, HMAC, timestamp, and nonce all succeed | **Yes** |
| `invalid` | Evidence/credential definitively rejected | No |
| `not_evaluated` | Body too large or request rejected before enough evidence to verify | Inconclusive |
| `unavailable` | Mandatory authentication dependency unavailable or outcome indeterminate | Inconclusive |
| `error` | Unexpected internal error on the authentication path | Inconclusive |

`reason` is a **fixed-value** label for internal breakdown:

| `result` | Example `reason` | Explanation |
| --- | --- | --- |
| valid | `none` | All authentication conditions passed |
| invalid | `malformed` | Header/nonce/key ID syntax invalid, duplicate, or non-standard |
| invalid | `credential` | Key non-existent/expired/revoked, client disabled |
| invalid | `signature` | HMAC mismatch |
| invalid | `timestamp` | Signed timestamp outside window |
| invalid | `replay` | Nonce already claimed |
| not_evaluated | `body_limit` | Signature not checked because request body exceeded threshold |
| unavailable | `dependency` | Registry, secret manager, or replay store unavailable |
| error | `internal` | Verifier logic bug or unexpected error |

Do not use `exception.getMessage()` as `reason`: the message may contain a key ID, unstable detailed causes, URI, or secret. Internal reasons can be more detailed in **security audits**, whereas metrics should only use a bounded label set.

### "Valid" Differs from "Safe," "Authorized," and "Processed"

- `valid` proves that HMAC evidence was **accepted** for the current submission.
- `authorized` proves that the principal has permission for the tenant/action/resource under current policy.
- `2xx` proves that the HTTP handler returned a successful API response.
- `business_committed` may require a separate event/audit transaction.

These four concepts **should not be collapsed** into a single counter named `success`.

## 5. Designing the Metric Contract for Micrometer/Prometheus

A concise set of instruments sufficient to answer most operational questions:

| Logical Metric | Type | Controlled Labels | Meaning |
| --- | --- | --- | --- |
| `hmac.authentication.attempts` | Counter | `route`, `result`, `reason`, `contract` | Each HMAC attempt finishes with one outcome |
| `hmac.authentication.duration` | Timer | `route`, `result` | Authentication time from adapter start to terminal decision |
| `hmac.authorization.decisions` | Counter | `route`, `decision` | Policy allow/deny **after** principal is established |
| `hmac.authentication.inflight` | LongTaskTimer or controlled gauge | `route` | In-flight attempts being processed |
| `hmac.replay.store.operations` | Counter | `operation`, `outcome` | Nonce claim succeeded, duplicate, timeout, unknown |
| `hmac.credential.lookup.duration` | Timer | finite `result` type | Cost of looking up state/secret |
| `hmac.credential.revocation.propagation` | Composite Timer/histogram | managed `region` | Revocation propagation delay to verifiers |
| `hmac.gateway.canonical.mismatch` | Counter | `route`, finite `gateway` | Mismatch on verified-cause tests/probes |

**Metric names in the table are Micrometer logical names.** Prometheus typically exposes counters as `hmac_authentication_attempts_total` and Timers as `hmac_authentication_duration_seconds_count`, `_sum`, and possibly `_bucket` if histograms are configured. Check the **actual names from the exporter/library version** instead of guessing exact names across every deployment.

### Choosing Contract Version

If signer and verifier have `HMAC-REQUEST-V1` and `V2`, `contract` can be `v1` or `v2` **after the server parses and checks an allowlist**. Do not take any arbitrary string from `X-Signing-Version` and use it directly as a label; an attacker could generate millions of distinct values.

Contract version helps isolate canonicalization errors during rollouts. To prevent unbounded metric cardinality, keep only a small set of actively supported versions, and use `unknown` for out-of-list inputs.

## 6. Where to Place Metric Recording Points in Spring Security?

A Spring MVC application using `SecurityFilterChain`/HMAC `OncePerRequestFilter`, `AuthenticationManager`, and `AuthenticationProvider` can place instrumentation as follows:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["SecurityFilterChain match HMAC route"]
    B --> C["Start HMAC attempt timer"]
    C --> D["Parse + bounded body + canonical request"]
    D --> E["AuthenticationManager / HMAC provider"]
    E --> F["Credential state + HMAC + timestamp"]
    F --> G["Atomic nonce claim"]
    G --> H{"HMAC authentication decision?"}
    H -->|Valid| I["Record result=valid once"]
    H -->|Invalid| J["Record result=invalid once"]
    H -->|Unknown dependency| K["Record result=unavailable once"]
    I --> L["SecurityContext principal"]
    L --> M["AuthorizationManager"]
    M --> N["Controller/service + HTTP result"]
~~~

**Ideal location:** directly at the component that **owns the final conclusion** of HMAC authentication. Do not record "valid" when `MessageDigest.isEqual() == true` is checked before claiming the nonce.

There are two instrumentation approaches:

1. **Decorator around the authentication service/manager:** one component receives request evidence, runs full credential/MAC/timestamp/nonce checks, and returns a result or typed failure. The decorator measures duration, classifies, and records **one terminal outcome**.
2. **Custom filter with a single decision branch:** the adapter parses the request, invokes the manager, catches errors from **only the authentication block**, records the outcome, and then passes down `chain.doFilter`.

Do not record `valid` in the provider, manager, filter, and controller all at once: the same request would be counted four times. For endpoints with multiple authentication providers, identify the exact provider/challenge responsible and avoid counting internal "provider trials" as independent requests.

### Watch Out for Downstream Exceptions

Do not place metric recording logic in a `finally` block wrapping the entire `chain.doFilter` and then change the outcome from `valid` to `error` when a controller throws an exception. Authentication already completed **before** the controller; business errors belong to separate HTTP/business metrics.

If a custom filter sits before `ExceptionTranslationFilter`, authentication exceptions thrown directly inside the filter may need to be forwarded by it to `AuthenticationEntryPoint`. Instrumentation must record the result before/alongside this step, and the response must not run through the controller after authentication fails.

## 7. Java 17 Example: Micrometer Counting HMAC Authentication Attempts

The following is a sample implementation for an application using **Micrometer**, enforcing label values via server-side enums. It **does not read any secret or sensitive data** as tags.

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.TimeUnit;

enum HmacRouteGroup {
    PAYMENTS("payments"),
    ORDERS("orders"),
    WEBHOOKS("webhooks"),
    OTHER("other");

    private final String tag;

    HmacRouteGroup(String tag) {
        this.tag = tag;
    }

    String tag() {
        return tag;
    }

    // Server-controlled route group.
    // Do not use raw URI, resourceId, or clientId as labels.
    static HmacRouteGroup fromTrustedRoute(String routePattern) {
        return switch (routePattern) {
            case "hmac-payments" -> PAYMENTS;
            case "hmac-orders" -> ORDERS;
            case "hmac-webhooks" -> WEBHOOKS;
            default -> OTHER;
        };
    }
}

enum HmacAttemptOutcome {
    VALID("valid", "none"),
    BAD_HEADER("invalid", "malformed"),
    BAD_CREDENTIAL("invalid", "credential"),
    BAD_SIGNATURE("invalid", "signature"),
    TIMESTAMP_REJECTED("invalid", "timestamp"),
    REPLAY_REJECTED("invalid", "replay"),
    BODY_TOO_LARGE("not_evaluated", "body_limit"),
    DEPENDENCY_UNAVAILABLE("unavailable", "dependency"),
    INTERNAL_ERROR("error", "internal");

    private final String resultTag;
    private final String reasonTag;

    HmacAttemptOutcome(String resultTag, String reasonTag) {
        this.resultTag = resultTag;
        this.reasonTag = reasonTag;
    }

    String resultTag() {
        return resultTag;
    }

    String reasonTag() {
        return reasonTag;
    }
}

public final class HmacAuthenticationMetrics {
    private final MeterRegistry registry;

    public HmacAuthenticationMetrics(MeterRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public void record(
            HmacRouteGroup route,
            HmacAttemptOutcome outcome,
            String contractVersion,
            long elapsedNanos) {

        // This is an allowlist, not the verbatim header.
        String contract =
            "v1".equals(contractVersion) ? "v1"
            : "v2".equals(contractVersion) ? "v2"
            : "unknown";

        Counter.builder("hmac.authentication.attempts")
            .description("Completed HMAC authentication attempts")
            .tag("route", route.tag())
            .tag("result", outcome.resultTag())
            .tag("reason", outcome.reasonTag())
            .tag("contract", contract)
            .register(registry)
            .increment();

        Timer.builder("hmac.authentication.duration")
            .description("HMAC authentication decision latency")
            .tag("route", route.tag())
            .tag("result", outcome.resultTag())
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofMillis(5),
                Duration.ofMillis(20),
                Duration.ofMillis(100),
                Duration.ofMillis(500))
            .register(registry)
            .record(Math.max(0, elapsedNanos), TimeUnit.NANOSECONDS);
    }
}
~~~

The route value passed into `fromTrustedRoute` must be **a route ID determined from server configuration/matcher**, not a URL or header directly sent by the client. The `contractVersion` parameter in the example is still a `String`, but it is normalized through an allowlist before being used as a label.

Micrometer caches registered meters by name + tags. Nevertheless, registering via builders on every request still carries overhead; under high throughput, you can pre-create meters for the fixed enum/route/contract set or use a `MeterProvider`/tested bounded-size cache. Never cache arbitrarily by key ID, nonce, or URI.

### When to Call record?

An integration pattern isolating the decision branch:

~~~java
long started = System.nanoTime();
HmacAttemptOutcome outcome = HmacAttemptOutcome.INTERNAL_ERROR;
Authentication authenticated = null;

try {
    // parseProof must use actual method/URI/header/body;
    // manager must verify key, MAC, timestamp, and claim nonce.
    var proof = parseProof(request);
    authenticated = authenticationManager.authenticate(proof);
    if (authenticated == null || !authenticated.isAuthenticated()) {
        throw new BadCredentialsException("authentication_failed");
    }

    outcome = HmacAttemptOutcome.VALID;
} catch (MalformedHmacRequestException ex) {
    outcome = HmacAttemptOutcome.BAD_HEADER;
    throw ex;
} catch (HmacSignatureMismatchException ex) {
    outcome = HmacAttemptOutcome.BAD_SIGNATURE;
    throw ex;
} catch (HmacNonceAlreadyUsedException ex) {
    outcome = HmacAttemptOutcome.REPLAY_REJECTED;
    throw ex;
} catch (HmacDependencyUnavailableException ex) {
    outcome = HmacAttemptOutcome.DEPENDENCY_UNAVAILABLE;
    throw ex;
} finally {
    metrics.record(
        HmacRouteGroup.PAYMENTS,
        outcome,
        "v1",
        System.nanoTime() - started);
}

// Only after this point set SecurityContext and call chain.doFilter.
// Authorization/HTTP response does not alter the recorded outcome.
~~~

This is **Java pseudocode inside an authentication adapter** and does not compile standalone: the exceptions and `parseProof` are project-defined components. The specialized exceptions in the example create *server-side* classification. In practice, you can use an `HmacFailureReason` enum/typed result, and then translate to a public `BadCredentialsException` or safe exception; do not rely on exception message strings.

If `parseProof` can return `BODY_TOO_LARGE` or `TIMESTAMP_REJECTED`, expand the catch/typed result branches accordingly. If an unexpected exception occurs, `INTERNAL_ERROR` is recorded once and the pipeline must fail closed; do not continue business processing.

**Common pitfall:** inside `finally`, `metrics.record` must not break authentication if the metrics registry/exporter runs into issues. In-memory registries are generally safe to write to, but custom meter handlers can throw exceptions; design observability so that **telemetry errors never turn into security bypasses** or mask the true cause, and test exporter failures.

## 8. Accurate Duration Measurement: Do Not Mix Business Time

`hmac.authentication.duration` is measured from when the authentication step begins until a **terminal decision** is reached, including:

- Parsing headers/canonical request in the adapter.
- Hashing body bytes (if the contract signs the body).
- Looking up credential and secret, checking key/client state.
- Computing HMAC / comparing signature.
- Checking timestamp and atomic nonce claim.
- Completing principal creation or failure conclusion.

Do not include controller execution, business DB queries, payment provider calls, or HTTP response serialization in this Timer. Those steps belong to `http.server.requests` and separate business metrics.

Secondary measurement points help pinpoint bottlenecks:

~~~text
HTTP server duration
  ├─ HMAC header parsing
  ├─ Canonicalization + body digest
  ├─ Credential lookup / vault lookup
  ├─ HMAC calculation
  ├─ Nonce claim latency
  ├─ Authorization policy latency
  └─ Business/controller duration
~~~

This is a **latency breakdown diagram**, not a mandatory additive sum: multiple steps may run in parallel, use caches, or be recorded at different points. Do not add all timers together as an always-valid arithmetic identity.

### Histogram Instead of Per-Instance Percentiles

With Prometheus, histogram buckets allow aggregating latency across multiple instances:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(hmac_authentication_duration_seconds_bucket[5m])
  )
)
~~~

The query is only valid when the exporter actually emits bucket metrics with the name above and the `le` label. If the application does not enable histograms or the exporter uses another name, cross-check `/actuator/prometheus`. Avoid averaging per-instance p95 values and treating that as cluster-wide p95.

The SLO buckets `5ms`, `20ms`, `100ms`, and `500ms` in the code are only examples that need adjustment based on real latency and dependency budgets.

## 9. Calculating the Valid HMAC Request Rate

Defined over an observation window/timestamp:

\[
\operatorname{validRate} =
\frac{N_{\text{valid}}}
{N_{\text{valid}}+N_{\text{invalid}}}
\times 100\%
\]

Under this lesson's contract, **`not_evaluated`, `unavailable`, and `error` are excluded from the denominator** of this rate because there is no reliable true/false conclusion yet. The dashboard title should state clearly: *HMAC validity among conclusively evaluated attempts*. Do not interpret it as API availability or success rate.

Example over 5 minutes:

| Outcome | Request Count |
| --- | ---: |
| valid | 9,200 |
| invalid | 300 |
| not_evaluated | 100 |
| unavailable | 350 |
| error | 50 |
| **Total** | **10,000** |

Then:

\[
\operatorname{validRate}
= \frac{9200}{9200+300}\times 100\%
\approx 96.84\%
\]

However, **500 requests** (350 unavailable, 50 error, and 100 not_evaluated) cannot be used to conclude whether HMAC was valid or not. Report two additional rates:

\[
\operatorname{evaluatedCoverage} =
\frac{N_{\text{valid}}+N_{\text{invalid}}}{N_{\text{attempts}}}
\times 100\%=95\%
\]

\[
\operatorname{authenticationAvailability} =
\frac{N_{\text{attempts}}-N_{\text{unavailable}}-N_{\text{error}}}
{N_{\text{attempts}}}\times100\%=96\%
\]

This availability formula is an **illustrative operational definition**: it measures the proportion of attempts not ending in an infrastructure/verifier error. An API may choose to classify oversized bodies, client disconnects, and gateway errors separately; do not use this figure in place of a general SLO without finalizing scope.

### Sample PromQL

Valid HMAC rate among conclusively evaluated attempts:

~~~promql
sum(rate(hmac_authentication_attempts_total{result="valid"}[5m]))
/
clamp_min(
  sum(rate(hmac_authentication_attempts_total{result=~"valid|invalid"}[5m])),
  0.000001
)
~~~

Rate broken down by route group:

~~~promql
sum by (route) (
  rate(hmac_authentication_attempts_total{result="valid"}[5m])
)
/
clamp_min(
  sum by (route) (
    rate(hmac_authentication_attempts_total{result=~"valid|invalid"}[5m])
  ),
  0.000001
)
~~~

Multiply by `100` if the dashboard should show percentages instead of 0–1. These examples assume the Prometheus exporter uses the counter names above. `clamp_min` only prevents division by zero; **when traffic is 0, the rate has no meaning**. Dashboards should display N/A or apply a minimum traffic condition, rather than treating "0/0 clamped" as proof that the system is failing.

Dependency error rate:

~~~promql
sum(rate(hmac_authentication_attempts_total{
  result=~"unavailable|error"
}[5m]))
/
clamp_min(
  sum(rate(hmac_authentication_attempts_total[5m])),
  0.000001
)
~~~

Queries using `sum(rate(...))` must include `job`, `environment`, or `cluster` filters from the Prometheus configuration when multiple environments are scraped together, avoiding accidental mixing of staging and production.

## 10. Counting Accurately Across Gateways and Multiple Instances

Suppose a client goes through **gateway A → Spring Boot service B**. If both A and B record `hmac.authentication.attempts_total` into a shared metric, aggregate charts may count **twice**.

Establish a **measurement authority**:

- **Gateway verifies HMAC:** gateway records HMAC authentication metrics. Backend records `gateway_assertion.verification` or internal authorization metrics; do not treat each assertion as a new client HMAC attempt.
- **Backend verifies HMAC:** backend records HMAC authentication metrics. Gateway records ingress/proxy request metrics and does not claim HMAC valid when merely forwarding.
- **Both verify:** define metrics separated by `verification_layer` or different metric names. A dashboard for "valid client HMAC requests" uses only **one designated layer**, never summing both.

Do not deduce "unique requests" by `sum`-ming counters across every hop without defining the unit and path.

### Architecture Example

~~~mermaid
flowchart LR
    C["Clients"] --> G1["Gateway A"]
    C --> G2["Gateway B"]
    G1 --> R["HMAC verification authority"]
    G2 --> R
    R --> N[("Shared nonce store")]
    R --> S["Backend service"]
    S --> P["Authorization policy"]
    G1 -.-> M["Ingress metrics"]
    G2 -.-> M
    R -.-> H["HMAC auth metrics"]
    S -.-> B["Service/authorization metrics"]
~~~

If a request is internally retried by a gateway, clearly document whether the metric counts **verification attempts at the verifier** or **unique client requests**. A nonce replay blocked on retry increments `invalid{reason="replay"}`; that reflects actual behavior but does not necessarily imply an attacker. Correlate with gateway retries and network incidents.

### Load Balancing and Aggregation

Prometheus counters are **cumulative per process**, so use `rate()` or `increase()` when aggregating. Do not sum raw counter values across instances with different uptimes and treat the result as total requests in a window. Note counter resets on restarts and missing series when pods leave the cluster.

## 11. Monitoring Anti-Replay and Timestamp

Replay is an important **`invalid` branch**, though it should not be equated with a bad signature:

| Signal | Possible Interpretation |
| --- | --- |
| `invalid{reason="signature"}` rises | Client using wrong secret, canonicalization drift, proxy rewrite, signature guessing attack |
| `invalid{reason="timestamp"}` rises | Client clock skew, invalid timestamp format, gateway delay, or stale replay |
| `invalid{reason="replay"}` rises | Replayed request, client retrying same nonce, filter double-run, buggy nonce generator |
| `unavailable{reason="dependency"}` rises | Replay store/registry/vault unable to verify request |
| `valid` drops and `replay` rises simultaneously | Gateway may be blindly retrying or filter is running twice |

The timestamp must be part of the signed canonical request; the nonce must also be included in signed data. The replay store must claim via an **atomic insert-if-absent** operation after HMAC passes and be shared across verifiers protecting the same credential.

### TTL Must Match the Timestamp Window

If the window is `±W`, the fixed TTL of a replay record should cover the entire duration a signature remains acceptable—for example, at least `2W + margin` when claimed at the future edge. If TTL is too short, **an old HMAC request may be accepted again** after the nonce record disappears. A low `replay` metric does not prove safety if Redis has evicted keys or TTL is misconfigured.

Monitor:

- Atomic claim operation latency.
- Timeouts and indeterminate claim results.
- Eviction, memory pressure, replication/failover, and TTL policy.
- Gateway/verifier clock sync status and time drift.
- Timestamp rejection windows by route/region/contract version.
- Periodic test probes proving **a nonce is accepted only once** across authorized verifiers.

Do not record full nonces in metric labels. If a specific case requires investigation, use security audits with hashed/access-controlled identifiers.

## 12. Monitoring Key Rotation and Credential Revocation

Key rotation allows multiple `ACTIVE` key versions during a transition window, but every request must be verified using the **secret for its exact key ID**. When key `K3` is `REVOKED`, signatures computed with K3's secret must still be rejected.

For monitoring, distinguish:

- **Migration progress:** how many valid requests continue using old versus new versions?
- **Revocation enforcement:** do all verifiers already know the `REVOKED` status?
- **Operational impact:** is a rise in `invalid{reason="credential"}` after deployment/rotation caused by un-updated clients?
- **Security incident:** are requests signed with a REVOKED key still being accepted at any gateway?

Do not use `key_id`, `client_id`, or `tenant_id` as unbounded counter labels. To measure migration progress by cohort, use a **finite version label** such as `generation="legacy|current"`, only after server-side mapping from the registry. For specific clients, use audit logs with appropriate access controls and retention, or offline analytics instead of high-cardinality metrics.

### Revocation Propagation Latency

An SLO may require: "all verifiers stop accepting credential K3 within a set deadline after revocation." Measure and test:

1. Time when `REVOKED` state commits at the source of truth.
2. Time when each gateway/verifier receives the new revision.
3. Time when the verifier **actually applies the new state** to authentication decisions.
4. Tests with valid K3 signatures after revocation are all rejected within the committed deadline.

Event arrival metrics alone do not prove the verifier has applied the right revision; use probes or audits against actual authentication decisions. Asynchronous events + TTL cannot be called "instant revocation" if a stale window still exists.

If the registry/secret manager cannot prove state freshness, **fail closed** and record `unavailable` rather than silently accepting credentials from an insufficiently trusted cache.

## 13. Observing Canonical Request Errors Across Proxies/Gateways

A sudden spike in `invalid{reason="signature"}` after enabling a reverse proxy or changing ingress may be **canonicalization drift**. Do not immediately conclude secret compromise or brute force.

Common elements that diverge between client/gateway/backend:

| Field | Cause of Mismatch |
| --- | --- |
| Method | HTTP method rewritten or overridden outside contract |
| URI | External path differs from internal route |
| Query | Parameter ordering, duplicate query params, percent-encoding, `+` vs `%20` |
| Host/scheme | `Host`, `Forwarded`, TLS termination |
| Header | Case, whitespace, duplicate values, proxy additions/removals |
| Body | JSON whitespace, charset, content encoding, compression, line endings |
| Timestamp/nonce | Proxy drops or alters signed headers |
| Key ID | Inconsistent key version rotation/lookup |

Maintain a **versioned signing contract** and use standard test vectors to compare client ↔ gateway ↔ backend. Do not log raw canonical requests or production bodies as they may contain sensitive data. You can log `contract_version`, `route_group`, `proxy_revision`, the failing **component group**, and a managed correlation ID.

A useful chart compares `invalid{reason="signature"}` by route, contract, and a **finite list** of regions/gateways before and after deploy. Do not use full raw URLs, user-agents, or per-request IPs as labels.

## 14. Distinguishing Public Errors, Internal Metrics, and Security Audits

An HMAC API may return the same public error:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC realm="api"

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED",
  "requestId": "req-5b612"
}
~~~

In this example, `HMAC realm="api"` is a challenge **using a custom scheme defined by the API**, not a default Spring Security HMAC challenge. The problem JSON structure follows RFC 9457 with `code` and `requestId` as extension fields.

A generic `401` can mask detailed causes such as nonexistent key ID, wrong signature, revoked key, or reused nonce to mitigate a **credential enumeration oracle**. Internally, `reason` must still be classified for metrics and audits.

### Three Information Channels with Different Sensitivity Levels

| Channel | Purpose | Allowed Contents |
| --- | --- | --- |
| Public HTTP response | Inform client request was not accepted | Status, generic public code, normalized requestId |
| Metrics | Trends, alerts, dashboards | **Finite** labels, no per-request identifiers |
| Security audit/traces | Incident investigation | Detailed reason codes, controlled references, correlation ID; no secrets |

Do not log shared secrets, intact HMAC signatures, full canonical strings containing sensitive bodies, authentication headers, or raw sensitive payloads. Even a hash of a low-entropy body can allow guessing data; avoid treating digests as non-sensitive in all cases.

**Sampling:** you may sample a fraction of traces for valid requests to reduce overhead, but do not rely on sampled tracing for accurate request counts. Counters must be recorded on every in-scope attempt, while tracing serves investigation. Security audits may require different retention/sampling policies based on risk requirements.

## 15. Preventing Cardinality Explosion and Label Leakage

Prometheus creates a new time series for **each combination of label values**. If you attach `client_id`, `tenant_id`, `key_id`, `nonce`, `request_id`, or the full URL to a counter, the number of series can grow without bound.

Example:

~~~text
10,000 clients × 500 tenants × 4 outcomes × 6 routes
= 120,000,000 label combinations (in theory)
~~~

In practice not every combination exists, yet the series creation surface is huge. Attackers can also send arbitrary headers to create new labels if instrumentation uses raw input directly.

### Label Design Rules

**Recommended (managed):**

- `route`: `payments|orders|webhooks|other`.
- `result`: `valid|invalid|not_evaluated|unavailable|error`.
- `reason`: `none|signature|credential|timestamp|replay|malformed|body_limit|dependency|internal`.
- `contract`: `v1|v2|unknown`.
- `region`/`cluster`/`gateway_group`: from deployment config with a bounded list.

**Do NOT use as metric labels:**

- `X-Key-Id`, `X-Client-Id`, `X-Tenant-Id`, `X-Nonce` from requests.
- Full URL/path containing resource IDs or emails.
- Signatures, tokens, body hashes, raw canonical requests.
- `exception.getMessage()`, arbitrary header values, raw user-agents.
- Per-client IP addresses, request IDs/trace IDs.

With bounded cardinality, audit actual scraped series counts after every new label addition. Alert if series counts spike abnormally or the exporter starts lagging.

### Histograms and Labels

Histograms have many buckets, so every label combination multiplies into many `_bucket` series. Therefore, Timers should use **fewer labels than counters**; for instance, the code only uses `route` and `result`, omitting `reason`/contract from latency histograms.

## 16. Dashboards: Viewing a Complete HMAC System

A useful production dashboard should group information across matching observation windows (e.g., 5-minute and 24-hour trends):

### A. Authentication Volume and Quality

- Total authentication attempts/second.
- Valid/invalid/not_evaluated/unavailable/error by route.
- `valid/(valid+invalid)` ratio and **coverage**.
- Invalid rate by fixed reason.
- Comparison against the same time last week or pre-deploy period.

### B. HMAC Security Posture

- Replay rejection rate.
- Timestamp rejection rate and clock skew.
- Credential invalid/revoked trends.
- Key rotation progress by `legacy/current` cohort.
- Count of key-revoked probes properly rejected after source update.

### C. Availability

- `unavailable` and `error` among authentication attempts.
- Nonce store latency, timeouts, evictions, failovers.
- Credential registry/secret manager latency and errors.
- Rate of requests returning 413/429/502 at the gateway, correlated with backend metrics.

### D. Latency and Permissions

- HMAC authentication p50/p95/p99 or histogram.
- HTTP server p95/p99 by route; do not confuse with HMAC latency.
- Authorization allow/deny after authentication.
- 401/403/429/503 by gateway/service layer.
- Business success/error or payment idempotency conflicts on a separate business dashboard.

**Do not make "HMAC valid = 98%" the sole metric.** An attack generating many invalid HMAC requests can drive down the valid ratio even while the system is **blocking properly**. Conversely, a high valid rate can hide that the HMAC filter is not applied on a sensitive route. Use a combination of coverage, chain probes, error/latency metrics, and policy checks.

## 17. Alerting: Choosing Actionable Conditions

These are example alerts **to be customized per baseline and SLO**, not universal thresholds:

| Alert | Signal | Investigation Action |
| --- | --- | --- |
| Authentication dependency unavailable | Significant rise in `result="unavailable"` | Check vault/registry/nonce store, verify fail closed |
| Replay spike | `reason="replay"` rises vs baseline with sufficient volume | Check retries, client signer, filter double registration |
| Signature mismatch spike | `reason="signature"` rises after deploy | Check canonical contract, proxy rewrite, key migration |
| Timestamp rejection spike | `reason="timestamp"` rises | Check clock sync, proxy delay, client SDK |
| HMAC p95 latency regression | Histogram p95 exceeds SLO | Check credential lookup, HMAC body buffering, nonce store |
| Revoked key accepted | Probe/audit sees request with revoked key accepted | **Critical security incident**, check stale cache/gateway |
| HMAC metrics silent | Attempt metrics disappear despite ongoing ingress traffic | Check filter chain, scrape/exporter, route bypass |
| Cardinality growth | Series count increases abnormally | Check labels sourced from raw input |
| Authorization denied spike | HMAC valid but policy deny rises | Check tenant grants, resource owners, policy changes |

### Sample Count-Based PromQL Alert

~~~promql
sum(
  increase(hmac_authentication_attempts_total{
    result="unavailable"
  }[5m])
) > 10
~~~

The threshold of 10 attempts/5 minutes is illustrative only. On a low-traffic API, 1 unavailable event can be critical; on a multi-million-request API, 10 may not warrant paging. Combine **minimum count + ratio + window duration** according to traffic characteristics.

Sample signature error alert by route:

~~~promql
sum by (route) (
  rate(hmac_authentication_attempts_total{
    result="invalid", reason="signature"
  }[10m])
)
/
clamp_min(
  sum by (route) (
    rate(hmac_authentication_attempts_total{
      result=~"valid|invalid"
    }[10m])
  ),
  0.000001
) > 0.10
~~~

`0.10` is **10%**. Add a sufficient traffic volume gate and compare against baseline; do not trigger a security incident simply because a new client mis-signed 1–2 requests.

### Monitoring Missing Data

If the HMAC attempt metric disappears, the valid/invalid ratio cannot be calculated—**never** assume by default that the system is 100% valid. Also monitor:

- Scrape `up` and sample freshness.
- HTTP ingress counters for HMAC-required routes.
- Filter chain matcher/registration across deployments.
- Synthetics sending invalid-signature requests must be rejected.
- Synthetics sending a valid request (using test credentials in a protected environment) must be measured exactly once.

## 18. Synthetic Probes and Bypass Verification

**Metrics only measure steps that are actually instrumented.** If a route accidentally bypasses the HMAC filter, auth metrics on that route may be completely silent while the HTTP handler still processes requests.

Therefore, add active checks (*synthetic security probes*) in authorized environments:

1. Send a request missing HMAC headers to a required endpoint → expect 401, controller does not run.
2. Send a request with a test key/credential and bad signature → expect 401, invalid metric increments.
3. Send a valid HMAC request with a fresh nonce → valid metric increments **by exactly one**, using a non-side-effecting operation or sandbox fixture if permitted by policy.
4. Resend the same request/nonce → blocked as replay, no side effects.
5. Send a valid HMAC request lacking tenant/resource permissions → authentication valid and authorization denied, no data leaked.
6. Run the same test across multiple gateways/regions to prove nonce store and canonicalization consistency.
7. Revoke the test credential and verify all verifiers reject within the committed SLA.

**Do not use real production keys or production payment-creating endpoints for uncontrolled automated probes.** Use test accounts/credentials, sandbox routes, or predefined safe operations. These monitoring actions must still obey appropriate authorization and rate limits.

## 19. Testing Micrometer Metrics: Unit Counts and Labels

A unit test with `SimpleMeterRegistry` can prove that counters increment exactly once, classify replay, and avoid confusing `valid` with `unavailable`.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import org.junit.jupiter.api.Test;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

class HmacAuthenticationMetricsTest {

    @Test
    void recordsValidAttemptExactlyOnce() {
        try (SimpleMeterRegistry registry =
                 new SimpleMeterRegistry()) {
            HmacAuthenticationMetrics metrics =
                new HmacAuthenticationMetrics(registry);

            metrics.record(
                HmacRouteGroup.PAYMENTS,
                HmacAttemptOutcome.VALID, "v1",
                12_000_000L);

            double count = registry
                .get("hmac.authentication.attempts")
                .tags(
                    "route", "payments",
                    "result", "valid",
                    "reason", "none",
                    "contract", "v1")
                .counter()
                .count();

            assertEquals(1.0, count);
        }
    }

    @Test
    void separatesReplayFromDependencyFailure() {
        try (SimpleMeterRegistry registry =
                 new SimpleMeterRegistry()) {
            HmacAuthenticationMetrics metrics =
                new HmacAuthenticationMetrics(registry);

            metrics.record(HmacRouteGroup.ORDERS,
                HmacAttemptOutcome.REPLAY_REJECTED, "v1", 6_000L);
            metrics.record(HmacRouteGroup.ORDERS,
                HmacAttemptOutcome.DEPENDENCY_UNAVAILABLE, "v1",
                8_000L);

            assertEquals(1.0, registry
                .get("hmac.authentication.attempts")
                .tags(
                    "route", "orders",
                    "result", "invalid",
                    "reason", "replay",
                    "contract", "v1")
                .counter().count());

            assertEquals(1.0, registry
                .get("hmac.authentication.attempts")
                .tags(
                    "route", "orders",
                    "result", "unavailable",
                    "reason", "dependency",
                    "contract", "v1")
                .counter().count());

            assertEquals(2L, registry
                .find("hmac.authentication.duration")
                .tag("route", "orders")
                .timers().stream()
                .mapToLong(timer -> timer.count())
                .sum());
        }
    }
}
~~~

This test uses Micrometer and JUnit Jupiter. `registry.find(...).tag(...).timers()` queries Timers sharing the same name and route but differing `result` labels; when upgrading Micrometer, verify meter-lookup behavior against the project's actual version.

### Other Important Unit/Integration Test Cases

- 100 `valid` records for 100 attempts → counter is exactly 100, independent of HTTP response.
- 1 request with wrong HMAC → invalid once, no extra valid recorded.
- 1 request with valid HMAC but 403 from tenant policy → valid once, authorization deny once.
- 1 request with valid HMAC where controller returns 500 → valid once, HTTP 500 metric recorded separately.
- 1 request with valid HMAC and duplicate nonce → invalid/replay once.
- Replay store timeout → unavailable once, **not** invalid and not valid.
- Body too large before verification → not_evaluated if already inside boundary, separate HTTP 413.
- Arbitrary malformed version header → `contract="unknown"`, no new label created.
- URIs with thousands of resource IDs → do not generate thousands of `route` labels.
- `MeterRegistry` failure → does not allow unauthenticated request to proceed and does not mask security errors.
- Filter re-runs on `ERROR`/async dispatch → does not create duplicate attempts.
- HMAC filter skipped on a protected route → synthetic probe detects bypass.

### Testing with MockMvc and Gateway

With `MockMvc` running the real Spring Security chain, use an **independent signer** separate from the verifier. Snapshot meter values before/after each request in `SimpleMeterRegistry` and assert a delta. Use a fixed `Clock`, test nonce store fixtures, and test secrets. Do not simply mock `AuthenticationManager` to return authenticated for every request and treat that as real HMAC testing.

Also run E2E tests through the actual production-like gateway/proxy topology to verify no double counting across hops, no lost metrics when the gateway rewrites paths, and cross-instance nonce replay detection.

## 20. Case Study Exercise: Dashboard Reports "99% Valid Requests"

An operations team reports:

~~~text
hmac_valid_requests_total = 9900
http_requests_total = 10000
valid_request_rate = 99%
~~~

However, within one hour, the following events actually occurred:

- 500 requests rejected by the gateway with `413` before reaching the backend.
- 300 requests with invalid HMAC signatures.
- 200 requests with valid HMACs but replayed nonces.
- 150 requests with valid HMACs but missing tenant permissions.
- 100 requests where the verifier could not reach the Redis nonce store.
- 20 requests handled by a new route **bypassing the HMAC filter** due to a misconfigured matcher.
- 50 requests with valid HMACs where the controller returned JSON validation errors.

Explain:

1. Why can using `http_requests_total` as the denominator for `hmac_valid_requests_total` be a scope error?
2. Should the 150 requests receiving 403 be counted as HMAC valid? Why?
3. Can the 50 requests with JSON validation errors still be HMAC valid?
4. Do the 100 requests when the Redis store is unavailable belong to `invalid` or `unavailable`?
5. Should the 500 requests rejected with 413 by the gateway be counted in the backend auth counter?
6. Should a replayed request with a matching MAC be recorded as `valid` or `invalid` under this lesson's contract?
7. How can the 20 requests bypassing the HMAC filter be detected when auth metrics do not record them?
8. Why should `X-Client-Id` or `X-Nonce` not be used as Prometheus labels?
9. If both gateway and backend increment a counter named `hmac_valid_requests_total`, how does `sum` distort the data?
10. What dashboards/alerts are needed to distinguish an attack, proxy configuration drift, and secret/replay store outages?

**Guidance:** lock down the attempt boundary and final authentication conclusion; classify `valid/invalid/not_evaluated/unavailable/error` before computing ratios. 403 and JSON validation can occur after HMAC valid. Gateway 413s and bypass paths require separate measurement/testing. Nonce replay is authentication `invalid` under this contract, not cryptographically MAC invalid. Cardinality must be finite; measure a request at a single measurement authority and use probes to detect missing-filter paths.

## 21. Production Readiness Checklist for Valid Request Metrics

- Documented definition of **HMAC-valid**: valid credential/key state, canonical signature, timestamp, and nonce claim; **not synonymous with** HTTP 2xx/authorization.
- Defined **attempt boundary** by route and measurement layer; each attempt ends in exactly one terminal outcome.
- Outcomes have a fixed value set; distinguish `valid`, `invalid`, `not_evaluated`, `unavailable`, and `error`.
- `reason` comes solely from a server-side enum, never from exception messages or verbatim headers.
- HMAC counters sit at the authoritative verifier; gateway and backend do not both count the same request into one total.
- Authentication metrics are recorded before the controller and do not change due to authorization/DB/HTTP errors.
- Latency metric measures **authentication duration alone**, unmixed with business processing.
- Prometheus exporter/counter/timer/histogram names are verified from real output; queries scope `environment`/`cluster` properly.
- Dashboard includes valid ratio **and** evaluated coverage; zero-traffic periods display N/A.
- Low label cardinality: controlled route group, result, reason, contract version, and region.
- No key ID, client ID, tenant ID, nonce, IP, signature, dynamic URL, or request ID in metric labels.
- Tracing/audits include correlation IDs and proper retention/access controls without logging sensitive secrets/bodies.
- Replay store latency, errors, eviction, TTL, and failover are observed; `unavailable` is never treated as `invalid`.
- Key rotation by version is monitored with finite labels; revocation enforcement has tests and alerts.
- Signature mismatches by gateway/contract are observed to detect canonicalization drift.
- Alerts include minimum traffic gates and baselines; distinguish increased spoofed requests from verifier failures.
- Synthetic probes verify HMAC-required routes are not bypassed, nonce replays are blocked, and revoked keys are genuinely rejected.
- Unit tests verify **no double counting** and classification; integration tests run real credentials, signers, and nonce stores.
- Gateway E2E tests verify edge blocking before backend, route rewrites, multi-instance replay, and metric duplication.
- System **fails closed** when authentication evidence is missing; telemetry failures must never relax security policy.
- "Valid requests" sits alongside authorization-denied and HTTP/transaction results to avoid wrong conclusions about permissions and business outcomes.

**Valid request metrics are only useful when they record exactly one HMAC authentication conclusion at the right trust boundary.** Measure after verifying credentials, signature, timestamp, and nonce, and before authorization; separate client errors from infrastructure failures and unevaluated requests; keep labels finite; and verify across gateways and multiple instances. Then dashboards not only tell you "how many requests were valid," but also help detect signing errors, replays, key rotation issues, missing permissions, and operational incidents without sacrificing data safety.
