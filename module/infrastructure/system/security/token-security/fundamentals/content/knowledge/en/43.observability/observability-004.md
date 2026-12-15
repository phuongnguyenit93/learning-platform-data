# Introspection Latency Metrics: Measuring Token Verification Delay

## 1. Context and Objectives

With **opaque access tokens**, a resource server usually cannot decode and verify the token itself like a JWT. Instead, it calls the authorization server's (AS) introspection endpoint to ask whether the token is still active and retrieve the attributes needed for access decisions. Every remote call can add latency to an API request, especially when traffic increases, the AS is overloaded, the network is slow, or the cache lacks the entry.

**Introspection latency** is the processing time of a single introspection call at the boundary chosen by the system for measurement. Measuring at the right boundary helps answer operational questions: how slowly is the AS responding, how many requests time out, how does latency increase at higher percentiles, and how many remote calls is the cache eliminating?

Within **Security Token Security Fundamentals**, this metric ties into the token lifecycle, opaque tokens, access tokens, refresh tokens, OAuth 2.0/OIDC, and token status checks. Learners need to distinguish opaque token introspection from local JWT verification: a JWT can be verified by signature and claims directly at the resource server, whereas an opaque token typically requires an authoritative state source such as the AS.

After this lesson, learners will be able to:

- Define the exact time interval to measure for a single introspection call.
- Design timers, histograms, percentiles, and error metrics using Micrometer/Prometheus.
- Analyze p50, p95, p99, timeouts, cache hits, and AS load.
- Establish SLOs and alerts based on latency together with error rates.
- Avoid token leakage and cardinality explosion when labeling metrics.
- Test instrumentation to ensure all introspection outcomes are recorded accurately.

## 2. Where Does Introspection Occur in the Authentication Flow?

RFC 7662 defines OAuth 2.0 Token Introspection. The resource server sends the token to the introspection endpoint over HTTPS, typically via an HTTP POST with a `token` parameter. The resource server must also authenticate to the endpoint using the mechanism configured by the AS. The AS returns token metadata; the most critical attribute is `active`.

Illustrative request example:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=<opaque-access-token>
```

An active response may include attributes such as `active`, `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, `iat`, `nbf`, or `jti`, depending on the AS and deployment contract. When `active` is `false`, the resource server must not treat the token as valid. When `active` is `true`, the resource server must still check audience, scope, tenant context, and resource permissions per API policy.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: API request + opaque access token
    R->>R: Check introspection cache
    alt Valid cache hit
        R->>R: Use cached metadata
    else Cache miss
        R->>A: POST /introspect + token
        A->>A: Check token state
        A-->>R: active + metadata or error
        R->>R: Record latency and cache metadata per policy
    end
    R->>R: Check audience, scope, tenant, and permissions
    R-->>C: API response
