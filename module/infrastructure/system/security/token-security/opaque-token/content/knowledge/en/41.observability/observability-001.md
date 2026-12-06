# Introspection Metrics

An **OAuth 2.0 Resource Server (RS)** system receives an **opaque access token** as a Bearer token. Because the RS does not verify claims offline as when using a self-contained JWT, the RS usually has to call the **Authorization Server (AS)** via **Token Introspection (RFC 7662)**, or use an introspection cache entry that is still valid according to the security policy. Each verification can directly affect latency, scalability, API error rate, and the acceptance window for revoked tokens.

Consider a scenario: the dashboard shows “99.9% introspection HTTP 200”, yet users keep receiving HTTP 401. The cause may be that the AS is returning **HTTP 200 with `{"active":false}`** for many revoked tokens, or a middleware is not checking audience/scope properly. In another case, the chart only records “5xx spike”, making the operations team think the AS is failing when in fact **the Resource Server is sending the wrong introspection client secret** after rotation. A 99% cache hit ratio chart also does not prove that revoked tokens are rejected within the security SLO.

The lesson **“Introspection Metrics”** belongs to the **Observability** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. Its goal is to design metrics, traces, and logs for the path **opaque token → RFC 7662 introspection → validation → scope/audience/tenant authorization → cache/revocation**; define SLIs/SLOs, alerts, dashboards, and how to test observability. The examples use **Spring Boot 3.x, Spring Security 6.x, Micrometer, Prometheus, Grafana, OpenTelemetry, Redis, and event streams**, though the principles apply across other technologies.

**Assumptions of this lesson:**

- All URLs, tokens, issuer aliases, measurements, and credentials are **synthetic**.
- Metric/label names in examples are a **proposed schema defined by the application team**, not metrics automatically available in every Spring Security release.
- APIs/frameworks vary by version; integration tests must be run on the actual version.
- Scope, audience, expiration, revocation, and token holder binding must be verified independently of whether metric collection succeeds.
- **Never use a raw bearer token, refresh token, or introspection client secret as a metric label, log field, or trace attribute.**

> **Key takeaway:** **Introspection metrics must measure protocol outcomes, validation decisions, cache behavior, and execution duration**, without conflating them. **HTTP 200 does not mean the token is active; `active:false` is not an AS outage; a timeout does not prove the token is invalid; a missing scope is not an introspection failure; a high cache hit ratio does not prove correct revocation.**

## 1. What questions does introspection observability need to answer?

A metrics design must help answer:

1. **Is the AS responding according to the RFC 7662 protocol?**
2. **How many introspection attempts reach the AS, and what are their p50/p95/p99 latencies?**
3. **How many tokens are verified active, how many inactive, and how many responses are invalid?**
4. **Is the RS rejecting tokens with the wrong issuer/audience, expired `exp`, revoked status, or missing scope?**
5. **How many requests use a fresh positive cache instead of calling the AS?**
6. **Is the cache receiving stale entries, wrong tenant context, or losing deny markers?**
7. **Does an AS timeout lead to a dependency failure, how many times is it retried, and does it increase load on the AS?**
8. **Is the RS's AS caller `client_id` or mTLS credential failing after rotation?**
9. **How fast does the system reject revoked tokens across every RS, gateway, and region?**
10. **Is a tenant/noisy-neighbor slowing down the AS/pool/Redis for other tenants?**
11. **Do HTTP 401/403/503 responses outside the gateway originate from the RS auth gate, domain ACL, or AS unavailability?**
12. **Are raw tokens, secrets, or PII leaking through telemetry?**

If a dashboard only has three lines “QPS, p95, errors” without separating **token decision** from **transport failure**, it is not sufficient for operating opaque-token security.

### 1.1. Observing security correctness and availability in parallel

For token verification, there are two easily conflicting goals:

- **Security:** Do not grant access to invalid/revoked/wrong-audience tokens.
- **Availability:** Users with valid tokens can still use the API when the AS is slow/down, within what the security policy allows.

Failing closed on AS timeout may increase HTTP 503 while still being **security-correct**. Conversely, accepting stale `active:true` may lower 5xx and raise cache hit ratio, but **violates the revoke-to-deny SLO**. Metrics must show both sides rather than optimizing solely for “% 2xx”.

### 1.2. Status axes that must not be merged

A request can have:

```text
inbound bearer present: yes
cache lookup: miss
AS HTTP status: 200
AS introspection active: true
issuer/audience check: pass
scope check: deny (orders.write missing)
domain authorization: not reached
client HTTP status: 403 insufficient_scope
```

The corresponding metrics can increment:

```text
oauth_token_verification_requests_total{decision="verified"}
oauth_introspection_http_attempts_total{outcome="success"}
oauth_introspection_response_total{token_state="active"}
oauth_resource_authorization_total{decision="scope_denied"}
http_server_requests_seconds_count{status="403"}   # if HTTP server timer enabled
```

Do **not** increment `oauth_introspection_dependency_failures_total` just because the client received 403. These metrics describe **different stages**, so do not add them together as a single “number of requests”.

## 2. Define instrumentation boundaries before creating metrics

```mermaid
flowchart TD
    C["Client / BFF"] --> GW["API Gateway<br/>inbound metrics"]
    GW --> RS["Resource Server<br/>Bearer authentication request"]
    RS --> K{"Fresh token cache / deny?"}
    K -->|"Deny marker"| D["DENY: revoked"]
    K -->|"Fresh positive"| V["Validate resource policy"]
    K -->|"Miss/expired"| H["HTTP introspection delegate"]
    H --> AS["Authorization Server<br/>RFC 7662"]
    AS --> H
    H --> P["Parse + active decision"]
    P --> V
    V --> AUTH{"Audience/tenant/scope/object policy"}
    AUTH -->|"Allow"| OK["API operation"]
    AUTH -->|"Deny"| NO["HTTP 401/403"]
    H -->|"Dependency error"| ERROR["Fail closed / 503 policy"]
    RS -.-> OBS["Micrometer / OTel<br/>metrics & traces"]
    H -.-> OBS
    K -.-> OBS
    AUTH -.-> OBS
```

Name the three main boundaries:

| Boundary | One measurement corresponds to | Example |
| --- | --- | --- |
| **Authentication attempt** | One inbound request with a Bearer token needing verification | Client → Orders RS |
| **Introspection HTTP attempt** | One outbound POST to the AS, including retries | Orders RS → AS `/introspect` |
| **Token decision** | Final active/invalid/unknown decision for the request | Verified, denied, fail-closed |

An inbound request can have **0 HTTP attempts** on a cache hit; it can have **2–3 HTTP attempts** on retries. Do not divide `HTTP attempts` by `inbound requests` and call that the “user failure rate”.

### 2.1. Other metrics belong to separate phases

- **Cache lookup:** one check of the positive/negative/deny store.
- **AS HTTP call:** measures transport, HTTP response status, timeout.
- **RFC 7662 parse/validate:** measures metadata schema, `active`.
- **RS resource policy:** measures audience, scope, tenant/object denial.
- **Revocation propagation:** measures AS commit → stable deny at each RS.
- **Business request:** measures 2xx/4xx/5xx end-to-end.

Each phase needs a **decision owner**. Do not increment the same counter in both the HTTP client interceptor and a custom introspector and then report it as “AS requests ×2”.

### 2.2. A retries scenario

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server

    C->>R: GET /orders (Bearer T)
    R->>A: Introspection attempt 1
    Note over A: HTTP read timeout
    R->>A: Introspection attempt 2
    A-->>R: 200 active=true
    R-->>C: 200 OK if scope/domain pass
```

Under consistent counting:

```text
authentication attempts (inbound): 1
introspection HTTP attempts:       2
transport timeouts:                1
valid introspection responses:     1
authentication verified:           1
client successful requests:        1
```

Do not lump “1 timeout” into “1 failed request” when the second attempt succeeds. Have separate metrics for **request-level final outcome** and **attempt-level failure**.

## 3. RFC 7662 outcome taxonomy: HTTP response is not token state

### 3.1. HTTP 200 can be active or inactive

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

This is a **valid introspection response** for a token that is inactive/unrecognized/not visible per policy. Do not mark the AS unhealthy just because the count of `active:false` is high.

The AS can also return:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "client_id": "synthetic-dashboard",
  "exp": 1893456000
}
```

An `active:true` result is **not yet** enough to allow the request; the RS still needs audience, expiration, scope/tenant/domain, and sender proof if applicable.

### 3.2. Classification table at the exact point of origin

| Source | Outcome | Telemetry classification | Decision |
| --- | --- | --- | --- |
| AS HTTP | 200 + `active:true`, valid JSON | `http_outcome=success`, `token_state=active` | Continue RS policy |
| AS HTTP | 200 + `active:false` | `http_outcome=success`, `token_state=inactive` | Deny token |
| AS HTTP | 200 + invalid body | `http_outcome=protocol_error` | Fail closed |
| AS HTTP | 401/403 of **RS caller** | `http_outcome=caller_auth_error` | Fail closed, incident |
| AS HTTP | 429 | `http_outcome=rate_limited` | Bounded retry / fail closed |
| AS HTTP | 500/502/503/504 | `http_outcome=server_error` | Bounded retry / fail closed |
| Transport | connect/read/pool timeout | `http_outcome=timeout`, `phase=...` | Fail closed if no fresh policy |
| RS validator | AS active, wrong audience | `validation_decision=audience_denied` | Deny |
| RS validator | AS active, expired | `validation_decision=expired_denied` | Deny |
| RS authorization | AS active, missing scope | `authorization_decision=scope_denied` | 403 insufficient_scope |
| RS domain | ACL/tenant not permitted | `authorization_decision=domain_denied` | 403/404 policy |
| Cache | Trusted revoke marker | `cache_decision=deny_hit` | Deny token immediately |

**AS HTTP 401** due to wrong introspection credentials is not client-facing **401 `invalid_token`**. If metrics merge both, the system may be misdiagnosed by the operations team as “all tokens expired” and cause a login/refresh storm.

### 3.3. Parser must validate schema

Do not classify:

```json
{"active": "true"}
```

as an active token. RFC 7662 requires a Boolean `active`. A response missing `active` or with incomplete JSON must fall into `protocol_error`, not `success` or `inactive`.

### 3.4. Do not assign an inactive reason that the AS did not prove

RFC 7662 `active:false` can be due to expired, revoked, unknown, or not authorized to view. Do **not** attach `reason=revoked` solely from `active:false` if the AS does not provide a trusted error/revocation reason. Metrics should use `token_state=inactive`, combined with other AS events when authorized.

### 3.5. “No AS response” is a distinct state

```text
as_response = none
cause = deadline_exceeded
token_state = unknown
final_authentication = failed_closed
```

Do not fabricate `token_state=inactive`, do not cache negative permanently, do not return a principal.

## 4. Build metric taxonomy and naming convention

Design metrics based on operational questions, not internal class names. Example Micrometer names:

| Micrometer metric | Type | Purpose | Cardinality |
| --- | --- | --- | --- |
| `oauth.token.verification.requests` | Counter | Inbound token verification attempts | Low |
| `oauth.token.verification.decisions` | Counter | Verified/invalid/dependency_unknown | Low |
| `oauth.introspection.http.attempts` | Counter | Each outbound HTTP attempt to the AS | Low |
| `oauth.introspection.http.duration` | Timer/histogram | Latency of outbound AS call | Low |
| `oauth.introspection.response` | Counter | JSON token state active/inactive/schema_error | Low |
| `oauth.introspection.validation` | Counter | Issuer/audience/exp/token-kind decisions | Low |
| `oauth.introspection.transport.failures` | Counter | Connect/TLS/read/pool/timeout categories | Low |
| `oauth.introspection.retry.attempts` | Counter | Additional attempts after the first | Low |
| `oauth.introspection.retry.exhausted` | Counter | Global deadline/retry budget exhausted | Low |
| `oauth.introspection.cache.lookup` | Counter | Hit/miss/deny/stale/error | Low |
| `oauth.introspection.cache.entry.ttl` | Distribution summary/histogram | TTL of verified positive entries | Low |
| `oauth.introspection.inflight` | Gauge | AS calls currently executing | Low |
| `oauth.introspection.pool.pending` | Gauge | Waiting to acquire an HTTP connection | Low |
| `oauth.introspection.circuit.state` | Gauge | Circuit CLOSED/OPEN/HALF_OPEN | Low |
| `oauth.resource.authorization` | Counter | Scope/tenant/domain decisions | Low |
| `oauth.revocation.events.applied` | Counter | Trusted revoke events durably applied | Low |
| `oauth.revocation.consumer.lag` | Gauge | Consumer lag/freshness | Medium |
| `oauth.revocation.to.stable.deny` | Timer/histogram | AS commit to stable deny | Low/medium |
| `oauth.revocation.stale.allow.violations` | Counter | Test/synthetic detected revoked token allowed | Low |

These are **proposed names**, not default auto-instrumentation. On Prometheus, Micrometer typically converts dots to underscores and appends corresponding suffixes (for example `oauth.introspection.http.attempts` Counter → `oauth_introspection_http_attempts_total`; Timer → `_seconds_count`, `_seconds_sum`, and possibly `_seconds_bucket` when histogram is enabled). **Verify the actual output at `/actuator/prometheus`**, rather than assuming one export name across every registry/version.

