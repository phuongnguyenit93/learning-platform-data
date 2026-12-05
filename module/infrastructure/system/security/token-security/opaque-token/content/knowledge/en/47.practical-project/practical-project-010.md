# Adding Observability

**Adding observability** means building the ability to see and explain the behavior of an authentication system: which trust path verified a request, how many times the RS called the Authorization Server (AS), how much the cache helped, how long introspection took, why a token was rejected, how quickly revocation propagated to RS instances, and how dependency failures affect users. For opaque access tokens, observability must reflect both the introspection flow and the subsequent authorization steps.

This hands-on lesson builds an observability suite for a Spring Boot Resource Server using opaque-token introspection. We instrument **logical token checks**, **remote introspection attempts**, **cache operations**, **authorization decisions**, **revocation propagation**, logs, and distributed traces. Afterward, we build dashboards, alerts, SLOs, synthetic probes, and a test pipeline.

The most important rule is that observability must never become a credential leakage path. Raw access tokens, refresh tokens, ID tokens, Authorization headers, introspection form bodies, and token fingerprints must never be placed in logs, traces, metric labels, or baggage. The system must provide sufficient data for investigation without storing bearer credentials.

This lesson belongs to the **Hands-On Project** chapter, topic **Adding Observability**, of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module teaches the OAuth 2.0 opaque access token mechanism, how it differs from JWTs, and how an RS verifies tokens via introspection; alongside managing scope, audience, expiration, revocation, caching, and resilience.

> **Expected Outcome:** After completing the project, the operations team can answer: whether authentication is slow at the cache, network, or AS; whether requests are denied due to an inactive token, insufficient scope, wrong audience, or domain ACL; whether caching delays revocation; whether an AS/cache outage creates unknown states; and whether all telemetry is free of credentials.

**Scope:** An Orders API using Spring Boot/Spring Security opaque-token Resource Server, an AS introspection endpoint, local or distributed cache, Micrometer metrics, and OpenTelemetry tracing. Metric names, code, and configurations are illustrative examples to be implemented per your specific versions; the lesson does not assume an existing production system or pre-run benchmarks. SPECIAL_NOTE confirms the previous lesson passed YAML/Markdown readback and requires continuing only with this next lesson.

## 1. Project Scenario

Suppose an organization has the following system:

- AS issues opaque access tokens to web/BFF clients.
- Orders API is an RS that verifies tokens via RFC 7662 introspection.
- Orders API has a positive introspection cache with a short TTL.
- Some APIs call a downstream Billing service.
- AS supports revoking access tokens and refresh-token families.
- The system runs multiple RS pods across two availability zones.
- The Platform team uses Prometheus-compatible metrics, Grafana, OpenTelemetry Collector, and log aggregation.

Currently, the API returns 401/503, but operations does not know where the failure is. They cannot distinguish an inactive token from an AS timeout. Cache hit ratio is missing, revoke event consumer lag is not measured, HTTP client retry counts are unknown, traces may contain Authorization headers, and dashboards only show overall request latency.

### Problems to Solve

1. Identify whether a protected request went through the cache or remote introspection.
2. Separate a single logical token check from multiple remote attempts caused by retries.
3. Distinguish an inactive token from an unknown state caused by a dependency.
4. Measure cache hits/misses/expired/errors and TTL effectiveness.
5. Measure AS latency, status classes, retries, connection-pool pressure, and circuit state.
6. Measure authorization denials by bounded reason.
7. Measure revocation event propagation and end-to-end revoke-to-deny.
8. Trace requests across gateway, RS, AS, and downstream without carrying credentials.
9. Create actionable alerts.
10. Prove telemetry contains no raw tokens or unnecessary personal data.

## 2. Target Architecture

```mermaid
flowchart LR
    C["Client / BFF"] --> GW["API Gateway"]
    GW --> RS["Orders Resource Server"]
    RS --> CACHE["L1 / L2 Introspection Cache"]
    CACHE -->|miss| AS["Authorization Server"]
    AS -->|RFC 7662 response| CACHE
    CACHE --> RS
    RS --> AUTHZ["Scope + tenant + object ACL"]
    AUTHZ --> DB["Orders DB"]
    RS --> BILL["Billing API"]
    AS --> EVT["Revocation Event"]
    EVT --> CACHE
    RS --> MET["Micrometer / Metrics"]
    RS --> TRACE["OpenTelemetry Traces"]
    RS --> LOG["Structured Logs"]
    AS --> ASMET["AS Metrics / Audit"]
    MET --> PROM["Prometheus"]
    TRACE --> OTEL["OTel Collector"]
    LOG --> COL["Log Collector"]
    PROM --> DASH["Grafana / Alerting"]
    OTEL --> DASH
    COL --> DASH
```

### Trust Boundaries

- Clients only send Bearer tokens to the resource for which they were issued.
- The gateway must not log Authorization/Cookie headers or forge unverified identity headers.
- The RS selects the introspection endpoint from trusted configuration.
- The RS authenticates itself as a caller to the AS per the provisioned profile.
- Cache keys isolate AS/RS/resource contexts.
- The AS is the authoritative source of active state; the cache only holds verdicts within a freshness window.
- Domain authorization still runs after authentication.
- Metrics/logs/traces contain no raw credentials.

## 3. Distinguishing Observability Signals

The signals complement each other:

| Signal | Question answered | Example |
|---|---|---|
| Metrics | Is the system healthy, and what are the trends? | AS p95, cache hit ratio, unknown rate |
| Logs | Which specific event occurred? | Request denied due to wrong audience |
| Traces | Which components did the request traverse and where was time spent? | Cache miss → AS introspection → ACL |
| Audit events | Who/which component performed a security action? | Token family revoked, policy changed |

Do not use logs in place of metrics for everything; do not use metric labels to store individual tokens; do not use trace spans to store request/response bodies. Audit events require dedicated integrity, retention, and access controls.

## 4. Safe Telemetry Design Principles

1. **Allowlist:** Only emit fields with explicit names, types, cardinality, and purposes.
2. **No credential capture:** No raw tokens, Authorization headers, Cookies, client secrets, or introspection bodies.
3. **Bounded labels:** Only controlled enums/profiles/route templates.
4. **Separate outcomes:** active, inactive, unknown, caller error, and protocol error are not merged.
5. **Separate layers:** logical checks, cache operations, and remote attempts are separate metric families.
6. **No identity labels:** No sub, email, phone, raw tenant ID, request ID, or token fingerprint as metric labels.
7. **Server-side trust labels:** JWT legacy/opaque profile comes from configuration, not inferred from token shape.
8. **Monotonic timing:** Measure duration using a monotonic clock/Timer.
9. **Trace propagation:** Propagate trace context, do not propagate bearer tokens via baggage.
10. **Redact at source:** Sanitize before telemetry leaves the process.

## 5. Catalog of Allowed Identifiers

| Identifier | Where used | Conditions |
|---|---|---|
| request_id | Logs, response diagnostics | Random, bounded, carries no user input |
| trace_id/span_id | Traces, log correlation | Per tracing SDK; not used as a metric label |
| rs_profile | Metrics/logs/traces | Bounded server config, e.g., orders-api |
| as_profile | Metrics/logs/traces | Logical ID, not URL/secret |
| route_template | Metrics/traces/logs | E.g., GET /api/orders/{id} |
| auth_type | Metrics/logs | Enum opaque/jwt_legacy/mTLS |
| auth_outcome | Metrics/logs | Bounded enum |
| cache_tier/result | Metrics/logs | L1/L2; hit/miss/expired/error |
| event_id | Audit/revocation logs | Random/unique, retention policy |
| token_reference | Restricted audit only | AS-issued non-bearer reference; not a raw token |
| tenant_id | Restricted business audit | Not used as a metric label; pseudonymize if needed |