```

Introspection may be invoked on every request, or only on cache misses. Therefore, you must specify whether a metric measures an **actual AS call** or the **processing time of the entire token authentication step**, including caching. These two metrics answer different questions and should have separate names.

## 3. Defining Latency Measurement Boundaries

Before creating metrics, agree on the start and end timestamps. A useful definition for `security.token.introspection` is:

- **Start:** immediately before the resource server invokes the HTTP client to send the request to the AS.
- **End:** when the introspection response has been received and read, or when a timeout/network error/response processing error occurs.

This interval includes HTTP client overhead, DNS/TLS if establishing a new connection, round-trip network latency, AS queueing, AS processing, response transfer, and deserialization. If a connection pool reuses existing connections, measured duration is typically shorter because new connections do not need to be established.

Do not conflate the following intervals:

| Metric | Start / End | Question Answered |
| --- | --- | --- |
| **Remote introspection latency** | Around the HTTP call to the AS. | How fast or slow are the AS and network path responding? |
| **Token validation duration** | From the start of token authentication until a decision is reached, including cache and local policy. | How much does token authentication contribute to the request? |
| **API request latency** | From when the server receives the request until it returns a response. | How much total latency do users/APIs experience? |
| **AS processing duration** | Measured inside the AS around introspection handling. | How long does the AS itself take to process, excluding client network time? |

For example, remote introspection p95 is 180 ms while API request p95 is 700 ms. That indicates introspection is a component worth monitoring, while the remaining time likely sits in databases, business logic, queues, or other services. Never conclude that all 700 ms is caused by the AS.

### 3.1. Use a Monotonic Clock

Latency is a duration, so use a monotonic clock such as `System.nanoTime()` or Micrometer's timer. Do not subtract two timestamps from `LocalDateTime.now()` or a wall-clock because system clocks can be synchronized or adjusted while a request is in flight.

Micrometer `Timer` uses appropriate time units and can export histograms. When using `Timer.Sample`, stop the sample inside `finally` so both successful and failed outcomes are recorded. With asynchronous HTTP clients, stop the timer only when the future completes or times out; do not stop it immediately after dispatching the request.

### 3.2. Timeouts and Retries

Configure connect timeout, response/read timeout, and an overall deadline for an introspection call. Timeouts must be shorter than or aligned with the API's latency budget. If an API must respond within 300 ms, a 2-second introspection timeout will cause requests to blow past their budget.

If retries are enabled, define metrics clearly:

- **Attempt latency:** measures each individual AS call. One request may produce multiple attempts.
- **Logical introspection latency:** measures from the first attempt until the final outcome, including backoff/retries.
- **Retry count:** number of additional attempts for a single logical call.

Do not measure only attempt latency and conclude users are unaffected. Two 100 ms calls with a 50 ms backoff create roughly 250 ms of logical latency. Retries can also worsen AS overload; retry only transient failures, with strict limits and appropriate backoff/jitter. Do not retry inactive token responses or client authentication errors as if they were network failures.

## 4. Designing the Metric Set

A small but sufficient metric set can include:

| Metric | Type | Meaning |
| --- | --- | --- |
| `security.token.introspection` | Timer / histogram | Latency of each remote introspection call. |
| `security.token.introspection.cache` | Counter | Cache hits and misses with bounded result values. |
| `security.token.introspection.retry` | Counter | Additional attempts caused by retries. |
| `security.token.introspection.in_flight` | Gauge | Number of calls currently awaiting the AS, if the system needs visibility. |
| `security.token.validation` | Timer | Total token validation time, including cache and policy steps as defined. |

Metric names are application conventions; keep them consistent across services and dashboards. Micrometer may normalize names depending on the backend. For Prometheus, timers are typically exported as series such as `_bucket`, `_count`, and `_sum`, along with unit suffixes depending on registry/configuration.

### 4.1. Low-Cardinality Tags

Tags enable breakdowns by outcome, but each tag combination creates additional time series. Use only finite, bounded, operationally meaningful values.

Acceptable tags:

- `outcome`: `active`, `inactive`, `error`, `timeout`.
- `issuer`: configured alias with finite count, e.g., `primary` or `partner-idp`; never arbitrary issuer URLs from requests.
- `client`: preconfigured registration name if the count is small and stable.
- `cache`: `hit` or `miss` for dedicated cache metrics.
- `retry`: `true` or `false` if attempt analysis is needed; avoid unbounded dynamic tags.

Do not use the following values as metric tags:

- Raw access tokens, refresh tokens, token hashes, or `jti`.
- `sub`, username, email, session ID, request ID, or correlation ID.
- User-created tenant IDs, resource IDs, or client IDs if counts can grow large.
- Arbitrary URLs, exception messages, or response payloads.

Even a token hash creates near one-to-one cardinality per token and can aid sensitive data correlation. Never put tokens or token derivatives into labels. Use access-controlled traces/logs and a separate correlation ID when investigating a specific request.

### 4.2. Active and Inactive Are Two Distinct Outcomes

A valid introspection response with `active=false` is not necessarily an AS error. It is a business outcome: the token is no longer active or the AS does not recognize it. Metrics should distinguish:

- `active`: the AS returned a valid response and the token is active.
- `inactive`: the AS returned a valid response but the token is inactive.
- `error`: HTTP failure, malformed response, resource server authentication error, or other errors.
- `timeout`: no result received within the deadline.

When using an abstraction such as `OpaqueTokenIntrospector`, the library may convert an inactive response into an exception. To distinguish `inactive` from `error`, place instrumentation at a layer that still sees the raw introspection response, or match specific exception types documented by that library version. Never assume every exception means the token is inactive.

## 5. Instrumentation with Java and Micrometer

Wrap the timer tightly around the remote introspection call. The snippet below uses application interfaces `IntrospectionClient` and `IntrospectionResponse` to illustrate the boundary; an actual adapter may wrap Spring Security `OpaqueTokenIntrospector`, `RestClient`, `WebClient`, or another HTTP client.

```java
public record IntrospectionResponse(boolean active) {}

public interface IntrospectionClient {
    IntrospectionResponse introspect(String token);
}

public final class MeteredIntrospectionClient implements IntrospectionClient {
    private final IntrospectionClient delegate;
    private final MeterRegistry registry;

    public MeteredIntrospectionClient(
            IntrospectionClient delegate,
            MeterRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
    }

