# Inactive Token Metrics

In an OAuth 2.0 architecture using **opaque access tokens**, a Resource Server (RS) typically cannot decode the token on its own to know whether it is still valid. The RS sends the token to the Authorization Server (AS) via **RFC 7662 token introspection** and receives a response such as `{"active":true}` or `{"active":false}`. Observing the count of `active:false` sounds simple, yet a misnamed or miscounted metric can cause operations teams to conflate **expired tokens**, **revoked tokens**, **non-existent tokens**, **RS callers not allowed to know the token**, and even **AS connectivity loss** into a single error type.

In a system with caching, retries, multiple Resource Servers, multiple tenants, and multiple AS replicas, a single token can be sent in thousands of HTTP requests while causing only **one real introspection**. Conversely, one HTTP request can generate **multiple attempts** due to retries. Looking at only a single counter leaves the on-call engineer unable to tell whether the metric represents a **token**, a **request**, a **verdict**, or a **network call**. This inaccuracy directly affects alerting, rate limiting, incident investigation, and revocation policies.

The lesson **“Inactive Token Metrics”** belongs to the **“Observability”** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module explores opaque access tokens and JWTs in OAuth 2.0, how a Resource Server verifies tokens via introspection, and the management of scope, audience, expiration, revocation, caching, and resilience. This lesson provides a **semantically accurate, token-safe telemetry model measurable across AS/RS/cache/HTTP**, complete with Java, Spring Security, Micrometer/Prometheus, PromQL, testing, dashboards, and runbooks.

> **Most important invariant:** Only label `inactive` for a **confirmed verdict** at the right instrumentation boundary. **Do not infer `expired` or `revoked` from `active:false`**, and **do not turn introspection HTTP 401/429/5xx/timeouts into an `active:false` verdict**. Under no circumstances may metrics contain raw bearer tokens, refresh tokens, introspection client secrets, or unnecessary identifying claims.

**Example conventions:** Java 17, Spring Boot 3.x, Spring Security 6.5+, Micrometer, and Prometheus. Metric names, labels, thresholds, SLOs, and classification codes in this lesson are **design proposals**; not all of them are provided out of the box by Spring/Micrometer. URLs like `example.test`, subjects, tenants, and tokens are placeholder data only. When using Spring Security 7/Boot 4 or another observability platform, verify against the actual API/BOM/version.

## 1. What does the “token inactive” metric actually measure?

In RFC 7662, **`active`** is a required **JSON boolean** for a successful introspection response:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CALLER_CREDENTIAL_REDACTED>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN_REDACTED>
```

When the AS verifies that the token is valid under policy and the RS caller is authorized, the response may be:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-123",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "exp": 1893456000
}
```

When the token is not active or the caller is not permitted to know about that specific token:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

Therefore, a clear metric definition is:

> **`oauth_introspection_verdicts_total{verdict="inactive"}` counts the number of times the RS receives and successfully decodes an HTTP introspection response whose `active` field is the JSON boolean `false` from a trusted AS**, on the real call path, under the defined context. It does not directly count unique tokens, token expirations, or rejected API requests.

Other definitions can be valid **if given distinct names**: the AS counting its own inactive decisions before serializing the response; the RS counting rejected Authentication; or the cache counting hits of an inactive verdict. **Do not merge them into the same counter without a source label.**

### 1.1. Three different facts

| Fact | Who can know reliably? | Example |
|---|---|---|
| **AS decides the token is inactive** | Authorization Server | Token record expired or revoked under AS policy |
| **RS received the inactive verdict** | Resource Server HTTP introspection client | HTTP 200 + `{"active":false}` |
| **API request is rejected** | RS authentication/authorization layer | HTTP 401 `invalid_token` or 403 `insufficient_scope` |

Between these three layers sit the network, retries, cache, filters, concurrency, and business authorization. Do not expect their counts to always be equal.

### 1.2. Counting “occurrences” does not mean counting “unique tokens”

Two clients sending the same revoked AT 1,000 times can produce 1,000 `active:false` responses without caching, or just one AS response and 999 **negative-cache hits**. Inferring **1,000 revoked tokens** from the counter is wrong.

If the product needs the number of **unique** invalidated tokens, the AS/token store must have event/state data and reliable deduplication; do not treat a `Prometheus counter` incremented per request as a unique token count.

## 2. Standard RFC 7662 semantics: do not guess the reason from `active:false`

RFC 7662 specifies that the AS may return `active:false` when a token is no longer active, does not exist, or the protected resource performing introspection **is not allowed to know about that token**. An inactive response is recommended **not to include any additional metadata beyond `active:false`**.

### 2.1. Possible causes leading to the same verdict

| Actual state at AS | What RS typically sees | Can RS conclude the reason? |
|---|---|---|
| AT past `exp` | `active:false` | **No** if AS does not provide a separate reason |
| AT revoked before `exp` | `active:false` | **No** |
| AT never existed | `active:false` | **No** |
| AT belongs to another AS/partition | `active:false` or routing error per contract | **Not by default** |
| RS caller lacks permission to introspect this AT | `active:false` | **No** |
| Grant/user/client disabled | `active:false` if AS policy applies | **No** |
| AT sent to wrong resource/caller and AS intentionally hides metadata | `active:false` | **No** |

**Invariant:** `active:false` is not an internal reason-debugging API. Classifying `expired`, `revoked`, or `unknown_token` can only be done at the **AS when sufficient data sources exist**, and the reason should usually be kept in **internal** telemetry rather than public responses.

### 2.2. `active:false` differs from RS caller authentication error responses

| AS HTTP outcome | Valid `active` verdict? | How to record metric |
|---|---|---|
| HTTP 200, `{"active":false}` | **Yes: inactive** | Increment inactive verdict |
| HTTP 200, `{"active":true,...}` | **Yes: active** | Increment active verdict |
| HTTP 200, `{"active":"false"}` | **No: invalid schema** | Increment protocol/schema error, do not increment inactive |
| HTTP 200, missing `active` | **No: invalid schema** | Increment protocol/schema error |
| HTTP 401 from `/introspect` | **No** | Increment AS caller authentication failure |
| HTTP 403 from `/introspect` | **No** | Increment AS caller authorization failure |
| HTTP 429 | **No** | Increment AS throttling |
| HTTP 500/503 | **No** | Increment dependency server error |
| Connection/TLS/timeout | **No** | Increment transport failure |

An HTTP 401 returned by the AS usually relates to the **RS introspection caller's credentials**, not a conclusion that the user's token has expired. If a metric lumps everything into `inactive`, a botched secret rotation can look like thousands of users being revoked.

### 2.3. `active:true` does not automatically mean the API request is allowed

The RS must still verify the correct **audience, scope, tenant, subject/object authorization**, as well as sender-constrained proof (DPoP/mTLS) if the profile requires it. A token with `active:true` and `aud=payments-api` must not be allowed into the Orders API.

Denials due to `audience_mismatch` or `insufficient_scope` are **separate authorization/authentication policy decisions** and must not be added to `oauth_introspection_verdicts_total{verdict="inactive"}` if the AS actually returned `active:true`.

## 3. Measurement flow in an OAuth 2.0 opaque token architecture

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant K as Introspection Cache
    participant A as Authorization Server
    participant T as Token Store
    C->>R: GET /api/orders + Bearer AT
    R->>K: Lookup verified token metadata
    alt Positive/negative cache hit still valid
        K-->>R: Cached decision
        R->>R: Increment cache_hit metric only
    else Cache miss
        R->>A: POST /introspect with RS credential
        A->>T: Evaluate token/grant/caller
        T-->>A: Decision ACTIVE or INACTIVE
        A->>A: Increment AS decision metric
        A-->>R: HTTP 200 active=true/false
        R->>R: Increment HTTP attempt and verdict metrics
        R->>K: Cache if allowed, within TTL/exp policy
    end
    R->>R: Enforce audience/scope/tenant/expiry
    R-->>C: Authorized response or safe denial
```

The diagram distinguishes four counters:

1. **Inbound API requests**: each client request entering the RS.
2. **Cache events**: hit/miss/evict/expiry, which may happen multiple times per request depending on the implementation.
3. **Outbound HTTP introspection attempts/verdicts**: emitted only when the RS calls the AS and receives a response.
4. **Authentication/authorization decisions**: the final outcome of the request at the filter/domain layer.

They do not have a one-to-one relationship when caching, retries, or multiple protected resource checks exist.

### 3.1. Where should instrumentation be placed?

| Measurement layer | Instrumentation point | What it can know |
|---|---|---|
| **AS token evaluator** | After AS decides token status | Internal reason expired/revoked/unknown/denied depending on policy |
| **AS introspection controller** | Before serializing HTTP response | Result returned to the RS caller |
| **RS HTTP client** | After each HTTP attempt | Status, latency, timeout, transport issue |
| **RS response parser** | After verifying the `active` schema | Active/inactive verdict with a clear source |
| **RS introspector/provider** | After returning principal or throwing error | Success/rejected/error at the API abstraction level |
| **RS cache** | On hit/miss/invalidation/TTL expiry | Cache effectiveness and stale-prevention |
| **RS filter/authorization** | After authentication/authorization decision | 401/403 and policy reasons if applicable |

**Do not place the same semantic metric at multiple layers and sum them up.** If both AS and RS use Prometheus, give them clear names like `as_*` / `rs_*` or bounded-cardinality source labels and query them separately.

## 4. Design a metric dictionary before writing code

A sustainable dashboard starts from a **metric contract**, not copying a `Counter.increment()` snippet into multiple places. Each metric should specify:

- **Name and unit**: event count counter or timer in seconds?
- **Event boundary**: when the AS computes the verdict, when the RS parses the response, or when the API returns 401?
- **Increment count**: one increment per response/attempt/request, and how are retries counted?
- **Label schema**: which bounded values are accepted?
- **Source of truth**: AS, RS, or cache?
- **Data retention**: how long are aggregates kept, sampled or full?
- **Privacy**: do we need user/tenant info or can we use anonymous aggregates?
- **Owner/SLO**: who is responsible for alerts and runbooks?

### 4.1. Minimal metric set

| Proposed Prometheus name | Type | Event counted/measured |
|---|---|---|
| `oauth_introspection_http_attempts_total` | Counter | Each real outbound HTTP attempt from RS to AS |
| `oauth_introspection_verdicts_total` | Counter | Each **schema-valid HTTP 200** with `active:true/false` |
| `oauth_introspection_http_duration_seconds` | Histogram | Duration of one outbound introspection HTTP attempt |
| `oauth_introspection_errors_total` | Counter | HTTP AS auth/throttle/5xx/transport/protocol errors by class |
| `oauth_introspection_cache_events_total` | Counter | Cache positive/negative hit, miss, eviction/invalidation |
| `oauth_bearer_authentication_decisions_total` | Counter | RS accepts or rejects Authentication by reason |
| `oauth_authorization_denials_total` | Counter | Authenticated but failed aud/scope/tenant/object rule |
| `oauth_introspection_inflight` | Gauge | Number of in-flight HTTP attempts |
| `oauth_revocation_to_denial_seconds` | Histogram | Synthetic/controlled revocation propagation experiment |

These are **new instrumentation proposals**; Spring Security does not export all of them automatically. A Micrometer counter metric is typically named **without `_total`** in Java; when exported to Prometheus, a Counter is usually converted into a metric with the `_total` suffix per the registry's naming convention.

### 4.2. Two meanings of “inactive” to separate

**`AS inactive decision`:** The AS actually evaluates the token/caller and decides on an `active:false` response.

**`RS inactive verdict observed`:** The RS receives a valid `active:false` response from the AS.

An AS may make 10,000 inactive decisions while only 9,950 responses reach the RS successfully due to dropped connections; or an RS may replay responses from cache without creating new AS decisions. **Do not compare the two counters as if they must always be equal** without accounting for scope, retries, availability, and observation point.

## 5. Define low-cardinality labels

A Prometheus time series is uniquely identified by **metric name + set of label values**. If a label has 10,000 distinct token values, the number of series can explode.

**Bounded** example:

```text
oauth_introspection_verdicts_total{
  resource_server="orders-api",
  issuer_alias="primary-as",
  region="ap-southeast",
  verdict="inactive"
}
```

**Unsafe** example:

```text
oauth_introspection_verdicts_total{
  token="RANDOM_BEARER_TOKEN",
  sub="customer-123",
  email="person@example.test",
  tenant_id="arbitrary-tenant-value",
  ip="203.0.113.50",
  verdict="inactive"
}
```

Unsafe labels introduce two risks: **leaking identity/credentials** into the metrics system and **cardinality explosion** as tokens/users/tenants/IPs vary.

### 5.1. Recommended label allowlist

| Label | Example | Rule |
|---|---|---|
| `resource_server` | `orders-api`, `payments-api` | From service configuration, allowlisted |
| `issuer_alias` | `primary-as`, `legacy-as` | Configured alias, never client-supplied URL |
| `region` | `ap-southeast`, `eu-west` | From deploy metadata, bounded set |
| `verdict` | `active`, `inactive` | Enum, never arbitrary raw text |
| `result` | `success`, `http_401`, `http_429`, `http_5xx`, `timeout` | Enum |
| `cache_event` | `hit_positive`, `hit_negative`, `miss`, `evicted` | Enum |
| `reason_code` | `wrong_audience`, `insufficient_scope`, `dependency_error` | Versioned internal enum |
| `token_profile` | `user_at`, `service_at` | Only when profile is verified, never from headers |
| `route_template` | `/api/orders/:id` | Normalized; never raw paths/user IDs |

Do not attach `token`, `Authorization`, `client_secret`, `subject`, `session_id`, `jti`, `email`, arbitrary `tenant_id`, or raw `user_agent` to metric labels.

### 5.2. Series count grows as the product of cardinalities

Suppose you have:

```text
  10 resource_servers