Do not construct correlation IDs from token prefixes/suffixes or plain hashes. If you need to link a revocation event to a cache entry, prefer an AS internal token reference or a keyed fingerprint in a restricted control channel; do not emit fingerprints to metric labels/traces.

## 6. Defining the Outcome Taxonomy

To make dashboards meaningful, standardize outcomes:

| Outcome | Meaning | Authentication |
|---|---|---|
| active | AS returned active true and metadata is valid | May proceed to authorization |
| inactive | AS returned valid active false or token expired/revoked per contract | Reject credential |
| missing_credential | No Bearer credential present | Reject/challenge |
| malformed_credential | Invalid Bearer syntax | Reject |
| wrong_issuer | Untrusted issuer/profile | Deny |
| wrong_audience | Token not intended for this RS | Deny |
| insufficient_scope | Token active but lacks action permission | 403 per contract |
| tenant_denied | Tenant membership/context check failed | Deny |
| object_acl_denied | Domain/object permission check failed | Deny |
| unknown_timeout | AS/cache miss did not return a result within deadline | No principal |
| as_caller_error | AS rejected RS credentials or RS config is wrong | No principal; alert operator |
| as_throttled | AS rate limit | No principal on cache miss |
| as_unavailable | AS 5xx/network unavailable | No principal on cache miss |
| cache_error | Cache backend error | Bounded direct AS fallback or unknown |
| protocol_error | Introspection response malformed/contract mismatch | No principal |

Do not count inactive as an AS availability failure. An invalid token is a security business outcome; a timeout is a dependency failure.


## 7. Metric Taxonomy: Measuring Each Layer Separately

Do not create a single metric named auth_success to represent everything. Split into layers:

| Layer | Metric family | Meaning |
|---|---|---|
| Request | API requests/latency | User-facing service health |
| Logical authentication | Token checks/outcomes/duration | Each time the RS needs a verdict |
| Cache | Lookup result/latency/entries/evictions | Cache effectiveness and health |
| Remote introspection | Attempts/status/latency/retries | AS dependency load and health |
| Authorization | Scope/tenant/object decisions | Policy behavior |
| Revocation | Event received/applied/lag | Invalidation propagation |
| Resilience | Circuit/bulkhead/pool/timeouts | Failure containment |
| Telemetry pipeline | Export failures/dropped spans/log events | Observability itself healthy? |

### Logical Checks and Remote Attempts Differ

A protected request may hit the cache and make no AS call. A cache miss may retry twice. Therefore:

- Logical token check: one instance of the RS needing to verify a token.
- Cache lookup: an L1/L2 read attempt.
- Remote attempt: an actual HTTP request to the AS.
- Final outcome: the final result of the logical check.

If you merge the three layers, operations will misread AS QPS or token failure rates.

## 8. Metric Naming and Cardinality

Example metric names per application convention:

| Metric | Type | Measures |
|---|---|---|
| oauth_token_checks_total | Counter | Logical token checks |
| oauth_token_check_duration_seconds | Timer/Histogram | Logical check duration |
| oauth_introspection_attempts_total | Counter | Remote HTTP attempts |
| oauth_introspection_duration_seconds | Timer/Histogram | AS round-trip |
| oauth_introspection_responses_total | Counter | AS response categories |
| oauth_cache_lookups_total | Counter | Cache reads by tier/result |
| oauth_cache_operation_duration_seconds | Timer | Cache operation latency |
| oauth_cache_entries | Gauge | Entry count if backend exposes it |
| oauth_cache_evictions_total | Counter | Evictions |
| oauth_revocation_events_total | Counter | Events received/applied/rejected |
| oauth_revocation_event_lag_seconds | Gauge/Timer | Event delivery/apply lag |
| oauth_authz_decisions_total | Counter | Authorization decisions |
| oauth_authz_duration_seconds | Timer | Authorization processing |
| oauth_circuit_state | Gauge | Circuit state by AS profile |
| oauth_inflight_introspection | Gauge | Concurrent remote attempts |

### Allowed Labels

- rs_profile: orders-api, billing-api.
- as_profile: primary-as, partner-as.
- auth_type: opaque, jwt_legacy, mtls.
- outcome: active, inactive, unknown_timeout, as_unavailable, protocol_error.
- cache_tier: l1, l2.
- cache_result: hit, miss, expired, error.
- http_status_class: 2xx, 4xx, 5xx, none.
- route: bounded route template.
- error_type: bounded enum defined by application.

### Forbidden Labels

- Raw access/refresh/ID tokens.
- HMAC token fingerprints.
- Subject, email, phone, username.
- Raw tenant ID when cardinality is unbounded.
- Request ID, trace ID, session ID.
- Full URL/query or exception message.
- Arbitrary AS response values or unknown client-supplied strings.

Cardinality grows as combinations of label values multiply. A token-per-request label can generate millions of time series, driving up costs and destabilizing the metrics backend. Use bounded enums; identity-level investigations belong in an audit store with dedicated access controls.

## 9. Logical Token Checks

This metric answers: “Each time the RS needs to verify a token, what was the final result?”

```text
oauth_token_checks_total{
  rs_profile="orders-api",
  auth_type="opaque",
  outcome="active"
}

oauth_token_checks_total{
  rs_profile="orders-api",
  auth_type="opaque",
  outcome="inactive"
}

oauth_token_checks_total{
  rs_profile="orders-api",
  auth_type="opaque",
  outcome="unknown_timeout"
}
```

### Interpretation

- active: introspection metadata verified and token is valid for the authentication step.
- inactive: AS returned valid inactive or token expired/revoked per contract.
- unknown_timeout: no verdict because deadline expired.
- as_caller_error: RS credential/config error when calling AS.
- protocol_error: response failed schema/security contract.

Do not lump wrong audience or insufficient scope into inactive if the token is still active but cannot be used for that resource/action. Record them under resource-policy/authorization metrics.

## 10. Remote Introspection Attempts

Instrument at the HTTP client/delegate calling the AS, not only at the outer cache wrapper. If instrumented at the outer logical layer, cache hits will be miscounted as remote attempts.

```text
oauth_introspection_attempts_total{
  rs_profile="orders-api",
  as_profile="primary-as",
  http_status_class="2xx",
  outcome="response"
}

oauth_introspection_attempts_total{
  rs_profile="orders-api",
  as_profile="primary-as",
  http_status_class="none",
  outcome="connect_timeout"
}
```

### What to Measure

- Attempts/s and attempts/logical check.
- HTTP status class.
- Connect/TLS/read/overall timeout stage.
- Retry count/budget exhausted.
- Connection pool acquire latency/pending.
- In-flight calls.
- AS response latency p50/p95/p99.
- Circuit open/half-open/closed.
- 429 rate and 5xx rate.

Do not put response bodies or token form fields into metrics. If HTTP client auto-instrumentation captures headers/bodies, disable or sanitize it before export.