    @Override
    public IntrospectionResponse introspect(String token) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";

        try {
            IntrospectionResponse response = delegate.introspect(token);
            outcome = response.active() ? "active" : "inactive";
            return response;
        } catch (IntrospectionTimeoutException exception) {
            outcome = "timeout";
            throw exception;
        } finally {
            Timer timer = Timer.builder("security.token.introspection")
                    .description("Remote OAuth token introspection latency")
                    .tag("outcome", outcome)
                    .register(registry);
            sample.stop(timer);
        }
    }
}
```

`IntrospectionTimeoutException` is an illustrative adapter exception type; map the timeout exception of whichever HTTP client you use. If the HTTP client returns an error response instead of throwing an exception, the adapter must classify `outcome` before stopping the timer. Never catch exceptions and return `active=true` to mask failures.

In a real deployment, register the timer with a histogram and buckets aligned with the latency budget:

```java
Timer introspectionTimer = Timer.builder("security.token.introspection")
        .description("Remote OAuth token introspection latency")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(25),
                Duration.ofMillis(50),
                Duration.ofMillis(100),
                Duration.ofMillis(250),
                Duration.ofMillis(500),
                Duration.ofSeconds(1))
        .register(registry);
```

These thresholds are examples only. Choose buckets according to your system's latency budget, timeouts, and actual SLOs. Histograms must be enabled wherever cluster-wide percentiles need to be aggregated across multiple instances; client-side percentiles computed inside individual processes cannot be aggregated accurately like histogram buckets.

With Spring Security Resource Server, `OpaqueTokenIntrospector` is the abstraction used to obtain an authenticated principal from token introspection. You can wrap the implementation in use with a decorator to measure duration, while preserving exception and authentication semantics. If caching is used, measure cache hits/misses separately and record the remote introspection timer only when the AS is actually called.

## 6. Histograms, Percentiles, and Prometheus

### 6.1. Why Are p50, p95, and p99 Needed?

Averages can hide slow requests. Suppose 99 introspection calls take 30 ms and 1 takes 2 seconds. The average may still look acceptable, yet the user of that slow request experiences severe delay. Percentiles expose the tail of the distribution:

- **p50:** half of calls have latency at or below this value; reflects typical performance.
- **p95:** 95% of calls complete within this threshold; useful for tracking the experience of most requests.
- **p99:** exposes rare but severe slowdowns; requires sufficient traffic to interpret meaningfully.

Histograms record observation counts falling into buckets. With Prometheus, percentiles can be computed from buckets:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(security_token_introspection_seconds_bucket[5m])
  )
)
```

To inspect p95 by outcome:

```promql
histogram_quantile(
  0.95,
  sum by (le, outcome) (
    rate(security_token_introspection_seconds_bucket[5m])
  )
)
```

The series names in the example assume the Prometheus registry exports the timer as `security_token_introspection_seconds`. Verify the actual metric name at `/actuator/prometheus` or your scrape endpoint before using queries.

### 6.2. Average Latency and Throughput

Average over a 5-minute window can be computed from total duration divided by observation count:

```promql
sum(rate(security_token_introspection_seconds_sum[5m]))
/
sum(rate(security_token_introspection_seconds_count[5m]))
```

Introspection throughput per second:

```promql
sum(rate(security_token_introspection_seconds_count[5m]))
```

Timeout ratio if the timer carries an `outcome` tag:

```promql
sum(rate(security_token_introspection_seconds_count{outcome="timeout"}[5m]))
/
clamp_min(sum(rate(security_token_introspection_seconds_count[5m])), 1)
```

The valid response ratio (`active` or `inactive`) can be computed by summing the counts of those two outcomes and dividing by total count. This is the rate at which the AS returned a processable response, not the valid-token ratio. To measure the active-token rate, take only the `active` outcome and interpret it against real traffic.

## 7. Introspection Caching and Its Impact on Latency

Caching can reduce AS load and latency, but it changes how quickly a resource server learns that a token has been revoked. Therefore, cache TTL must align with the system's revocation policy and risk profile.

Measure separately:

- `cache_hit`: token metadata was served from cache without calling the AS.
- `cache_miss`: an AS call was required.
- `remote_introspection_latency`: recorded only on a cache miss when an actual HTTP request occurs.
- `token_validation_duration`: may cover cache lookup, remote call, and policy checks.

For example, if 95% of requests are cache hits, the p95 of remote introspection describes only the remaining 5% of misses. Dashboards must show both hit ratio and remote latency to avoid drawing false conclusions about overall user experience.

### 7.1. TTL and Token Revocation