### 4.1. Counter, Timer, Histogram, and Gauge differ

- **Counter:** cumulative event count, monotonically increasing; use `rate(...)` or `increase(...)` in PromQL.
- **Timer:** duration and count; Micrometer has count, sum, and maximum depending on the backend, and can publish a histogram.
- **Histogram:** cumulative buckets for percentiles/SLIs across multiple replicas.
- **Gauge:** snapshot of in-flight connections, queue, consumer lag; do not use a counter to represent current in-flight count.
- **DistributionSummary:** observed payload size/TTL/queue size; does not inherently express time without appropriate units.

### 4.2. There are two latencies to measure

1. **AS HTTP attempt latency:** measured from the start of the I/O attempt to the response/error/timeout of that attempt.
2. **Resource Server authentication wall time:** from receiving the token to concluding verified/denied/unknown, **including cache, queuing, retries, and backoff**.

Do not equate AS attempt p99 = auth gate p99. On retries, authentication latency can double even if the AS HTTP attempt histogram barely changes.

### 4.3. Count exactly once per event

A successful introspection can simultaneously:

- increment `http.attempts{outcome=success}`;
- increment `response{token_state=active}`;
- increment `validation{decision=accepted}`;
- finally increment `token.verification.decisions{decision=verified}`.

These are multiple **intentional** measurements, not “four requests”. Each metric's documentation must clearly state its **denominator, owner, event time, labels, and exclusions**.

## 5. Label design rules: bounded and no secret disclosure

### 5.1. Commonly useful labels

| Label | Example | Meaning |
| --- | --- | --- |
| `issuer_alias` | `as-primary` | Configured AS, not a client-supplied URL |
| `resource_alias` | `orders` | Resource Server/audience logical group |
| `region` | `region-a` | Deployment region |
| `environment` | `prod` | Staging/prod |
| `outcome` | `success`, `timeout` | Stable taxonomy |
| `phase` | `connect`, `read`, `pool` | Timeout boundary |
| `token_state` | `active`, `inactive`, `unknown` | Protocol state, if sufficient evidence |
| `decision` | `verified`, `invalid`, `dependency_unknown` | Final RS auth decision |
| `cache_result` | `hit_positive`, `miss`, `deny_hit` | Cache behavior |
| `tenant_tier` | `shared`, `dedicated` | Bounded grouping |
| `http_status_class` | `2xx`, `4xx`, `5xx` | AS HTTP protocol outcome |
| `route_template` | `/api/orders/{id}` | Bounded path template |

**Only use labels with an allowed/bounded value set**, preferring static aliases from server config. If multi-tenant has tens of thousands of tenant IDs, **do not directly add tenant ID** as a label to all request metrics.

### 5.2. Labels that must never exist

```text
access_token="opq_live_secret"
refresh_token="rt_live_secret"
authorization_header="Bearer opq_live_secret"
introspection_client_secret="client_secret"
token_fingerprint="per_token_unique_hmac"
user_email="person@example.invalid"
subject_id="user-42"
order_id="ord-874910273"
tenant_id="arbitrary_external_user_input"
exception_message="raw error body containing token"
introspection_uri="https://host/path?token=..."
```

Even a non-plaintext **HMAC token fingerprint** can still be a per-token identifier with huge cardinality and enable correlation; do not use it as a Prometheus label or public dashboard field.

### 5.3. Calculating cardinality

Suppose metrics have:

```text
issuer_alias = 5 values
region = 3 values
outcome = 8 values
phase = 6 values

Maximum combinations = 5 × 3 × 8 × 6 = 720 series
```

The number 720 is the **upper bound for one metric when every combination exists**, not counting pods/instances, histogram buckets, status labels, and metric variants. A 15-bucket histogram can multiply many more time series; 100,000 token labels explode cardinality.

### 5.4. Tenant-aware observability without exposing tenant IDs

Instead of labeling tenant ID on every request:

- Use `tenant_tier`/`shard_alias`/`region` to detect noisy neighbors.
- Use per-tenant rate-limits/quota metrics in an ACL-protected analytics system when truly needed.
- Store tenant details in a **strictly permissioned audit/event store**, with retention and access review, not in Prometheus by default.
- If business requires per-tenant SLOs, consider an allowlist for the small number of contracted tenants and control cost/cardinality.

### 5.5. Label normalization

Do not create labels from raw HTTP host/path, client-sent issuer URL, `error_description`, or arbitrary exception class. Normalize into an enum:

```text
outcome ∈ {success, inactive, protocol_error, timeout,
           rate_limited, caller_auth_error, server_error,
           network_error, policy_denied, other}
```

Do not let an attacker create millions of label values by varying the `X-Tenant-Id` header, dynamic scope, or bearer token.

## 6. End-to-end measurement model: four independent decisions

Define the **event tree**:

```text
Inbound Resource Server request
  ├── Bearer extraction: present/missing/malformed
  ├── Authentication: verified/invalid/dependency_unknown
  │   ├── cache lookup: positive/negative/deny/miss/error
  │   ├── HTTP AS attempts: 0..N
  │   ├── RFC7662 response: active/inactive/protocol_error
  │   └── token validation: accepted/audience/expiry/issuer/holder deny
  ├── OAuth authorization: scopes sufficient/insufficient
  ├── Domain authorization: tenant/object ACL allowed/denied
  └── Business operation: succeeded/failed/not reached
```

**Do not confuse scope with introspection result**: a token with `active:true` + `scope=orders.read` sending a POST requiring `orders.write` is an **introspection HTTP success** but **authorization 403 insufficient_scope**.

### 6.1. Authentication outcome denominator

If you want the fraction of requests that could not be verified due to a dependency:

\[
SLI_{\mathrm{auth\_dependency\_availability}}
=
1 -
\frac{N_{\mathrm{dependency\_unknown}}}
{N_{\mathrm{eligible\_auth\_attempts}}}.
\]

`eligible_auth_attempts` are requests carrying a token requiring validation by policy; exclude public endpoints if the metric applies only to auth-protected APIs. Negative tokens `active:false` are a **valid conclusion** of the verification mechanism, even though the request is rejected.

### 6.2. AS HTTP availability denominator

The fraction of outbound AS attempts with a trustworthy protocol/transport response:

\[
SLI_{\mathrm{AS\_HTTP}}
=
\frac{N_{\mathrm{successful\_protocol\_responses}}}
{N_{\mathrm{outbound\_AS\_attempts}}}.
\]

If `active:false` is valid, it belongs in the numerator; HTTP `200` malformed JSON does **not** belong in the numerator. Document which HTTP errors are counted.

### 6.3. Security correctness cannot be reduced to 2xx rate

Security goals can be measured via **synthetic known-revoked probes**:

\[
SLI_{\mathrm{revoke\_enforcement}}
=
1-
\frac{N_{\mathrm{revoked\_token\_allowed}}}
{N_{\mathrm{synthetic\_revoked\_probes}}}.
\]

This indicator requires a test harness that knows the **authoritative revoke commit point** and checks multiple RS instances/regions. Do not measure it merely by counting `active:false` from the AS.

### 6.4. Performance and security are two related dashboards

- **Performance:** p95/p99 latency, QPS, retries, queue, cache hit ratio.
- **Security:** issuer/audience deny, token invalid/revoked, deny marker, stale allow, event lag.
- **Availability:** dependency unknown, fail closed, 503, probe recovery.

A system can improve Performance while worsening Security by increasing positive TTL excessively. SLOs must protect both.

## 7. Spring Boot + Micrometer + Prometheus: base measurement layer

Spring Boot Actuator and Micrometer can provide JVM, HTTP server/client, and application meters. **Metrics specific to RFC 7662 token state do not exist by default** merely because `spring.security.oauth2.resourceserver.opaquetoken` is configured; custom instrumentation is required where trusted outcomes exist.

### 7.1. Typically required dependencies

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
```

The snippet is for **Maven + Spring Boot dependency management**; versions are not pinned because actual releases differ. Resource Server opaque support uses Spring Security OAuth2 Resource Server machinery, but dependency/version setup must be checked per project.

### 7.2. Application configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: orders-api
      environment: staging
```

**Warnings:**

- The configuration shown above is an example only; the `/actuator/prometheus` endpoint must be **access-restricted** via network policy, mTLS/identity, ACL, or scraping topology. Do not expose metrics to the public Internet.
- `client-secret` is a synthetic environment placeholder; do not commit real secrets.
- Common tags must be bounded; do not turn `tenant_id`, token, or user into a common tag.
- Do not configure the metrics endpoint to return stack traces/config/secrets.

### 7.3. Verify the exporter works

In an authorized environment, use the monitoring stack to scrape:

```text
GET /actuator/prometheus
Accept: text/plain

# HELP ...
# TYPE oauth_introspection_http_attempts_total counter
oauth_introspection_http_attempts_total{outcome="success",issuer_alias="as-primary",...} 42
```

The lines above are a **format example**, not guaranteed output. New meters may only appear after being used; this must be accounted for in startup tests/dashboards. A failed Prometheus scrape **must not** cause the RS to skip token verification.

## 8. Implementing instrumentation: decorator for Servlet introspector

A relatively safe approach is to **wrap a trusted `OpaqueTokenIntrospector`** to measure wall-clock time from calling the introspection delegate until a principal or exception is returned. This metric is **verification delegate duration**, not necessarily HTTP transport latency if the delegate includes caching/retries.

### 8.1. Java Micrometer wrapper

```java
package example.orders.metrics;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class InstrumentedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;
    private final String issuerAlias;
    private final String resourceAlias;

    public InstrumentedOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry registry,
            String issuerAlias,
            String resourceAlias
    ) {
        this.delegate = Objects.requireNonNull(delegate);
        this.registry = Objects.requireNonNull(registry);
        this.issuerAlias = Objects.requireNonNull(issuerAlias);
        this.resourceAlias = Objects.requireNonNull(resourceAlias);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        String errorClass = "unclassified";

        try {
            OAuth2AuthenticatedPrincipal principal =
                    delegate.introspect(token);
            outcome = "verified";
            errorClass = "none";
            return principal;
        } catch (BadOpaqueTokenException ex) {
            // The delegate classifies token invalidity.
            // Without HTTP-level metadata we cannot prove the
            // precise AS cause (revoked vs expired vs unknown).
            outcome = "invalid";
            errorClass = "bad_opaque_token";
            throw ex;
        } catch (RuntimeException ex) {
            // No token/secret/exception-message labels!
            // Transport-specific errors need separate typed
            // classification by the HTTP client boundary.
            outcome = "error";
            errorClass = "unclassified";
            throw ex;
        } finally {
            Timer timer = Timer
                .builder("oauth.introspection.verification.duration")
                .description("Opaque token verification delegate duration")
                .tag("issuer_alias", issuerAlias)
                .tag("resource_alias", resourceAlias)
                .tag("outcome", outcome)
                .tag("error_class", errorClass)
                .publishPercentileHistogram()
                .register(registry);

            sample.stop(timer);
        }
    }
}
```

**This is illustrative component code**: appropriate bean/qualifier wiring and Spring Security version verification are needed. Do not inject an `OpaqueTokenIntrospector` bean into the very bean factory creating the wrapper, which causes a circular dependency. Create an explicit trusted HTTP delegate and then wrap it.

### 8.2. What this wrapper can and cannot do

**Can do:**

- Measure duration and outcome of the delegate call.
- Avoid using the raw token as a tag.
- Distinguish some identified exception types.
- Attach static issuer/resource aliases from server config.

**Cannot yet do:**

- Does not know **HTTP retries count** if they happen inside the delegate.
- Does not know whether it was AS HTTP 200 `active:false` or expired/wrong audience solely from `BadOpaqueTokenException`.
- Does not know the connect/pool/read timeout phase if the exception is wrapped.
- Does not distinguish cache hit from HTTP call on its own if the delegate contains a cache.
- Does not measure route/method scope/tenant/domain authorization.
- Does not guarantee dependency errors return HTTP 503; the filter chain must be tested.
- Does not measure revoke-to-deny using request latency alone.

Do not attach the label `token_state=revoked` in `catch BadOpaqueTokenException`; there is no evidence.

### 8.3. For HTTP-level metrics, also instrument at the outbound client

At the HTTP client it is possible to know:

```text
POST /introspect start
  → pool wait/connect/TLS/write/read
  → response code / exception
  → elapsed duration
```

An outbound interceptor/observation can emit a separate metric `oauth.introspection.http.duration`, with tags **status class, error taxonomy, phase, issuer alias**. It must ensure:

- The token in the POST form body is not captured.
- Basic header/mTLS credentials are not captured.
- The URL label is the fixed route template `/introspect`, not the raw URI query.
- Redirects do not forward credentials to an untrusted host.
- Every retry attempt is counted accurately at the transport boundary.

### 8.4. Avoid double-counting from overlapping instrumentation

If Micrometer HTTP client auto-observations and a custom interceptor both emit `oauth.introspection.http.attempts`, numbers will double. You can keep both the built-in HTTP client metric and the specialized introspection metric, but **their names, denominators, and owners must differ**, or designate one layer as the primary source.