## 11. Cache Metrics

Measure L1/L2 separately:

- Lookups: hit, miss, expired, error.
- Read/write latency.
- Entry count/estimated bytes.
- Evictions and rejected writes.
- Invalidations received/applied.
- Event consumer lag.
- Singleflight leaders/followers/wait duration.
- Cold-start cache miss rate.
- Cache schema/deserialization failures.

### Hit Ratio

\[
H = \frac{cache\_hits}{cache\_hits + cache\_misses}
\]

Calculate per tier and per time window. Do not combine L1 hits with L2 hits if you want to know how much L2 is helping.

Example:
- L1 hit: no L2/AS needed.
- L1 miss + L2 hit: no AS needed, but includes a cache network hop.
- L1 miss + L2 miss: remote introspection.
- Cache error: a separate outcome, not counted as an ordinary miss if it alters the fallback path.

A high hit ratio alone does not prove a good design. You must examine TTL, revoke lag, AS attempts, and unauthorized-access tests together.

## 12. Authorization Decision Metrics

Authentication and authorization are two distinct stages.

| Decision | Metric outcome |
|---|---|
| Token active, sufficient scope, ACL allow | allow |
| Token active, insufficient scope | insufficient_scope |
| Wrong audience/resource | wrong_audience |
| Tenant membership check failed | tenant_denied |
| Object owner/ACL deny | object_acl_denied |
| Principal lacks actor/client policy | actor_policy_denied |

Do not log object IDs or user IDs as metric labels. If you need to audit object-level decisions, use restricted audit events with resource references/pseudonyms and approved retention.

### Do Not Measure Permissions by Arbitrary Role Names

If the AS has custom scopes/roles, map them into bounded categories per application policy. Unknown scopes must not dynamically create new labels; count bounded unknown_scope or unmapped_authority and alert if it spikes abnormally.

## 13. Revocation Observability

There are at least two signals:

1. **Event propagation lag:** from when the RS receives the event until the cache tier applies the invalidation.
2. **End-to-end revoke-to-deny:** from revoke effective time at the AS until all tested RS instances reject the token.

Do not equate consumer ack with token enforcement. An event may have been consumed while L1 cache remains stale.

### Synthetic Revocation Probe

- AS issues a synthetic token for a probe client/resource.
- Probe verifies the token is active at RS instances.
- AS revokes the token.
- Probe records the revoke effective time from the AS audit/control plane.
- Each RS/region continues checking the token on a defined cadence.
- Record the timestamp when the RS denies.
- Compute max lag, and alert if it breaches the SLO.
- Probes use only synthetic credentials, never user tokens.

Do not log probe tokens; correlation uses a probe run ID and an AS audit reference that is not a bearer credential.

## 14. Logging Schema for Auth Events

Structured logs should emit a defined event, for example:

```json
{
  "event": "oauth_token_check",
  "timestamp": "2026-12-05T05:00:00Z",
  "request_id": "req-4d72c1",
  "trace_id": "2a1f...",
  "rs_profile": "orders-api",
  "as_profile": "primary-as",
  "auth_type": "opaque",
  "cache_result": "l1_hit",
  "outcome": "active",
  "duration_ms": 2
}
```

### Do Not Log

- Authorization header or raw token.
- Raw introspection request/response.
- Subject/email/phone.
- Raw tenant ID unless required for audit.
- Token fingerprint.
- Arbitrary exception messages.
- Query/body or full request object.

Event name, route, profile, and outcome must be bounded. request_id/trace_id are only used to correlate telemetry, not as metric labels.

## 15. Logs by Level: INFO, WARN, and ERROR

| Level | Example | Avoid |
|---|---|---|
| INFO | Auth decision summary, cache result, bounded outcome | Over-logging every request at high volume unnecessarily |
| WARN | AS latency exceeding budget, circuit transitions, event lag | Logging raw response/header/body |
| ERROR | AS caller credential failure, schema mismatch, cache TLS error | Dumping full exceptions containing requests |
| DEBUG | Local test diagnostics with synthetic tokens | Enabling wiretap/raw body in production |

Do not log a stack trace for every invalid token; an attacker can trigger a log flood. Use counters, rate-limited logs, and sampled diagnostic events. Security-relevant events such as invalid RS credentials or revocation event signature failures require appropriate alerts/audits.

## 16. Trace Model: One Request, Multiple Spans

A protected request trace may have spans:

```text
HTTP GET /api/orders/{id}
  ├─ bearer_authentication
  │    ├─ introspection_cache_lookup (L1)
  │    ├─ introspection_cache_lookup (L2)
  │    └─ as_token_introspection (only on miss)
  ├─ authorization_scope_check
  ├─ tenant_membership_check
  ├─ order_object_acl
  └─ downstream_billing_call (if needed)
```

### Safe Span Attributes

- rs.profile, as.profile.
- auth.type, auth.outcome.
- cache.tier, cache.result.
- http.request.method, http.response.status_code.
- server.route (template).
- error.type (bounded enum).
- duration and retry count (bounded numeric).

### Do Not Attach to Spans

- Authorization header.
- Raw token/form body.
- Full query string.
- Subject/email/tenant PII.
- Token fingerprint.
- Raw AS response.
- Arbitrary exception messages that may contain credentials.

A span may be exported to a vendor or retained long-term. Treat trace attributes as sensitive log fields.

## 17. Context Propagation: Trace ID Yes, Token No

W3C Trace Context uses traceparent/tracestate to link spans. OpenTelemetry baggage can propagate arbitrary key/value pairs between services; therefore, never put tokens or PII into baggage.

- Propagate trace context across gateway/RS/downstream per policy.
- Do not copy Authorization headers into baggage.
- Do not put tokens into MDC.
- Do not attach tokens to span names.
- Do not put subject/email/raw tenant into baggage.
- If downstream needs principal context, use authenticated service identity or a protected contract; do not turn trace context into authorization context.
- Verify sampling/exporters do not capture headers/bodies.


## 18. Spring Boot Dependencies

A Spring Boot project may use the following components (select versions per the application's Spring Boot BOM):

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("io.micrometer:micrometer-registry-prometheus")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    implementation("io.opentelemetry:opentelemetry-exporter-otlp")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.micrometer:micrometer-test")
}
```

This is a dependency example; the Spring Boot BOM/version may already manage several artifacts. Do not add arbitrary versions or mix incompatible OTel SDKs/bridges/exporters. Check the dependency tree and guidance for your specific Spring Boot version.

## 19. Configuring Actuator and the Metrics Endpoint

An example configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    tags:
      application: orders-api
  observations:
    key-values:
      application: orders-api
```

Notes:

- Expose the Prometheus endpoint only within a protected network/control plane.
- Do not expose env/config/beans/loggers or diagnostic endpoints publicly.
- Static tags must be bounded; do not add token, user, tenant, or request IDs.
- Do not enable percentiles for every dimension if time-series cost is too high.
- Health endpoints must not call introspection on every probe; liveness/readiness must avoid creating an AS load storm.
- Readiness may check a separate dependency policy, but must not turn an AS outage into a restart loop across all RS pods.
- Metrics endpoints need appropriate authentication/network policies.

## 20. Instrumenting Logical Token Checks with Micrometer

Instrument the outer authentication/introspector boundary to measure the final result after cache/delegate. The example below is Java pseudocode; exception classes must be mapped to your actual adapter and Spring Security version.