×  3 issuer_aliases
×  4 regions
×  2 verdicts
= 240 series
```

Adding a `tenant_id` with 50,000 values can combinatorially yield up to **12 million series** for the same metric. That is why per-tenant drilldown needs should be solved with a **controlled audit/event store, sampling, or partitioned aggregates**, rather than pushing all IDs into Prometheus.

### 5.3. Multi-tenant observability must protect privacy

A Tenant ID is not a bearer secret, but it can reveal customer lists and business relationships. If per-tenant analysis is needed for incidents, consider:

- A dedicated audit system with role-based access and clear retention.
- Aggregates grouped by tenant plan/size **only when large enough to prevent re-identification**.
- Structured logs with read access controls/masking and without ATs.
- Internal queries based on request ID, without using a token fingerprint as a public key.

**Do not treat a hashed tenant ID as immune to privacy risks**; hashed identifiers can still enable correlation and increase cardinality.

## 6. Choose counters, histograms, gauges, and logs for the right roles

| Telemetry | Use when | Do not use when |
|---|---|---|
| **Counter** | Counting cumulative `active:false`/cache miss/HTTP 429 events | Wanting a “current value” or unique tokens |
| **Histogram/Timer** | Measuring latency distribution, revocation-to-denial | Using raw token as a label |
| **Gauge** | Number of in-flight introspection calls, connection pool size | Counting total failures over time |
| **Structured log/event** | Investigating a request ID and bounded reason, with access controls | Storing raw headers/claims |
| **Trace** | Observing an AS call within a request path | Putting raw tokens/PII into span attributes |
| **Audit record** | Who changed a grant/revocation, who was authorized to act | Replacing everything with Prometheus counters |

Prometheus counters are queried using `rate()` or `increase()` over a time window; raw counter values can reset on pod restarts. Do not subtract raw counter values across two pods to conclude whether errors increased or decreased.

### 6.1. Do not measure “currently existing inactive tokens” with a counter

The number of tokens **currently inactive in the store** is an **inventory/state query** that may require a snapshot/gauge/DB report, not an hourly count of AS responses. If token store cleanup deletes old records, the inventory changes as well; **do not abuse a gauge that scans all bearer tokens**, as it wastes resources and leaks metadata.

### 6.2. Naming patterns for Micrometer and Prometheus

In Java Micrometer:

```java
Counter.builder("oauth.introspection.verdicts")
    .tag("verdict", "inactive")
    .register(meterRegistry)
    .increment();
```

Prometheus output typically normalizes the name as:

```promql
oauth_introspection_verdicts_total{verdict="inactive"}
```

Exact exporter naming, tags, and histogram buckets depend on the Micrometer/registry version; verify via **`/actuator/prometheus` in integration/staging** rather than hardcoding untested names.

## 7. Build a unified semantic taxonomy across AS, RS, and API

A solid operational design uses **bounded outcome enums** instead of letting each service concatenate exception messages into labels.

### 7.1. HTTP attempt outcomes

```text
SUCCESS_200
AUTH_401
AUTHZ_403
THROTTLED_429
SERVER_5XX
CLIENT_4XX_OTHER
TIMEOUT
CONNECT_ERROR
TLS_ERROR
OTHER_TRANSPORT_ERROR
```

`SUCCESS_200` only means the HTTP transport received 200; **it does not yet conclude the token is active**. The parser may find invalid JSON or a wrong type for `active`. It is best to have a separate **parser outcome metric** or classify `protocol_error` at the parser boundary after receiving 200.

### 7.2. Introspection verdict outcomes

```text
ACTIVE       # received active:true, valid boolean
INACTIVE     # received active:false, valid boolean
NO_VERDICT   # not a verdict label; tracked as error instead
```

For the `oauth_introspection_verdicts_total` counter, **only create active/inactive series**; do not increment `NO_VERDICT` as if it were a verdict from the AS. HTTP/schema errors belong in `oauth_introspection_errors_total`.

### 7.3. Spring introspector outcomes

```text
PRINCIPAL_RETURNED
TOKEN_REJECTED
INTROSPECTION_FAILED
```

An `OpaqueTokenIntrospector` class may be wrapped by an audience/expiry/tenant decorator or a custom mapper. `TOKEN_REJECTED` does not automatically mean the raw AS response was `active:false`. Only increment `verdict=inactive` if instrumentation genuinely observes a schema-valid raw response.

### 7.4. API request outcomes

```text
AUTHENTICATED
UNAUTHENTICATED
INSUFFICIENT_SCOPE
WRONG_AUDIENCE
WRONG_TENANT
OBJECT_ACCESS_DENIED
AUTH_DEPENDENCY_UNAVAILABLE
OTHER_AUTHN_FAILURE
```

The categories above can span multiple layers and have policy-dependent HTTP mappings. Several policy failures occur **after** `active:true`. Do not feed `WRONG_TENANT` into the AS inactive counter if the AS did not issue that verdict.

## 8. Placing metrics at the AS: count `active:false` responses once

The AS has the advantage of knowing token state, but needs to separate the **public verdict** from **internal reasons**. Model:

```mermaid
flowchart TD
    R[RS calls introspection] --> C[AS caller authentication]
    C -->|401/403| E[HTTP caller error metric]
    C -->|Allowed| V[Token + grant evaluation]
    V --> D{Decide active?}
    D -->|true| T[Response active=true]
    D -->|false| F[Response active=false]
    T --> M[Increment AS verdict metric]
    F --> M
    M --> H[HTTP 200 response]
    V --> I[Restricted internal reason audit if known]
```

The AS can increment the counter where **the decision is established or the response is created**, but it must choose and document one boundary. If incremented before sending the HTTP response, a network disconnect can still cause the AS counter to increment while the RS counter does not — **that is not necessarily a bug**.

### 8.1. Java Micrometer example: AS-side metric recorder

```java
package com.example.authorization.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class AsIntrospectionMetrics {

    private final Counter active;
    private final Counter inactive;

    public AsIntrospectionMetrics(
            MeterRegistry registry,
            String stableCallerGroup) {
        // stableCallerGroup phải đến từ server allowlist.
        // KHÔNG lấy trực tiếp từ HTTP body/header do client khai.
        this.active = Counter.builder("oauth.as.introspection.verdicts")
            .description("AS introspection verdicts created")
            .tag("caller_group", stableCallerGroup)
            .tag("verdict", "active")
            .register(registry);

        this.inactive = Counter.builder("oauth.as.introspection.verdicts")
            .description("AS introspection verdicts created")
            .tag("caller_group", stableCallerGroup)
            .tag("verdict", "inactive")
            .register(registry);
    }

    public void record(boolean activeVerdict) {
        if (activeVerdict) {
            active.increment();
        } else {
            inactive.increment();
        }
    }
}
```

Example code calling **after the AS has determined the response**:

```java
// AS pseudocode: model nghiệp vụ riêng, không phải method của Spring Security.
IntrospectionDecision decision =
    tokenPolicy.evaluate(rawToken, authenticatedRsCaller);

metrics.record(decision.isActive());
return new IntrospectionResponse(decision.isActive());
```

`IntrospectionDecision`, `tokenPolicy`, and `IntrospectionResponse` are **illustrative AS abstractions**, not classes auto-generated by RFC 7662 or Spring Boot. Crucially, the code **must not call `metrics.record(false)` inside an exception handler for HTTP 401/429/500**. Only record a verdict when the AS actually decides on an `active` response.

### 8.2. Should you attach `reason=expired|revoked|unknown`?

Internally, the AS may have:

```text
token lookup -> EXPIRED
token lookup -> REVOKED
token lookup -> UNKNOWN
caller policy -> NOT_VISIBLE_TO_CALLER
grant policy -> DISABLED
```

However, the AS should ask first:

- Is that reason determined **with certainty** or is it an assumption?
- A token can be **both expired and revoked**; how is precedence chosen?
- Does it leak token existence when users view dashboards/logs?
- Should the cause be kept separate in an internal audit rather than public Prometheus?
- Could aggregating “unknown” trigger sensitive token store queries?

Recommendation: public/RS metrics **should only have `verdict=inactive`**; if the AS has a source-of-truth and controlled access, an **AS-only internal event** with a reason enum (no raw token) and formal precedence may be added. Do not turn internal reasons into extra claims inside the `active:false` response just to make dashboards look nicer.

### 8.3. Risk of double counting at the AS

An introspection request may pass through a controller, service, cache, and repository. If **every layer increments the same counter**, a single request could be counted 3–4 times. Pick one point to record `as.introspection.verdicts`; other layers should only measure **differently named metrics** (lookup/cache/db duration).

## 9. Placing metrics at the RS: distinguish HTTP 200 from the `active:false` verdict

With Spring Security 6.5, the RS typically uses `SpringOpaqueTokenIntrospector`/`OpaqueTokenIntrospector`. You should design **two instrumentation boundaries**:

1. **HTTP client/response parser**: sees the raw status and parsed JSON `active`; records exact `verdicts_total`.
2. **OpaqueTokenIntrospector wrapper**: sees principal returned, rejected token, or introspection failure; records **introspector outcome**.

### 9.1. Why a wrapper alone is not enough to count inactive

`BadOpaqueTokenException` can be thrown because the AS returned `active:false`, **but it can also** come from a custom decorator checking `exp`/`aud` or from wrong-profile logic. If you simply do:

```java
catch (BadOpaqueTokenException exception) {
    inactiveCounter.increment();
    throw exception;
}
```

then the `inactive` metric has mixed the AS verdict with **local rejections**. An AS release changing the audience schema could cause the inactive counter to spike even though the AS still returned `active:true`.

**Fix:** Name the wrapper metric `introspector_rejected` or `token_rejected`. To know the exact AS `active:false` count, instrument the **AS side or the HTTP parser** that verified the response.

### 9.2. Java wrapper: metric naming that does not misinfer from exceptions

```java
package com.example.orders.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class MeteredOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Counter principalReturned;
    private final Counter tokenRejected;
    private final Counter introspectionFailed;

    public MeteredOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry registry,
            String stableRsName) {
        this.delegate = Objects.requireNonNull(delegate);
        String metric = "oauth.rs.introspector.outcomes";
        this.principalReturned = Counter.builder(metric)
            .tag("resource_server", stableRsName)
            .tag("outcome", "principal_returned")
            .register(registry);
        this.tokenRejected = Counter.builder(metric)
            .tag("resource_server", stableRsName)
            .tag("outcome", "token_rejected")
            .register(registry);
        this.introspectionFailed = Counter.builder(metric)
            .tag("resource_server", stableRsName)
            .tag("outcome", "introspection_failed")
            .register(registry);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
            principalReturned.increment();
            return principal;
        } catch (BadOpaqueTokenException exception) {
            // Không mặc định gọi đây là AS active:false.
            tokenRejected.increment();
            throw exception;
        } catch (OAuth2IntrospectionException exception) {
            introspectionFailed.increment();
            throw exception;
        }
    }
}
```

This example measures the **outcome of the delegate introspection abstraction**, not HTTP attempts/retries/cache hits or raw AS verdicts. If a custom delegate throws a different runtime exception, define the error taxonomy at the HTTP boundary or expand catching in a controlled manner—**never swallow errors and never forge a principal**.

### 9.3. Decorator order affects metrics

```text
Case A:
  Metered(delegate = AudienceGuard(delegate = SpringIntrospector))
  outcome=token_rejected bao gồm local wrong-audience.

Case B:
  AudienceGuard(delegate = Metered(delegate = SpringIntrospector))
  metric có thể ghi principal_returned trước khi audience guard từ chối.
```

Both wrapper placements measure **different boundaries**; neither is inherently always wrong. Define them accurately:

- `rs.introspector.outcomes` if measuring policy decorators as well.
- `rs.raw_introspection_verdicts` only when seeing a valid JSON `active` field from the AS.
- `rs.local_authentication_denials{reason="wrong_audience"}` when the audience guard actually rejects.

Do not name a metric `authentication_success` at a layer **where audience/scope/tenant rules have not yet run**.

## 10. Measuring HTTP attempts and parser verdicts without touching raw bearer tokens

If real transport-level metrics are needed:

```text
RS receives Bearer AT
    |
    v
Trusted outbound HTTP client -> record attempt start
    |
    +-- timeout/TLS/401/429/5xx --> record error (no verdict)
    |
    +-- HTTP 200 --> strict parse response JSON
                          |
                          +-- active boolean true  -> record active verdict
                          +-- active boolean false -> record inactive verdict
                          +-- invalid JSON/type    -> record protocol error
```

**Do not log the request body** or expose the `token` parameter in tracing. HTTP client middleware can measure status/latency without reading the body; the **verdict recorder** must sit in the parser that reads the response **once**. Avoid an interceptor that “peeks” at the body and leaves downstream parsers with an empty stream.

### 10.1. Pseudocode for controlling event boundaries

```text
function introspectWithTelemetry(rawToken, trustedAsConfig):
    span = startLowCardinalitySpan("oauth.introspection")
    attempt = metrics.startHttpAttempt(trustedAsConfig.issuerAlias)
    try:
        response = trustedHttpClient.postForm(
            fixedIntrospectionUrl=trustedAsConfig.endpoint,
            rsCallerCredentials=trustedAsConfig.secretRef,
            token=rawToken)

        metrics.recordHttpStatus(classify(response.httpStatus))

        if response.httpStatus != 200:
            raise IntrospectionDependencyError(response.httpStatus)

        parsed = strictParseIntrospectionResponse(response.body)
        if parsed.active is not boolean:
            metrics.recordProtocolError("invalid_active_field")
            raise InvalidIntrospectionResponse()

        metrics.recordVerdict(parsed.active)
        if parsed.active == false:
            raise InvalidToken()

        return verifyAndBuildPrincipal(parsed)
    catch TransportException e:
        metrics.recordTransportError(classify(e))
        raise
    finally:
        metrics.recordAttemptLatency(attempt.elapsed)
        span.end_without_token_or_user_attributes()