Do not cache active metadata longer than permitted by the revocation policy. Options for choosing TTL include:

- A short maximum TTL suited to fast revocation detection requirements.
- Capping TTL by the remaining time until `exp`.
- Invalidating cache entries via revocation events if the system has a reliable event channel.
- Using safe cache keys and never putting raw tokens into metrics/logs.

When the AS returns `active=false`, a negative result can be cached briefly per policy to avoid repeated lookups for invalid tokens. Never cache network errors or timeouts as permanent `inactive` results; those are different states.

### 7.2. Analyzing Hit Ratio

Hit ratio:

```promql
sum(rate(security_token_introspection_cache_total{result="hit"}[5m]))
/
clamp_min(
  sum(rate(security_token_introspection_cache_total[5m])),
  1
)
```

The cache metric name here is illustrative. If the hit ratio drops suddenly, check TTL, cache eviction, cache distribution across instances, key rotation, deployment restarts, and traffic shifts. If hit ratio rises yet the API remains slow, inspect `token_validation_duration` and steps outside introspection.

## 8. SLOs and Alerting

SLOs should be derived from API experience and AS capacity rather than chosen simply because a number is popular. Illustrative example: 99% of remote introspection calls complete within 200 ms over a 30-day window, with timeouts below 0.1%. These numbers are not mandatory standards; tune them to your latency budget and service agreements.

A useful dashboard should include:

1. p50, p95, p99 remote introspection latency.
2. Request rate and in-flight call count.
3. Rates of `active`, `inactive`, `error`, and `timeout`.
4. Cache hit ratio and remote call rate.
5. AS HTTP status codes, retry counts, and connection pool utilization.
6. API request latency to compare end-to-end impact.
7. Breakdown by configured issuer alias or client registration, if counts are small.

Alerts should combine latency and errors. For instance, p95 breaching the SLO across multiple windows alongside rising timeouts is a stronger signal than a brief spike. Also alert on sustained increases in in-flight calls, connection pool exhaustion, or rising AS 5xx responses. Avoid alerting on a single slow request.

Across multiple instances, aggregate using histogram buckets. Never average per-instance p95s; averaging percentiles does not yield a cluster-wide p95. Use `histogram_quantile` over buckets aggregated via `sum by (le, ...)`.

## 9. Diagnosing Causes of Increased Latency

Increased introspection latency can originate from multiple layers. Correlate metrics within the same time window:

| Observation | Possible Cause | Where to Check |
| --- | --- | --- |
| p50 and p95 rise together | Slow AS processing, slow network/TLS, or AS dependency issues. | AS processing time, network, DNS, TLS, and AS dependencies. |
| p50 stable but p99 rises | Queueing, GC pauses, connection pool contention, burst traffic, or one slow network zone. | In-flight calls, pool wait time, thread pools, GC, and per-instance/zone distribution. |
| Timeouts rise alongside 5xx | AS or network unresponsive. | AS health, load balancers, retries, timeouts, and circuit breakers. |
| Remote latency stable while API latency rises | Slowness in database, business logic, or another service. | End-to-end traces and remaining spans. |
| Cache hits drop, remote calls rise | Cache eviction, TTL change, restarts, or key churn. | Cache metrics, deployments, and policy invalidations. |
| Latency rises after enabling retries | Multiple attempts/backoff extend logical latency or amplify AS load. | Attempt count, logical latency, and retry policy. |
| One issuer noticeably slower | That issuer's AS or network path has issues. | Issuer alias, endpoint health, and corresponding network route. |

Distributed tracing can add per-request detail: outbound HTTP span to the AS, status code, connection pool wait time, and response time. Trace attributes should contain only non-sensitive data such as issuer alias, outcome, HTTP status, and retry attempt. Never put tokens, `sub`, `jti`, or introspection bodies into spans.

## 10. Testing Introspection Latency Metrics

Instrumentation must also be tested to avoid missing, double-counted, or misclassified metrics. You can use `SimpleMeterRegistry` and a mock `IntrospectionClient` to test timers without calling a real AS.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| OBS-01 | AS returns `active=true`. | Timer count increments by 1; outcome `active`. |
| OBS-02 | AS returns `active=false`. | Timer count increments by 1; outcome `inactive`. |
| OBS-03 | AS returns HTTP 5xx or malformed response. | Timer is still recorded; outcome `error`. |
| OBS-04 | HTTP client times out. | Timer recorded up to timeout; outcome `timeout`. |
| OBS-05 | HTTP client throws exception. | Timer still recorded in `finally`; exception propagated per policy. |
| OBS-06 | Cache hit. | Cache hit increments; remote introspection timer does not increment. |
| OBS-07 | Cache miss followed by AS call. | Cache miss increments and remote timer increments once for that attempt. |
| OBS-08 | One retry. | Attempt timer recorded twice; retry counter increments by 1; logical latency measured separately if present. |
| OBS-09 | Multiple configured issuer aliases. | Metrics separate issuers with a finite label set. |
| OBS-10 | Different tokens/users/tenants. | No labels containing tokens, subjects, tenants, or request IDs are generated. |
| OBS-11 | Concurrent requests. | Timer counts and outcomes are neither duplicated nor lost due to race conditions. |
| OBS-12 | Prometheus scrape check. | Buckets, count, sum, and metric names match dashboard queries. |