```java
final class ObservedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;
    private final String rsProfile;

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "unknown_error";

        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
            outcome = "active";
            return principal;
        } catch (InvalidBearerTokenException ex) {
            outcome = "inactive";
            throw ex;
        } catch (IntrospectionDependencyException ex) {
            outcome = safeOutcome(ex);
            throw ex;
        } finally {
            Counter.builder("oauth.token.checks")
                .tag("rs_profile", rsProfile)
                .tag("auth_type", "opaque")
                .tag("outcome", outcome)
                .register(registry)
                .increment();

            sample.stop(Timer.builder("oauth.token.check.duration")
                .tag("rs_profile", rsProfile)
                .tag("auth_type", "opaque")
                .tag("outcome", outcome)
                .register(registry));
        }
    }
}
```

### Points to Adjust

- Example exception names may differ; distinguish invalid tokens from dependency failures using typed adapter errors.
- safeOutcome must return only allowlisted enums: timeout, as_unavailable, as_caller_error, protocol_error.
- Do not call ex.getMessage() to build tags.
- Do not log the token argument.
- Measure logical checks outside the cache layer; cache hits still count as one logical check.
- If the application supports multiple AS/RS profiles, take the profile from server-side config.
- Counter/Timer registration should use a helper or pre-registration to avoid unnecessary lookups/allocations on the hot path.

## 21. Instrumenting Remote Introspection Attempts Separately

Place instrumentation around the actual HTTP call to the AS, inside the cache layer/delegate. Only this layer knows whether a remote attempt occurred.

```java
Timer.Sample sample = Timer.start(registry);
String outcome = "response";
String statusClass = "none";

try {
    Response response = httpClient.post(introspectionRequest);
    statusClass = classifyStatus(response.statusCode());
    outcome = classifySafeResponse(response);
    return response;
} catch (ConnectTimeoutException ex) {
    outcome = "connect_timeout";
    throw ex;
} catch (ReadTimeoutException ex) {
    outcome = "read_timeout";
    throw ex;
} finally {
    Counter.builder("oauth.introspection.attempts")
        .tag("as_profile", "primary-as")
        .tag("rs_profile", "orders-api")
        .tag("http_status_class", statusClass)
        .tag("outcome", outcome)
        .register(registry)
        .increment();

    sample.stop(Timer.builder("oauth.introspection.duration")
        .tag("as_profile", "primary-as")
        .tag("rs_profile", "orders-api")
        .tag("outcome", outcome)
        .register(registry));
}
```

The pseudocode only illustrates the instrumentation boundary. In a real implementation, response status/body parsing and transport exception classification must be cleanly separated; all outcomes are bounded. Do not log request objects, form bodies, Authorization headers, or raw responses.

## 22. Instrumenting Cache Operations

Each tier should record lookup results and latency. Do not tag by cache key.

```java
Timer.Sample sample = Timer.start(registry);
String result = "error";

try {
    CachedMetadata value = cache.get(key);
    result = value == null ? "miss" : "hit";
    return value;
} catch (CacheBackendException ex) {
    result = "error";
    throw ex;
} finally {
    Counter.builder("oauth.cache.lookups")
        .tag("rs_profile", "orders-api")
        .tag("cache_tier", "l1")
        .tag("result", result)
        .register(registry)
        .increment();

    sample.stop(Timer.builder("oauth.cache.lookup.duration")
        .tag("cache_tier", "l1")
        .tag("result", result)
        .register(registry));
}
```

For L2, use cache_tier=l2. Expired entries can be counted separately prior to eviction. Cache write successes/failures should be a separate metric, not mixed into lookup results.

## 23. Instrumenting Authorization Decisions

Measure policy outcomes at the authorization boundary after authentication succeeds:

```java
void recordAuthorizationDecision(String outcome) {
    Counter.builder("oauth.authorization.decisions")
        .tag("rs_profile", "orders-api")
        .tag("outcome", safeAuthorizationOutcome(outcome))
        .register(registry)
        .increment();
}
```

safeAuthorizationOutcome maps only to allow, insufficient_scope, wrong_audience, tenant_denied, object_acl_denied, or actor_policy_denied. Do not put order ID, subject ID, tenant ID, or arbitrary permission strings into tags.

Do not instrument every repository row access as a metric dimension. Choose meaningful business boundaries to avoid generating excessive events/series.

## 24. OpenTelemetry Spans and Context

Use the OTel SDK/agent/bridge under one unified configuration. Custom spans can be added for cache and authorization when auto-instrumentation does not provide sufficient detail.

Example span attributes:

```text
rs.profile = "orders-api"
as.profile = "primary-as"
auth.type = "opaque"
auth.outcome = "active"
cache.tier = "l1"
cache.result = "hit"
server.route = "GET /api/orders/{id}"
```

### Span Design

- Root span: inbound HTTP server request.
- Authentication span: logical token check.
- Cache span: L1/L2 lookup.
- AS span: outbound HTTP request on miss only.
- Authorization spans: scope, tenant, and object ACL.
- Downstream span: Billing call if applicable.

### Error Recording

- Record bounded status/error.type.
- Do not record raw exception messages if they might contain URLs/headers/bodies.
- Mark the dependency span as error on AS transport/protocol failures.
- An inactive token is an expected authentication rejection; not necessarily an AS server error.
- Wrong scope/audience is an authorization denial, not an AS outage.


## 25. Configuring OpenTelemetry Collector: Defense-in-Depth

The Collector can filter/sanitize telemetry before export, but **does not replace redaction at the source**. If a raw token has already been written to a file or sent to another exporter before the Collector, the data has already leaked.

Illustrative processor example:

```yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: http.request.header.set_cookie
        action: delete
      - key: enduser.id
        action: delete

  batch:
    timeout: 5s
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [otlp]
```

This is an illustrative configuration; syntax/semantic conventions may vary by OTel Collector version and instrumentation. Verify:
- Under which keys header attributes are actually captured.
- That nested attributes/body/query are not under other keys.
- Whether logs and metrics have separate pipelines.
- That the Collector does not receive raw events prior to processors via a debug exporter.
- That raw rejected telemetry or processor error payloads are not logged.
- Test outputs after every processor/exporter.

It is best to disable sensitive capture at instrumentation, and then have the collector delete sensitive fields as defense-in-depth.

## 26. PromQL for Dashboards

Micrometer metric names may be normalized when exported to Prometheus (dots to underscores). The queries below assume metrics are exposed with the corresponding illustrative names.

### AS Remote Attempts/s

```promql
sum by (rs_profile, as_profile) (
  rate(oauth_introspection_attempts_total[5m])
)
```

### AS p95 Latency

```promql
histogram_quantile(
  0.95,
  sum by (le, rs_profile, as_profile) (
    rate(oauth_introspection_duration_seconds_bucket[5m])
  )
)
```

### Cache Hit Ratio by Tier

```promql
sum by (rs_profile, cache_tier) (
  rate(oauth_cache_lookups_total{result="hit"}[5m])
)
/
clamp_min(
  sum by (rs_profile, cache_tier) (
    rate(oauth_cache_lookups_total[5m])
  ),
  1
)
```

### Unknown Outcome Ratio