```

This is **architectural pseudocode**, not a built-in Spring/Micrometer API. Ensure `raise InvalidToken()` occurs **after** the verdict is recorded, yet before any authenticated principal is constructed. When a custom implementation applies a **local audience/exp guard**, record its separate outcome as well.

### 10.2. Note on retries

If the HTTP client retries 3 attempts for one logical request:

```text
HTTP attempt 1 -> 503
HTTP attempt 2 -> 503
HTTP attempt 3 -> 200 {"active":false}
```

The metrics can be:

```text
oauth_introspection_http_attempts_total += 3
oauth_introspection_errors_total{error="server_5xx"} += 2
oauth_introspection_verdicts_total{verdict="inactive"} += 1
oauth_rs_introspector_outcomes_total{outcome="token_rejected"} += 1
```

That is **correct**, provided each counter keeps its own boundary. Do not increment inactive 3 times or count the AS 503 as inactive.

### 10.3. Do not let instrumentation break functionality

Slow metric exports, a failing collector, or an exhausted cardinality cap **must not cause authentication to fail open**. Instrumentation must fail safely, contain no raw credentials, and make no network calls to the telemetry backend on the synchronous security critical path unless bounded behavior is guaranteed. Metrics should be collected into a local buffer/registry according to the approved architecture.

## 11. Micrometer registry: configuration in Spring Boot

Gradle Groovy dependencies example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

With Spring Boot, let the **BOM manage compatible Micrometer/Actuator versions**. Do not mix an exporter of a different major version with the runtime just to build a dashboard.

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    prometheus:
      enabled: true
  metrics:
    tags:
      application: orders-api
```

**Security note:** `/actuator/prometheus` can expose service names, endpoints, versions, and metric values. Restrict the endpoint to the **management network/port, authentication/authorization, scraper allowlist, and TLS** per your organization's policy. Do not expose it publicly just because metrics contain no tokens. Avoid an `application` label supplied by clients.

### 11.1. Spring Security and Actuator are two security domains

When declaring a custom `SecurityFilterChain` for business APIs, verify that management endpoints are properly protected on the management port/dispatcher. Do not configure `anyRequest().permitAll()` across the entire application just to make Prometheus scraping convenient. Define a dedicated **scraper identity** and test that anonymous requests cannot access anything outside policy.

### 11.2. Metrics do not exist without instrumentation

Spring Boot provides some HTTP server/client observations depending on version/configuration, but **`oauth_introspection_verdicts_total` will not appear automatically just by adding the Micrometer dependency**. You need code at the AS/RS parser or a custom metrics provider, followed by integration tests verifying the exact names/labels.

## 12. Latency histograms and their relationship to the inactive rate

An abnormal sequence can look like:

```text
AS latency p95 rises
   -> RS timeouts / HTTP 429 rise
   -> verdict counter rate drops (few responses arrive)
   -> request 401/503 distribution changes
```

If you only look at the `inactive rate`, the dashboard may **drop to 0 when the AS fails** — not because tokens suddenly became valid, but because **no responses arrive to produce verdicts**.

### 12.1. Recommended latency metrics

```text
oauth_introspection_http_duration_seconds_bucket
oauth_introspection_http_duration_seconds_sum
oauth_introspection_http_duration_seconds_count
```

Prometheus histogram buckets can be configured per the AS SLO, for example `0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2` seconds if traffic is high enough and retention/cardinality can handle it. These are **example buckets**, not default values for every AS.

### 12.2. Why look at latency alongside verdicts?

- `inactive rises + normal latency`: clients may be sending expired tokens, attacker spraying, grant revocation, or policy changes.
- `inactive drops + latency/timeouts rise`: the AS may be failing to return verdicts; **do not conclude this is an improvement**.
- `both active/inactive rise`: introspection volume simply increased.
- `verdicts drop + cache positive hits rise`: caching may be more effective, not a drop in traffic.
- `AS decisions rise + RS observed verdicts drop`: suspect network/disconnect/response parse errors.

### 12.3. P95/P99 do not replace throughput/errors

Latency percentiles only measure the duration distribution of **observed attempts**. If the client times out, ensure the timer records failed attempts as well rather than only HTTP 200; do not let p95 look artificially good because all slow requests were dropped from the histogram.

## 13. PromQL: counting inactive verdict rate over time

With the counter exported as `oauth_introspection_verdicts_total`, a common query is:

```promql
sum by (resource_server) (
  rate(oauth_introspection_verdicts_total{verdict="inactive"}[5m])
)
```

**The result has units of “verdicts/second”** averaged over 5 minutes, not total unique inactive tokens.

### 13.1. Counting verdicts over 15 minutes

```promql
sum by (resource_server) (
  increase(oauth_introspection_verdicts_total{verdict="inactive"}[15m])
)
```

`increase()` on a counter is an **estimate/extrapolation based on scrape samples**. The value may be non-integer even though the underlying event count is an integer; do not use it to audit the exact number of “n revoked tokens”. Use the AS event ledger or datastore for auditing/inventory.

### 13.2. Total active and inactive

```promql
sum by (resource_server, verdict) (
  rate(oauth_introspection_verdicts_total{
    verdict=~"active|inactive"
  }[5m])
)
```

This query pattern helps reveal whether **inactive rose because traffic rose** or because the actual inactive ratio changed.

### 13.3. Be careful when aggregating across multiple RSs

If a single token is introspected by Orders and Payments, it generates **two verdict events**. A `sum(...)` query across all RSs gives total **observations**, not unique tokens system-wide. With AS caller filtering, the same raw token can even be `active:true` for one RS and `active:false` for another under policy.

## 14. PromQL: inactive ratio with the right denominator

Define the ratio in terms of **validated introspection verdicts**:

\[
\text{inactive\_ratio} =
\frac{\text{RS observed verdict active=false}}
{\text{RS observed verdict active=true} + \text{RS observed verdict active=false}}
\]

PromQL example:

```promql
100 *
sum by (resource_server) (
  rate(oauth_introspection_verdicts_total{verdict="inactive"}[5m])
)
/
sum by (resource_server) (
  rate(oauth_introspection_verdicts_total{
    verdict=~"active|inactive"
  }[5m])
)
```

**This ratio is not the API's authentication failure rate**, nor the percentage of logged-out users. The denominator is **HTTP 200 responses parsed into a boolean active**, excluding from the denominator: AS 401/429/5xx, transport failures, schema errors, cache hits, or API requests that did not require introspection.

### 14.1. When traffic is too low, percentages easily trigger false alarms

```text
Window A:
  active=9, inactive=1 -> inactive ratio 10%

Window B:
  active=1, inactive=1 -> inactive ratio 50%
```

Window B has **insufficient samples** to conclude the system-wide inactive ratio suddenly jumped fivefold. An alert rule can require both `total verdict count > 100/5m` (an illustrative threshold depending on traffic) and a ratio exceeding baseline.

PromQL with a volume gate:

```promql
(
  100 *
  sum by (resource_server) (
    rate(oauth_introspection_verdicts_total{verdict="inactive"}[5m])
  )
  /
  sum by (resource_server) (
    rate(oauth_introspection_verdicts_total{
      verdict=~"active|inactive"
    }[5m])
  )
)
and on (resource_server)
(
  sum by (resource_server) (
    increase(oauth_introspection_verdicts_total{
      verdict=~"active|inactive"
    }[5m])
  ) > 100
)
```

This is a **suggested query for dashboards/alerts**, not a universal industry traffic standard. Across multiple instances/regions, verify whether aggregating by the same `resource_server` name matches your SLO scope.

### 14.2. Do not “force denominator = 1” and conclude no traffic = 0%

Some queries use `clamp_min(denominator,1)` to avoid division by zero, but when an AS outage leaves **no verdicts**, the 0% result makes the system look very healthy. It is better to display **No Data/Insufficient Traffic** and have separate alerts for `http_attempts`, `errors`, `up`, and scrape health.

### 14.3. 5-minute vs. 1-hour ratios tell different stories

- `[5m]` catches spikes but is sensitive to short-term fluctuations.
- `[1h]` is smoother and useful for viewing baseline trends.
- Compare by **time of day / day of week / API client release window** because the inactive rate can have cycles driven by token expiry.

Do not apply one fixed ratio to every API, as Payments requiring short TTLs can have a different inactive rate than Orders.

## 15. PromQL: measuring AS errors separately from inactive

Assume the error counter has a standardized `error_class`. Example:

```promql
sum by (resource_server, error_class) (
  rate(oauth_introspection_errors_total[5m])
)
```

**Do not** relabel `error_class="http_503"` as `verdict="inactive"` just for querying convenience.

### 15.1. Failed HTTP attempts ratio

```promql
100 *
sum by (resource_server) (
  rate(oauth_introspection_errors_total[5m])
)
/
sum by (resource_server) (
  rate(oauth_introspection_http_attempts_total[5m])
)
```

This assumes each failed attempt is incremented **exactly once** in `errors_total`. If one attempt emits multiple error metrics (e.g., an HTTP 503 counted both at the HTTP layer and recorded as a JSON error), normalize a **primary error class** for the ratio query or use a separate request-level outcome counter.

### 15.2. Alerting on a misrotated AS caller credential

```promql
sum by (resource_server) (
  rate(oauth_introspection_errors_total{
    error_class="as_http_401"
  }[5m])
)
```

When this counter spikes **after a secret rotation**, suspect an RS credential mismatch or AS caller policy issue. Do not conclude that masses of user tokens have expired.

### 15.3. When the AS errors out, `inactive_ratio` is unreliable

Example:

```text
Before AS incident (5 minutes):
  8,000 active + 2,000 inactive verdicts
  0 HTTP errors
  inactive ratio = 20%

During AS incident:
  100 active + 0 inactive verdicts
  9,900 HTTP 503/timeout
  inactive ratio among received verdicts = 0%
```

**The system has not become safer just because the inactive metric is 0%.** Dashboards must display **verdict coverage** and dependency errors side by side.

## 16. Verdict coverage: how many attempts produced a valid outcome?

A useful indicator:

\[
\text{verdict\_coverage} =
\frac{\text{received valid active/inactive verdicts}}
{\text{HTTP introspection attempts}}
\]

PromQL example:

```promql
100 *
sum by (resource_server) (
  rate(oauth_introspection_verdicts_total[5m])
)
/
sum by (resource_server) (
  rate(oauth_introspection_http_attempts_total[5m])
)
```

**Semantic limitation:** Because of retries and in-flight attempts, this ratio measures **coverage per attempt within a window** and can skew transiently; it is not the success probability of a **logical authentication request**. In systems using retries, add separate `oauth_introspection_logical_calls_total` and `oauth_introspection_logical_results_total` counters to compute the **logical success rate**.

### 16.1. Why logical-call success matters

```text
One API request:
    Attempt 1 => HTTP 503
    Attempt 2 => HTTP 200 active=true

Per-attempt success rate: 1/2 = 50%
Per-logical-call success rate: 1/1 = 100%
```

Both numbers are accurate **when named and explained properly**, yet they answer two different questions:

- Per-attempt: is the AS/network reliable right now, and how much do retries cost?
- Per-logical-call: was the RS able to verify the credential within its retry budget?

Do not use the logical-call ratio to hide a retry storm; always track **attempts per logical call**.

## 17. Example metric interpretation: is an inactive spike an attack?

Suppose two consecutive 5-minute windows show:

| Indicator | Normal | Abnormal |
|---|---:|---:|
| Received `active:true` | 9,500 | 3,000 |
| Received `active:false` | 500 | 7,000 |
| Valid verdicts | 10,000 | 10,000 |
| Inactive ratio | 5% | 70% |
| AS HTTP 429 | 0 | 10 |
| AS latency p95 | 35 ms | 40 ms |
| Cache miss rate | 40% | 95% |

Inactive genuinely increased, but **this is not yet enough to prove an attacker**. It could be:

- A mobile/SPA release causing clients to keep sending expired ATs.
- A broken refresh token flow where clients retry old ATs.
- The AS having just revoked a large grant family due to an incident.
- A load test or synthetic probe sending inactive test ATs in bulk.
- A token-spray attack with random bearer strings.
- A cache rollout increasing AS calls for the same tokens.

### 17.1. Triangulation (cross-checking multiple signals)

```text
Inactive spike
  + Cache miss spike
  + High unique request rate
  + Auth 401 spike
  + No AS latency increase
    => investigate client retry/token spraying.

Inactive spike
  + AS revoke events spike
  + No unusual HTTP request flood
    => investigate security/admin revocation rollout.

Inactive spike
  + Deployment start time matches
  + Client refresh errors/429
    => investigate client release and grant handling.
```

**Do not log raw tokens to verify a hypothesis.** Use versioned client releases, bounded reason codes, request IDs, and access-controlled AS revocation audits.

### 17.2. Relying on `inactive` will not detect every attack

When an attacker has stolen a **still-active token**, the AS can return `active:true` for the attacker. The inactive metric does not prove the absence of token theft/replay. Combine it with sender binding (DPoP/mTLS where applicable), anomaly detection, auditing, resource policies, and revocation controls.

## 18. Token spraying and the cost of metric collection

An attacker can send a different random Bearer string on every request to force the RS to call the AS, generating `active:false` verdicts and consuming AS token-store lookups.

```text
Attacker:
  10,000 unique random Bearer strings / second

RS without protection:
  10,000 introspection HTTP calls / second
  10,000 active:false observations

Naive metrics with token label:
  up to 10,000 new time series / second
```

**Observability must not become a DDoS amplifier**:

- Do not attach raw tokens/fingerprints/subjects/URLs as labels.
- Bound Bearer header size at the gateway/RS.
- Apply AS/RS rate limits and concurrency limits per trusted caller/service, not via an unbounded cache bucket per random token.
- Use HTTP connection/read timeouts, bounded retries with jitter, and fail-closed circuit breakers.
- Measure `rate_limit_rejections_total` separately from `active:false`, because a rate-limited request **may not have been evaluated by the AS**.
- Use a bounded negative cache per risk policy; random token spraying can cause **cache key cardinality/memory exhaustion** even without touching Prometheus.

### 18.1. Do not put source IPs directly into time-series labels

Proxy-provided IPs may represent shared NATs, spoofed headers, or individual users. If abuse analysis is needed, collect them in a **security event pipeline** with access protection, edge rate limits, and a retention policy. Prometheus aggregates can use `ingress_zone`/`client_type_allowlisted` if grounded, never per-request IPs.