## 9. Spring WebFlux: reactive instrumentation and cancellation

Reactive Resource Server uses `ReactiveOpaqueTokenIntrospector`. Instrumentation must measure **each actual subscription**, rather than measuring when creating the `Mono` and stopping the timer immediately.

### 9.1. Reactive decorator

```java
package example.orders.metrics;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

public final class InstrumentedReactiveIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;

    public InstrumentedReactiveIntrospector(
            ReactiveOpaqueTokenIntrospector delegate,
            MeterRegistry registry
    ) {
        this.delegate = delegate;
        this.registry = registry;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);
            AtomicReference<String> outcome =
                new AtomicReference<>("cancelled");

            return delegate.introspect(token)
                .doOnNext(principal ->
                    outcome.set("verified"))
                .doOnError(error ->
                    outcome.set("error"))
                .doFinally(signal -> {
                    if (signal == SignalType.CANCEL) {
                        outcome.set("cancelled");
                    }
                    Timer timer = Timer
                        .builder("oauth.introspection.verification.duration")
                        .tag("execution", "reactive")
                        .tag("outcome", outcome.get())
                        .register(registry);
                    sample.stop(timer);
                });
        });
    }
}
```

**Limitation:** A `Mono.empty()` (if the delegate abnormally returns empty) will have `outcome=cancelled` in this sample due to the initial default; production must add `doOnSuccess`/`SignalType.ON_COMPLETE` classification for empty-completion and verify that “empty” is not treated as a valid token. Because each subscriber has its own state, `AtomicReference` is not shared across requests.

### 9.2. A timeout operator can surface as cancellation

If an outer pipeline calls:

```java
delegate.introspect(token)
    .timeout(Duration.ofMillis(300))
```

then the upstream introspector can observe `SignalType.CANCEL` when the outer timeout occurs, while the outside sees `TimeoutException`. **Do not equate “every cancel = user disconnect”**. Place an **outer authentication outcome metric** at the boundary that knows the timeout cause, separating:

- Request cancelled by client.
- Upstream cancelled due to timeout.
- Authorization flow abandoned because of gateway deadline.
- Retry cancelled because result is already available.

### 9.3. Reactor context and labels

Do not read tenant ID/issuer from an unpropagated `ThreadLocal`. Use an immutable trusted context/Reactor Context, which must also be **verified against the AS/route registry** before being used for security attribution. Do not allow client-sent headers to inflate metric cardinality or change the issuer.

### 9.4. Do not `block()` inside metrics callbacks

A `doFinally` or `doOnEach` should not perform synchronous audit DB writes/remote HTTP calls or blocking Redis operations on the event loop just to emit metrics. Use a properly configured Micrometer local meter registry/OTel SDK; manage exporter queues/batching separately.

## 10. Cache metrics: measure “fresh verified”, not just hit ratio

An RS may have an L1 in-memory cache, L2 Redis, and a trusted deny overlay:

```mermaid
flowchart LR
    IN["Inbound Bearer request"] --> L1{"L1 positive cache"}
    L1 -->|"hit fresh"| DENY["Trusted deny lookup"]
    L1 -->|"miss/expired"| L2{"L2 Redis"}
    L2 -->|"hit fresh"| DENY
    L2 -->|"miss"| AS["RFC 7662 AS introspection"]
    AS --> DENY
    DENY -->|"deny marker"| BLOCK["Reject token"]
    DENY -->|"allowed"| POLICY["Audience/scope/domain policy"]
```

### 10.1. Cache events must have clear definitions

| `cache_result` | Meaning |
| --- | --- |
| `hit_positive_fresh` | Has verified active metadata and remaining absolute TTL |
| `hit_negative_fresh` | Has trusted `active:false` state with remaining TTL |
| `hit_deny` | Trusted revoke marker/generation applies |
| `miss` | No entry exists |
| `expired` | Entry exists but exceeds freshness bound |
| `bypass` | Cache not used due to lag/breaker/security policy |
| `error` | Cache/Redis unavailable or failed trusted lookup |
| `stale_write_blocked` | Late active response cannot be written due to revoke fence |

Do not have a `hit_positive_stale_allowed` label if the security policy does not permit it; if the application has a genuine exception, it requires a separate metric and review, not being buried inside “hit”.

### 10.2. Three distinct ratios

**Cache positive hit ratio:**

\[
H_{\mathrm{positive}} =
\frac{N_{\mathrm{fresh\ positive\ hits}}}
{N_{\mathrm{cache\ lookups}}}.
\]

**AS avoidance ratio:** the fraction of authentication requests not needing an outbound AS call (due to fresh cache/deny etc.):

\[
A_{\mathrm{AS}} =
\frac{N_{\mathrm{auth\ attempts\ with\ zero\ AS\ calls}}}
{N_{\mathrm{eligible\ auth\ attempts}}}.
\]

**Stale rejection ratio:** measures expired entries rejected, **not a system error**:

\[
R_{\mathrm{stale}} =
\frac{N_{\mathrm{expired\ entries\ rejected}}}
{N_{\mathrm{cache\ lookups}}}.
\]

Each metric has its own denominator. For example, `hit_deny` is a safe auth decision, not a positive hit.

### 10.3. Do not use sliding positive TTL

With AS `exp`:

\[
TTL_{\mathrm{positive}} =
\max(0,\min(TTL_{\max},exp-now-\mathrm{skew})).
\]

RFC 7662 does not require the AS to return `exp`. If missing, use a bounded TTL per the AS–RS contract or do not positive-cache. **Do not refresh absolute TTL on every cache hit**: a revoked token can remain accepted indefinitely if an attacker keeps calling the API.

### 10.4. A high cache hit ratio is not enough to confirm security correctness

A dangerous bug:

```text
AS revokes token T.
L1 cache still has active=true for T.
Every attacker request refreshes TTL.
Cache hit ratio = 99.9%.
AS QPS drops.
Security outcome = violated.
```

You must track trusted revoke markers, event lag, stale revalidation, and **revoke-to-deny**, rather than optimizing the dashboard solely for hit ratio.

### 10.5. Cache key context and telemetry

A proper cache key may include:

```text
trusted_issuer
verified/candidate_tenant_context
resource_audience
introspection_caller_profile
HMAC-SHA256(cache_secret, raw_token)
```

An HMAC digest reduces the risk of storing raw tokens, but do **not** use the fingerprint as a metric label, uncontrolled log field, or span name. Metrics only use `cache_tier=L1/L2`, `result`, `issuer_alias`, `resource_alias`, and a few bounded context labels.

### 10.6. Negative cache does not mean dependency cache

AS `active:false` may be negative-cached per policy; **AS timeout/503/401 caller credentials must not be negative-cached as an inactive token**. Metrics should separate:

```text
cache_result=hit_negative_fresh
dependency_result=timeout
dependency_result=caller_auth_error
```

There is no inference `timeout → token_state=revoked`.

## 11. Revocation metrics: measuring *stable deny* time system-wide

An opaque access token can be revoked under **RFC 7009**. The AS knows the authoritative state, but an RS/gateway may hold an active cache. An event bus can announce the revoke, yet **event received does not mean requests are already denied**.

### 11.1. Event diagram

```mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant DB as AS token state
    participant BUS as Trusted event bus
    participant RS1 as Orders RS
    participant RS2 as Billing RS
    participant P as Synthetic probe

    AS->>DB: Commit T=REVOKED
    AS->>BUS: Publish revoke event
    BUS->>RS1: Apply deny marker and evict
    BUS-->>RS2: Event delayed
    P->>RS1: Request with synthetic T
    RS1-->>P: DENY
    P->>RS2: Request with synthetic T
    RS2-->>P: ALLOW (violation until denied)
    BUS->>RS2: Apply deny
    P->>RS2: Request with T
    RS2-->>P: DENY stably
```

### 11.2. Timestamps to measure

| Timestamp | Meaning |
| --- | --- |
| `t_as_commit` | AS records authoritative inactive state |
| `t_outbox_published` | Trusted revoke event is published |
| `t_consumer_received` | Consumer group receives event |
| `t_deny_applied` | Deny state is durably applied |
| `t_first_denied` | First probe receives DENY |
| `t_stable_denied` | All subsequent continuous probes DENY across relevant paths |

From there:

\[
L_{\mathrm{publish}}=t_{\mathrm{outbox\ published}}-t_{\mathrm{as\ commit}}
\]

\[
L_{\mathrm{apply}}=t_{\mathrm{deny\ applied}}-t_{\mathrm{as\ commit}}
\]

\[
L_{\mathrm{stable\ deny}}=
t_{\mathrm{stable\ denied}}-t_{\mathrm{as\ commit}}.
\]

**Do not confuse `first deny` with `stable deny`:** an old `active:true` response may arrive late and rewrite the cache after eviction if atomic fencing is missing.

### 11.3. Measuring with synthetic token probes

An authorized orchestrator:

```text
1. AS issues a synthetic token T with intended aud/scopes.
2. Confirm T works at each intended RS path/region.
3. AS revokes T; capture authoritative commit point.
4. Probe every relevant RS/gateway endpoint repeatedly.
5. Record every ALLOW after revoke as violation.
6. Find first and stable deny times per path/region.
7. Compute system-wide max/p95/p99 latency and violations.
8. Do not expose raw T in metrics/logs/results.
```

A `deny_marker_hit` cache metric does not by itself prove other requests do not bypass the filter chain or that a region has applied the state. **Synthetic probing** is stronger evidence for end-to-end security.

### 11.4. Clock skew and measurement

Wall clocks between the AS and RS may skew: durations computed from logs can be negative. Use synchronized clocks/central capture and monotonic durations where appropriate. State versions and fencing are the consistency design; **do not merely compare event-received timestamps** to decide whether a token is revoked.

### 11.5. Event metrics should have boundaries

```text
oauth.revocation.events.published
oauth.revocation.events.received
oauth.revocation.events.applied
oauth.revocation.consumer.lag
oauth.revocation.stale.write.blocked
oauth.revocation.stale.allow.violations
oauth.revocation.to.stable.deny
```

Only record event applied when the deny has been **durably applied**; Kafka offset ack before apply can cause lost revocations if the consumer crashes. Track lag per partition/consumer group using **bounded labels**, without raw token references.

### 11.6. Lost events/Redis do not make metrics better

If the Redis deny store loses markers due to eviction/failover, the cache hit ratio can still remain high. Alert on `deny_store_unavailable`, `revoke_event_gap`, `consumer_lag_threshold_exceeded`, `cache_namespace_untrusted`. When the event channel is untrusted, the system must bypass/revalidate or fail closed per policy; **do not silently allow stale cache** to preserve the 2xx rate.

---

## 12. AS-side metrics: both sides of an introspection call

The Resource Server knows how long an outbound HTTP attempt waited, but only the **Authorization Server** can know why a request was slow internally: AS caller authentication, token store lookup, HMAC/KMS operations, DB locks, tenant shard routing, and policy evaluation.

### 12.1. Metrics recommended at the AS

| AS-side metric | Unit/type | Meaning |
| --- | --- | --- |
| `as.introspection.requests` | Counter | Inbound `/introspect` calls |
| `as.introspection.duration` | Timer | End-to-end AS handler latency |
| `as.introspection.caller.authentication` | Counter | RS caller verified/rejected |
| `as.introspection.token.lookup.duration` | Timer | Token store lookup latency |
| `as.introspection.token.lookup.result` | Counter | Found/not_found/denied_store_error |
| `as.introspection.response.token_state` | Counter | Active/inactive decision |
| `as.introspection.db.pool.pending` | Gauge | DB pool queue |
| `as.introspection.db.query.errors` | Counter | DB errors |
| `as.introspection.kms.duration` | Timer | Per-tenant key/decrypt latency, if applicable |
| `as.introspection.rate.limit.denied` | Counter | Caller/tenant/global quota rejects |
| `as.introspection.client.auth.failures` | Counter | Introspection client credential failures |
| `as.introspection.tenant.routing.errors` | Counter | Untrusted/missing/invalid routing |
| `as.introspection.response.bytes` | Summary | Payload size without content |
| `as.token.revocation.committed` | Counter | Authoritative token/grant revocations |

Do not create all metrics if too expensive: choose based on threat model, service latency budget, and troubleshooting questions. AS instrumentation must not noticeably slow down token store lookups/cryptographic verification.

### 12.2. Compare RS and AS latency to isolate bottlenecks

For example:

```text
Orders RS outbound AS p99 = 600ms
AS handler p99             =  60ms

Possible gaps:
  DNS, TLS handshake, connection pool,
  network, proxy retries, queue or response streaming.
```

Conversely:

```text
Orders RS outbound AS p99 = 600ms
AS handler p99             = 560ms

Investigate:
  AS database/KMS/authentication/tenant lookup,
  AS process saturation, rate limiting.
```

Do not subtract the p99 of two distributions to conclude precisely “network p99 = 40ms”: **p99(a) – p99(b) is not p99(a – b)**. Request-level paired traces or context-carrying histograms are needed to analyze each phase.

### 12.3. Use bounded metrics to protect AS caller secrets

The AS can identify callers by `client_id`. If the number of OAuth clients is very large, do not use raw `client_id` as a Prometheus label on every request. Use `caller_tier`, `caller_service_alias`, or a bounded set of service IDs; store specific client details in an ACL-protected audit store.