```promql
sum by (rs_profile) (
  rate(oauth_token_checks_total{outcome=~"unknown_timeout|as_unavailable|as_caller_error|protocol_error"}[5m])
)
/
clamp_min(
  sum by (rs_profile) (rate(oauth_token_checks_total[5m])),
  1
)
```

### Authorization Deny Ratio

```promql
sum by (rs_profile, outcome) (
  rate(oauth_authorization_decisions_total{outcome!="allow"}[5m])
)
/
clamp_min(
  sum by (rs_profile) (rate(oauth_authorization_decisions_total[5m])),
  1
)
```

### Query Notes

- If a counter has no series for an outcome that has never occurred, the query needs clamp_min or or vector(0) as appropriate.
- Deny ratio is not AS availability; wrong scope/tenant may be expected policy.
- Cache hit ratio must be viewed alongside revoke lag and AS load.
- Histogram buckets must be properly configured and aggregated.
- Avoid adding dynamic labels to filter per user/token.

## 27. Dashboard Layout

A useful dashboard should organize rows by operational question.

### Row A — API Health

- Request rate, 4xx/5xx, p50/p95/p99.
- Valid-request success rate.
- Latency split: gateway, authentication, business logic, downstream.

### Row B — Authentication

- Logical checks/s by outcome.
- Authn duration p50/p95/p99.
- Active/inactive/unknown ratio.
- JWT legacy vs opaque by server-side profile.

### Row C — Cache

- L1/L2 hit ratio.
- Miss/expired/error rate.
- Lookup latency.
- Entries/memory/evictions.
- Singleflight leaders/followers.
- Invalidation event lag.

### Row D — AS Introspection

- Remote attempts/s.
- HTTP status classes and safe error categories.
- AS p95/p99.
- Retry amplification.
- Connection pool pending/in-flight.
- Circuit breaker state.
- AS 429/5xx/caller-auth failures.

### Row E — Authorization

- insufficient_scope.
- wrong_audience.
- tenant_denied.
- object_acl_denied.
- Actor/client policy denials.
- Do not display raw principal/object identifiers.

### Row F — Revocation and Security

- Revocation events received/applied/rejected.
- Event consumer lag.
- Synthetic revoke-to-deny by RS/region.
- Stale positive entries count/age.
- Canary leakage scan result.
- Unexpected high invalid-token rate.

### Row G — Telemetry Pipeline

- Dropped spans/log records.
- Exporter queue/retry.
- Collector CPU/memory.
- Sampling rate.
- Sanitization processor failures.
- Log ingestion lag.

Dashboards should include annotations for deploys, config changes, HMAC key rotations, cache schema rollouts, and AS maintenance.

## 28. SLOs and Error Budgets

Do not create a single “authentication success rate” SLO because it can penalize the system when clients send invalid tokens. Split SLOs by traffic type and responsibility.

| SLO | Suggested definition | Owner |
|---|---|---|
| Valid-request availability | Requests with valid credentials + policy allow served | RS/platform |
| Authentication latency | p95/p99 of logical checks | RS |
| AS dependency availability | Remote introspection success with dependency errors isolated | AS/platform |
| Revocation freshness | Synthetic revoke-to-deny max/p99 | AS + RS |
| Cache correctness | Zero acceptance of stale/incorrect-context entries | RS |
| Telemetry safety | Zero synthetic canaries in sinks | Platform/security |
| Authorization correctness | No unauthorized success/side effects in regression suite | Product/security |

### Hypothetical SLO Examples

- Valid request availability: 99.9% over 30 days.
- Logical authentication p95: under 40 ms in steady-state.
- Revocation probe: all RS instances deny within at most 10 seconds.
- Unknown outcome ratio due to AS/cache dependency: under 0.1% over the measurement window.
- Synthetic credential leakage: zero occurrences.

These numbers are examples to illustrate how to write SLOs. Security owners, SREs, and product owners must choose targets based on risk, workload, and the AS contract.

## 29. Alert Rules: Alerts Must Be Actionable

| Alert | Illustrative trigger | First action |
|---|---|---|
| AS introspection latency high | p95 continuously exceeds budget | Check AS saturation, pool, network |
| AS caller auth failures | Any sudden spike | Check RS secret/cert rotation and AS client policy |
| AS 429/5xx elevated | Rate exceeds threshold | Slow rollout, check quota/capacity |
| Unknown auth outcomes high | Unknown ratio exceeds SLO | Distinguish timeout, cache, protocol |
| Cache hit ratio drop | Drop after deploy/eviction | Check cold start, key/schema/TTL |
| Cache backend unavailable | Read/write errors increasing | Direct AS fallback budget or fail closed |
| Revocation lag breach | Synthetic probe exceeds SLO | Check event lag, L1 invalidation, stale entries |
| Circuit open | Open beyond duration | Check AS/cache dependency, avoid retry storm |
| Connection pool pending | Queue growing persistently | Check pool sizing and overall deadline |
| Canary secret detected | Canary appears in any sink | Security incident, contain/purge |
| Cardinality spike | Time series spiking unexpectedly | Check dynamic labels/token/user IDs |
| Collector export failures | Queue/drops increasing | Check collector/exporter capacity |

Do not alert merely because inactive token counts increase if that is normal traffic. Establish baselines by route/client class and distinguish attacks/token sprays from client misconfiguration.

## 30. Health Checks and Synthetic Probes

Health checks must avoid self-inflicted outages.

### Liveness

- Check basic process/event loop.
- Do not call AS introspection on every liveness probe.
- Do not restart pods merely because the AS is temporarily unavailable; this can trigger a restart storm/cold cache.

### Readiness

- Check whether the app can accept requests per policy.
- May perform a lightweight cache connectivity check, but do not turn a cache outage into a restart loop.
- AS readiness policy must align with cache/fail-closed design; do not probe the AS every second from every pod.

### Synthetic Token Probe

- Use a dedicated client/resource.
- Short-lived, synthetic token with minimal scope.
- Never use real user data.
- Probe periodically through a protected canary route.
- Record status, latency, cache result, and safe outcome.
- Do not log tokens or token fingerprints.
- Revoke probe tokens after testing if verifying revocation.
- Rate-limit and distinguish synthetic traffic from user traffic.


## 31. Instrumenting the AS Introspection Endpoint

Observability must cover the AS side as well. If you only see RS outbound latency, you cannot tell whether time is spent in the load balancer, client authentication, token lookup, or datastore.

### Suggested AS Metrics

- introspection requests/s by RS client profile.
- HTTP status classes and authenticated/unauthorized caller outcomes.
- active/inactive response counts.
- Token lookup duration p50/p95/p99.
- Datastore query latency, pool pending, connection errors.
- Rate-limit decisions and quota usage.
- Revocation writes, token-family revoke outcomes.
- Replication/consistency lag if token state is multi-region.
- Event publish success/failure and outbox backlog.
- Invalid client credentials/certificate expiry.

### AS Logs/Audit

- RS client profile ID.
- Event ID/request ID.
- Result category: active/inactive/caller_denied/rate_limited.
- Token record reference only in restricted audit if needed.
- Timestamp, duration, policy revision.

Do not log raw tokens received at the introspection endpoint, raw Authorization headers, client secrets, client assertions, full request forms, or full response metadata. AS-side auditing must separate operational logs from the security audit store.

## 32. Project Implementation Plan

Proceed in the following order so you do not produce misleading telemetry before defining semantics.

### Phase A — Contract and Inventory