### 18.2. Exemplars are not an exception for secrets

Prometheus/OTel exemplars can link a metric to a trace ID, but **must not include raw ATs/RTs/subjects/tenant memberships in exemplar labels**. A trace ID is only an investigation pointer, not proof of identity or authorization.

## 19. Cache: how to avoid miscounting the inactive metric

An RS with a positive/negative introspection cache:

```mermaid
flowchart TD
    A[Incoming API request] --> B[Token fingerprint + trusted cache context]
    B --> C{Cache entry available?}
    C -->|No| M[cache miss]
    M --> H[AS HTTP introspection]
    H --> P[Record genuine HTTP verdict]
    C -->|Yes, active| D[cache hit_positive]
    C -->|Yes, inactive| E[cache hit_negative]
    D --> F[Verify expiry/context/PoP + authorization]
    E --> G[Reject without AS network attempt]
    P --> F
    P --> G
```

### 19.1. Do not treat a negative cache hit as a new AS response

```text
1 invalid AT:
    first request -> AS active:false
    next 999 requests -> negative-cache hit

Expected counters:
    rs_verdict_inactive_received += 1
    cache_hit_negative += 999
    API authn denied += 1000
```

If an `inactive` counter increments by 1,000 while the AS returned only one verdict, **it is counting request-level rejections rather than received introspection verdicts**. That is fine if named `api_auth_denied`, but wrong if called `introspection_responses_inactive`.

### 19.2. Positive cache and expiration

RFC 7662 requires that if `exp` is present, a cached introspection response **must not be kept past the token's expiration time**. Test:

```text
AS returned active=true at t0
token exp = t0+2s
configured positive-cache TTL = 30s

effective TTL <= 2s
at t0+3s: no stale cache acceptance
```

**A cached `active:true` past `exp` is a security failure**, even if the inactive metric looks nicely low. Dashboards therefore also need **cache TTL boundary probes and synthetic token expiry-to-denial**; do not infer cache correctness solely from the inactive ratio.

### 19.3. Negative cache needs a TTL and must not turn AS errors into inactive

Only consider caching `active:false` when a **valid verdict** has been received. Do not store HTTP 429/timeout/503 as a negative verdict. If the AS has replica lag, an overly long negative-cache TTL can cause a newly issued AT to keep getting rejected even after state converges.

### 19.4. Cache keys must follow the trust context

A cache key is not just `sub` or a simple token hash when multiple issuers/RS callers/audiences share a cache. Model:

```text
cache_namespace =
    issuer_alias
  + rs_introspection_caller_identity
  + expected_resource_audience
  + policy_version
  + HMAC_k("introspection:v1:" || raw_access_token)
```

This is a **conceptual cache key**: the secret HMAC key must be managed separately; never log the key or raw token, and never use client-provided issuer/audience values as trusted context. With DPoP/mTLS, cached introspection metadata **does not replace per-request proof verification**.

## 20. Retries, single-flight, and metric double counting

The three mechanisms have different impacts:

| Mechanism | Result | Metrics to observe |
|---|---|---|
| **Retry** | One logical call has multiple HTTP attempts | attempts, errors, final logical outcome |
| **Single-flight** | Multiple requests for the same token share one in-flight HTTP call | waiters/coalesced, one HTTP attempt/verdict |
| **Cache hit** | No new HTTP attempt | cache_event + API decision |

### 20.1. One HTTP attempt receives `active:false`, 20 waiters on the same token

```text
20 API requests concurrently
  => 1 shared introspection call
  => AS returns active:false
  => 20 requests denied

Counters:
  http_attempts += 1
  received_inactive_verdict += 1
  requests_coalesced += 19
  api_authentication_denied += 20
```

If an implementation records the verdict in a callback for **every waiter**, the counter will increment by 20 even though there was only one AS response. This **must be tested**, and the metric contract must state it clearly.

### 20.2. One HTTP attempt times out then a retry receives inactive

```text
attempt=1 timeout    -> errors{timeout} +1
attempt=2 HTTP 200   -> verdicts{inactive} +1
final logical result -> token_rejected +1
```

Do not record `verdict=inactive` for the first timeout. A timeout does not prove the token exists, is active, is expired, or is revoked.

### 20.3. Do not retry `active:false` indefinitely

An RFC 7662 inactive verdict semantically confirms that the token is not active or not permitted for introspection. Retrying after a verdict is received rarely helps and can cause a storm. If a client wants a new AT using a refresh token per its grant, that is a **different workflow**—not retrying the same raw AT until the AS returns active.

## 21. Inactive ratio needs to sit beside protected request volume

Suppose:

```text
RS incoming private API requests: 100,000 / 5m
Cached positive requests:        90,000
Cached negative requests:         5,000
Fresh AS active verdicts:         4,000
Fresh AS inactive verdicts:       1,000
```

Of fresh verdicts, the inactive ratio is **1,000 / 5,000 = 20%**. Yet of total private API requests, the share that **produced a fresh inactive verdict from the AS** is only **1%**. If API rejections include negative cache hits, that can be **6,000 / 100,000 = 6%**. **All three numbers are right for three different questions**:

- **20%**: among fresh AS verdicts, how many were inactive?
- **1%**: among all private requests, how many triggered a fresh inactive verdict?
- **6%**: among all private requests, how many were rejected as inactive (fresh or cached) in this example?

Do not title a dashboard panel simply “Token inactive percentage” without stating the denominator and measurement layer.

## 22. SLOs: measure introspection quality instead of trying to minimize every inactive

**`active:false` is the right and necessary behavior** for revoked/expired/unknown tokens. Do not set an SLO like “inactive rate must always stay below 1%” as a global security target; it can incentivize weakening controls or altering how events are counted to hit the number.

Instead, set indicators **that the AS/RS can actually control**:

| SLO / invariant | How to measure | Meaning |
|---|---|---|
| **Trusted-introspection availability** | Logical calls with schema-valid verdict / logical calls needing verification | RS can obtain a trustworthy decision |
| **Introspection latency** | P95/P99 duration of HTTP attempts/logical calls | Verification cost |
| **Fail-closed invariant** | Synthetic requests with unverified tokens during AS outage | Never produce a principal without a valid verdict |
| **Expiration-to-denial** | Synthetic expired token, measure RS rejection across all replicas | Expired ATs are not accepted |
| **Revocation-to-denial** | AS revokes test AT, measure until all RSs deny | Cache/replication window |
| **Metric correctness** | HTTP stub fixtures → exact counter deltas | Never count AS errors as inactive |
| **Telemetry privacy** | Canary/sentinel scans in logs/metrics/traces | No raw credential leaks |

Example thresholds:

```text
SLO: >= 99.95% trusted introspection logical calls per 30 days
SLO: introspection p99 < 250ms for a defined service/region
SLO: revoked synthetic AT is denied by all RS <= 5s
Invariant: active=false never produces authenticated principal
Invariant: no raw bearer token in telemetry
```

**These are illustrative hypothetical thresholds**; measure your baseline, threat model, and system cost before applying them. If positive caching is used, the revocation SLO must be compatible with TTL, event invalidation, AS replication, and consistency.

### 22.1. Is a 401 inactive token considered downtime?

Usually **no**. When a client presents a revoked/expired token, the RS rejecting it is **the availability of the security mechanism working as intended**. Counting those 401 requests as “Service availability errors” like HTTP 500 can trigger pager storms and create pressure to drop token checks.

However, an abnormal 401 spike can indicate a **UX/client correctness issue** worth investigating. Use **triage** dashboards/alerts based on baselines and volume—do not treat every inactive verdict as an AS outage.

### 22.2. API availability vs. introspection availability

An opaque-token RS can fail closed when the AS is unavailable. The result may be an API **unable to serve** valid requests—correct security policy, reduced availability. Track all of:

- AS caller HTTP connection/latency/error rates.
- Share of private API requests with a verified result (cached or fresh).
- HTTP 503/401 distribution per tested error mapping.
- Alerts on cache/AS overload and client retries.

**Do not switch from fail-closed to fail-open to meet an availability SLO.** Instead, improve AS HA, bounded cache TTLs, rate limits, and retry budgets.

## 23. Designing alerts with thresholds, baselines, and traffic floors

An inactive spike requires at least **two conditions**:

1. The rate or ratio of `active:false` exceeds baseline.
2. There is **sufficient volume** and the AS is healthy enough to measure verdicts reliably.

### 23.1. Prometheus alert example for an inactive spike

```yaml
groups:
  - name: oauth-opaque-introspection
    rules:
      - alert: OpaqueTokenInactiveSpike
        expr: |
          (
            (
              sum by (resource_server) (
                rate(oauth_introspection_verdicts_total{
                  verdict="inactive"
                }[10m])
              )
              /
              sum by (resource_server) (
                rate(oauth_introspection_verdicts_total{
                  verdict=~"active|inactive"
                }[10m])
              )
            ) > 0.30
          )
          and on (resource_server)
          (
            sum by (resource_server) (
              increase(oauth_introspection_verdicts_total{
                verdict=~"active|inactive"
              }[10m])
            ) > 200
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Unexpected increase in inactive introspection verdicts"
          description: "Check client refresh, AS revocations and token spraying."
```

**`0.30`, `200/10m`, and `for:10m` are illustrative only**, not universally recommended thresholds. Actual thresholds must rely on baselines per service/region/client release. When the AS is returning 503, a separate alert is needed; the inactive ratio may be unmeasurable.

### 23.2. Alerting on AS errors separately

```yaml
- alert: OpaqueIntrospectionDependencyFailure
  expr: |
    (
      sum by (resource_server) (
        rate(oauth_introspection_errors_total[5m])
      )
      /
      sum by (resource_server) (
        rate(oauth_introspection_http_attempts_total[5m])
      )
    ) > 0.05
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "Introspection dependency errors exceed the configured budget"
```

This example assumes `oauth_introspection_errors_total` **increments exactly once per failed attempt**. Add a traffic floor and scrape-health gating in production to avoid low-volume false positives; **do not apply a 5% threshold unconditionally**.

### 23.3. Alert fatigue and expected security events

Inactive counts can rise during:

- Planned AS grant/session revocations.
- Secret rotations or logout-all incident responses.
- Announced expiration policy changes.
- Approved synthetic load/chaos tests.
- Client rollouts/rollbacks.

The alerting system should include **maintenance/change context** and sensible escalation. Do not suppress all inactive spikes around deployments; distinguish expected changes from unexplained abuse using evidence.

### 23.4. Avoid alerting by unbounded raw client ID

In systems with many OAuth clients, alert only by allowlisted `client_tier` or `app_family`, or a set of client IDs with managed cardinality and privacy review. Do not automatically attach `client_id` from arbitrary token metadata to every metric; when inactive, this metadata may **not exist**.

## 24. Dashboard: organize from health to root cause

A useful dashboard has sections ordered for investigation:

| Section | Main panels | Question answered |
|---|---|---|
| **A. Traffic** | Private API RPS, AS introspection calls, cache hit/miss | Did traffic increase or only cache misses? |
| **B. Verdicts** | Active/inactive per second, inactive ratio, 5m/1h baseline | Is the AS returning more inactive verdicts? |
| **C. Availability** | AS HTTP 401/403/429/5xx, timeouts, TLS failures | Are we missing trusted verdicts? |
| **D. Latency** | HTTP attempt p50/p95/p99, in-flight calls, pool wait | Is the AS/network slow? |
| **E. Security decisions** | RS token rejects, wrong audience, insufficient scope, tenant denials | Is the failure in the token or in post-introspection policy? |
| **F. Cache** | Positive/negative hits, TTL cap, evictions, stale hits prevented | Is caching altering observability? |
| **G. Freshness** | Synthetic expiry/revoke-to-denial, AS replica lag | Are expired/revoked tokens blocked on time? |
| **H. Changes** | AS/RS/client deployment markers, key rotations, grant revocation event counts | Does any change coincide with the timing? |

### 24.1. Dashboards must state exact units and names

Do not use a panel titled `“Token inactive: 10,000”` without clarifying whether 10,000 means:

- 10,000 AS inactive **responses**,
- 10,000 rejected API **requests**,
- 10,000 negative-cache **hits**,
- or 10,000 distinct tokens.

Name it clearly: **“RS-observed inactive introspection verdicts / 5m (not unique tokens)”**. If reconciling AS and RS is needed, display both panels side by side with their differing measurement logic.

### 24.2. No-data differs from zero

If Prometheus stops scraping, the AS returns continuous 503s, or the RS skips introspection due to caching:

- A missing metric **does not mean inactive is 0**.
- The dashboard needs `up`/scrape health and an expected-traffic panel.
- When samples are insufficient, display **No Data / Insufficient Volume** instead of “0% inactive”.

### 24.3. Use deployment annotations instead of unbounded version labels

Deployment versions can proliferate and blow up time series. Prefer dashboard events/annotations with rollout timestamps or a bounded deployment-group label; do not permanently attach Git commit SHAs to every counter without a budget.

## 25. Traces: link a request to its introspection call without leaking the token

A trace for a protected API request can include:

```text
Trace root: GET /api/orders/:orderId
  Span: Bearer authentication
    Span: AS introspection HTTP call
      attributes:
        oauth.resource_server = "orders-api"
        oauth.issuer_alias = "primary-as"
        oauth.introspection.http_result = "200"
        oauth.introspection.verdict = "inactive"
        oauth.introspection.cache_state = "miss"
  Span: Authorization decision
    attributes:
        auth.decision = "deny"
        auth.reason_code = "token_inactive"
```

These are **proposed custom tracing attributes**; not all are standard OTel semantic conventions. **Do not** record:

- `http.request.header.authorization` or form body `token=...`.
- Full introspection JSON (which may contain `sub`, `aud`, `tenant_id`).
- Client secrets, mTLS key/certificate private material, or RTs.
- Raw user IDs, tenant membership lists, emails, or token fingerprints in span attributes.

### 25.1. Span correlation via trace ID