### 12.4. AS `active:false` may be due to token non-visibility

A caller not authorized to introspect a token outside its tenant/resource may receive `active:false` per AS policy. Do not automatically conclude “token revoked”. AS internal metrics may classify **lookup_not_visible** or **policy_denied** separately if safe, while the public AS response must not disclose that distinction.

### 12.5. Do not use token values for AS cache hit analysis

When the AS has a DB token store and cache, measure lookup by stage:

```text
token_locator_cache: hit/miss
tenant_token_shard_lookup: hit/miss/error
token_state: active/inactive
caller_authorized: true/false
```

Do not log database rows containing bearer secrets or public token digests. HMAC lookup tokens can help limit raw token storage, yet the digest still needs protection.

## 13. Distributed tracing: seeing the call chain without spreading tokens

Metrics are great for trends, but investigating “why p99 spiked in region B” often requires traces.

### 13.1. Span hierarchy

```text
HTTP SERVER span: POST /api/orders
  ├─ application auth span: oauth.token.verify
  │  ├─ cache span: oauth.introspection.cache.lookup
  │  ├─ HTTP CLIENT span: POST /oauth2/introspect
  │  │  └─ AS SERVER span: POST /oauth2/introspect
  │  │      ├─ AS caller authentication
  │  │      ├─ AS token store lookup
  │  │      └─ AS active decision
  │  ├─ token metadata validation
  │  └─ scope/resource authorization
  └─ domain operation: orders.create
```

There is no need to create a span for every scalar check if overhead is high. Keep key spans: auth gate, AS attempt, cache, critical dependency, business operation. Tracing may be sampled; metrics should maintain sampling-independent counts.

### 13.2. Safe span attributes

```text
oauth.resource.alias = "orders"
oauth.issuer.alias = "as-primary"
oauth.introspection.outcome = "timeout"
oauth.introspection.phase = "response_headers"
oauth.introspection.attempt = 2
oauth.cache.result = "miss"
oauth.authorization.decision = "not_reached"
deployment.region = "region-b"
```

These are **illustrative custom semantic attributes**, with no claim that they are standardized in OpenTelemetry Semantic Conventions. Use standard semantic conventions where available, and document custom extensions.

### 13.3. Never capture bearer tokens into spans

Never emit:

```text
http.request.header.authorization = "Bearer opq_SECRET"
http.request.body = "token=opq_SECRET"
oauth.token = "opq_SECRET"
oauth.client_secret = "secret"
url.full = "https://auth.example/introspect?token=opq_SECRET"
```

OpenTelemetry instrumentation may **not** capture body/headers by default, yet some configurations/custom interceptors can enable it. Audit exporters, HTTP header capture options, log enrichers, and error attributes. **Only provide an allowlist of safe attributes**, rather than merely redacting at the dashboard while the collector already stored raw secrets.

### 13.4. Trace context propagation to the AS

An RS can propagate W3C Trace Context headers `traceparent`/`tracestate` to the AS per policy to stitch traces together. Ensure:

- Propagation happens over TLS/trusted AS endpoints.
- Baggage does not contain raw tokens/PII.
- Clients cannot arbitrarily inject trace attributes trusted for issuer/tenant authorization.
- Tracing context is **not a credential** and does not replace AS caller authentication.
- The AS and RS may belong to different organizations; propagate only under a trust/privacy agreement.
- Appropriate sampling so tenant identity is not leaked in cross-organization traces.

### 13.5. Correlate retry attempts

One inbound auth request can call the AS twice. One trace should contain **two client spans** with bounded attempt numbers; do not create two unlinked root request traces if you want to determine root cause. However, **traces are usually sampled**: do not use sampled span counts to replace Counters of all attempts.

### 13.6. Cancellation vs timeout in tracing

A reactive source can emit cancellation on an outer timeout; if looking only at `SignalType.CANCEL`, a span might record “client cancelled” even though the cause was an AS read timeout. The outer auth span must record the right classification; the relationship between inner cancellation and outer deadline is explained via trace events/metrics without logging exception messages containing sensitive payloads.

## 14. Logs, audit, and Metrics: three evidence sources with different retentions

### 14.1. Metrics

- Used for aggregates, SLOs, trends, thresholds.
- Bounded labels, no per-token identity.
- Retention and cardinality must be managed.
- Not sufficient to investigate whether a specific token was revoked incorrectly.

### 14.2. Structured diagnostic logs

- Used to investigate request failures by trace ID and error category.
- Can store safe issuer/resource alias, route template, AS status class, retry count.
- Do not echo Authorization header, form body, Basic secret, subject email, or token reference unless authorized.
- Separate sampling/retention; production debug logs require review.

### 14.3. Security audit events

- Used for sensitive actions: grant revocation, credential rotation, tenant policy changes, break-glass.
- Stricter access control/retention/tamper-evidence than ordinary logs.
- May contain a **safe non-bearer token reference** managed by the AS (privacy-reviewed) to correlate revocation.
- Do not use raw bearer tokens as audit identifiers just for easy searching.

### 14.4. Example of a safe structured log

```json
{
  "event": "oauth.introspection.dependency_failure",
  "service": "orders-api",
  "issuerAlias": "as-primary",
  "resourceAlias": "orders",
  "region": "region-b",
  "phase": "read",
  "category": "timeout",
  "attemptCount": 2,
  "latencyMs": 704,
  "finalDecision": "FAIL_CLOSED",
  "httpResponseStatus": 503,
  "traceId": "synthetic-trace-42",
  "rawAccessToken": "REDACTED",
  "introspectionClientSecret": "REDACTED"
}
```

This is a synthetic record; in practice it is not recommended to even include a `rawAccessToken` key in logs just to write `REDACTED`. It is best **not to serialize sensitive fields in the first place**, because an exception/error logger branch might forget to redact.

### 14.5. Error messages are untrusted data

Do not put:

```text
exception.message = "POST https://auth?token=... failed"
```

into labels/spans/logs. Some client exceptions include URIs, response bodies, and headers. Only log a **typed error enum**; details are controlled in a secure diagnostic pipeline if mandatory.

### 14.6. Auditing the revocation chain

Example record:

```json
{
  "eventId": "synthetic-revoke-evt-18",
  "issuerAlias": "as-primary",
  "tokenReferenceAlias": "synthetic-tokref-7",
  "scope": "one_access_token",
  "asCommittedAt": "2030-01-01T10:00:00Z",
  "resource": "orders",
  "region": "region-a",
  "appliedAt": "2030-01-01T10:00:01Z",
  "outcome": "DENIED"
}
```

Do not treat the RS receiving/writing an audit event as proof that the token has been denied on **all** paths. Combine synthetic probes and authoritative AS state.

## 15. Prometheus: writing queries without conflating denominators

The queries below assume Micrometer exports the exact metric names/tags defined in earlier sections. **Check `/actuator/prometheus` and actual label names**; PromQL examples will not work automatically if the app has not instrumented them or histograms are not enabled.

### 15.1. Introspection HTTP attempt rate

```promql
sum by (issuer_alias, resource_alias) (
  rate(oauth_introspection_http_attempts_total[5m])
)
```

This is **AS HTTP attempts/s**, which can be higher than auth requests/s due to retries. It is not the token issuance rate or user login rate.

### 15.2. AS dependency failure ratio

```promql
sum(
  rate(oauth_introspection_http_attempts_total{
    outcome=~"timeout|network_error|server_error|rate_limited|protocol_error"
  }[5m])
)
/
clamp_min(
  sum(rate(oauth_introspection_http_attempts_total[5m])),
  1
)
```

This is the **failure ratio over outbound HTTP attempts**. Counting `protocol_error` as an AS dependency failure is a reasonable choice but must be documented; **caller_auth_error** can be reported separately instead of mixing into the server reliability SLO.

### 15.3. Inactive token ratio is not AS availability

```promql
sum(rate(oauth_introspection_response_total{
  token_state="inactive"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_response_total{
    token_state=~"active|inactive"
  }[5m])),
  1
)
```

A spike in this ratio can be due to token expiration/revocation, client bugs, or token spraying. Do not alert “AS down” solely because inactive rises.

### 15.4. P99 AS HTTP latency by issuer/region

If `Timer.publishPercentileHistogram` generated buckets:

```promql
histogram_quantile(
  0.99,
  sum by (le, issuer_alias, region) (
    rate(oauth_introspection_http_duration_seconds_bucket[5m])
  )
)
```

**Use histogram aggregation** across replicas, rather than averaging per-pod p99s. Be careful when the histogram includes error/timeout durations: to measure **successful AS response latency**, include a bounded `outcome` label and filter by the SLI.

### 15.5. P95 latency of requests where AS returns success

```promql
histogram_quantile(
  0.95,
  sum by (le, resource_alias) (
    rate(oauth_introspection_http_duration_seconds_bucket{
      outcome="success"
    }[10m])
  )
)
```

If the metric lacks the `outcome` label, the query returns no results. Do not add a raw token label just to debug one slow request; use redacted traces.

### 15.6. Cache fresh positive hit ratio

```promql
sum(rate(oauth_introspection_cache_lookup_total{
  cache_result="hit_positive_fresh"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_cache_lookup_total[5m])),
  1
)
```

**The denominator is cache lookups**, not HTTP attempts. If both L1 and L2 increment one `cache.lookup` counter in the same request, choose a level/phase label or a **request-level cache outcome** metric to avoid miscalculation.

### 15.7. Auth decision fail-closed due to dependency

```promql
sum(rate(oauth_token_verification_decisions_total{
  decision="dependency_unknown"
}[5m]))
/
clamp_min(
  sum(rate(oauth_token_verification_decisions_total[5m])),
  1
)
```

This is the ratio of **final token verification decisions**, different from the per-attempt AS timeout ratio. Avoid putting requests with missing/malformed Bearer tokens or public endpoints into the denominator if the SLO is defined only for requests with syntactically valid tokens.

### 15.8. Caller credential failures

```promql
sum by (issuer_alias, resource_alias) (
  increase(oauth_introspection_http_attempts_total{
    outcome="caller_auth_error"
  }[10m])
)
```

When the counter is greater than 0 after secret rotation, a quick check may be needed; however, alert conditions should account for traffic volume, deployment state, and whether the AS is actually returning 401/403.

### 15.9. Retry amplification

```promql
sum(rate(oauth_introspection_http_attempts_total[5m]))
/
clamp_min(
  sum(rate(oauth_token_verification_requests_total{
    source="inbound"
  }[5m])),
  1
)
```

Understand that this metric **can be below 1** when cache hit is high, and **can be above 1** when retries are heavy. Do not call this value “retries per request” without subtracting cache/no-call or joining per request. It is **AS attempts / eligible authentication requests**. The label `source=inbound` only exists if the team declared it.

### 15.10. Directly measure additional retries

```promql
sum by (issuer_alias) (
  rate(oauth_introspection_retry_attempts_total[5m])
)
```

With a Counter incremented **only from the second attempt onward**, this metric measures additional attempts/s and helps detect a retry storm.

### 15.11. In-flight requests

```promql
sum by (issuer_alias, resource_alias) (
  oauth_introspection_inflight
)
```

Gauge name depends on registry/exporter. Sustained high values alongside latency and timeouts indicate pool/AS concurrency saturation.

### 15.12. Security redline: stale token allow violations

```promql
sum(
  increase(oauth_revocation_stale_allow_violations_total[15m])
)
```

This counter is meaningful only if generated by **trusted synthetic probes or a security test harness**. Do not mark every HTTP 200 as “stale token allow”; a violation is only known when the token is authoritatively revoked, the request target matches, and the probe is trustworthy.

### 15.13. Consumer lag

```promql
max by (issuer_alias, region) (
  oauth_revocation_consumer_lag_seconds
)
```

If lag is recorded as Kafka offset count instead of seconds, rename/change the unit; do not put `_seconds` on an offset count. One successful consumer heartbeat is not enough: **per-partition lag/gap** is needed.

### 15.14. PromQL pitfalls

- Counter reset on process restart: use `rate`/`increase`, do not subtract raw counters from two pods.
- Low traffic: `rate` can be unstable; use longer windows/min-volume gating.
- Histograms require buckets with identical boundaries before aggregating.
- Prometheus timeouts/scrape gaps are not proof of an AS outage.
- Missing series can mean **the meter has not been registered yet**, not zero.
- Sampled metrics? Built-in Counters are normally not sampled like traces; if the app samples counters, SLO calculations break.
- A series label `status="200"` does not distinguish `active:true` from `active:false`.

## 16. SLI/SLO: setting targets that measure what users actually experience

The numbers below are **examples for a workshop**, not default recommendations or product commitments.

### 16.1. AS availability SLI

```text
Eligible requests: outbound introspection calls made by trusted RS.
Successful protocol outcome:
  response received, valid RFC 7662 JSON,
  caller authenticated, no transport/server/protocol failure.

Active=true and active=false both count as successful protocol outcome.
```

Hypothetical SLO:

```text
AS introspection protocol availability >= 99.9%
over rolling 30 days, excluding approved maintenance if contract permits.
```