Unit test example with an in-memory registry:

```java
@Test
void recordsLatencyWhenIntrospectionTimesOut() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    IntrospectionClient timeoutClient = token -> {
        throw new IntrospectionTimeoutException("timeout");
    };
    MeteredIntrospectionClient client =
            new MeteredIntrospectionClient(timeoutClient, registry);

    assertThrows(IntrospectionTimeoutException.class,
            () -> client.introspect("test-token"));

    Timer timer = registry.find("security.token.introspection")
            .tag("outcome", "timeout")
            .timer();

    assertNotNull(timer);
    assertEquals(1L, timer.count());
    assertTrue(timer.totalTime(TimeUnit.MILLISECONDS) >= 0);
}
```

`test-token` is strictly dummy test data in memory; never use production tokens. Timeout tests can reliably assert count and outcome; avoid asserting fixed millisecond latencies because schedulers and CI environments introduce timing jitter.

In addition to unit tests, run integration tests with a mock HTTP server to verify real HTTP client timeouts, slow responses, connection resets, 5xx statuses, and malformed bodies. Inspect the scrape endpoint to verify the registry exports metrics properly, not just the in-memory `Timer`.

## 11. Security and Operations

The introspection endpoint is sensitive: the resource server sends bearer tokens to the AS and must authenticate itself to that endpoint. Therefore:

- Always use HTTPS and verify the AS certificate.
- Keep introspection credentials in a proper secret store; never expose them in metrics, traces, or logs.
- Do not log form bodies containing `token` or responses containing identifying data.
- Restrict resource server credential permissions by audience/client/policy if supported by the AS.
- Set timeouts, connection pools, and concurrency limits so a single resource server cannot overload the AS.
- Consider a circuit breaker with explicit states; when the AS is unavailable, fail closed for new authentication decisions unless a valid cache policy permits using unexpired cached metadata.
- Never treat an introspection error as `active=true`; never skip verification when the AS is slow.
- Never cache active tokens beyond the defined revocation window.

If metrics are exposed over an administrative endpoint, protect the scrape endpoint with network controls and access permissions. Metrics contain no tokens yet still reveal load, issuers, and authentication health.

## 12. Completion Checklist

- [ ] Remote introspection latency is clearly defined and separated from token validation/API latency.
- [ ] Measured with a monotonic timer stopped on both success and exception/timeout.
- [ ] Bounded outcomes exist: `active`, `inactive`, `error`, and `timeout`.
- [ ] Histogram buckets align with the latency budget and SLO.
- [ ] Dashboards show p50/p95/p99, throughput, timeouts, errors, cache hits, and in-flight calls.
- [ ] PromQL aggregates histograms from buckets cluster-wide rather than averaging per-instance percentiles.
- [ ] Cache hits are not miscounted as remote introspection calls.
- [ ] Retry attempts and logical latency are distinguished.
- [ ] Tags contain no tokens, subjects, tenants, request IDs, or high-cardinality data.
- [ ] Timeouts, retries, pools, and circuit breakers are configured per the latency budget.
- [ ] Unit/integration tests cover `active`, `inactive`, errors, timeouts, caching, and retries.
- [ ] Introspection failures are never interpreted as an active token.

**Remember:** Introspection latency metrics are only useful when they accurately measure the AS call, separate `active`/`inactive`/`error`/`timeout`, and are read alongside cache hit ratio, throughput, and API latency. Never let tokens or user identifiers leak into metric labels; when the AS does not respond, authentication decisions must follow the designed fail-closed policy.

## Reference Materials

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection protocol, request, response, and `active` attribute.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles of authorization server/resource server and access tokens.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring duration, histograms, and percentiles with Timer.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histograms, service level objectives, and percentiles.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): aggregating histograms and calculating quantiles.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): PromQL syntax and querying time series.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): integrating opaque token introspection in Spring Security.