1. Document AS profiles, RS profiles, and introspection caller identities.
2. Finalize the outcome taxonomy and error mapping.
3. List cache tiers, TTL policies, and revocation event paths.
4. List sensitive fields to exclude from logs/traces.
5. Finalize bounded labels and metric naming.
6. Select synthetic probe clients/resources.

### Phase B — Instrument RS

1. Add logical token-check counter/timer outside the cache.
2. Add cache lookup metrics for L1/L2.
3. Add remote attempt counter/timer at the HTTP delegate.
4. Add authorization decision metrics.
5. Add structured auth event logger per allowlist.
6. Add custom spans if auto-instrumentation does not separate cache/AS/ACL.
7. Verify no tokens appear in MDC, baggage, or span attributes.

### Phase C — Instrument AS

1. Measure introspection requests and active/inactive counts.
2. Measure client authentication failures and throttling.
3. Measure token lookup/store latency.
4. Measure revocation updates and event publishing.
5. Measure event consumer lag/replication lag.
6. Ensure AS logs do not record request token bodies.

### Phase D — Dashboards and Alerts

1. Build dashboards covering API/auth/cache/AS/authz/revocation/telemetry rows.
2. Define SLOs and error budgets.
3. Create alerts with actions/owners.
4. Add annotations for deployments/config/key rotations.
5. Test alerts using synthetic fault injection.

### Phase E — Verify and Release

1. Unit tests for metrics/log schemas.
2. Integration tests across gateway, RS, cache, and AS stub.
3. Canary scan across the entire telemetry pipeline.
4. Load/soak/cold-cache tests.
5. Revocation probes across all RS/regions.
6. Progressive rollout and rollback plan.
7. Finalize dashboard/runbook ownership.

## 33. Test Fixtures and Synthetic Credentials

Create test-only fixtures:

```text
ACCESS_TOKEN_CANARY_OPAQUE_010_A
REFRESH_TOKEN_CANARY_010_B
CLIENT_SECRET_CANARY_010_C
COOKIE_CANARY_010_D
AUTH_CODE_CANARY_010_E
```

Do not use production tokens or real user tokens in tests. The AS stub needs to return responses for:

- active true with valid issuer/audience/scope/exp.
- valid active false.
- 401 when RS caller credentials are wrong.
- 429 throttling.
- 500/503.
- connect/read timeout.
- malformed JSON/schema.
- active true but missing required audience/issuer/exp.
- delayed responses to test revoke races.

All synthetic credentials must be expired/revoked after testing; do not put real markers into production source code or dashboard screenshots.

## 34. Unit Test: Metrics Distinguish Active, Inactive, and Unknown

Illustrative example with Micrometer SimpleMeterRegistry:

```java
@Test
void recordsActiveOutcomeWithoutTokenTag() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    OpaqueTokenIntrospector delegate = token -> principalWithValidScope();

    OpaqueTokenIntrospector observed =
        new ObservedOpaqueTokenIntrospector(
            delegate, registry, "orders-api");

    observed.introspect("ACCESS_TOKEN_CANARY_OPAQUE_010_A");

    Counter active = registry.get("oauth.token.checks")
        .tag("rs_profile", "orders-api")
        .tag("auth_type", "opaque")
        .tag("outcome", "active")
        .counter();

    assertThat(active.count()).isEqualTo(1.0);
    assertThat(registry.getMeters()).allSatisfy(meter ->
        assertThat(meter.getId().getTags())
            .noneMatch(tag -> tag.getKey().contains("token")));
}
```

This is a test skeleton; create principal fixtures and assertions per your project's test stack. Add inactive and dependency unknown cases. Check the tag set using an allowlist, rather than only searching for tag names containing the word token.

## 35. Unit Test: Never Log Raw Credentials

A test appender can capture output in tests:

```java
@Test
void authenticationLogNeverContainsCredential() {
    String canary = "ACCESS_TOKEN_CANARY_OPAQUE_010_A";
    ListAppender<ILoggingEvent> appender = attachTestAppender();

    OpaqueTokenIntrospector delegate = token -> principalWithValidScope();
    OpaqueTokenIntrospector observed =
        new ObservedOpaqueTokenIntrospector(
            delegate, meterRegistry(), "orders-api");
    observed.introspect(canary);

    recordAuthenticationDecision(
        "req-test-010",
        "GET /api/orders/{id}",
        "opaque",
        "active",
        true
    );

    String output = appender.list.stream()
        .map(ILoggingEvent::getFormattedMessage)
        .collect(Collectors.joining("\n"));

    assertThat(output).doesNotContain(canary);
    assertThat(output).doesNotContain("Authorization");
}
```

This test illustrates the logger boundary. In a real test suite, pass the canary through every observable layer; do not call the logger directly alone. Do not include the canary in failure messages if assertions fail in public log environments.

## 36. Integration Test: A Request Through Cache and AS

Key cases:

1. Cold cache + active response: one remote attempt, one logical active check.
2. Warm cache: logical active check increments, remote attempt does not increment.
3. Expired cache: re-introspection occurs.
4. Inactive response: deny, no business handler.
5. AS timeout + miss: unknown, no principal, no side effects.
6. Cache read failure: bounded AS direct fallback or fail closed.
7. Cache write failure after active response: current request handled per policy, cache write error recorded separately.
8. Wrong audience: authentication metadata may be active, but the request is denied.
9. Insufficient scope: 403 per contract.
10. Tenant/object ACL deny: no unauthorized data reads/writes.

Assert status, principal, authorities, cache state, AS call count, and DB/event side effects as well.

## 37. Integration Test: Revocation and Stale Response Races

### Scenario A — Event Invalidation

- Introspect active synthetic token.
- Confirm L1/L2 entry exists.
- AS revokes the token and emits an event.
- Confirm the event is authenticated and applied.
- Next request must deny.
- Measure time from revoke effective to deny.

### Scenario B — Delayed Active Response

- Start an introspection call and hold the active response without returning yet.
- Emit a revoke event with a newer version.
- RS writes a tombstone/version.
- Return the delayed active response.
- Assert the old response does not overwrite the tombstone.
- Next request still denies.

### Scenario C — Missed Event

- Disconnect the consumer/invalidation channel in test.
- Revoke the token.
- Confirm hard TTL still bounds stale active state.
- Event lag/disconnect alert must fire.
- Reconnect/replay/reconcile per contract.

Do not use long fixed sleeps if the test framework supports controllable clocks/latches. Test both concurrency and event ordering.

## 38. End-to-End Canary Scan

Run synthetic credentials through:

- API gateway access logging.
- Spring Security authentication filter.
- Opaque introspector and HTTP client.
- AS introspection stub.
- Cache diagnostics/slowlog if permitted by the test environment.
- OpenTelemetry spans/exporters/collectors.
- Structured logs/log collector/SIEM.
- Metrics exporter.
- Error handling/retry/circuit paths.
- Support diagnostic exports if any.

After pipeline ingestion completes, scan all enabled sinks. **No raw canary may be found** in logs, traces, metrics, exceptions, responses, attachments, or dashboard exports. Also verify that safe metadata remains sufficient for investigation.

## 39. Load and Soak Testing

### Workload Profiles