AS caller 401s due to wrong secrets can be a separate **operational correctness** category yet still affect users; do not exclude them from the user-facing auth availability SLO just to keep numbers looking good.

### 16.2. Authentication user-facing availability SLI

```text
Eligible authentication attempts:
  presented bearer token can be parsed for verification.

Failure due to dependency_unknown:
  AS timeout, AS 5xx, unavailable deny store, AS caller auth error, etc.

Exclude:
  known invalid/revoked tokens as security-correct denials.
```

Hypothetical SLO:

```text
<= 0.1% of eligible auth attempts fail closed
due to unverified dependency state per 30 days.
```

**Do not exclude AS outages from the SLO just because failing closed is the safe behavior.** Availability still drops, requiring an error budget and resilience improvements that do not weaken security.

### 16.3. Latency SLI

```text
P95 verified auth gate latency: <= 120ms
P99 verified auth gate latency: <= 450ms
```

These examples are valid only for a specific test/load profile, region, and cache policy. When many requests fail fast due to an OPEN circuit, average latency may drop while availability collapses. Therefore, a latency SLI must be paired with a success/availability SLI.

### 16.4. Revocation security SLO

A requirement might be:

```text
95% synthetic revocations stable-denied across intended RS paths
within 3 seconds of AS authoritative commit.

100% synthetic probes must not ALLOW after the
defined maximum revocation enforcement bound.
```

This is an **example**; actual security requirements may be stricter. If the architecture only uses a 30s positive TTL without online revalidation/deny overlay, stable deny under 3s cannot be promised merely via a dashboard.

### 16.5. Attack rate is not an availability error

A token spraying wave pushes `active:false` from 1% to 40%. If the AS still handles it accurately and fast, that may be a **security abuse indicator**, not an AS SLO violation. Put it on a separate security/threat dashboard.

### 16.6. Error budget and burn rate

With a 99.9% SLO, the error budget is 0.1% of eligible events in the defined window. **Multi-window burn rate** alerting helps avoid alert noise under low traffic. However, a security metric such as “revoked token was ALLOWED” can be a **zero-tolerance incident trigger**, without waiting on a 30-day availability budget.

### 16.7. Do not use AS p99 as a token correctness SLO

A good AS p99 does not guarantee:

- audience check is enforced;
- cache TTL ≤ exp;
- trusted revoke events reached every RS;
- tenant/object ACL is correct;
- no stale active responses;
- DPoP/mTLS proof is valid.

SLIs must cover **behavior after the AS response**, not just AS performance.

## 17. Alerting: alert on the right cause, avoid alert fatigue

### 17.1. Alerting scale

| Level | Signal | Suggested response |
| --- | --- | --- |
| Critical Security | Synthetic revoked token was ALLOWED | Immediate incident response |
| Critical Security | Wrong audience/tenant principal was granted access | Isolate and fail closed |
| High | Revoke consumer gap makes cache untrusted | Bypass cache/fail closed and recover events |
| High | Caller auth 401/403 after secret rotation | Check deployment/credentials |
| High | Auth dependency_unknown sustained increase | Investigate AS/network/Redis |
| High | AS p99 exceeds budget alongside 5xx/timeouts | Dependency incident |
| Medium | Retry amplification rises alongside AS latency | Rate limits/bulkhead |
| Medium | Sustained increase in pool pending/inflight | Check leaks/slow AS |
| Medium | Sudden drop in cache hit ratio | Capacity/load tuning, do not loosen TTL arbitrarily |
| Informational | Inactive tokens rise, AS healthy | Analyze expiration/revoke/token spraying |

**Do not raise a Critical alert just because all tokens are `active:false`**. A revoked token being properly rejected is a security success.

### 17.2. Illustrative alert rule — dependency failures

```yaml
groups:
  - name: opaque-introspection
    rules:
      - alert: IntrospectionDependencyFailureRateHigh
        expr: |
          (
            sum(rate(oauth_introspection_http_attempts_total{
              outcome=~"timeout|network_error|server_error|protocol_error"
            }[10m]))
            /
            clamp_min(
              sum(rate(oauth_introspection_http_attempts_total[10m])),
              1
            )
          ) > 0.02
          and
          sum(rate(oauth_introspection_http_attempts_total[10m])) > 5
        for: 10m
        labels:
          severity: high
        annotations:
          summary: "Introspection dependency errors sustained"
```

The rule above is an **example**: 2%/10 minutes, traffic threshold 5 attempts/s, 10-minute hold, not a standard production threshold. Measure per issuer/region where needed; a global aggregation can mask an AS outage in a single region.

### 17.3. Alert — caller credential errors

```yaml
- alert: IntrospectionCallerAuthenticationFailures
  expr: |
    sum(increase(oauth_introspection_http_attempts_total{
      outcome="caller_auth_error"
    }[5m])) > 10
  for: 2m
  labels:
    severity: high
```

Under low traffic, even a small number of caller auth errors is worth attention. Correlate with deployment/rotation events, percentage of affected services, and AS HTTP 401/403 to reduce noise. **Do not expose client secrets in annotations**.

### 17.4. Alert — revocation stale allow

```yaml
- alert: RevokedOpaqueTokenAllowed
  expr: |
    sum(increase(oauth_revocation_stale_allow_violations_total[5m])) > 0
  for: 0m
  labels:
    severity: critical
```

Only create this rule if the counter source is a **trusted synthetic probe** with no false positives and a runbook exists. A “revoked token was ALLOWED” event may demand urgent response, yet an exporter duplicate/scrape artifact also needs cross-checking via audit/probes.

### 17.5. Alert — auth dependency unknown

```yaml
- alert: OpaqueAuthenticationFailClosedSpike
  expr: |
    sum(rate(oauth_token_verification_decisions_total{
      decision="dependency_unknown"
    }[5m]))
    /
    clamp_min(
      sum(rate(oauth_token_verification_decisions_total[5m])),
      1
    ) > 0.01
  for: 5m
  labels:
    severity: high
```

A “fail closed” error is security-correct yet hurts availability and needs investigation. Do not “fix the alert” with `permitAll`/stale accept.

### 17.6. Multi-window burn rate

A production approach may use:

- 5–15 minute window: catch major incidents quickly.
- 1–6 hour window: confirm sustained burn.
- Multi-day window: track the error budget.
- Security redline: alert immediately when a synthetic revoked token is allowed.

Do not leave the exact threshold as an unreviewed constant across varying traffic of each issuer/region/tenant tier.

## 18. Grafana dashboard: tell an investigation story, not just many panels

A good dashboard separates **user-visible signals**, **AS dependency**, **cache**, **revocation**, and **security**.

### 18.1. Top row — overall health

| Panel | Unit | Question |
| --- | --- | --- |
| Inbound Bearer auth attempts/s | req/s | How many requests require token validation? |
| Final auth decisions | stacked rate | Verified, invalid, dependency_unknown? |
| Auth dependency failure ratio | % | How many requests cannot be verified due to AS/cache? |
| Auth gate latency p95/p99 | seconds | How long do users wait for auth? |
| Client HTTP 401/403/503 rate | req/s | Failures at the public API? |
| Active AS HTTP attempts/s | req/s | How are retries/caching affecting AS load? |

### 18.2. Second row — Authorization Server

| Panel | Content |
| --- | --- |
| AS outbound latency p50/p95/p99 | Broken down by issuer_alias/region |
| AS HTTP status categories | Success, rate_limited, server_error, caller_auth_error |
| Transport timeout phases | Connect/read/pool/TLS/whole-operation |
| AS in-flight/pool pending | Concurrency and queue |
| AS caller secret rotation correlation | Overlay deployment/rotation events |
| AS-side DB/KMS p99 | Internal root causes |

### 18.3. Third row — cache/revocation

| Panel | Content |
| --- | --- |
| L1/L2 fresh positive hit ratios | Per resource/region |
| Cache misses/expired/bypass | Policy and capacity |
| Cache stale writes blocked | Revocation race signals |
| Deny marker hits | Revocation enforcement |
| Event consumer lag/gap | Per AS/region/group |
| Revoke-to-stable-deny p95/p99 | Synthetic system-wide SLO |
| Stale allow violations | Security redline |

### 18.4. Fourth row — security decisions

- Wrong audience denials.
- Unknown/invalid issuer denials.
- Wrong tenant denials.
- Missing scope `insufficient_scope`.
- Invalid token `active:false`.
- Domain ACL denials.
- DPoP/mTLS holder proof failures.
- Suspicious token spraying/invalid token rate.

Do **not** put `sub`, raw tenant ID, or token refs onto a public dashboard. Drill-down should go through a protected trace/audit system with access control.

### 18.5. Selecting correlation panels

Example `auth.dependency_unknown` spike:

```text
Look at:
  AS 5xx?
  AS read timeout?
  Connection pool pending?
  Region-specific latency?
  Cache miss ratio?
  Redis deny-store errors?
  Caller auth 401?
  Retry attempts?
```

Charts help eliminate causes and pinpoint the owning team, rather than merely reporting “API failing”.

## 19. Common measurement mistakes

### 19.1. Counting every `401` as an expired token

An AS caller credential 401 is an error between RS→AS, not an expired user Bearer token. Client HTTP 401 can come from a missing header, invalid_token, or gateway/WAF. You must measure **origin and reason**.

### 19.2. Counting every `403` as a missing OAuth scope

A token with sufficient scope whose user lacks object/tenant permission can receive 403/404. `insufficient_scope` is a specific Bearer error (RFC 6750), not a generic name for every domain deny.

### 19.3. Counting every AS HTTP 200 as a valid token

`active:false` also returns HTTP 200. You must parse the Boolean field before incrementing `token_state=active`. A `200` response with malformed JSON is a protocol_error.

### 19.4. Using mean latency instead of p99

An AS with 99% of requests at 20ms and 1% at 10s has a relatively low mean; auth deadlines/connection pools can still saturate. Use p95/p99 histograms alongside traffic volumes and in-flight gauges.

### 19.5. Averaging p99 across pods

Do not sum per-pod p99s and take the average if you want global p99. Aggregate histogram buckets before `histogram_quantile`. Histograms with incompatible buckets across services must not be merged arbitrarily.

### 19.6. Retries hide outbound attempt errors

An inbound request retries three times; HTTP error metrics increase yet the final API returns 200. Both are true; you must have attempt-level and request-level metrics to avoid conflating them.

### 19.7. High cache hit ratio = good security

A revoked token can remain active in L1 due to a deny marker failure. A high hit ratio does not measure revoke-to-deny.

### 19.8. Zero errors when the AS has no traffic

If the breaker is OPEN, the app sends no AS calls. The AS HTTP error counter can drop to 0 while auth requests fail closed 100%. You must track **auth decision** and breaker state.

### 19.9. Scrape up does not mean the AS is healthy

`up{job="orders"}=1` only proves Prometheus can scrape the Orders metrics endpoint. It does not confirm AS introspection or user authentication succeeds.

### 19.10. Slow Prometheus samples distort SLOs

A 30s scrape interval can miss a very brief spike in gauges. Cumulative counters/timers are more stable for total event counts, though high-resolution traces/logs are needed when investigating races.

## 20. Multi-tenant metrics and noisy-neighbor detection

An AS serving multiple tenants can be hit by one tenant sending thousands of random Bearer tokens. An invalid request-token still causes lookups, QPS, and network load.

### 20.1. Do not use an unverified tenant header as a metric tag

Wrong:

```java
// PHẢN VÍ DỤ:
String tenant = request.getHeader("X-Tenant-Id");
Counter.builder("oauth.introspection.requests")
    .tag("tenant", tenant)
    .register(registry)
    .increment();
```

An attacker can pick millions of tenant IDs to explode time series and impersonate other tenants to skew quotas/alerts. Only attach a **trusted tier/registry alias**, never raw external input.

### 20.2. Fairness metrics

```text
introspection_connection_pool_inflight{tenant_tier="shared"}
introspection_rate_limit_denied_total{reason="anonymous_edge"}
introspection_bulkhead_rejected_total{resource_alias="orders"}
introspection_retry_budget_rejected_total{issuer_alias="as-primary"}
```

The names above are illustrative; choose actual metrics based on architecture. If per-tenant quotas need details, send them to an ACL-protected per-tenant operational store, not public Prometheus metrics.

### 20.3. Tenant isolation in cache/revocation observability

Cache keys should include issuer/tenant/resource/caller context, while metrics only record `tenant_tier` or `shard_alias`. Alpha's cache affecting Beta can be detected via:

- Cross-tenant validation guard counter.
- Cache namespace mismatch denial.
- Wrong audience/tenant authorization denial.
- Synthetic negative tests.
- Shard/region latency disparity.

Do not try to detect data leaks by writing raw tokens/cached principals into logs.

### 20.4. Per-tenant security SLOs

If contracts mandate per-tenant SLOs, consider:

- Allowlisted tenant aliases for the small set of entitled enterprise tenants.
- Isolated Prometheus project/namespace per tenant.
- Cardinality budgets and access controls.
- Moving details into a protected analytics store.
- Per-tenant synthetic probes using synthetic data and proper retention.

## 21. Resilience metrics: retry, circuit breaker, and pool saturation

### 21.1. Retry taxonomy