`trace_id`/`request_id` can link metrics ↔ logs ↔ traces **inside an access-controlled system** without logging bearer tokens. Because trace IDs have high cardinality, **do not use them as Prometheus metric labels**. Some dashboards support safe exemplars when infrastructure is configured properly; link only the trace ID, with no user/token data attached.

### 25.2. Do not trust identity claims from `traceparent`

W3C `traceparent` and client custom headers can be used for distributed tracing, **not as an authoritative source for user/tenant authentication**. A trace showing “caller=orders-rs” in a client-supplied header does not grant introspection permissions.

### 25.3. Trace sampling can skew counts

Sampling 1% of traces may suffice for diagnosing latency, but **must not be used as a system-wide inactive counter** without proper statistical accounting. Metric counters should be recorded in the local registry for every event, while trace sampling is a separate decision.

## 26. Structured logs: one sufficient reason code, no credentials

An API auth failure event:

```json
{
  "timestamp": "2030-01-01T00:05:00Z",
  "request_id": "req-test-123",
  "resource_server": "orders-api",
  "trusted_issuer_alias": "primary-as",
  "route_template": "/api/orders/:orderId",
  "authentication_decision": "deny",
  "reason_code": "TOKEN_INACTIVE",
  "http_status": 401
}
```

If the AS returns HTTP 401, the event should differ:

```json
{
  "request_id": "req-test-124",
  "resource_server": "orders-api",
  "authentication_decision": "deny",
  "reason_code": "AS_CALLER_AUTH_FAILED",
  "dependency_status": 401
}
```

**Do not assign `reason_code="EXPIRED"` when the RS only observed `active:false`**. Since unknown/revoked tokens or blocked callers can also return inactive, `TOKEN_INACTIVE` is accurate enough at the RS. If the AS has an internal audit log knowing the exact cause, keep that record in an access-controlled store.

### 26.1. Log correlation without token fingerprints

A request ID from trusted middleware + AS caller alias + normalized route + timestamp can help trace incidents. If the AS/RS genuinely needs per-token correlation for forensics, consider a **short-lived keyed HMAC token fingerprint** in a separate audit store with rotation/retention/access controls—never raw tokens or plain SHA-256, and **never put fingerprints into metric labels**. Do not implement token fingerprints just to make dashboard drilldowns look nicer.

### 26.2. Do not blindly log exception messages

HTTP libraries/debuggers may embed Authorization headers, query strings, or request forms inside exceptions. When logging `exception.getMessage()` or enabling HTTP wire debug logging, verify redaction. Log **error class enums**, status codes, and request IDs—not bearer payloads or credentials.

## 27. Metrics from the AS may contain internal reasons — govern access strictly

A source-of-truth AS might use:

```text
as_token_lifecycle_denials_total{
  reason="expired|revoked|unknown|grant_disabled|caller_not_allowed"
}
```

However, these metrics carry higher **security/privacy sensitivity** than RS aggregates because they can reveal revocation events, policies, and sometimes whether a token class exists. Expose them only in an **internal observability realm** with RBAC, mTLS/network isolation, and clear retention; do not automatically forward them to tenant/customer dashboards.

### 27.1. Reason precedence is not a single absolute truth

A token may be simultaneously expired, revoked, and disallowed for the caller. If the AS records only one reason, it must define a **stable evaluation order** and name it `primary_reason`, without advertising it as the sole cause. If the AS wants to avoid leaking token existence to callers, it may intentionally classify `not_visible` before lookup, according to its threat model.

### 27.2. Reason labels should not rely on raw exception class names

Exception names can change across framework/SDK versions and contain sensitive state. Use a stable enum such as `expired`, `revoked`, or `invalid_caller` when a source of truth exists, and verify the mapping with tests. Do not use `exception.toString()` as a label.

## 28. Multi-tenant: why inactive cannot always be counted per tenant

An RFC 7662 inactive response typically contains only:

```json
{"active":false}
```

**There is no reliable `tenant_id`, `sub`, or `aud` for the RS to label**, because the AS may intentionally withhold token metadata. Nor can the RS decode a raw opaque token to discover the tenant.

### 28.1. Do not infer tenant from URL/header onto the token verdict

A client may send:

```http
GET /api/tenants/tenant-red/orders HTTP/1.1
X-Tenant-ID: tenant-red
Authorization: Bearer <AT_UNKNOWN>
```

If the token is inactive, the route tenant is a **client-selected target**, not a verified tenant identity. Attaching `tenant_id="tenant-red"` to an inactive-token metric makes readers believe the token belonged to Red, even though it could be a random token or attacker spray.

### 28.2. If per-tenant telemetry is needed

Separate:

- `requested_tenant_context` (untrusted; do not use as an unbounded metric label);
- `verified_tenant_id` (only after AS `active:true` and domain validation);
- `AS-authoritative token tenant` if the AS knows it and privacy policy allows internal auditing.

**Do not mix these three fields**; unverified data does not become an identity just by appearing on a dashboard.

### 28.3. Tenant-specific policy denials differ from AS inactive

An AT is active but permitted only for Blue; the user sends a request to Red. The RS rejects with `WRONG_TENANT`—**do not increment `verdict="inactive"`** if introspection returned `active:true`.

## 29. Multiple Resource Servers and multiple Authorization Servers

```text
Orders RS  --introspection--> Primary AS
Payments RS --introspection--> Primary AS
Inventory RS --introspection--> Regional AS
```

The same client/AT can produce different observations due to:

- Different audience restrictions.
- AS per-RS caller authorization and caller-specific introspection visibility.
- Regional replication/token state lag.
- Different cache TTLs.
- Distinct RS caller secrets and rotation deadlines.

### 29.1. `issuer_alias` label from trusted config

Do not let clients pass `X-Issuer: https://attacker.example.test` so the RS picks an endpoint and attaches an arbitrary label. With opaque tokens, do not blindly decode the issuer from the token string. Only call AS endpoints in a trusted registry, enforcing client/tenant routing authorization; the label must be a **bounded alias** from the registry.

### 29.2. AS and RS counts must not be summed when they overlap

If the AS records 100 inactive decisions and the RS records 100 received inactive verdicts for the same 100 calls, **the total is not 200 inactive tokens**. A dashboard may compare the divergence within the same time window/topology (AS sent vs. RS observed), while noting asynchronous scrape delays and connection drops.

### 29.3. Protect metrics against collisions

Two ASs can issue similar-looking bearer strings or overlapping subjects; telemetry must not join solely on raw token/`sub`. Maintain issuer namespace/RS caller context in controlled event analytics, and **do not infer issuer from client headers**.

## 30. Unit testing the AS-side metric recorder with Micrometer

Metric correctness requires **asserting exact increments**, not merely checking that code throws no exceptions. `SimpleMeterRegistry` is useful because it holds counters in memory without needing a Prometheus server.

### 30.1. JUnit 5: each verdict increments exactly once

```java
package com.example.authorization.observability;

import static org.junit.jupiter.api.Assertions.assertEquals;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class AsIntrospectionMetricsTest {

    @Test
    void countsExactlyOneOutcomeForEachCreatedVerdict() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new AsIntrospectionMetrics(
                registry, "orders-rs");

            metrics.record(false);
            metrics.record(true);
            metrics.record(false);

            assertEquals(2.0,
                registry.get("oauth.as.introspection.verdicts")
                    .tags("caller_group", "orders-rs",
                          "verdict", "inactive")
                    .counter().count());

            assertEquals(1.0,
                registry.get("oauth.as.introspection.verdicts")
                    .tags("caller_group", "orders-rs",
                          "verdict", "active")
                    .counter().count());
        }
    }
}
```

This tests the **recorder** defined in Section 8, not AS token/grant evaluation itself. Tests of the AS business flow must ensure `metrics.record(false)` is only called when **returning an `active:false` response**, never on HTTP 401/429/5xx exception paths.

### 30.2. Test not recording a reason when the AS does not know it

```text
Given:
  unknown token
When:
  AS returns {"active":false}
Then:
  as_introspection_verdict{inactive} increments 1
  no fabricated reason "expired"
  no token identifier in labels
```

If the AS has internal reason recording, unit tests must simulate a token that is **both revoked and expired** and assert the documented precedence, preventing refactors from shifting reasons randomly.

## 31. Unit testing the RS wrapper: rejected is not AS inactive

`MeteredOpaqueTokenIntrospector` in Section 9 only knows the delegate's outcome.

```java
package com.example.orders.observability;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class MeteredOpaqueTokenIntrospectorTest {

    private static final String METRIC =
        "oauth.rs.introspector.outcomes";

    @Test
    void successfulDelegateProducesPrincipalReturnedNotInactive() {
        try (var registry = new SimpleMeterRegistry()) {
            OpaqueTokenIntrospector trustedFake = token ->
                new DefaultOAuth2AuthenticatedPrincipal(
                    "customer-123",
                    Map.of("sub", "customer-123"),
                    List.of());

            var metered = new MeteredOpaqueTokenIntrospector(
                trustedFake, registry, "orders-api");

            metered.introspect("AT_TEST_ONLY");

            assertEquals(1.0,
                registry.get(METRIC)
                    .tags("resource_server", "orders-api",
                          "outcome", "principal_returned")
                    .counter().count());
        }
    }

    @Test
    void badOpaqueTokenCountsAsRejectionNotProvenAsInactive() {
        try (var registry = new SimpleMeterRegistry()) {
            OpaqueTokenIntrospector delegate = token -> {
                throw new BadOpaqueTokenException("invalid_token");
            };

            var metered = new MeteredOpaqueTokenIntrospector(
                delegate, registry, "orders-api");

            assertThrows(BadOpaqueTokenException.class,
                () -> metered.introspect("AT_TEST_INVALID"));

            assertEquals(1.0,
                registry.get(METRIC)
                    .tags("resource_server", "orders-api",
                          "outcome", "token_rejected")
                    .counter().count());
        }
    }

    @Test
    void dependencyErrorIsNotTokenInactive() {
        try (var registry = new SimpleMeterRegistry()) {
            OpaqueTokenIntrospector delegate = token -> {
                throw new OAuth2IntrospectionException("AS unavailable");
            };

            var metered = new MeteredOpaqueTokenIntrospector(
                delegate, registry, "orders-api");

            assertThrows(OAuth2IntrospectionException.class,
                () -> metered.introspect("AT_TEST_ANY"));

            assertEquals(1.0,
                registry.get(METRIC)
                    .tags("resource_server", "orders-api",
                          "outcome", "introspection_failed")
                    .counter().count());

            assertEquals(0.0,
                registry.get(METRIC)
                    .tags("resource_server", "orders-api",
                          "outcome", "token_rejected")
                    .counter().count());
        }
    }
}
```

**This is a unit test of the wrapper**; it does not test HTTP AS statuses, parsed `active` fields, or production OAuth policies. The fake delegate only verifies **correct counter increments per exception type without swallowing errors**. Tests running against actual versions must also account for subclassed/wrapped exceptions thrown by HTTP client/proxy libraries.

### 31.1. When a custom audience decorator also throws `BadOpaqueTokenException`

Test:

```text
AS response: 200 active=true, aud=payments
RS: orders-api expected aud=orders
Audience guard: reject

Expected:
  raw AS verdicts{active} +1
  RS local_denials{wrong_audience} +1
  wrapper token_rejected +1 (if wrapper surrounds guard)
  raw AS verdicts{inactive} +0
```

If a test only asserts `token_rejected == 1`, it does not prove the system separates local policy from AS inactive. Include this case to catch double counting.

## 32. Testing a strict `active` parser: boolean, no type coercion

A telemetry parser must **distinguish JSON boolean `false`** from malformed variants:

```json
{"active":false}
```

```json
{"active":"false"}
```

```json
{"active":0}
```

```json
{"error":"temporarily_unavailable"}
```

With Jackson, a class **reading a response body already verified by the HTTP client** can look like:

```java
package com.example.orders.observability;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class IntrospectionVerdictRecorder {

    private final ObjectMapper json;
    private final Counter active;
    private final Counter inactive;
    private final Counter invalidSchema;

    public IntrospectionVerdictRecorder(
            ObjectMapper json,
            MeterRegistry registry) {
        this.json = json;
        String verdictMetric = "oauth.introspection.verdicts";
        this.active = Counter.builder(verdictMetric)
            .tag("resource_server", "orders-api")
            .tag("verdict", "active")
            .register(registry);
        this.inactive = Counter.builder(verdictMetric)
            .tag("resource_server", "orders-api")
            .tag("verdict", "inactive")
            .register(registry);
        this.invalidSchema =
            Counter.builder("oauth.introspection.protocol.errors")
                .tag("resource_server", "orders-api")
                .tag("error_class", "invalid_active_type")
                .register(registry);
    }

    // Chỉ gọi sau HTTP 200 từ trusted introspection endpoint.
    public boolean parseAndRecord(String responseBody)
            throws JsonProcessingException {

        JsonNode root = json.readTree(responseBody);
        JsonNode flag = root == null ? null : root.get("active");

        if (root == null || !root.isObject()
                || flag == null || !flag.isBoolean()) {
            invalidSchema.increment();
            throw new IllegalArgumentException(
                "Invalid introspection response");
        }
        boolean verdict = flag.booleanValue();
        if (verdict) {
            active.increment();
        } else {
            inactive.increment();
        }
        return verdict;
    }
}
```

**Limitations of the code snippet:** This is an **illustrative parser/telemetry component**, not a replacement for Spring's `SpringOpaqueTokenIntrospector`. Call it only during **trusted HTTP 200 response handling** after verifying the endpoint/TLS/RS caller contract, and only **once per response**. It does not handle size/depth limits, duplicate JSON keys, invalid UTF-8, streaming bodies, or full metadata claims; production AS parsers must handle those. If Jackson throws `JsonProcessingException` before schema validation, the integration layer must record `protocol_error` **once**, never ignoring it and never folding it into inactive. Do not log `responseBody`.

### 32.1. JUnit check for counter deltas