| Profile | Goal |
|---|---|
| Warm-cache hot token | Hit latency and AS offload |
| Cold-cache unique token | AS capacity and connection pool |
| Mixed hot/cold | Representative production reuse |
| Expiry burst | Stampede behavior |
| Cache restart | Cold-start recovery |
| AS slow/timeout | Deadlines, bulkheads, circuits |
| AS 429/5xx | Retry budget and backoff |
| Revocation burst | Event consumer capacity |
| Multi-RS aggregate | AS total QPS |
| Token spray synthetic | Admission control and bounded memory |

### Soak Acceptance

- Memory/cache entries bounded.
- No thread/connection leaks.
- Retry amplification within budget.
- AS p95/p99 does not exceed capacity target.
- Revocation lag meets SLO.
- Unknown outcomes do not grow continuously.
- Telemetry exporter does not drop data abnormally.
- Canary scanner finds no raw credentials.
- No unauthorized 2xx responses or write side effects.

## 40. Security Tests for Observability

- Tokens/secrets do not appear in metric names/labels.
- Tokens/secrets do not appear in span attributes/baggage.
- Tokens/secrets do not appear in logs/exceptions/causes.
- Authorization/Cookie headers are not captured by proxies/APMs.
- Introspection form bodies are not exported.
- Query strings do not record raw sensitive parameters.
- CR/LF log injection is sanitized.
- Arbitrary client strings do not create new metric labels.
- Trace baggage contains no principal PII.
- Canary scans run after dependency/agent/config upgrades.
- Access to log/audit stores has RBAC and auditing.
- Telemetry endpoints are not public outside the control plane.


## 41. Progressive Rollout Observability

Enable instrumentation before enabling opaque tokens for a large cohort. Initially telemetry is observe-only, and then used as a release gate.

### Rollout Sequence

1. Deploy metric/log/trace instrumentation in staging.
2. Run synthetic active/inactive/timeout/revoke probes.
3. Enable canary in production with a dedicated synthetic client/resource.
4. Inspect dashboards and alerts over a sufficiently long observation window.
5. Select a small client/resource cohort to receive opaque tokens.
6. Compare logical checks, cache hits, AS attempts, latency, and denial outcomes.
7. Expand cohort by cohort as SLOs and security gates pass.
8. Halt rollout if unknown outcomes, revoke lag, or telemetry leaks exceed thresholds.
9. Keep a tested rollback path for issued opaque tokens.
10. Once stable, transition dashboard/runbook ownership to operations.

### Do Not Use Telemetry as an Authorization Mechanism

Metrics/traces are for observation, not a source for granting access. Do not let an alert or dashboard flag automatically enable bypasses, raise TTLs, or swap verifiers. Policy changes must go through audited config/release controls.

## 42. Runbook: Rising AS Latency or Timeouts

1. Inspect logical token-check duration and remote introspection duration separately.
2. Inspect cache hit/miss/expired/error to see why AS calls increased.
3. Inspect connection pool pending/acquire latency and in-flight attempts.
4. Inspect AS status classes, 429/5xx, and server-side lookup latency.
5. Inspect retry amplification and overall deadline.
6. Inspect DNS/TLS/network/zone latency.
7. Check recent deployments/cold starts/key rotations around the start time.
8. Slow down rollout or traffic cohort if the AS exceeds capacity.
9. Do not raise TTL beyond the revoke SLO or fail open.
10. On cache miss when the AS cannot verify, maintain no-principal behavior.

## 43. Runbook: Rising Unknown Authentication Outcomes

- Separate unknown_timeout, as_unavailable, as_caller_error, cache_error, and protocol_error.
- If AS caller error: check secret/certificate rotation, client registration, and RS authorization.
- If timeout: check pool, network, AS saturation, and retries.
- If 429: check quota, retry amplification, and rollout.
- If malformed: check schema/version/response contract.
- If cache error: check Redis/L1 process health, TLS/ACL, and serializer.
- Check whether unknown occurs only on cache misses or also on fresh cache hits.
- Reconcile AS inbound request counts with RS remote attempt counts.
- Do not map unknown to inactive to reduce displayed errors.
- Do not map unknown to active to preserve availability.

## 44. Runbook: Revocation Lag Exceeds SLO

1. Check the revoke effective timestamp from the AS audit/control plane.
2. Check event publish success/outbox backlog.
3. Check consumer lag, duplicates, rejected signatures, and replays.
4. Check L2 invalidation applied.
5. Check L1 invalidation across each pod/region.
6. Check delayed active responses and fencing/tombstones.
7. Check gateway/mesh caches outside the RS.
8. Run a synthetic revoke-to-deny probe for every resource region.
9. If high-risk routes breach the SLO, throttle/pause the cohort or require revalidation.
10. Record evidence using event IDs/request IDs, never raw tokens.

## 45. Runbook: Credential Detected in Telemetry

- Treat as a security incident; record an incident reference, do not paste the raw token into tickets.
- Identify signal/sink/source: application log, proxy, trace, metric, collector, or vendor.
- Contain source capture and restrict read/export permissions on the sink.
- Classify the credential: access, refresh, ID token, code, cookie, client secret, or key.
- Revoke/rotate the appropriate credential; assess token family/session descendants.
- Review usage during the exposure window.
- Identify copies in replicas, backups, SIEM, APM, and support exports.
- Purge/expire per incident/data policy; document immutable copies that cannot be deleted.
- Re-run synthetic canary scans after the fix.
- Close the incident only when sources and downstream sinks are clean, credential containment is confirmed, and regression tests are added.

## 46. Observability Anti-Patterns to Avoid

| Anti-pattern | Why it is wrong | Right approach |
|---|---|---|
| One auth_success metric for everything | Merges inactive and dependency failures | Outcome taxonomy |
| Counting cache hits as AS attempts | Misrepresents capacity | Instrument remote calls separately |
| Token as metric label | Secret + cardinality explosion | Bounded labels |
| Subject/tenant as label | PII and cardinality | Restricted audit reference |
| Logging raw Authorization | Credential replay | Allowlist, redaction at source |
| Traces containing introspection body | Credential/data leak | Disable body capture |
| Timeout as inactive | False negative | Unknown outcome |
| Timeout as active | Authentication bypass | No principal |
| Counting inactive as AS outage | Skewed SLO | Separate verdicts/dependencies |
| Looking only at hit ratio | Ignores revoke freshness | Measure revoke lag alongside hit ratio |
| Liveness calling AS on every probe | AS load/restart storm | Local liveness |
| Readiness restarting all pods when AS is down | Cold-cache storm | Dependency policy with budget |
| Treating event ack as revoke-to-deny | L1 may still be stale | End-to-end synthetic probe |
| Assuming sampled traces are safe | Sampled spans can still hold secrets | Redact before export |
| Debug/wiretap in production | Dumps headers/bodies | Synthetic debugging in tests |
| Alerting on every inactive token | Alert fatigue | Baselines/rate-limiting |
| Arbitrary error messages as labels | Cardinality and data leak | Safe error enum |
| Ignoring telemetry exporter errors | Loss of visibility | Monitor telemetry pipeline |
| Dashboard auto-adjusting TTL | Policy bypass | Manually reviewed config release |
| Not testing dependency upgrades | Capture behavior can change | Canary scan in CI/release |

## 47. Acceptance Criteria and Deliverables

### Deliverables