| Metric | When incremented |
| --- | --- |
| `retry.attempts` | From the second attempt onward |
| `retry.exhausted` | Max retries/total deadline reached |
| `retry.skipped` | Not retried due to non-retryable error |
| `retry.budget.rejected` | Blocked by global retry budget |
| `retry.backoff.duration` | Wait time before a new attempt |

`active:false`, wrong audience, insufficient_scope, AS caller 401, and TLS trust failures are **non-retryable**. AS HTTP 429/5xx/network timeouts may be retried within a bounded total deadline. Metrics must not encourage retrying errors that are security conclusions.

### 21.2. Circuit breaker metrics

```text
state: CLOSED | OPEN | HALF_OPEN
recorded failure: network_timeout, AS_5xx, ...
ignored: active_false, insufficient_scope, invalid_token
half-open allowed probes: bounded
```

An OPEN breaker raising auth dependency_unknown is policy-compliant fail-closed behavior, yet it is still an availability incident requiring action. Do not increment “token invalid” just because the breaker is OPEN.

### 21.3. HTTP connection pool

Track active, idle, pending, acquisition timeout, and pending queue duration. A saturated pool can raise AS HTTP attempt latency even when the AS handler is normal. Retrying on pool acquisition timeout can worsen the queue; alerts should pair with in-flight and rejected metrics.

### 21.4. Timeouts have phases

```text
phase=pool_acquire
phase=dns
phase=connect
phase=tls
phase=write
phase=response_headers
phase=response_body
phase=overall_deadline
phase=unknown
```

Do not assign `phase=read` to every `RuntimeException`; classify only when the HTTP client/telemetry provides evidence. Otherwise, `unknown` is the honest label.

### 21.5. When the AS recovers

Metrics needed:

```text
breaker_halfopen_probe_success
auth_dependency_unknown_rate returns to baseline
AS HTTP attempts and success recover
cache miss ratio stabilizes
no previously timed-out token remains falsely negative-cached
```

A circuit breaker stuck OPEN can drive AS HTTP errors to 0 because no calls reach the AS anymore; dashboards must show breaker state and authentication availability.

## 22. Protecting the metrics pipeline from becoming a new dependency

### 22.1. Metrics exporter must not block authentication

If Prometheus/OTel Collector fails to receive samples, the RS must still verify tokens according to AS/cache policy. A synchronous/blocking metrics exporter inside authentication can cause request timeouts, trigger retry storms, or even cause fail-open behavior if errors are caught improperly.

### 22.2. Do not fail open when metric writing fails

Wrong:

```java
// PHẢN VÍ DỤ:
try {
    principal = delegate.introspect(token);
    metrics.publish(principal.getAttributes());
} catch (Exception e) {
    return fallbackAuthenticatedUser();
}
```

Even if only the metrics exporter fails, code must never fabricate a principal. Normal instrumentation should isolate error handling safely and avoid serializing sensitive metadata.

### 22.3. Bounded exporter queues

- The OTel SDK batch processor has bounded queues and sampling/limits.
- Drop telemetry per policy during collector outages instead of blocking auth.
- Track dropped spans/metrics/log records.
- Do not flood warning logs containing tokens.
- Configure appropriate backpressure.
- Limit histogram buckets and label cardinality.

### 22.4. Access control for the metrics endpoint

`/actuator/prometheus` can expose topology issuer aliases, routes, and error counts. Required measures:

- Appropriate network isolation/mTLS/caller auth.
- Do not expose sensitive actuator endpoints publicly.
- Rotate scrape credentials and store them in a secret manager.
- Audit metric label values before production.
- Rate limits to prevent the metrics endpoint from being used for DoS.

### 22.5. Secret redaction must be tested end-to-end

A secret can appear in many places:

```text
HTTP CLIENT request logs
AS proxy access logs
OpenTelemetry span attributes
Micrometer tags
Prometheus scrape snapshots
Grafana dashboard/drilldowns
Incident chat notifications
CI test failure dumps
```

**Redacting at the collector does not replace protection at the source**. Test with a synthetic known secret marker and search across outputs the test suite is authorized to access; do not test with real production tokens.

---

## 23. Testing the observability contract: metrics must reflect the truth

A wrong metric can be nearly as dangerous as a wrong policy: the system might be failing open while the dashboard reports “no errors”. Beyond OAuth correctness, **contract tests for instrumentation** are needed.

### 23.1. Three testing layers

| Layer | How to test | Evidence |
| --- | --- | --- |
| **Unit** | `SimpleMeterRegistry` + fake introspector | Metric names, bounded tags, accurate counters/timers |
| **HTTP component** | Mock AS RFC 7662 + real HTTP client | Active/inactive outcomes vs HTTP status/timeout classified |
| **End-to-end** | Gateway + RS + AS mock + cache/event | Dashboard/auth SLIs, no secret leakage, revoke-to-deny |

Use synthetic token/secret markers in fixtures. Do **not** execute intrusive tests against production AS or real tenants outside authorized scope.

### 23.2. Unit testing a Micrometer wrapper

This example tests the **wrapper metrics** of `InstrumentedOpaqueTokenIntrospector`, not HTTP introspection:

```java
package example.orders.metrics;

import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class InstrumentedIntrospectorMetricsTest {

    @Test
    void recordsVerifiedWithoutUsingRawTokenAsTag() {
        try (SimpleMeterRegistry metrics = new SimpleMeterRegistry()) {
            OpaqueTokenIntrospector stub = token ->
                new DefaultOAuth2AuthenticatedPrincipal(
                    Map.of("sub", "synthetic-subject"),
                    List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
                );

            var instrumented = new InstrumentedOpaqueTokenIntrospector(
                stub, metrics, "as-primary", "orders"
            );

            instrumented.introspect("opq_SYNTHETIC_SECRET_MARKER");

            Timer timer = metrics
                .find("oauth.introspection.verification.duration")
                .tags("issuer_alias", "as-primary",
                      "resource_alias", "orders",
                      "outcome", "verified",
                      "error_class", "none")
                .timer();

            assertNotNull(timer);
            assertEquals(1L, timer.count());
            assertTrue(timer.totalTime(java.util.concurrent.TimeUnit.NANOSECONDS)
                        >= 0.0);
        }
    }

    @Test
    void recordsInvalidTokenDecisionSeparateFromTransportError() {
        try (SimpleMeterRegistry metrics = new SimpleMeterRegistry()) {
            OpaqueTokenIntrospector invalid = token -> {
                throw new BadOpaqueTokenException("synthetic invalid");
            };

            var instrumented = new InstrumentedOpaqueTokenIntrospector(
                invalid, metrics, "as-primary", "orders"
            );

            assertThrows(
                BadOpaqueTokenException.class,
                () -> instrumented.introspect("opq_SYNTHETIC_T")
            );

            Timer timer = metrics
                .find("oauth.introspection.verification.duration")
                .tags("outcome", "invalid")
                .timer();

            assertNotNull(timer);
            assertEquals(1L, timer.count());
        }
    }
}
```

**Test limitation:** The sample above does not prove the AS returned `active:false` or that the Basic header was correct; `BadOpaqueTokenException` is the fake delegate's conclusion. HTTP integration tests are required to verify RFC 7662 state/transport. The timer may be registered with multiple tag combinations, so verify that cardinality does not grow from token inputs.

### 23.3. Test that labels do not depend on token value

Use 1,000 different synthetic tokens and call the wrapper. Verify:

```text
unique metric series count remains bounded
metric tag names do not include token/user/client secret
tag values belong to allowlisted enums or static aliases
same result/error categories reuse the same series
```

Do not assert “metric registry has 1 series” if there are legitimately different outcomes/phases. The goal is that **series count does not grow linearly with the number of tokens**.

### 23.4. Test AS HTTP 200 inactive

A mock HTTP AS returns:

```json
{"active": false}
```

Assertions:

```text
AS HTTP outcome success += 1
RFC7662 token_state=inactive += 1
RS verification decision invalid += 1
AS dependency timeout += 0
scope authorization decision does not increment as scope_denied
business handler not invoked
```

If the library only exposes an aggregate `BadOpaqueTokenException`, AS HTTP instrumentation is needed at the layer with the **parsed** response body to know the exact `token_state`.

### 23.5. Test AS HTTP 401 caller credentials

The AS returns `401` due to an incorrect RS client secret:

```text
AS caller_auth_error += 1
AS invalid token state += 0
RS final dependency_unknown += 1
no negative token cache entry
no principal; no order created
```

Do not assume the client status will automatically be 503 if Spring Security exception mapping has not been configured/tested.

### 23.6. Test timeout

Mock AS holds headers for two seconds, auth deadline is 300ms:

```text
outbound HTTP attempt timeout += 1
timeout phase = response_headers (if transport can prove it)
final auth decision dependency_unknown += 1
no token_state=inactive event
no authenticated principal
no business side effect
latency within test tolerance
```

If only a generic client exception is seen without knowing the phase, label `phase=unknown` instead of guessing.

### 23.7. Test retries

One inbound request:

```text
Attempt 1 -> HTTP timeout
Attempt 2 -> HTTP 200 active:true

Expected:
    inbound auth request = 1
    outbound HTTP attempts = 2
    timeout attempts = 1
    response token active = 1
    final verified decision = 1
    retries additional = 1
```

**Important:** Do not increment final `dependency_unknown` for a request that was verified on the second attempt; doing so exaggerates user-facing outages.

### 23.8. Test cache hit

A request with a fresh positive cache, no AS call:

```text
inbound auth = 1
cache lookup fresh_positive = 1
outbound AS HTTP attempts = 0
final token verification verified = 1
```

If a trusted deny marker exists, the test must deny, without incrementing verified. Deny marker lookup can be measured separately if required by the security design.

### 23.9. Test revoke and late response

Orchestrator:

```text
1. Issue synthetic token T.
2. Hold AS active response in flight.
3. Commit revoke(T) at AS.
4. Apply trusted deny marker.
5. Release old active response.
6. Assert stale_write_blocked += 1.
7. Probe all RS paths; no ALLOW after revoke bound.
8. Record stable deny latency and violation count.
```

Do not increment `stale_allow_violations` just because a stale write attempt was **blocked**; that is a safety success. A violation is only when a revoked token is **actually ALLOWED** after the authoritative commit under the test contract.

### 23.10. Testing metric scrape and exporter outage

- Metrics route is only permitted from trusted scraping clients/networks.
- When Prometheus/collector fails, auth code still operates per AS/cache policy.
- Registry does not grow unboundedly in dynamic meters.
- Counters/timers do not contain raw tokens/secrets in exported text.
- Histogram buckets can be aggregated across pods.
- Missing metrics are recognized, rather than treating missing series as zero successes.

## 24. Introspection Metrics test matrix — 120 cases