```java
package com.example.orders.observability;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class IntrospectionVerdictRecorderTest {

    @Test
    void countsOnlyActualBooleanFalseAsInactive() throws Exception {
        try (var registry = new SimpleMeterRegistry()) {
            var recorder = new IntrospectionVerdictRecorder(
                new ObjectMapper(), registry);

            recorder.parseAndRecord("{\"active\":false}");
            assertThrows(IllegalArgumentException.class,
                () -> recorder.parseAndRecord("{\"active\":\"false\"}"));
            assertThrows(IllegalArgumentException.class,
                () -> recorder.parseAndRecord("{\"active\":0}"));

            assertEquals(1.0,
                registry.get("oauth.introspection.verdicts")
                    .tags("resource_server", "orders-api",
                          "verdict", "inactive")
                    .counter().count());
            assertEquals(2.0,
                registry.get("oauth.introspection.protocol.errors")
                    .tag("error_class", "invalid_active_type")
                    .counter().count());
        }
    }
}
```

This test proves **boolean parsing + metric deltas**. To prove **HTTP 401/429/5xx never enter the parser**, write an HTTP transport integration test with an AS stub/MockWebServer; do not call the parser directly on an HTTP 401 body and treat that as a network test.

### 32.2. Do not let the parser grant privileges

`parseAndRecord` returning a boolean **does not create an OAuth principal**. When it returns true, the Resource Server still must check `aud`, `scope`, `exp` (per contract), `tenant_id`, and sender binding. Parser returns false → never create an Authentication. If the AS serializer returns a malformed body, fail closed.

## 33. HTTP integration tests: a matrix distinguishing outcome types

With Spring Boot/Spring Security, use a **real Bearer header + real Resource Server filter/provider**, and **mock the AS over HTTP** (WireMock/MockWebServer), not just `MockMvc.with(opaqueToken())`.

### 33.1. Fixtures and expected counter deltas

| AS stub response | Received verdict inactive | Error metric | API behavior |
|---|---:|---|---|
| `200 {"active":true,...}` | +0 | None | May return 200 after aud/scope/object checks |
| `200 {"active":false}` | **+1** | None | No principal created; typically 401 |
| `200 {"active":"false"}` | +0 | `protocol_error +1` | Fail closed |
| `200 {}` | +0 | `protocol_error +1` | Fail closed |
| `200` malformed JSON | +0 | `json_parse_error +1` | Fail closed |
| AS HTTP `401` | +0 | `as_http_401 +1` | Fail closed; RS caller error |
| AS HTTP `403` | +0 | `as_http_403 +1` | Fail closed |
| AS HTTP `429` | +0 | `as_http_429 +1` | Fail closed |
| AS HTTP `500` | +0 | `as_http_5xx +1` | Fail closed |
| AS HTTP `503` | +0 | `as_http_5xx +1` | Fail closed |
| Connect timeout | +0 | `timeout +1` | Fail closed |
| TLS hostname verification fail | +0 | `tls_error +1` | Fail closed |

**Expected deltas apply only to instrumentation properly wired into transport/parser**, not default Spring metrics. If a custom Java `IntrospectionVerdictRecorder` is invoked once on HTTP 200, tests can assert exact deltas; if only a wrapper records `token_rejected`, do not expect a `raw inactive verdict` counter to appear on its own.

### 33.2. Concrete test steps

1. Start the test AS stub on loopback with the configured response.
2. Point the RS introspection URI and RS test credentials at the stub.
3. Send a request with `Authorization: Bearer AT_TEST_INACTIVE`, **without using `with(opaqueToken())`**.
4. Assert the stub received `POST /introspect` and the form contained the test token; **do not print the token to logs**.
5. Assert the protected API HTTP status matches the real `AuthenticationEntryPoint`.
6. Assert controller/DB mutations are not invoked when inactive.
7. Assert the **in-memory `MeterRegistry`** shows a delta of exactly 1 inactive verdict, if parser instrumentation is wired.
8. Switch the stub to HTTP 401, 429, 503, and timeout; assert **inactive delta = 0**, error delta = 1.
9. Test HTTP retries; assert attempt count increases with attempts while verdict count only increases with real parsed responses.
10. Assert raw tokens/RS secrets do not appear in telemetry.

### 33.3. Testing with caching enabled

Send two requests with the same `AT_TEST_INACTIVE`:

```text
first request:
  cache miss
  AS response active:false
  verdict inactive +1
  API denied +1

second request within approved negative-cache TTL:
  cache hit_negative +1
  AS no new HTTP request
  verdict inactive +0
  API denied +1
```

If tokens are not negative-cached under policy, the second request may call the AS again. Test expectations must reflect the running cache implementation; do not assume Spring Security caches introspection by default.

### 33.4. Be careful with the `opaqueToken()` test helper

`SecurityMockMvcRequestPostProcessors.opaqueToken()` creates a preauthenticated `BearerTokenAuthentication` for testing authorization. It does not invoke HTTP `/introspect`; therefore **do not use this helper to assert AS inactive metrics**. Use it to test scope/tenant mapping, and test AS metrics separately at the HTTP layer.

## 34. Testing cardinality bounds and never recording raw tokens

Having a `MeterRegistry` and seemingly safe labels is not enough. Test with **attacker-controlled input** to prove series counts remain bounded.

### 34.1. Define a series budget

Suppose the service allows:

```text
resource_server: 5 values
issuer_alias:    3 values
region:          4 values
verdict:         2 values

Expected upper bound for this metric:
    5 × 3 × 4 × 2 = 120 series
```

This is an **example budget**. When adding labels, recalculate the number of combinations along with histogram buckets, process replicas, retention, and scrape intervals.

### 34.2. Negative test sending 10,000 distinct tokens

```text
Given:
  10,000 fake bearer strings, each unique
  one RS name, one trusted issuer alias
  2 allowed verdict values

When:
  10,000 responses are classified/instrumented

Then:
  verdict series count remains <= 2
  no time series includes token value or token fingerprint
  app memory does not grow linearly with unique token strings
```

If code calls `Counter.builder(...).tag("token",rawToken)`, the test must FAIL because it creates a metric series per token. Do not try to “fix” it by using plain SHA-256 of the token as a label: it still creates per-token series and can enable correlation.

### 34.3. Guarding with MeterFilter and allowlists

Micrometer `MeterFilter` can help enforce upper bounds on tags or deny meters, but **design code never to accept untrusted labels in the first place**. `MeterFilter` does not erase tokens already leaked into source logs/traces, and hitting a full cap can blind observability. Test **both label hygiene and series budgets**, not just the cardinality cap.

### 34.4. Testing telemetry privacy with a token sentinel

In CI/staging, send a fake credential containing an easily recognizable string:

```text
AT_TEST_SENTINEL_MUST_NOT_APPEAR_41A3
```

After the test, verify:

- `/actuator/prometheus` does not contain the sentinel.
- Structured logs and traces do not contain the sentinel.
- AS HTTP request bodies are not dumped in debug/error logs.
- `AuthenticationEntryPoint`/error bodies do not reflect the token.
- No tokens/secrets appear in annotations/exemplars.

Do not use a real production bearer AT or client secret as the sentinel.

## 35. Combined unit tests: one API request can produce multiple metric types

Build an **event accounting table** before writing integration tests:

| Scenario | HTTP attempts | Valid verdicts | Cache hits | API denied | Local authorization deny |
|---|---:|---:|---:|---:|---:|
| One active AT, cache miss, request allowed | 1 | 1 active | 0 | 0 | 0 |
| One inactive AT, cache miss, request rejected | 1 | 1 inactive | 0 | 1 | 0 |
| One inactive AT, negative-cache hit | 0 | 0 | 1 negative | 1 | 0 |
| AS 503, no retry, no cache | 1 | 0 | 0 | 1 due to dependency | 0 |
| AS 503 then retry 200 inactive | 2 | 1 inactive | 0 | 1 | 0 |
| AS 200 active, wrong audience | 1 | 1 active | 0 | 1 local authn/policy | 1 wrong-audience |
| AS 200 active, insufficient scope | 1 | 1 active | 0 | 1 authorization | 1 insufficient-scope |
| 20 concurrent requests single-flight, inactive | 1 | 1 inactive | 0 | 20 | 0 |

**Counts are expectations of a specific model**, assuming one verification per request, with no hidden requests or other middleware. If actual Spring filters involve multiple security chains/dispatches, tests must measure the exact boundary and not silently re-increment each metric when exceptions are re-handled.

### 35.1. Do not use the AS inactive metric as a proxy for API HTTP 401

An API request can receive 401 **before introspection** due to a missing Authorization header. `API 401` can exceed `AS inactive` without any error. Conversely, one AS introspection result can be reused across many API requests via single-flight; unequal counts across the two layers are normal.

### 35.2. Do not use HTTP error count as failed request count

A request with 3 failed retries that ultimately succeeds:

```text
http_errors += 3
logical_authentication_failure += 0
logical_authentication_success += 1
```

If a dashboard says “300% request failure” by dividing 3 failed attempts by 1 logical request, that is the **wrong denominator**. You can report **3 errors per logical call**, but do not call it 300% failed user requests.

## 36. Synthetic probes for checking expiration-to-denial and revoke-to-denial

The inactive metric only measures observed AS verdicts; it does not prove expiration/revocation is enforced promptly across all RSs. Use **synthetic credentials** created in a test tenant/account isolated from production data.

### 36.1. Expiration-to-denial probe

```mermaid
sequenceDiagram
    autonumber
    participant P as Synthetic Probe
    participant A as Authorization Server
    participant R as Resource Server
    P->>A: Obtain test opaque AT, short configured lifetime
    A-->>P: AT_TEST with expiration known to test framework
    P->>R: Request before expiration
    R-->>P: Allowed if valid grant/policy
    Note over P: Controlled wait/clock advancement in test environment
    P->>R: Request at/after expiration
    R-->>P: Denied
    P->>P: Record expiration-to-denial safety result
```

With an in-house AS supporting an injectable `Clock`, test exact `exp-ε`/`exp`/`exp+ε` boundaries using a test clock. With an external AS lacking a test clock, use short-lived test ATs in a valid test environment—**never change the OS clock of a production or shared CI host**.

**Important:** The probe must identify **the time authentication is performed**, not merely see a request finish after expiration. A request that begins valid before `exp` may complete after `exp` if policy does not require transaction-level rechecks.

### 36.2. Revocation-to-denial probe

```text
1. AS issues AT_PROBE with correct audience/scope.
2. Probe confirms RS initially accepts it.
3. AS revokes AT_PROBE at timestamp T0.
4. Probe sends safe idempotent requests via each RS replica/region.
5. Record earliest denial and latest acceptance.
6. Assert all instances deny within approved SLO.
7. Never reuse test AT for production business actions.
```

Do not treat **HTTP 503/AS outage** as valid proof that revocation was enforced by the AS: the RS may be failing closed due to a dependency error rather than reflecting revocation. The probe must distinguish an **inactive token verdict** from **unable to verify**.

### 36.3. Probes must not inflate false alerts

Tag synthetic clients under an **allowlisted test profile** in the AS/RS, with a bounded metric namespace/label group for dashboard filtering where permitted. Do not put raw ATs or arbitrary test-run IDs into labels; run probes at safe rates/limits and document planned test windows.

### 36.4. When the AS returns `active:false` because the caller is disallowed

If a probe loses RS caller permission and receives inactive, it could falsely “pass” revoke-to-denial. Verify the probe has a **healthy authorization path** before revocation, and that AS status/caller policy remain healthy afterward. When measuring the revocation SLO, separate denials caused by **target token state** from denials caused by **dependency/caller** issues.

## 37. Runbook: sudden spike in inactive verdicts

A playbook should proceed from **metric definition → sample validity → root-cause verification**.

### 37.1. Step 1 — Verify the counter

1. Confirm whether the metric is **AS decision**, **RS received verdict**, or **API rejection**.
2. Verify `verdict=inactive` labels increment only when a JSON boolean `false` is received.
3. Check scrape health, counter resets, and deployment/restart timestamps.
4. Check the traffic floor and whether the denominator has enough samples.
5. Check whether a cache/retry/single-flight rollout changed the number of AS calls.

### 37.2. Step 2 — Check AS health and dependency errors

6. Inspect HTTP 401/403/429/5xx/timeouts and p95/p99.
7. If AS caller 401 rises, check secret rotation and RS caller permissions.
8. If 429/5xx rises, investigate AS quotas, pool limits, and retry storms.
9. If valid verdicts drop due to an AS outage, **do not call a low inactive ratio healthy**.

### 37.3. Step 3 — Cross-check client behavior and AS lifecycle

10. Was there a client release, logout-all, forced revocation, or key/secret rotation?
11. Did protected API RPS or 401 `invalid_token` increase?
12. Did refresh token rotation/reuse detection cause clients to keep retrying an old AT?
13. Are scheduled synthetic probes or load tests running?
14. Did AS internal aggregate revoke/expired events rise? **Do not treat RS inactive as the exact reason.**

### 37.4. Step 4 — Look for signs of abuse without leaking secrets

15. Check edge rate limits and bot/token spray signals via **safe aggregates**.
16. Check HTTP attempts per logical call and cache miss rate.
17. Check AS token-store lookup latency, DB CPU, and network.
18. If token compromise is suspected, switch to the incident-response workflow; inspect revocations, sender-constrained tokens, DPoP/mTLS, and audits with proper authorization.
19. Do not turn on debug logging of full `Authorization`/`token` form bodies to “know exactly who”.

### 37.5. Step 5 — Evaluate remediation

20. After fixing the client/AS/rate limiting, monitor **inactive ratio + AS errors + cache hits** together.
21. Run smoke tests for AS `active:false` and dependency HTTP 401/429 classification.
22. Verify authentication fails closed with no protected side effects.
23. Confirm telemetry contains no tokens after temporary debug flags were toggled.

## 38. Incident scenario A: mobile app keeps using expired access tokens

### 38.1. Symptoms