- Metric catalog with names, types, label allowlists, and owners.
- Structured log schema for auth/cache/revocation events.
- Trace span model for requests, cache, AS, and authorization.
- Spring Boot/Micrometer instrumentation.
- OTel Collector sanitize pipeline and source redaction.
- Dashboards for API/auth/cache/AS/authz/revocation/telemetry.
- SLO definitions and alert rules.
- Synthetic active/inactive/revoke probes.
- Unit/integration/load/security test results.
- Runbooks for AS timeout, unknown outcomes, revoke lag, and telemetry leaks.
- Data classification/retention/access policies for logs and audits.

### Acceptance Criteria

- Can distinguish cache hits, cache misses, remote attempts, and logical checks.
- active, inactive, wrong audience, insufficient scope, and unknown are distinct outcomes.
- AS caller errors are not misclassified as invalid user tokens.
- AS/cache miss failures create no principal.
- Cache hits still run scope/tenant/object ACLs and sender proofs.
- Revocation-to-deny is measurable across all RS/regions and meets the approved SLO.
- Metric labels are bounded, with no tokens/fingerprints/PII.
- Logs/traces contain no Authorization headers or introspection bodies.
- Synthetic canaries appear in zero telemetry sinks.
- Dashboards/alerts have owners and actions.
- Load/soak tests cause no AS overload, memory leaks, or exporter drops.
- Rollback and incident runbooks have been rehearsed.

### Definition of Done

The project is marked complete only when all acceptance criteria have evidence, security owners/SREs have reviewed dashboards and alerts, and no canary leaks remain. A pretty dashboard or a high cache hit ratio is not sufficient for sign-off.

## 48. 25 Self-Check Questions

**1. Which layers must opaque-token observability measure?**

API requests, logical authentication, cache, remote introspection, authorization, revocation, resilience, and the telemetry pipeline.

**2. How does a logical token check differ from a remote attempt?**

A logical check is one instance of the RS needing a verdict; a remote attempt is an actual HTTP call to the AS, which may happen multiple times due to retries or zero times on a cache hit.

**3. Why must active false be separated from timeout?**

active false is a valid verdict; timeout is an unknown dependency state. Merging them distorts availability and client behavior.

**4. Should cache hits record a logical check?**

Yes. Every request still requires a token verdict; only the remote attempt does not increment.

**5. Where should remote attempts be instrumented?**

At the HTTP client/delegate calling the AS inside the cache layer, not only at the outer cache wrapper.

**6. Can raw tokens be used as metric labels?**

No. They are both credentials and cause cardinality explosions.

**7. Should subject or tenant ID be used as Prometheus labels?**

Not unless bounded and approved; identity details generally belong in a restricted audit store.

**8. Which metrics indicate whether the cache reduces AS load?**

Cache hits/misses by tier, remote introspection attempts, and logical checks; viewed alongside token reuse distribution.

**9. Does a high hit ratio prove the cache is safe?**

No. You need to measure TTL, revoke-to-deny, stale entries, cross-context tests, and authorization correctness.

**10. Does a revocation event consumer ack prove the token is already denied?**

No. L1/gateway/mesh may still be stale; end-to-end probes across each RS/region are needed.

**11. Why use a synthetic revoke probe?**

To measure revoke effective time to enforcement without using real user tokens or storing raw credentials in telemetry.

**12. What attributes should an authentication span have?**

RS/AS profile, auth type/outcome, cache tier/result, route template, status, and bounded error type.

**13. Should the Authorization header be placed in baggage?**

No. Baggage is propagated and exported; it is not a secret store.

**14. Does sampling replace redaction?**

No. Retained spans can still contain secrets; sanitize at the source before export.

**15. What should an AS HTTP 401 caused by a wrong RS client secret be counted as?**

as_caller_error or config/credential failure, not an inactive user token.

**16. Why should health probes not call the AS on every liveness check?**

It generates traffic and can cause restart storms during AS outages; liveness should check the local process.

**17. Which rows should a dashboard separate?**

API health, authentication, cache, AS introspection, authorization, revocation/security, and telemetry pipeline.

**18. How can an authentication success SLO be misleading?**

Clients sending invalid tokens can lower the success rate even when the system works correctly; separate valid-request availability and dependency SLOs are needed.

**19. What should be checked on a cache hit ratio drop alert?**

Cold starts, evictions, key/schema/HMAC rotation, TTL, cache errors, and AS attempts.

**20. What should be checked on a revocation lag breach alert?**

Event publish/consumer lag, L1/L2 invalidation, delayed active responses, fencing, and gateway/mesh caches.

**21. Why must the telemetry pipeline be monitored?**

Collector/exporter data drops can leave dashboards with missing data and create a false sense of system health.

**22. Where must the canary test pass through?**

App, Spring Security, HTTP client, AS stub, gateway/proxy, cache diagnostics, OTel, logs, metrics, and support exports.

**23. When is the project accepted?**

When signals are accurate, credentials do not leak, revoke SLOs are met, failure semantics fail closed, dashboards/alerts/runbooks have owners, and tests prove it.

**24. Should cache TTL be automatically raised when AS latency is high?**

No. TTL is a security freshness policy; changes must go through risk review, never automatically exceeding the revoke SLO.

**25. What must a good dashboard help answer?**

Where authentication is slow, whether the AS is healthy, whether the cache is effective, why tokens are denied, whether revocations have reached every RS, and whether telemetry is safe.

## Key Takeaways

**Opaque-token observability must cleanly separate logical checks, cache operations, remote introspection attempts, and authorization decisions.** Merging these layers leaves operations unable to tell how much load the AS is bearing, whether the cache is actually helping, or whether requests are being rejected due to credentials or dependencies.

**Metrics, logs, and traces must be safe right at the source.** Use only bounded profile/route/outcome labels; never put raw tokens, token fingerprints, subjects, tenants, Authorization headers, or introspection bodies into telemetry. Trace context may propagate, but bearer credentials must never enter baggage. Instrument both the AS and RS to see both ends of introspection.

**Dashboards and alerts must measure both performance and security freshness.** A high hit ratio is insufficient if revoked tokens remain accepted. Measure end-to-end revoke-to-deny with synthetic probes, separate inactive from unknown, and monitor event lag, AS capacity, and cache errors. When an AS/cache miss cannot verify, fail closed. Sign off only when canaries are clean, SLOs are met, tests pass, and runbooks have owners.

### References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection endpoint, active metadata, and caller authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential handling.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint semantics.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): OAuth token security recommendations.
- [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer integration and metrics endpoint.
- [Spring Boot Actuator — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): observations, tracing, and context propagation.
- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector integration.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counters and rate measurement.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): duration and histogram instrumentation.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): instrumentation model.
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): spans and attributes.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): trace context and baggage.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/): processors, pipelines, and exporters.
- [Prometheus — Instrumentation Practices](https://prometheus.io/docs/practices/instrumentation/): metric naming, labels, and cardinality.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert rule design.
- [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): SLOs and error budgets.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data exclusion and logging controls.

**Technical Note:** Metric names in code are Micrometer logical names; Prometheus names may normalize according to naming conventions. OTel Collector configuration and semantic attributes depend on version/instrumentation. Code snippets are illustrative skeletons that require mapping exception classes, bean wiring, registry, and the application's test stack. No build, benchmark, or production deployment was run during this content-authoring step. This lesson completes **STEP 4 content authoring**; it does not replace **STEP 6 subject-matter Content QA**.