| ID | Scenario | Expected metric/behavior |
| --- | --- | --- |
| 001 | AS HTTP 200 + `active:true` | HTTP success, token_state=active |
| 002 | AS HTTP 200 + `active:false` | HTTP success, token_state=inactive |
| 003 | AS HTTP 200 missing `active` | protocol_error |
| 004 | AS HTTP 200 `active:"true"` string | Reject schema, no principal |
| 005 | AS HTTP 200 malformed JSON | protocol_error, not active |
| 006 | AS HTTP 204 empty | Protocol-invalid for expected contract |
| 007 | AS HTTP 401 caller auth fails | caller_auth_error, not user invalid_token |
| 008 | AS HTTP 403 caller unauthorized | caller_auth_error/authz category |
| 009 | AS HTTP 429 | rate_limited, bounded retry |
| 010 | AS HTTP 500 | server_error |
| 011 | AS HTTP 502 | server_error |
| 012 | AS HTTP 503 | server_error |
| 013 | AS HTTP 504 from upstream proxy | dependency_error, origin identified |
| 014 | AS TCP connect timeout | timeout phase connect if evidenced |
| 015 | AS DNS resolution stalls | timeout/phase with evidence |
| 016 | AS TLS handshake timeout | timeout/phase TLS if evidenced |
| 017 | AS TLS trust mismatch | security/trust error, not retryable |
| 018 | AS HTTP read timeout | timeout phase read |
| 019 | AS HTTP pool-acquire timeout | timeout phase pool |
| 020 | AS HTTP connection refused | network_error, not timeout |
| 021 | AS response partial body | protocol/read error, no principal |
| 022 | AS headers delayed beyond deadline | deadline exceeded, no principal |
| 023 | AS responds active but aud=Billing at Orders | validation audience_denied |
| 024 | AS responds active but wrong issuer | validation issuer_denied |
| 025 | AS responds active but expired | validation expired_denied |
| 026 | AS responds active and scope read-only, POST write | scope_denied, not AS error |
| 027 | Token active but wrong tenant | tenant_denied, not scope denial |
| 028 | Object ACL denies user with valid scope | domain_denied |
| 029 | No Bearer header | Missing credentials, not AS attempt |
| 030 | Malformed Bearer header | invalid_request, no AS HTTP call |
| 031 | AS response token state unknown due to timeout | dependency_unknown, not inactive |
| 032 | AS response `active:false` retry attempted | Regression: must not retry |
| 033 | AS caller 401 triggers password rotation alert | No raw secret in logs |
| 034 | AS 200 active then custom validator rejects aud | HTTP success + validation denied |
| 035 | AS 200 active and all validators pass | Final verified decision |
| 036 | Inbound request triggers two AS retries | Attempts count per actual request |
| 037 | Retry one timeout then success | One final verified, one failed attempt |
| 038 | Retry budget exhausted | retry.exhausted and final unknown |
| 039 | Retry HTTP 429 exceeds request deadline | Deadline wins |
| 040 | Proxy retries without app awareness | AS-side counts detect amplification |
| 041 | AS breaker OPEN, no AS HTTP calls | Final fail-closed still counted |
| 042 | Breaker HALF_OPEN probe succeeds | State and recovery events |
| 043 | AS active:false miscounted as breaker failure | Regression detected |
| 044 | Pool pending count grows | Gauge increases |
| 045 | Pool pending count declines after recovery | Gauge recovers |
| 046 | Socket leak after many timeouts | Inflight/pool metrics detect |
| 047 | HTTP attempts metric double-instrumented | Count invariant test fails |
| 048 | Token verification count increments twice per request | Count invariant test fails |
| 049 | HTTP 200 inactive counted as AS availability error | Regression test fails |
| 050 | HTTP client exception class changes after upgrade | Error taxonomy remains bounded |
| 051 | Static issuer alias only | Metric label bounded |
| 052 | Raw issuer URL from client used as label | Reject/untrusted label test |
| 053 | Raw token used as label | Security test fails |
| 054 | Raw Basic secret used as label | Security test fails |
| 055 | HMAC token fingerprint used as label | Cardinality/security test fails |
| 056 | Email/subject used as label | Privacy test fails |
| 057 | Untrusted X-Tenant-Id used as label | Security test fails |
| 058 | Dynamic route path/object ID used as label | Cardinality test fails |
| 059 | Route template used as label | Bounded |
| 060 | 1000 unique tokens same outcome | Time series count bounded |
| 061 | 1000 random exception messages | Normalized error_class |
| 062 | Histogram on introspection latency enabled | Buckets available |
| 063 | Histograms aggregate across replicas | p99 calculated from buckets |
| 064 | Aggregate average of p99 per pod | Anti-pattern detected |
| 065 | Unbounded histogram buckets | Cost review fails |
| 066 | Counter process restarts | PromQL rate handles resets |
| 067 | Scrape gap occurs | Missing samples not treated as zero |
| 068 | Missing metric before first event | Dashboard handles absent series |
| 069 | Prometheus scrape endpoint exposed publicly | Access-control test fails |
| 070 | Collector outage | Auth still works by security policy |
| 071 | Exporter blocks event loop | Latency/resource regression |
| 072 | Exporter queue grows unbounded | Backpressure policy test fails |
| 073 | OTel traces sampled at 10% | Do not use sampled spans as total counts |
| 074 | Trace shows two AS attempts | One root auth span, two client spans |
| 075 | Trace records raw HTTP request form body | Redaction test fails |
| 076 | Trace captures Authorization header | Redaction test fails |
| 077 | Trace baggage contains tenant PII | Privacy test fails |
| 078 | Untrusted traceparent used to select AS | Authentication must remain independent |
| 079 | WebFlux outer timeout cancels inner Mono | Outcome classified at correct boundary |
| 080 | WebFlux client disconnect | Distinguish cancellation from timeout |
| 081 | Servlet wrapper catches BadOpaqueTokenException | Invalid label without fabricated revoke cause |
| 082 | Servlet wrapper catches generic RuntimeException | Error label unclassified, no raw message |
| 083 | Default introspector HTTP retries hidden inside | Separate transport instrumentation |
| 084 | Cache miss results in AS call | Miss + outbound attempt |
| 085 | Cache positive fresh hit | Fresh hit + zero outbound attempts |
| 086 | Cache negative fresh hit | Negative hit + final invalid |
| 087 | Cache trusted deny hit | Deny hit, no allow |
| 088 | Cache entry expired | Expired metric, no stale allow |
| 089 | Cache hit extends TTL without bound | Regression test fails |
| 090 | AS `exp` absent with unlimited TTL | Regression test fails |
| 091 | AS outage causes cache stale bypass | Fail-closed/metric according to policy |
| 092 | AS timeout negative-cached as revoked | Regression test fails |
| 093 | Redis deny lookup fails | Fail closed or trusted online fallback |
| 094 | L1 cache hit ignores shared deny marker | Security test fails |
| 095 | Token raw embedded in Redis key/log label | Security test fails |
| 096 | Revoke event produced at AS commit | Published metric and audit record |
| 097 | Event received but not durably applied | Received != applied |
| 098 | Event consumer ack before apply then crashes | Reconciliation/metric detects gap |
| 099 | Duplicate revoke event | Idempotency; no false extra token revocations |
| 100 | Out-of-order event v41 after v42 | State version protects deny |
| 101 | Old `active:true` response after revoke | stale_write_blocked increments |
| 102 | Old response re-allows revoked T | stale_allow_violations increments |
| 103 | First deny followed by ALLOW | Stable-deny measurement fails |
| 104 | AS and RS clocks skew | Measurement strategy accounts for skew |
| 105 | Region B misses revoke events | Consumer lag alert, unsafe cache disabled |
| 106 | One RS denies but another RS ALLOWs | System-wide SLO fails |
| 107 | AS replicas inconsistent after revoke | Deny marker/AS contract review |
| 108 | Tenant Gamma invalid token spraying | AS QPS and quota metrics reveal |
| 109 | Cache hit ratio high with revoked token allowed | Security redline takes priority |
| 110 | Auth 503 rises while AS HTTP errors fall (breaker OPEN) | Dashboard shows dependency_unknown |
| 111 | AS caller secret rotation breaks one RS | Caller auth error by resource |
| 112 | Status 401 from gateway hides AS timeout | Trace/metric origin identified |
| 113 | Domain 403 counted as insufficient_scope | Taxonomy regression |
| 114 | AS HTTP 200 active:false reported as token valid | Taxonomy regression |
| 115 | Security probe reports false allow due to wrong audience | Probe fixture validation |
| 116 | Prometheus labels contain raw exception message | Cardinality/redaction failure |
| 117 | OpenTelemetry collector unavailable during introspection | No security fail open |
| 118 | Synthetic token revoked and probed all regions | Stable deny evidence |
| 119 | AS recovers after timeout and valid token works | Recovery and error metrics normalize |
| 120 | Full end-to-end metrics + audit + probe test | Safety, observability, privacy and SLO consistency |

### 24.1. A clearly defined test case

```yaml
id: 037
name: "AS timeout then succeeds on bounded retry"
given:
  as_first_response: "response timeout"
  as_second_response:
    http_status: 200
    body: {"active": true, "scope": "orders.read"}
  cache_state: "miss"
  retry_budget: "one additional attempt"
when:
  route: "GET /api/orders"
then:
  inbound_auth_requests: 1
  as_http_attempts: 2
  as_timeout_attempts: 1
  as_active_responses: 1
  final_verified_decisions: 1
  final_dependency_unknown_decisions: 0
  leak_raw_credentials: false
```

The schema is illustrative for a test harness, not standard Spring/Micrometer YAML. Expected audience/expiry, synthetic clock, business authorization, and an appropriate HTTP integration fixture must be added.

### 24.2. Security tests must not rely only on metrics

Even when `oauth_revocation_stale_allow_violations_total` equals 0, that only means **no violations have been detected/counted yet**. You must verify that probes run on every path, instrumentation is being scraped, clocks/AS commits are accurate, and there are no bypass routes.

## 25. Hands-on exercise: building an introspection metrics dashboard

Synthetic model:

```text
Client/BFF
  → Orders API (Spring Security opaque)
  → Redis positive cache + trusted deny overlay
  → AS https://auth.example/oauth2/introspect

Metrics:
  Spring Boot Actuator + Micrometer + Prometheus
Traces:
  OpenTelemetry (optional)
Dashboard:
  Grafana
```

### Step 1 — Define the taxonomy

Create a data dictionary for `oauth.token.verification.decisions`, `oauth.introspection.http.attempts`, `oauth.introspection.response`, and cache/revoke metrics. For each metric record type, unit, owner, labels, and the definition of “one event”.

### Step 2 — Enable Actuator and protect the scrape endpoint

Configure dependencies and `management.endpoints.web.exposure.include=prometheus`. Only allow trusted Prometheus/collector scraping; do not expose all actuator endpoints publicly.

### Step 3 — Create a mock AS

Use MockWebServer/WireMock in the staging/test suite to return `active:true`, `active:false`, malformed JSON, HTTP 401 caller, HTTP 429/503, and response delays. Use synthetic tokens/credentials.

### Step 4 — Attach HTTP-level timers/counters

Instrument outbound POST `/introspect` at the HTTP client boundary without logging the Authorization header/form body. Verify request counts match mock AS captures, including retries.

### Step 5 — Attach the token-state classifier

After parsing RFC 7662, count `active`/`inactive`/`protocol_error`. Do not infer `revoked` from inactive if the AS does not provide a reason.

### Step 6 — Attach verification outcomes

Count final decisions verified/invalid/dependency_unknown at the auth boundary. Use the right denominator per inbound protected request.

### Step 7 — Attach scope/tenant/domain authorization outcomes

Count `scope_denied` separately from `domain_denied`, without treating 403 as an AS error. Verify client HTTP status mapping is correct.

### Step 8 — Attach cache metrics

Test miss/fresh positive/negative/deny hit/expired. Compare the cache hit ratio against actual AS QPS. Do not publish raw token fingerprints.

### Step 9 — Create a synthetic revoked token probe

Issue token T, confirm it works, revoke at the AS, probe across all intended paths/regions. Record stable deny latency and stale allow violations. If a late `active:true` response arrives, assert deny-wins.

### Step 10 — Create Prometheus recording rules

Use `rate`/`increase` for Counters; use `histogram_quantile` with bucket aggregation for p95/p99. Do not average per-pod p99s.

### Step 11 — Create Grafana panels

Display inbound/final auth decisions, AS attempts/p99, cache freshness, retry amplification, caller errors, revocation event lag, and stable deny violations.

### Step 12 — Simulate an AS timeout

Set header delay higher than the auth deadline. Check that `dependency_unknown` increases; `active:false` does not increase just due to timeout; the business operation does not execute.

### Step 13 — Simulate AS `active:false`

An inactive token leads to 401 per Bearer policy; AS HTTP 200 remains a protocol success. Verify counters do not treat inactive as an AS outage.

### Step 14 — Simulate AS caller 401

Use an incorrect test credential. Ensure the `caller_auth_error` metric increments, alerts fire appropriately, and there is no per-token negative cache.

### Step 15 — Simulate retries and breaker

Make the first attempt time out and the second succeed. AS calls = 2, inbound = 1, final verified = 1. When the breaker is OPEN, AS QPS may drop while `dependency_unknown` rises.

### Step 16 — Test privacy/cardinality

Generate many distinct synthetic tokens. Assert metric series cardinality does not scale with token count, and exporters/traces do not leak marker secrets.

### Step 17 — Simulate event channel lag

Stop the consumer in the test environment and issue a synthetic revoke. The cache namespace must be treated as untrusted per policy. Event lag/gap alerts and security probes must reflect the risk.

### Step 18 — Simulate a collector outage

Shut down the OTel collector/scraping in staging. Verify the RS still verifies tokens safely (or fails closed if the AS is unavailable), without blocking auth due to the exporter.

### Step 19 — Write hypothetical SLOs

Define inbound auth availability, AS HTTP reliability, p99 verified latency, and revoke-to-stable-deny SLOs, explicitly documenting denominators/exclusions instead of using one “99.9%” number for everything.

### Step 20 — Run an incident drill

Simulate a `dependency_unknown` spike or stale allow violation. Use dashboards/traces/runbooks to identify phase, cause, mitigation, and recovery. Store evidence without raw tokens.

## 26. Runbook: from charts to action

### 26.1. API returns many 401s while AS HTTP 200 looks fine

1. Check whether `token_state=inactive` is increasing.
2. Check recent expiration/revocation events.
3. Check wrong audience/issuer/tenant validation.
4. Check whether clients are sending tokens for the right resource.
5. Check whether the gateway is generating 401s on its own.
6. Do not assume “AS outage” if the AS is accurately returning `active:false`.

### 26.2. AS HTTP 401/403 increases after credential rotation

1. Identify the affected RS caller service/resource.
2. Compare `client_id`/credential version metadata in the secrets management system (do not log secrets).
3. Check AS caller permissions, mTLS trust, and expiry.
4. Distinguish user Bearer `invalid_token` from RS caller 401.
5. Restore credentials/roll out per procedure; do not disable auth.
6. Observe recovery of HTTP attempts and final authentication decisions.

### 26.3. Introspection p99 spikes while AS handler p99 stays low

1. Compare outbound latency against AS-side handler latency.
2. Check DNS/TLS/connect/pool acquire, proxies, and network.
3. Check HTTP client/retry budgets.
4. Check pool queue/inflight.
5. Compare per-region/per-replica traces.
6. Do not take the difference of p99s as “exact network latency”.

### 26.4. AS HTTP attempts triple