```text
13:00 Mobile client release vNext
13:05 RS observed inactive verdict rate x8
13:06 API 401 invalid_token rate x7
13:07 AS latency/p95 normal, AS 429 near zero
13:10 Mobile refresh/token endpoint error rate increased
```

### 38.2. Interpretation

This **could** be a client refresh/lifetime logic bug—such as the client misreading `expires_in` (seconds) as milliseconds, or refresh token rotation concurrency causing an old AT to be retried repeatedly. Still, `active:false` alone does not tell which tokens expired.

### 38.3. Safe investigation

- Compare 401/inactive rates by **allowlisted application family/release channel**, not by raw device IDs.
- Inspect AS token issuance/grant-refresh aggregate errors.
- Check whether clients retry the same old AT indefinitely.
- Test with a fixed AS clock and short-TTL tokens in a test environment.
- If the client token cache uses the wrong `audience`/tenant, separate policy errors from inactive.

### 38.4. Remediation

Fix refresh coordination, `expires_in` units, and retry budgets. Do not blindly extend AT TTLs or disable revocation/introspection just to bring the inactive ratio down.

## 39. Incident scenario B: token spray causes a flood of `active:false`

### 39.1. Symptoms

```text
Inbound protected requests:      +1000%
AS fresh introspection attempts: +1500%
AS active:false verdicts:        +1700%
Positive cache hit ratio:        -80%
AS HTTP 429:                      rising
```

### 39.2. What metrics can and cannot say

The numbers suggest **many unaccepted tokens**, potentially from random token spraying, a client bug, or a load test. Aggregate metrics **do not prove attacker identity** and do not reveal the exact count of unique tokens.

### 39.3. Actions

1. Limit request/header size and rate at ingress.
2. Reduce retry amplification via bounded deadlines/circuit breakers.
3. Enforce per-RS caller quotas at the AS.
4. Check AS token-store CPU/DB pools and latency.
5. Analyze abuse through protected security event logs with privacy controls; do not push raw tokens into Prometheus.
6. Confirm the RS fails closed when throttled by the AS and never builds a principal from stale cached results.
7. After mitigation, check traffic and data-plane errors alongside inactive metrics.

## 40. Incident scenario C: introspection secret rotation causes 401 errors

### 40.1. Signs

```text
AS HTTP 401 -> spikes to 80% attempts
RS valid verdicts -> near zero
RS API authentication errors -> spike
RS observed inactive verdicts -> may drop
```

### 40.2. Common misinterpretation

**80% of user tokens were not revoked.** AS HTTP 401 is a **caller authentication failure**; no verdict on the bearer AT was produced yet. If the system increments `inactive` for every exception, the dashboard will mislead you.

### 40.3. Remediation

- Check RS `client-id`/`client-secret` in the secret manager, secret version, and rollout order.
- Check AS caller permissions and introspection endpoint allowlist.
- Rotate/roll back only the affected RS's credential; do not borrow Payments' secret for Orders as a quick fix.
- Verify TLS and per-RS routing before returning to normal.
- Test that `AS_HTTP_401` increments while `verdict=inactive` **does not increment** when only 401 occurs.
- Do not instruct users to refresh/log in again as a fix for a broken RS secret.

## 41. Incident scenario D: token revoked yet RS still returns 200

### 41.1. Misleading observation

```text
AS revoke event was recorded at T0
AS test introspection returns active:false at T0+1s
RS positive cache TTL is 30s
At T0+5s, RS still accepts AT_PROBE from cache

RS received inactive verdict metric: 0 during the cache window
```

**`inactive=0` does not mean the token is still valid.** It shows there were **no fresh introspection responses** at the RS within the measured window.

### 41.2. Signals actually needed

- Positive cache hits and remaining TTL.
- Synthetic revoke-to-denial from the AS revoke timestamp.
- Current AS `active:false` state for a trusted caller.
- RS instances/regions still accepting requests.
- Cache policy version/invalidation event delivery.

### 41.3. Actions

Audit cache TTL, event invalidation, `exp` bounds, and replication lag. If policy requires revoke-to-denial ≤ 5 seconds while cache TTL = 30 seconds **without reliable invalidation**, the design does not meet the SLO. **Do not extend stale caches** to “preserve availability” during an AS outage.

## 42. Incident scenario E: multi-region RS/AS produce inconsistent results

```text
RS ap-southeast -> AS replica A -> active:false
RS eu-west      -> AS replica B -> active:true
For same controlled test AT and equivalent allowed caller policy
```

Differences can stem from:

- AS token-store replication lag.
- Different AS caller authorization per region.
- Clock skew affecting expiration.
- Region-specific policy/code versions.
- Positive cache in one RS vs. fresh AS response in another.

Do not use system-wide total inactive to diagnose. Compare **region + issuer alias + RS caller group** (bounded labels), run safe synthetic probes, and reconcile AS state with cache freshness. Do not paste raw ATs/AS secrets into tickets; keep correlation via request IDs and restricted-access audits.

## 43. Inactive token metrics test matrix

A critical security metric must be tested for **semantic correctness**, **negative/fault behavior**, **cardinality/privacy**, and **cross-layer consistency**. The following matrix categorizes by measurement point and guaranteed outcomes.

| Test case | Measurement point | Expected behavior |
|---|---|---|
| AS response `active:true` | AS verdict recorder | Increment `active` exactly once |
| AS response `active:false` | AS verdict recorder | Increment `inactive` exactly once |
| AS unknown token | AS decision | May be inactive; do not log `expired` if unknown |
| AS expired token | AS internal evaluator | Inactive; internal reason expired if AS actually checked |
| AS revoked token | AS internal evaluator | Inactive; internal reason revoked if source of truth exists |
| AS token both expired and revoked | AS internal evaluator | Stable primary-reason precedence if reason is recorded |
| AS caller not allowed to know token | AS privacy policy | May be inactive, do not leak token existence |
| AS caller not authenticated | AS HTTP 401 | **Do not increment inactive verdict** |
| AS caller not authorized for endpoint | AS HTTP 403 | **Do not increment inactive verdict** |
| AS throttles before token evaluation | AS HTTP 429 | **Do not increment inactive verdict** |
| AS internal exception | AS HTTP 5xx | **Do not increment inactive verdict** |
| AS builds response then connection drops | AS vs. RS counters | AS response decision may increment, RS has no verdict |
| AS callback records counter twice | AS instrumentation | Test catches duplicate increment |
| HTTP 200 `active:true` | RS parser | Increment received-active, not inactive |
| HTTP 200 `active:false` | RS parser | Increment received-inactive, no error |
| HTTP 200 `active:"false"` | RS parser | Protocol error, inactive +0 |
| HTTP 200 `active:0` | RS parser | Protocol error, inactive +0 |
| HTTP 200 `active:null` | RS parser | Protocol error, inactive +0 |
| HTTP 200 missing `active` | RS parser | Protocol error, inactive +0 |
| HTTP 200 body not a JSON object | RS parser | Protocol error, inactive +0 |
| HTTP 200 malformed JSON | RS parser | Parse error, inactive +0 |
| HTTP 200 duplicate `active` keys | RS parser | Reject/handle per strict agreed JSON contract |
| HTTP 200 oversized/deep body | RS parser | Bounded rejection; no principal |
| HTTP 401 from introspection | RS HTTP client | AS caller auth error, no verdict |
| HTTP 403 from introspection | RS HTTP client | AS caller policy error, no verdict |
| HTTP 429 from introspection | RS HTTP client | Throttled error, no verdict |
| HTTP 500/503 | RS HTTP client | Dependency error, no verdict |
| Connect timeout | RS HTTP client | Transport error, no verdict |
| TLS certificate/hostname failure | RS HTTP client | TLS error, no verdict |
| DNS failure | RS HTTP client | Transport error, no verdict |
| HTTP retry 503 then 200 inactive | Attempts + verdicts | Attempts +2, error +1, inactive +1 |
| HTTP retry 429 then timeout | Attempts + errors | Attempts +2, inactive +0 |
| Single-flight request | RS concurrency | One HTTP attempt/verdict, N request decisions |
| Cache positive hit | RS cache | Cache hit +1, fresh AS verdict +0 |
| Cache negative hit | RS cache | Negative hit +1, received-inactive +0 |
| Cache miss | RS cache | Miss +1; AS attempt when permitted |
| Cache TTL exceeds `exp` | RS cache | Test FAILS if stale positive served |
| Cache entry TTL expired, AS timeout | RS cache/RS auth | Fail closed; not a fake inactive verdict |
| Revocation event within positive TTL | Synthetic probe | Denial within approved freshness budget |
| AS replica lag on newly issued AT | Negative cache | Do not retain false verdict beyond policy |
| Active token with wrong audience | RS local guard | AS active +1, wrong-audience deny +1, inactive +0 |
| Active token with insufficient scope | RS authorization | AS active +1, scope deny +1, inactive +0 |
| Active token with wrong tenant | RS authorization | AS active +1, tenant deny +1, inactive +0 |
| Active token with wrong owner | RS domain authorization | AS active +1, object deny +1, inactive +0 |
| Expired AT + correct scope | AS/RS | Inactive reject, does not enter controller |
| Revoked AT + future exp | AS/RS | Inactive reject, does not enter controller |
| Refresh old AT via RT | AS/client | Old AT does not “come back to life”; measure new token separately |
| `opaqueToken()` MockMvc helper | Test layer | No HTTP introspection metric if only faking principal |
| Real Bearer HTTP test | Filter/provider integration | Stub AS is called, exact response metrics |
| Misconfigured AS secret rotation | Dependency | AS 401 errors rise, inactive verdict does not falsely rise |
| Synthetic expiry probe | RS/AS | Deny after exp; exact metric reason if observed |
| Synthetic revoke probe | AS/RS | Deny after revoke within SLO, not confused with AS outage |
| 10,000 random bearer strings | Load test | Bounded CPU/memory/series; no user/AT labels |
| Oversized Authorization header | Gateway/RS | Reject before costly AS call per limit |
| High-cardinality tenant header | Label hygiene | No tenant-based metric series explosion |
| Missing DPoP proof but active token | RS sender guard | Local reject, AS inactive does not auto-increment |
| mTLS cert mismatch but active token | RS sender guard | Local reject, AS inactive does not auto-increment |
| Multi-issuer same `sub` | RS/AS identity | Do not join identity by bare subject alone |
| Arbitrary client `X-Issuer` | Security routing | Do not call attacker AS endpoint |
| Duplicate app metric registration | Micrometer config | Do not double count on a single event |
| Application restart resets counter | PromQL | `rate`/`increase` handles reset properly |
| Prometheus scrape missing | Observability | No Data instead of “0% inactive” |
| AS timeout makes verdicts ≈0 | Dashboard | Alert AS outage, do not report all tokens valid |
| Public metrics export endpoint | Security integration | Disallow unauthorized access per policy |
| Fake token sentinel | Log/trace/metrics scan | No raw token/secret leaked |
| 1% sampled traces | Aggregation | Counter not scaled wrongly by trace sampling |
| HTTP 200 before parser runs | Instrumentation | Do not increment active/inactive in pure HTTP middleware |
| Multiple security chains | Spring Security | Only the right boundary increments the metric |
| Same token sent to Orders/Payments | AS caller policy | Separate resource/caller context, do not treat as unique |
| Many RS pods, AS regional replicas | E2E | Separate region/issuer alias and detect split brain |
| AS authoritative reason unavailable | AS internal telemetry | Do not fill in guessed reasons |
| Stale/absent Prometheus histogram buckets | Dashboard | Show unconfigured metric, do not report p99 as 0 |

### 43.1. PASS criteria under five invariants

```text
Verdict invariant:
  only parsed HTTP 200 "active": boolean contributes to RS verdict counter.

Classification invariant:
  AS transport/authentication errors never count as token inactive.

Accounting invariant:
  retries/cache/single-flight are tracked independently without double count.

Security invariant:
  inactive token does not create an authenticated principal or protected action.

Privacy invariant:
  raw AT/RT, secrets and arbitrary identities never enter metric labels.
```

### 43.2. Which test level provides which evidence?

| Level | Tooling | Evidence |
|---|---|---|
| Pure Java recorder | JUnit + `SimpleMeterRegistry` | Exact counter deltas |
| Parser | JUnit + Jackson malformed fixtures | Boolean-only semantics |
| RS HTTP transport | Spring Boot + AS HTTP stub | AS 401/429/5xx differ from 200 inactive |
| RS security filter | MockMvc real Bearer header | Inactive never enters controller |
| AS contract | Test AS/token-store with controllable clock | Expired/revoked → `active:false` |
| Cache | Fake ticker / Redis test environment | Negative/positive hits do not count fake verdicts |
| Prometheus exporter | `/actuator/prometheus` in staging | Exact exported name/label/type |
| Multi-pod/region | Synthetic probe | Freshness and consistency |
| Security/privacy | Sentinel scan + access test | No leaked credentials/sensitive claims |

## 44. Common misconceptions about the inactive metric

**“`active:false` means the token has definitely expired.”** False. It may be revoked, unknown, or the RS caller may not be allowed to know about the token.

**“`active:false` means the AS is failing.”** No. It can be a completely valid HTTP 200 response.

**“AS HTTP 401 means the user's access token is invalid.”** Not necessarily. It usually means the **RS introspection caller's** credentials are wrong.

**“HTTP 429 from `/introspect` is also inactive.”** False. The AS is rate-limiting; no token verdict has been produced.

**“HTTP 200 automatically means the token is active.”** False. You must parse the JSON boolean `active`.

**“The string `active:"false"` is also boolean false.”** Not under RFC 7662. A strict parser must reject the wrong type.

**“An inactive counter counts unique revoked tokens.”** False. It usually counts **received responses/decisions**, which can repeat many times for a single token.

**“AS and RS both see 100 inactive, so the total is 200.”** No. Both layers may be observing the exact same 100 events.

**“One API request only makes one introspection attempt.”** Not if there are retries or multiple security checks.

**“Every failed HTTP attempt is a failed logical authentication request.”** Not if a subsequent retry succeeds.

**“A negative-cache hit is a fresh AS response.”** False. It makes no HTTP request.

**“Cache hits need no telemetry.”** False. They alter the denominator and can mask stale-grant bugs.

**“A positive cache needs no `exp` bound if its TTL is small.”** False. A 5-second TTL still exceeds `exp` if the token only had 1 second left.

**“`active:false` and API HTTP 401 can be added to the same counter.”** Not if the metric is defined as an introspection verdict.

**“`BadOpaqueTokenException` always means the AS returned `active:false`.”** Not with custom audience/expiry/tenant decorators.

**“`active:true` always leads to API 200.”** No. Scope/audience/tenant/object policies can still reject it.

**“Missing `scope` means the token is inactive.”** No. A token can be active while lacking sufficient scope.

**“The lower the inactive metric, the safer the system.”** No. A fail-open system or an unresponsive AS can also make inactive look low.

**“0% inactive ratio during an AS 503 means all tokens are valid.”** No. Practically no verdicts are arriving.

**“If the inactive rate is high, disabling introspection caching will always reduce load.”** No. Disabling cache can increase AS calls and worsen the situation.

**“If the inactive rate is high, extending token lifetime is the best fix.”** No. That can widen the replay window and mask refresh bugs.

**“A `token_hash` label is no longer sensitive.”** Not necessarily. It carries correlation risk and high cardinality.

**“Tenant ID is not a secret, so use it freely as a metric label.”** No. It can be business-sensitive and explode series counts.

**“The tenant in the URL is the tenant authorized by the token.”** No. The URL is client-chosen; inactive responses usually lack a verified tenant.

**“Using email/`sub` to analyze inactive verdicts is more accurate.”** It does not belong in Prometheus labels; moreover, inactive verdicts may not even include a subject.

**“If we have trace IDs, we can drop request IDs and AS event context.”** No. Trace sampling and privacy/access controls differ.

**“1% sampled traces can simply be scaled up to get exact inactive counts.”** Not without a valid sampling design and proper weighting.

**“A Prometheus counter dropping after a pod restart means the AS has fewer errors.”** No. Counters reset; use `rate`/`increase` appropriately.

**“`increase()` is always an exact integer.”** No. It is an extrapolation over scrape samples.

**“`clamp_min(denominator,1)` makes no-data dashboards accurate.”** It can fabricate a false 0% when the AS has no verdicts.

**“A 10% inactive alert fits every service.”** No. Baselines vary by API, token TTL, client version, and traffic.

**“Seeing a token accepted after revocation while the inactive metric is 0 means the AS didn't revoke it.”** No. The RS may be using a stale positive cache without asking the AS.

**“A synthetic probe only needs to see HTTP 503 after revocation to PASS.”** No. That is a dependency failure and does not prove AS revocation is enforced.

**“The AS can return internal revoke reasons to every RS for easier debugging.”** Not by default. RFC 7662 inactive responses protect token existence/metadata.

**“Enabling HTTP client wire logging makes investigation safe.”** Dangerous if bodies contain `token=...` or Basic credentials.

**“Micrometer includes a token inactive metric automatically when Actuator is added.”** No. Outcome-specific instrumentation is required.

**“Metrics should capture as much user info as possible.”** No. Data minimization improves security and keeps costs predictable.

**“If metrics break, requests can be allowed through to avoid disruption.”** No. Authentication and telemetry must be decoupled, always preserving fail-closed policy.

**“Seeing the AS internal reason `expired` on one event means the RS also knew it was expired.”** Not if the RS only received `active:false`. Never fabricate reasons on the RS side.

## 45. Roadmap for adding inactive metrics to a running system

If a running Spring Boot Resource Server uses `SpringOpaqueTokenIntrospector` without dedicated metrics yet, avoid starting by **catching every exception and incrementing an inactive counter**. Roll out in verifiable phases.

### 45.1. Phase 1 — Lock down the semantic contract

1. Decide whether `inactive` means **AS response created** or **RS parsed response received**.
2. Separate three groups: verdicts, transport/dependency errors, and local authentication/authorization failures.
3. Choose **one instrumentation point** per semantic counter.
4. List allowed labels and the cardinality budget.
5. Assign ownership: AS team owns `as_verdicts`, RS team owns `rs_verdicts` and `api_auth_denials`.
6. Identify whether caching exists, whether retries create multiple attempts, and which metric tracks logical calls.

### 45.2. Phase 2 — Minimal instrumentation without altering authentication behavior

- Add `MeterRegistry` and an `AsIntrospectionMetrics` recorder at the AS decision boundary if you own the AS.
- On the RS, add metrics at the HTTP client/strict parser or decorator outcome while **naming semantics accurately**.
- Emit only low-cardinality labels from trusted configuration/enums.
- Never log raw Bearer headers, token request bodies, Basic credentials, or full introspection responses.
- Use a buffered/local registry; if the exporter is down, the authentication path remains unchanged.

**Do not refactor or loosen security chains just to collect metrics.** A metric must never make an invalid token become active.

### 45.3. Phase 3 — CI and staging contract tests

At minimum:

```text
AS 200 active:false   => inactive verdict +1
AS 200 active:true    => active verdict +1
AS 200 malformed      => protocol error +1, inactive +0
AS 401/429/503        => dependency error +1, inactive +0
Cache hit_negative    => cache metric +1, fresh verdict +0
HTTP retry 503 -> 200 false:
    http_attempts +2
    http_errors +1
    verdict_inactive +1
```

Tests must also ensure protected controllers never execute on inactive tokens, counters do not double count, and test sentinels never leak into logs/metrics/traces.

### 45.4. Phase 4 — Verify the exporter and metrics cardinality

1. Verify `/actuator/prometheus` or the exporter endpoint in staging.
2. Verify Counter `_total` suffixes and real Timer histogram buckets if dashboards query them.
3. Run a load test with fake invalid tokens under safe limits.
4. Assert series counts do not grow with tokens/subjects/tenants.
5. Verify the metrics endpoint is protected and the scraper identity has no business privileges.
6. Review Prometheus scrape/remote-write capacity and retention.

### 45.5. Phase 5 — Shadow dashboards before paging

- Observe metrics long enough to cover **weekday/weekend cycles, token TTL cycles, and deploy windows**.
- Compare AS vs. RS observations accounting for retries, cache, and scrape delays.
- Establish traffic floors, baselines, and No Data dashboards.
- Temporarily use warning/triage instead of critical pages for inactive spikes lacking baselines.
- Enable on-call paging only when runbooks, alert owners, and error budgets are clear.

### 45.6. Phase 6 — Continuous operation

- Review after every change to AS introspection semantics, cache policy, or client refresh logic.
- Verify the metrics contract when upgrading Spring Boot/Security/Micrometer/BOM.
- Run synthetic expiry/revocation probes.
- Periodically review telemetry access controls and retention.
- Maintain negative tests preventing misclassification of AS HTTP 401/429/5xx as inactive.
- Monitor cost/capacity so metric collection cannot cause DoS during token spraying.

## 46. Production checklist for inactive token metrics

1. **Define the exact `inactive` event**: AS decision or RS received verdict.
2. State clearly that the metric **counts observations, not unique tokens**.
3. Distinguish **AS `200 active:false` responses** from API HTTP 401.
4. Do not assume `active:false` definitely means expired/revoked.
5. Do not treat AS HTTP 401 as an invalid user AT.
6. Do not treat AS HTTP 429/503/timeouts as an inactive verdict.
7. Strict parser requires `active` to be a JSON boolean.
8. Missing/wrong-type `active` or malformed body → protocol error.
9. For `active:false`, do not require the AS to return `sub`/`exp`/reason for the metric to work.
10. For `active:true`, the RS still checks audience/scope/expiry/tenant/domain policy.
11. AS records verdicts at **a single boundary**.
12. RS parser records received verdicts **once per parsed HTTP response**.
13. RS `OpaqueTokenIntrospector` wrapper does not infer inactive solely from `BadOpaqueTokenException`.
14. Distinguish `token_rejected` from `introspection_failed`.
15. Distinguish local `wrong_audience`/`insufficient_scope`/`wrong_tenant` from AS inactive.
16. Count outbound HTTP attempts separately from logical introspection calls.
17. Retries must increment attempts without double-counting verdicts.
18. Single-flight with multiple waiters receives only one HTTP verdict.
19. Positive cache hits do not auto-increment fresh AS verdicts.
20. Negative cache hits do not auto-increment fresh AS inactive verdicts.
21. Do not negative-cache HTTP timeouts/429/503 as inactive tokens.
22. Positive cache TTL **must not exceed `exp`** if the introspection response includes `exp`.
23. Have synthetic expiration-to-denial and revocation-to-denial probes.
24. Do not treat dependency 503 as proof that a token was revoked.
25. Metric names, units, and types are documented in the contract.
26. Micrometer Counter names and Prometheus `_total` are verified on a real exporter.
27. Histograms/Timers measure both successful and failed HTTP attempts.
28. In-flight call gauge cleans up properly on timeouts/cancellations.
29. Use `rate()/increase()` for counters; do not compare raw counters across pod restarts.
30. Compute inactive ratio as **inactive / (active + inactive) valid verdicts**.
31. Do not include AS errors in the valid-verdicts denominator.
32. Do not infer a healthy AS from a low inactive ratio when verdict coverage is low.
33. Maintain separate AS dependency error ratios and p95/p99 latencies.
34. Add a logical-call success metric if retries make per-attempt ratios hard to interpret.
35. Alerts have proper baselines, traffic floors, and `for` durations.
36. Dashboards distinguish **No Data** from **0% inactive**.
37. Separate inactive spike alerts from AS outage/HTTP 401 secret-rotation alerts.
38. Dashboards show cache hit/miss, in-flight calls, retries, and revocation freshness.
39. Never create labels from raw ATs, RTs, client secrets, or Authorization headers.
40. Never create labels from `sub`, email, session ID, `jti`, or token fingerprints.
41. Never attach unverified tenant IDs from URLs/headers to token verdicts.
42. Use resource server/issuer/region aliases from a trusted allowlist.
43. Never accept an arbitrary issuer endpoint from tokens/headers to send raw ATs.
44. Enforce a metric cardinality budget and test with 10,000 fake unique tokens.
45. Enforce retention/RBAC/network/TLS protections on the exporter and metrics backend.
46. Never reflect introspection response JSON into logs/traces.
47. Never use raw exception messages as labels.
48. Traces carry only trusted metadata sufficient for correlation, no raw credentials.
49. Internally audit expired/revoked causes only when the AS truly has a source-of-truth and privacy controls.
50. Do not expose AS internal revoke/unknown-token reasons on unauthorized customer dashboards.
51. Test `SimpleMeterRegistry` for exact active/inactive/error increments.
52. Test that the parser rejects string/number/null/missing `active`.
53. Test with an HTTP AS stub that 200 `active:false` differs from 401/429/5xx/timeouts.
54. Test the real Bearer filter path; do not use `opaqueToken()` to measure AS inactive.
55. Test that wrong scope/audience/tenant policies do not falsely increment AS inactive.
56. Test that token spraying does not cause unbounded growth in AS/RS threads, DB pools, or metric series.
57. Test that credential sentinels never appear in metrics/logs/traces.
58. Test AS/RS counters with cache/retry/single-flight against the accounting table.
59. Maintain runbooks distinguishing client refresh bugs, token spraying, secret rotation, and cache revocation lag.
60. When numbers look abnormal, **investigate using request IDs, aggregate errors, and secured audits**, never by enabling raw-token logging.

## 47. Conclusion

**Inactive token metrics** are part of security observability for OAuth 2.0 opaque access tokens, yet they are only valuable when **their semantics are clearly defined and verified**. An RFC 7662 `active:false` tells us the AS did not confirm the token as active or did not allow the caller to introspect it; it does not implicitly state whether the token expired, was revoked, belonged to a particular user/tenant, or was used by an attacker.

Therefore, a sound system should measure **multiple complementary boundaries**: AS verdicts, RS observed HTTP verdicts, HTTP attempts/errors, caching, final Authentication/Authorization decisions, and synthetic expiration/revocation freshness. One inactive access token can generate many API 401s, an AS outage can produce very few verdicts alongside many dependency errors, and a positive-cache bug can allow a revoked token to remain usable even when the inactive ratio is near 0. **No single counter captures every situation.**

On the implementation side, **instrument where the `active` boolean is actually parsed**, name local `BadOpaqueTokenException` rejections distinctly, keep counts consistent across caching/retries/single-flight, write PromQL with proper denominators/traffic floors, and pair counts with histograms and error metrics. On the security side, **never put raw bearer tokens, secrets, or arbitrary tenant/user identities into labels/traces/logs**, never turn AS errors into inactive verdicts, and never alter authentication behavior for telemetry's sake.

Once these properties are proven through **JUnit `SimpleMeterRegistry`, AS HTTP stub integration, cache/chaos tests, and synthetic revocation probes**, “inactive token metrics” become a trustworthy tool for on-call triage, diagnosing broken clients, mitigating abuse, and verifying fail-closed policies—rather than a misleading number on a dashboard.

## 48. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active` boolean, AS caller authorization, inactive responses, optional metadata, caching/privacy.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer `invalid_token`, 401/403, and `WWW-Authenticate`.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): AS, RS, OAuth client, grants, scopes, and access/refresh tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation is not synonymous with expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): audience/resource restriction.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS sender constraint.
- [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): proof validation and replay controls.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security best practices and token protections.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): `Counter`, rate, and distinction from Timer.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `Timer`, duration, counts, and distribution statistics.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): current-state measurements.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): tag filtering, cardinality controls, and metric registration.
- [Spring Boot — Metrics and Observability](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator and Micrometer integration.
- [Spring Boot — Prometheus endpoint](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.export.prometheus): registry/exporter in Spring Boot.
- [Spring Security 6.5 — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, AS verification, and principal mapping.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): `introspect(String)` contract.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming, units, and low-cardinality label conventions.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, expression rules, and alerts.
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/): metric signals and instrumentation concepts.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): span context and trace correlation.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe logging, data minimization, and sensitive-data protection.