1. Compare inbound auth requests/s and cache miss ratio.
2. Compare additional retry attempts/s.
3. Check gateway/service-mesh HTTP retries.
4. Check AS HTTP 429/503/timeouts.
5. Add bounded retries, single-flight/bulkheads; do not allow stale tokens.
6. Verify rate limit changes using synthetic load within authorized scope.

### 26.5. Cache hit ratio is high, yet a revoked token still ALLOWs

1. Verify the AS authoritative revoke commit.
2. Check event outbox/publish/consumer lag.
3. Check L1/L2/gateway cache namespaces.
4. Check deny markers, TTL, Redis failover/eviction.
5. Check whether a late active response overwrote the cache.
6. Use a synthetic probe across all RS instances/regions and measure stable deny.
7. Isolate/fail closed affected routes if required by security policy.
8. Do not loosen TTL to solve availability before verifying revocation correctness.

### 26.6. Prometheus dashboard suddenly has no data

1. Check `up` and scrape target config/network ACL.
2. Check that the Actuator endpoint is protected and not returning 401 to the trusted scraper.
3. Check whether the application emits metrics after deploy.
4. Check naming/label changes in Micrometer/registry.
5. Check OTel collector queues/dropped samples.
6. Do not infer “no error metrics = no real errors”.
7. Do not turn off auth to restore the metrics endpoint.

### 26.7. A tenant causes a noisy-neighbor effect

1. Compare AS/Redis/pool load by tier/region/trusted caller.
2. Check invalid token spraying/anonymous edge quota.
3. Check retry amplification and negative cache cardinality.
4. Apply rate limits/bulkheads by trusted identity.
5. Do not use untrusted `X-Tenant-Id` as a quota/metric identity.
6. Do not let workarounds accidentally shift traffic onto other tenants.

### 26.8. A `403` status spikes after release

1. Separate `insufficient_scope` from domain ACL.
2. Check the route authorization policy version.
3. Check Spring's scope-to-`SCOPE_*` mapping.
4. Check tenant/object access policy.
5. Check that AS HTTP 403 caller permissions are not being proxied to clients by mistake.
6. Do not relax `hasAuthority` gates just to make dashboard errors drop.

## 27. Production checklist: Introspection Metrics

1. Have a data dictionary for every OAuth introspection metric.
2. Distinguish inbound auth requests from outbound AS attempts.
3. Distinguish HTTP success from token active.
4. Count `active:false` as a token decision, not an AS outage.
5. Do not infer “revoked” from `active:false` unless the AS proves it.
6. Count malformed JSON/wrong-type `active` as `protocol_error`.
7. Count AS caller 401/403 separately.
8. Count AS HTTP 429/5xx separately.
9. Count pool/connect/TLS/read/overall timeouts when evidence exists.
10. Label generic errors `unclassified` instead of guessing.
11. Do not merge final auth failures with failed HTTP attempts.
12. Multiple retries must count actual attempts.
13. Measure final verified/invalid/dependency_unknown accurately per auth request.
14. Scope denial is OAuth authorization, not an AS failure.
15. Wrong audience/issuer/tenant denial is security validation.
16. Domain ACL denies are classified separately.
17. Micrometer metric names are verified in the actual exporter.
18. Prometheus Counters use `rate`/`increase`.
19. Latency histograms are enabled selectively.
20. Aggregate histogram buckets before p95/p99.
21. Do not average per-pod p99s.
22. Have separate p95/p99 for auth gate and AS HTTP attempts.
23. Have AS-side token lookup/DB/KMS diagnostics when needed.
24. Have in-flight and pool-pending Gauges.
25. Observe breaker state independently of AS HTTP calls.
26. Measure retry rate/budget exhausted separately.
27. Labels come from an allowlist/static context.
28. No raw access/refresh tokens in labels.
29. No Basic introspection client secrets in labels.
30. No HMAC token fingerprints as per-token metric labels.
31. No user emails, subject IDs, order IDs, or unbounded tenant IDs.
32. Routes use templates, not object path values.
33. Exception messages do not become labels.
34. Cardinality budgets are calculated before histogram buckets/pods.
35. OTel spans do not capture Authorization headers/bodies.
36. Trace baggage contains no tokens/PII.
37. Trace context is not used for issuer/tenant authorization.
38. Sampled traces do not replace metric Counters.
39. Logs have safe enums/trace IDs and never full introspection responses.
40. Security audit events have appropriate retention/ACLs.
41. Separate cache hit positive/negative/deny/miss/expired.
42. Cache positive TTL is bounded by `exp` if present.
43. Missing `exp` has an explicit bounded TTL/no-cache policy.
44. Do not use sliding positive TTL.
45. Timeouts are not negative-cached as `active:false`.
46. Fresh cache use during AS outages follows documented security policy.
47. Deny markers beat cached `active:true`.
48. Have a `stale_write_blocked` counter for revoke races.
49. Separate revocation events published/received/applied.
50. “Received” does not equal “durably applied”.
51. Have lag/gap metrics for consumer partitions.
52. Have synthetic revoke-to-stable-deny probes per resource/region.
53. First deny does not replace stable deny.
54. Account for AS/RS clock skew.
55. Stale allow violations have critical alerts/runbooks.
56. Do not claim instant revocation when using only TTL.
57. Have availability and security dashboards in parallel.
58. AS HTTP 200 `active:false` does not falsely degrade the AS availability SLO.
59. Auth `dependency_unknown` still counts toward availability impact.
60. Security redlines are not masked by 2xx success rates.
61. Alerts have appropriate hold windows/traffic gating.
62. Have a multi-window burn-rate strategy when SLOs require it.
63. Do not put real tokens into PromQL/Grafana drilldowns.
64. Actuator Prometheus endpoint is network/identity protected.
65. Exporter outages do not block authentication.
66. Telemetry queues are bounded and dropped records are tracked.
67. Perform tests with `SimpleMeterRegistry`.
68. Have real mock AS integration tests for RFC 7662.
69. Have tests for token active/inactive, AS caller 401, timeouts, and retries.
70. Have a test that cache hits create zero outbound AS calls.
71. Have a test that metrics do not double-count in nested interceptors.
72. Have a test that AS 200 malformed JSON does not increment `token_active`.
73. Have a test that revoked token ALLOW is measured by a synthetic probe.
74. Have a test that AS outages do not fabricate principals.
75. Have a test that collection/export leaks no raw secret markers.
76. Have a test that 1,000 synthetic tokens do not create 1,000 unique time series.
77. Have a test that multi-region/tenant tier labels are bounded.
78. Have runbooks for 401/403/503/p99/cache/revocation incidents.
79. Do not change security policy just to make metrics “look better”.
80. Review config/framework versions and security/privacy before release.

## 28. Final measurement pitfalls

| Anti-pattern | What is wrong | Right approach |
| --- | --- | --- |
| HTTP 200 ⇒ token valid | RFC 7662 `active:false` also returns HTTP 200 | Parse Boolean, measure `token_state` separately |
| AS 401 ⇒ user token invalid | RS caller secret/permissions may be wrong | Separate caller auth metric |
| 403 ⇒ insufficient_scope | Domain/object ACL also returns 403 | Separate authorization reason |
| Timeout ⇒ token revoked | No token conclusion exists | `dependency_unknown`/fail closed |
| High cache hit ratio ⇒ fast revoke | Stale positives may still exist | Synthetic stable deny SLO |
| First deny ⇒ stable deny | Old active response can re-populate cache | Continuous probing, atomic deny-wins |
| AS HTTP QPS drops ⇒ AS healthy | Breaker OPEN stops requests from reaching AS | Measure auth fail-closed and breaker |
| Count retries as new inbound requests | Double-counts authentication | Separate inbound/attempt metrics |
| Merge all HTTP 5xx | Loses gateway/AS/RS origin | Trace/error origin |
| Put raw token into label for debugging | Secret leak + series explosion | Safe static aliases; secure audit |
| Put raw tenant ID into Prometheus | Privacy/cardinality/noisy-neighbor | Tenant tier/ACL analytics |
| Sampled traces = all requests | Sampling is not totals | Micrometer Counters/Timers |
| Average per-pod p99 | Not the aggregate p99 | Histogram buckets |
| Scrape up = auth works | Metrics route can be healthy while AS is down | End-to-end auth SLIs |
| Collector down ⇒ disable auth/allow tokens | Fail-open security bug | Isolate telemetry dependency |
| Good metrics mean no incident | May be mis-instrumented/bypassed path | Contract tests + synthetic probes |

## 29. A synthesis scenario: reading the dashboard to find the real fault

Suppose the team sees:

```text
HTTP 401 rate:                   up 300%
AS HTTP 200 rate:                stable
AS 5xx:                          near zero
Token_state inactive rate:       up 280%
Cache positive hit ratio:        unchanged
Revoke events committed:         up after account incident
Client login/refresh traffic:    increasing
```

**Reasonable inference:** Many tokens are being confirmed inactive by the AS, possibly due to a revocation wave or clients using old tokens. AS HTTP 200 does not mean user auth succeeded; higher 401s can be accurate when tokens are revoked. Investigate token lifecycle/revocation events, client refresh/login loops, and ensure there is no stale caching. **Do not claim an AS outage without timeout/5xx evidence**.

Another scenario:

```text
AS outbound attempts/s:          drops
AS 5xx attempts/s:               drops
Final dependency_unknown ratio:  rises to 60%
Circuit breaker state:           OPEN
Cache misses:                    increase
Resource Server 503:             increase
```

**Reasonable inference:** AS HTTP attempts dropped because the circuit breaker is blocking calls, not because the AS recovered. Without trusted fresh cache, the RS fails closed so 503 increases. Check breaker recovery, AS health, HTTP pool/deadlines, and Redis freshness; do not return fabricated principals to reduce 503s.

A severe security scenario:

```text
Cache hit ratio:                       99%
AS latency p99:                        20ms
Revocation consumer lag region-b:      high
Synthetic revoked token ALLOW region-b: >0
Stable deny latency:                   violates SLO
```

**Reasonable inference:** Performance looks great, yet revocation enforcement is broken. Prioritize investigating event lag, L1/L2 stale cache, and deny markers; you may need to fail closed/bypass cache in `region-b`. **Do not optimize cache p99 before ensuring revoked tokens are rejected**.

## 30. Conclusion and references

**Introspection metrics** are part of **opaque access token security** design, not just adding Prometheus counters around an HTTP client. A proper observability system must separate:

- **RFC 7662 transport/protocol outcome**: HTTP status, latency, retries, timeouts, malformed responses.
- **Token validation**: `active:true`/`active:false`, issuer, audience, expiration, token type, and sender binding.
- **Authorization**: OAuth scope, tenant, object ACL, method/domain policy.
- **Caching**: fresh positive/negative/deny, bounded TTL, cache misses, and stale writes blocked.
- **Revocation**: AS commit, durable event apply, consumer lag, stable deny across all RS instances/regions.
- **Availability and security**: user-facing fail-closed availability SLI in parallel with a no-stale-allow security SLO.

Use **Micrometer + Spring Security** to measure at the right boundaries, **Prometheus histograms/PromQL** to compute SLIs, **Grafana** to investigate, and **OpenTelemetry** to correlate phases without logging tokens. Every metric must have a **denominator, type, owner, bounded labels, and one clear meaning**. When the AS is unavailable and evidence of an active token is missing, the system **fails closed**; dashboards must also tell the truth instead of turning timeouts into invalid/revoked or recording fabricated auth successes.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** roles, grants, scopes, client authentication.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer authentication, `invalid_token`, `insufficient_scope`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** authoritative token revocation.
- **RFC 7662 — OAuth 2.0 Token Introspection:** protected introspection endpoint, `active`, `scope`, `aud`, `exp`.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated downstream tokens and scopes.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender proof and replay prevention.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth hardening and token protection.
- **RFC 9110 — HTTP Semantics:** HTTP 401/403/429/503/504 and retry semantics.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** `OpaqueTokenIntrospector`, authentication and authorities.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector`.
- **Spring Security Test Reference — MockMvc / WebTestClient / opaqueToken():** security tests, distinct from live HTTP introspection.
- **Spring Boot Reference — Actuator and Micrometer Metrics:** application metrics, registry and endpoint exposure.
- **Micrometer Reference — Timers, Counters, Distribution Summaries, Gauges, Histograms:** metric instrumentation contracts.
- **Prometheus Documentation — Metric types, Instrumentation, PromQL, Alerting Rules:** counters, histograms, aggregation and alerts.
- **Prometheus Documentation — Histograms and Summaries:** quantile calculation and bucket aggregation.
- **Grafana Documentation — Dashboards and Alerting:** panels, templating and SLO monitoring.
- **OpenTelemetry Specification — Traces, Metrics, Context Propagation and Semantic Conventions:** safe spans/attributes and telemetry collection.
- **Project Reactor Reference — Mono, cancellation, doFinally and operators:** reactive signal semantics.
- **Redis Documentation — Key expiration, replication and scripting:** cache/deny correctness.
- **Apache Kafka Documentation — Consumer groups, offsets and delivery semantics:** revocation event propagation.
- **OWASP API Security Top 10:** broken object authorization and resource consumption.
- **OWASP Logging Cheat Sheet:** security logging and sensitive data handling.
- **OWASP Secrets Management Cheat Sheet:** introspection caller credential/lookup key handling.
