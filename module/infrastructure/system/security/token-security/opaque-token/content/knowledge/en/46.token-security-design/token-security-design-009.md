# Designing Observability

Observability for an opaque access token security system must help the operations team answer three questions: **where was the token verified and with what evidence; why was a request allowed or denied; and when the Authorization Server (AS), cache, or network fails, does the system still preserve the proper security boundaries?** Having only an HTTP latency dashboard or 401 logs is not enough.

With OAuth 2.0 opaque tokens, the Resource Server (RS) typically sends the token to the **RFC 7662 introspection** endpoint to obtain status and metadata. Therefore, observability needs end-to-end visibility from the gateway, Bearer filter, introspector, AS caller authentication, L1/L2 caches, authorization by scope/audience/tenant/object, through to business operations. At the same time, access tokens, client secrets, principal data, and proof-of-possession material must be kept out of logs, traces, and metrics.

This lesson belongs to the **Token Security Design** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module focuses on opaque access tokens in OAuth 2.0, differences from JWT, introspection, scope/audience/expiry/revocation/cache management, and resilience. The direct topic is **“Designing Observability”**: choosing signals, metrics, logs, traces, audits, and synthetic probes suited to token risks; designing SLOs, dashboards, and alerts for safe operations. There is no additional SPECIAL_NOTE.

> **Principle:** Collect enough evidence to investigate and measure SLOs, without collecting bearer credentials. Metrics show trends, traces show request paths, logs show event context, audits record accountable security actions, and synthetic probes verify end-to-end behavior.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Translate the opaque token threat model into operational questions and measurable signals.
2. Choose the right roles for metrics, logs, traces, audit events, and synthetic monitoring.
3. Design a metric contract with name, type, unit, outcome, and bounded labels.
4. Monitor AS introspection, caller authentication, caching, latency, scope/audience denials, and revocation freshness.
5. Distinguish invalid tokens from unavailable introspection dependencies.
6. Instrument Spring Security opaque-token flows with Micrometer and OpenTelemetry.
7. Design dashboards, PromQL, SLOs, alerts, and escalation.
8. Protect tokens, secrets, PII, and proof material inside telemetry.
9. Build synthetic probes and a non-side-effecting test matrix.
10. Select the observability level matching sensitivity, traffic, SLO, and cost.

## 2. Why do opaque tokens need dedicated observability?

A request carrying a Bearer token typically traverses multiple layers:

1. Gateway receives the request and forwards it to the RS.
2. Spring Security Bearer filter extracts the token.
3. Opaque token introspector calls the AS or reads from cache.
4. RS validates active state, audience, expiry, and metadata.
5. Authorization layer checks scope/authority.
6. Domain checks tenant, ownership, transactions, and object policy.
7. Business handler executes or denies the action.

Each layer can fail in a different way. A 401 response could be caused by an inactive token, expired token, wrong audience, parser error, or policy guard; meanwhile an AS HTTP 401 could mean **the RS used the wrong client credential** when calling introspection. Two errors have the same HTTP status code at two different hops, yet completely different meanings and owners.

A cache hit can speed up an API yet reduce visibility into fresh AS state. A request denied at the scope layer can still cause side effects if the application calls services before authorization finishes. A dashboard showing only total 2xx/4xx/5xx requests cannot distinguish these cases.

**Token security observability must measure both correctness and availability.** Never optimize latency by hiding stale positives, skipping audience checks, or turning dependency errors into invalid tokens.

## 3. Start from operational questions

Before picking tools, write down the questions that on-call, security engineers, and service owners need to answer:

| Question | Required signal | Decision supported |
| --- | --- | --- |
| Is the RS actually introspecting tokens? | Resolution source: L1/L2/AS; AS attempt counter | Verify filter chain and cache |
| Is the AS slow or erroring? | AS latency, timeouts, HTTP outcomes, connection pool | Shift traffic, reduce retries, escalate |
| Why was a token rejected? | Outcome enum: inactive/expired/audience/scope/unknown | Separate client errors from policy |
| Are RS caller credentials wrong? | Separate AS caller-auth failure | Fix rotation/registration |
| Is caching delaying revocation? | Remaining TTL, invalidation lag, last-accepted timestamp | Adjust freshness policy |
| Is a token used cross-resource? | Wrong-audience denials by RS/resource | Check audience, routing, and cache isolation |
| Are permissions overly broad? | Scope issuance/denial, unknown/broad scope events | Fix AS registry and client grants |
| How does the RS behave when AS is unavailable? | Dependency errors, circuit state, decision outcomes | Verify fail-closed |
| Did a denied request cause side effects? | Domain event/DB/outbox assertions in tests/audits | Incident containment |
| Are tokens or PII leaking in telemetry? | Redaction tests, DLP scans, access audits | Revoke, restrict log access, handle incident |

Do not start with the question “which dashboard should we use?”. Start with **which decision will be made when a signal fires**, then select the needed metrics/logs/traces.

## 4. Classifying observability signals

| Signal | Answers what? | Characteristics | Should not be used to |
| --- | --- | --- | --- |
| **Metrics** | Frequency, rates, latency, saturation, SLOs | Aggregated, bounded cardinality, no per-request storage | Store tokens, principals, or payloads |
| **Logs** | What specific event occurred and in what context? | Has timestamp, event type, correlation ID, structured fields | Record Authorization headers or AS bodies |
| **Traces** | Which components a request traversed, where it slowed down? | Per-hop spans, latency, and dependency graph | Carry tokens/claims in span attributes |
| **Security audit** | Who/which client performed a security action under which policy? | Access-controlled, integrity-protected, retained | Replace metrics or debug logs |
| **Synthetic probes** | Is current end-to-end behavior correct? | Actively generates requests using dedicated fixtures | Use real user tokens or cause mutations |

A good system does not need every event in all five signals. Choose signals by question, sensitivity, and retention requirements.

### When to use which signal?

- Need to know if AS p95 is rising: **metric**.
- Need to know why a specific request was denied for audience: **trace/log** with reason enum.
- Need to know which client registration was granted a sensitive scope under which policy version: **security audit**.
- Need to know if a revoked token is rejected across all regions within SLO: **synthetic probe** and freshness metric.
- Need to investigate an HTTP 401 caused by wrong RS credentials: **dependency error trace/log** and rotation config audit if applicable.

## 5. Recommended telemetry architecture

```mermaid
flowchart LR
    C["Client"] --> G["Gateway"]
    G --> F["RS Bearer filter"]
    F --> I["OpaqueTokenIntrospector"]
    I --> L1["L1 cache"]
    L1 -- "miss" --> L2["L2 cache"]
    L2 -- "miss" --> A["Authorization Server"]
    L1 -- "hit" --> P["Token policy: active, aud, exp"]
    L2 -- "hit" --> P
    A --> P
    P --> Z["Scope / tenant / object authorization"]
    Z --> B["Business operation"]
    G -. "metrics / logs / trace" .-> O["Telemetry pipeline"]
    F -. "metrics / logs / trace" .-> O
    I -. "metrics / logs / trace" .-> O
    L1 -. "cache metrics" .-> O
    L2 -. "cache metrics" .-> O
    A -. "AS telemetry" .-> O
    Z -. "decision events" .-> O
    B -. "audit events" .-> U["Protected audit store"]
    O --> D["Dashboards / SLO / alerts"]
    U --> R["Restricted audit review"]
```

The diagram shows two data flows: the **request/authentication flow** and the **telemetry flow**. Telemetry must never alter authorization decisions; when the telemetry backend is unavailable, the system must act according to logging policy without failing open token validation. For mandatory security audits, a separate durable outbox/queue can be used, explicitly defining behavior if the audit sink is unavailable.

## 6. Instrument at the right boundaries

| Component | What to measure | Do not collect |
| --- | --- | --- |
| Gateway | Route template, status, latency, upstream outcome, auth boundary | Raw Authorization header, query containing tokens |
| Bearer filter | Token extraction outcome, missing/malformed header | Token value |
| Introspector | Logical resolution, AS attempts, latency, active/inactive/error class | Form body, raw introspection response |
| L1/L2 cache | Hit/miss/expired/invalid/error, TTL, evictions, invalidation lag | Cache key/token fingerprint |
| AS client | DNS/TLS/pool/connect/read timeouts, HTTP status class | Basic header, client secret |
| Audience/scope policy | Decision reason enum, bounded resource ID, policy version | Arbitrary scope strings/claim dumps |
| Domain authorization | Allow/deny reason, operation class, tenant policy outcome | Full objects/bodies/PII |
| Business/audit | Sensitive operations, actor reference per audit policy, approval state | Access tokens/proof material |
| Synthetic probe | Fixture ID, region, outcome, duration | Production user tokens |

Instrument both **logical token resolution** and **physical AS HTTP attempts**. A single request may resolve from L1 cache without calling AS; a single logical resolution may retry AS multiple times. Counting only one of the two distorts AS load and user-facing auth latency.

## 7. Designing the metric contract

Metrics must be defined before placing them on dashboards. A minimal contract includes:

- Stable name, consistent prefix.
- Type: counter, gauge, timer/histogram.
- Unit: seconds, bytes, requests, entries.
- Explicit increment/record point.
- Labels with a finite set of values.
- Owner and dashboards/alerts using the metric.
- Rules preventing double-counting between logical resolutions and HTTP retries.

### Metric catalog

| Metric | Type | Definition |
| --- | --- | --- |
| `oauth.introspection.resolutions` | Counter | One RS token resolution, regardless of source |
| `oauth.introspection.as.resolutions` | Counter | One call to the remote AS introspector |
| `oauth.introspection.as.http.attempts` | Counter | Each HTTP attempt to AS, including retries |
| `oauth.introspection.as.duration` | Timer | Duration of each AS attempt |
| `oauth.introspection.resolution.duration` | Timer | Total token resolution time, including cache/AS |
| `oauth.introspection.cache.lookups` | Counter | Each lookup by tier and result |
| `oauth.introspection.cache.size` | Gauge | Current entry count if safely exposed by cache |
| `oauth.introspection.cache.evictions` | Counter | Evicted entries |
| `oauth.introspection.cache.invalidation.lag` | Timer/Gauge | Event-to-cache invalidation lag |
| `oauth.token.policy.denied` | Counter | Denials by reason enum |
| `oauth.scope.issuance.denied` | Counter | AS rejections of scope requests |
| `oauth.revocation.commit.to.denial` | Timer/Histogram | From revoke commit to first rejected probe |
| `oauth.introspection.dependency.errors` | Counter | Dependency errors by class |
| `oauth.authorization.decisions` | Counter | Allow/deny by operation/resource |
| `oauth.telemetry.export.errors` | Counter | Telemetry export errors |

Names above are logical contracts. Micrometer/Prometheus may normalize dots to underscores and append `_total`, `_seconds`, or histogram buckets depending on registry/configuration.

## 8. Label cardinality: metrics are not a database

Every new label value can create a time series. Avoid labels that grow per request/token/user:

**Do not use as metric labels:**

- Raw access tokens, opaque token handles, or `Authorization` headers.
- Token hashes/HMAC fingerprints; even if not the raw token, they create cardinality and can correlate requests.
- `sub`, usernames, emails, tenant IDs, or user IDs.
- Full URLs, paths containing object IDs, query strings.
- Arbitrary scope strings or exception messages.
- Trace IDs, request IDs, correlation IDs.
- Unbounded Client IDs if the registry does not cap their count.

**Prefer bounded labels:**

| Label | Example values |
| --- | --- |
| `resource` | `orders`, `billing`, `inventory` |
| `source` | `l1`, `l2`, `as`, `none` |
| `outcome` | `active`, `inactive`, `error`, `invalid` |
| `reason` | `wrong_audience`, `expired`, `missing_scope`, `unknown_scope` |
| `dependency` | `authorization_server`, `redis`, `dns` |
| `error_class` | `timeout`, `tls`, `caller_auth`, `http_5xx`, `parse` |
| `tier` | `l1`, `l2` |
| `route` | Route template like `/api/orders/{id}` |
| `region` | Configured region code |
| `release_cohort` | `stable`, `canary`, or bounded version bucket |

If client registrations are very numerous, group by `client_class` or a small allowlist; use restricted audits to look up specific client registrations.

## 9. Do not conflate outcome types

| Scenario | Internal classification | Meaning |
| --- | --- | --- |
| AS HTTP 200, `active:false` | `inactive` | AS confirms token is not active |
| AS HTTP 200, `active:true`, token expired per policy | `expired` | Do not allow request through |
| AS HTTP 200, wrong audience | `wrong_audience` | Token not intended for RS |
| AS HTTP 200, missing scope | `missing_scope` | Authentication may succeed, authorization is denied |
| AS HTTP 401/403 | `caller_auth_error` | RS rejected by AS when calling introspection |
| AS timeout/5xx/429 | `dependency_error` | No trustworthy verdict available |
| Malformed JSON/field | `invalid_response` | Create no principal |
| Redis timeout yet AS fallback succeeds | `cache_error_as_success` | Request authoritatively verified, cache degraded |
| Redis required revoke ledger unavailable | `verification_unavailable` | Insufficient evidence per policy |

Client-facing HTTP responses depend on the API contract. Typically invalid/missing tokens use status 401, insufficient permissions use status 403, while unverifiable due to dependency outage may require status 503 or a dedicated error mapping. What matters is **never recording AS caller credential failures as inactive user tokens** and never failing open.

## 10. SLOs must reflect both security and performance

Do not set a generic SLO like “99.9% auth requests succeed”. Such an SLO can reward a system that accepts bad tokens or fails to distinguish invalid tokens from AS outages.

Separate:

| SLO | Measures | What it protects |
| --- | --- | --- |
| Introspection availability | Share of AS attempts getting valid responses from AS | AS dependency |
| Authentication decision availability | Share of requests getting a verification decision within budget | Prevents hanging threads indefinitely |
| Auth resolution latency | p95/p99 logical resolution | User-facing latency |
| Revocation freshness | Commit-to-last-acceptance/first-denial per probe | Prevents using revoked tokens past budget |
| Policy correctness | Wrong-audience/forbidden-scope synthetic acceptance | Security invariant, target zero |
| Cache freshness | Positive evidence never exceeding expiry/revoke budget | Prevents extending privileges |
| Telemetry delivery | Export success and audit durability | Investigation capability |

**Security invariants should not become error budgets tolerating some violations.** For instance, a synthetic wrong-audience token being accepted is an immediate release gate failure/incident, not just a tiny error percentage.

## 11. Structured logs: log reasons, never credentials

Logs useful for investigation need a stable schema, not free-form text sentences. A token decision record might include:

| Field | Example | Rule |
| --- | --- | --- |
| event.name | oauth.token.decision | Fixed event name |
| event.outcome | deny | Bounded enum |
| auth.reason | wrong_audience | Reason code, not exception text |
| auth.stage | audience_validation | Finite stage |
| resource.id | orders-api | Configured service/resource identifier |
| route.template | /api/orders/{id} | Do not log paths with object IDs |
| client.class | service | Bounded classification |
| policy.version | orders-authz-v4 | Non-secret version |
| trace.id | Trace identifier | For correlation, never a metric label |
| release.id | 2026.12.05.2 | Release version |

Not every event needs all fields. Log only where a meaningful decision or error occurs; avoid logging a line for every cache hit if metrics suffice.

### Safe log example

```json
{
  "timestamp": "2026-12-05T10:15:30.123Z",
  "level": "WARN",
  "event.name": "oauth.token.decision",
  "event.outcome": "deny",
  "auth.reason": "wrong_audience",
  "auth.stage": "audience_validation",
  "resource.id": "orders-api",
  "route.template": "/api/orders/{id}",
  "policy.version": "orders-authz-v4",
  "trace.id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "release.id": "2026.12.05.2"
}
```

The above is an illustrative record. Do not add token, token_hash, sub, username, Authorization, request body, AS form body, or full claims just to make logs “easier to search”.

### Dependency error logs differ from invalid token logs

```json
{
  "level": "ERROR",
  "event.name": "oauth.introspection.dependency",
  "event.outcome": "error",
  "dependency": "authorization_server",
  "error.class": "caller_auth",
  "http.status_code": 401,
  "resource.id": "orders-api",
  "trace.id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

An AS returning HTTP 401 on an introspection request usually indicates an RS caller authentication/authorization problem; do not conclude the user token is inactive. Logs must not contain Authorization Basic headers or secret version values. If needed to investigate rotation, log secret reference/version IDs from the secret manager, never secrets.

## 12. Traces: seeing which hop slows down requests

A trace may look like:

```text
HTTP server request
  ├─ gateway authentication/routing
  ├─ spring security bearer authentication
  │    └─ opaque token resolution
  │         ├─ L1 cache lookup
  │         ├─ L2 cache lookup
  │         └─ AS HTTP POST /introspect (nếu cache miss)
  ├─ audience / expiry / token policy
  ├─ scope authorization
  ├─ tenant / object authorization
  └─ business handler
```

Span names must be stable and describe components, e.g., oauth.introspection, oauth.cache.lookup, oauth.authorization.decision. Avoid span names containing tokens, subjects, route IDs, or arbitrary scopes.

### Span attributes to use

- oauth.resource with a bounded resource ID.
- oauth.introspection.source = l1, l2, as.
- oauth.introspection.outcome = active, inactive, error.
- oauth.cache.tier and oauth.cache.result.
- oauth.authorization.reason as an enum.
- server.address only when the endpoint/host is permitted in telemetry.
- http.request.method, http.response.status_code, and route template per HTTP semantic conventions.

### Never include in span attributes/events

- Raw bearer tokens, opaque handles, or token fingerprints.
- Introspection request bodies or response claims.
- Authorization Basic values, client secrets, private keys.
- DPoP proof JWTs, nonces, certificate private material.
- sub, emails, tenant/object IDs, or arbitrary scope lists.

Traces can be exported to external vendors or retained longer than intended. Treat trace attributes as data readable by many people; apply redaction before exporters, rather than relying solely on UI access controls.

## 13. Correlation IDs and trace context

Correlation IDs connect requests between gateways and RSs; trace IDs follow distributed calls. Requirements:

1. Generate or validate correlation IDs at trust boundaries.
2. Bound length/charset; do not let clients stuff tokens/PII into this header.
3. Use W3C Trace Context or a chosen internal standard.
4. Never use trace IDs as metric labels.
5. Never put tokens, scopes, subjects, or sensitive data into baggage.
6. Never treat inbound trace context as proof of identity or permissions.
7. For RS-to-AS calls, propagate trace context only if AS/network contracts permit; strip untrusted baggage and never forward user-controlled baggage.

**Trace context is observation data, not security context.** Never use traceparent, tracestate, baggage, or X-Correlation-ID to identify clients/subjects/tenants.

## 14. Security audits differ from application logs

Audit events record security actions requiring traceability and access control. Examples:

- Which scope/resource/policy version the AS issued a token with.
- AS denying a scope request because the client was unauthorized.
- Changes to client registrations or scope allowlists.
- Revocations of tokens/grants/sessions.
- RS denying a sensitive action per policy.
- Administrators approving step-up/exceptions.
- Secret/certificate rotations triggered.

### Audit records should include

- Unique event ID, reliable timestamp.
- Verified actor/client reference.
- Action, resource, and policy version.
- Outcome and reason code.
- Correlation/trace ID if needed.
- Source service/region.
- Integrity metadata or sequences to detect tampering/deletion.

### Audit records should exclude

- Raw tokens or opaque token handles.
- Authorization headers, Basic credentials, or introspection bodies.
- Private keys, DPoP proof JWTs, or session cookies.
- Full principal dumps/PII beyond audit needs.
- Arbitrary request bodies.

For audits needing specific subject/client identification, use references/pseudonyms per policy, store in a protected audit store, encrypt, restrict readers, and set retention. **Never place those detailed identifiers onto metric labels.**

## 15. Privacy and data minimization

Token telemetry can contain sensitive data even without raw tokens. For instance, subjects, client IDs, tenant IDs, scope combinations, IPs, and routes can reveal organizational relationships or business activity.

Apply these principles:

- **Purpose limitation:** every field must map to a specific operational/audit question.
- **Minimization:** record reason enums instead of full claims.
- **Pseudonymization:** use only when audits must correlate events; never turn pseudonyms into metric labels.
- **Access control:** separate permissions for logs/traces/audits; on-call does not automatically need to read PII.
- **Retention:** metrics, logs, traces, and audits have different retention periods by purpose.
- **Encryption:** protect data in transit and at rest.
- **Redaction at source:** block sensitive data before it enters exporters/collectors.
- **Access audit:** log who accesses audits/logs containing sensitive data.

Do not SHA-256 hash tokens and log them to “anonymize”. Token fingerprints remain stable identifiers that can correlate requests; token entropy, key management, and cardinality also pose risks. If a workflow truly needs correlating token events, use rotating keyed pseudonyms, restricted stores, and short retention per threat model; by default, never emit fingerprints into normal telemetry.

## 16. Sampling: never sample security invariants

Sampling reduces trace/log costs yet can drop evidence if applied wrongly:

| Data | Suggested sampling | Reason |
| --- | --- | --- |
| Metrics counters/histograms | Never sample in app instrumentation | Need accurate totals per scrape interval |
| Mandatory security audits | Never sample; use durable delivery | Cannot lose auditable events |
| Normal traces | Head/tail sampling by traffic and budget | Cost control |
| Error traces | Keep high rate or tail-sample by error class | Useful for investigation |
| Rejected-token logs | Rate-limit/aggregate; keep key security events | Prevent attackers flooding logs |
| Synthetic probes | Record every probe outcome | Intentional SLO data |

If an attacker sends millions of bad tokens, do not log a stack trace for every request. Increment metric counters, sample a portion of detailed logs, and alert on rates. For high-severity events like a synthetic wrong-audience token being accepted, log full events per incident policy.

## 17. Instrumenting the introspector with Micrometer

`OpaqueTokenIntrospector` can be wrapped to measure duration and outcomes. The example below uses bounded labels and keeps tokens out of metrics:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.security.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ObservedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;
    private final String resource;

    public ObservedOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry registry,
            String resource) {
        this.delegate = delegate;
        this.registry = registry;
        this.resource = resource; // bounded server-side configuration
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        long started = System.nanoTime();
        String outcome = "active";
        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
            registry.counter(
                "oauth.introspection.as.resolutions",
                "resource", resource,
                "source", "as",
                "outcome", "active"
            ).increment();
            return principal;
        } catch (RuntimeException ex) {
            outcome = classify(ex); // bounded enum; never exception message
            registry.counter(
                "oauth.introspection.as.resolutions",
                "resource", resource,
                "source", "as",
                "outcome", outcome
            ).increment();
            throw ex;
        } finally {
            Timer.builder("oauth.introspection.as.duration")
                .tag("resource", resource)
                .tag("outcome", outcome)
                .register(registry)
                .record(System.nanoTime() - started, TimeUnit.NANOSECONDS);
        }
    }

    private String classify(RuntimeException ex) {
        // Map known exception types to a small, reviewed enum.
        // Do not use ex.getMessage() as a metric tag or log field.
        return "error";
    }
}
```

### Limitations of the wrapper

- The snippet assumes delegate is the remote AS introspector. If delegate already caches, source=as is inaccurate; instrument each tier or pass source from the cache decorator.
- classify must map known exception types to a bounded enum such as invalid_token, dependency_error, caller_auth_error, invalid_response; never classify by parsing free-form messages.
- If a delegate returns a principal for active:false as a custom implementation, the wrapper needs a separate contract; standard Spring introspectors usually reject inactive tokens via exceptions.
- Counter as.resolutions counts remote introspector calls; logical resolutions must be instrumented outside the cache layer. AS retry attempts should be measured at the HTTP client layer to avoid miscounting.
- Never log full exception objects if messages/causes can contain request bodies, URI queries, or secrets.
- resource must be a finite configured value, never taken from request headers.

## 18. Measuring caches properly

For L1/L2 caches, separate:

- Lookup counts by tier and result: hit, miss, expired, invalid_entry, error.
- Lookup latency by tier.
- Cache size/evictions if exposed by the backend.
- Remaining TTL or positive entry age via appropriate histograms/gauges, without attaching token keys.
- Invalidation event lag and consumer lag.
- Late positive writes blocked by tombstones/CAS if present.
- AS fallback rate when cache is unavailable.

**Do not calculate cache hit rate by dividing all hits by all HTTP requests** if not every request carries a token or goes through introspection. Use the same denominator: logical token resolutions performing cache lookups.

### Basic formulas

```text
cache_hit_ratio =
    cache_hits / (cache_hits + cache_misses)

as_fallback_ratio =
    resolutions_using_as / logical_token_resolutions
```

Separate expired, invalid_entry, and error from misses when analyzing cache correctness. Do not count errors as ordinary misses; otherwise dashboards mask cache degradation.

## 19. Measuring revocation freshness end-to-end

Configured TTL is not proof that tokens are rejected on time. Measure using a synthetic token lifecycle:

1. Create a dedicated monitoring token with minimal privileges and a specific audience/resource.
2. Verify the token is active via the right RS route.
3. Warm caches along the production path.
4. Revoke the token at the AS and capture the **commit timestamp** from the authoritative source.
5. Poll periodically across all RS regions/pod cohorts.
6. Record the last accepted time and first denied time.
7. Compute lag per policy; probe timeouts/unavailability are inconclusive, not counted as denials.

Two helpful metrics:

- revocation_commit_to_last_acceptance: revoke commit to the last request still accepted.
- revocation_commit_to_first_denial: revoke commit to the first denied probe.

If polling every 10 seconds, the state transition time is only known within an interval; record the polling interval/uncertainty. Never claim millisecond precision when probes run once per minute.

## 20. Monitoring permission/scope changes

Scope policy changes and token revocations are two distinct event types. If the AS applies policy only at token issuance, updating an allowlist does not automatically narrow existing tokens. If AS introspection metadata is dynamic, caches may still hold stale projections.

Monitor:

- Requested/granted/denied scopes by bounded scope registry ID.
- Policy versions at token issuance and at RS authorization.
- Scope mapping versions in RS.
- Timestamp when policy updates were published to AS/RS.
- Cache invalidation event lag.
- Token/derived-token expiry and revocation lifecycles per contract.
- Synthetic probes carrying old/new policy scopes to verify enforcement.

**Never log the entire scope string per request.** Use bounded scope registry IDs or reason enums; audits may store approved scope sets in a protected store if required by purpose.

## 21. Spring Boot Actuator and Micrometer

Spring Boot Actuator exposes health/metrics endpoints; Micrometer provides abstractions to record counters, timers, gauges, and export to suitable registries. Pick only truly needed endpoints, expose them on a dedicated management boundary, and restrict who/which network paths can reach them.

Minimal configuration example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  endpoint:
    health:
      show-details: when-authorized
  metrics:
    tags:
      application: orders-api
```

This is an example only. Endpoint security configuration must align with deployment security policy; never expose Prometheus/Actuator publicly via the same uncontrolled ingress. Never add tokens, users, or tenants into common tags.

### Health indicators do not replace token probes

- Liveness: process is alive and can continue running.
- Readiness: instance qualifies to receive traffic per deployment policy.
- Dependency health: whether AS/Redis/TLS/pools can serve requests.
- Synthetic auth probe: whether real Bearer flows accept/deny accurately.

A single AS timeout should not fail liveness and restart all pods simultaneously. If the AS is a mandatory dependency to verify new tokens, readiness policy must be carefully designed per cache/fallback contract; never use health indicators to turn outages into fail-open.

## 22. Measuring authorization decisions at the RS

Count decisions by operation/resource and bounded reason. Example helper:

```java
import io.micrometer.core.instrument.MeterRegistry;

public final class AuthorizationDecisionMetrics {
    private final MeterRegistry registry;

    public AuthorizationDecisionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            String resource,
            String operation,
            String decision,
            String reason) {
        registry.counter(
            "oauth.authorization.decisions",
            "resource", resource,
            "operation", operation,
            "decision", decision,
            "reason", reason
        ).increment();
    }
}
```

Parameters must come from server-side enums/allowlists, e.g., operation = read/refund/approve and reason = allowed/missing_scope/wrong_audience/wrong_tenant. Never pass raw URLs, scope strings, or client-supplied values directly into tags. For domain authorization, never put object IDs into metrics.

## 23. OpenTelemetry: standardizing traces and context

OpenTelemetry helps instrument HTTP servers/clients, databases, and custom spans under the same trace. For opaque introspection:

- Create a span for logical introspection resolution.
- Create child spans for cache lookups and outbound AS HTTP calls.
- Record HTTP status class, dependency name, duration, and error class.
- Keep span names stable; never include tokens/subjects/tenants in names.
- Use semantic conventions for HTTP and network attributes.
- Configure redaction before exporters/collectors.
- Verify auto-instrumentation does not capture sensitive request/response headers.

If the AS HTTP client is auto-instrumented, check the header capture allowlist. Authorization Basic headers and request bodies holding opaque tokens must always be excluded. A trace may contain errors and stack traces; exception messages must also be checked before export.

### Tail sampling and error retention

Tail sampling can keep traces with high latency, dependency errors, or critical authorization failure classes. However, never use raw tokens to make sampling decisions. Use status, duration, and bounded error attributes. Mandatory security audits still flow through a dedicated audit pipeline, never relying on trace sampling.

## 24. PromQL: AS availability and latency

The queries below assume exporters produce corresponding metric names; verify exact names in Prometheus before alerting.

### AS HTTP attempts per second

```promql
sum by (resource) (
  rate(oauth_introspection_as_http_attempts_total[5m])
)
```

### AS caller authentication error ratio

```promql
sum(rate(oauth_introspection_as_http_attempts_total{
  outcome="caller_auth_error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_as_http_attempts_total[5m])), 1e-9)
```

### AS p95 latency

```promql
histogram_quantile(
  0.95,
  sum by (le, resource) (
    rate(oauth_introspection_as_duration_seconds_bucket[5m])
  )
)
```

### Logical resolution p99

```promql
histogram_quantile(
  0.99,
  sum by (le, resource) (
    rate(oauth_introspection_resolution_duration_seconds_bucket[5m])
  )
)
```

`clamp_min` only avoids division by zero; it does not fabricate samples. During low traffic, dashboards should indicate no-data/low-volume rather than interpreting ratios as 0% error.

## 25. PromQL: caching and policy denials

### L2 cache error ratio

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  tier="l2",result="error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_cache_lookups_total{
  tier="l2"
}[5m])), 1e-9)
```

### Positive resolution source share

```promql
sum by (resource, source) (
  rate(oauth_introspection_resolutions_total{
    outcome="active"
  }[5m])
)
/
clamp_min(
  sum by (resource) (
    rate(oauth_introspection_resolutions_total[5m])
  ),
  1e-9
)
```

### Authorization denies by reason

```promql
sum by (resource, reason) (
  rate(oauth_token_policy_denied_total[5m])
)
```

### Revocation freshness p99

```promql
histogram_quantile(
  0.99,
  sum by (le, region, resource) (
    rate(oauth_revocation_commit_to_denial_seconds_bucket[30m])
  )
)
```

Revocation metrics must be recorded from synthetic lifecycles with trusted revoke commit timestamps. Never log timeouts/unavailability as denial samples. If no histogram exists yet, show a separate probe report/SLO status; do not infer revoke freshness solely from cache TTL.

## 26. Dashboards: organized by decision

A primary dashboard should answer quickly: **are requests secure, are AS/caches healthy, is revocation timely, and are there signs of overprivilege?**

### Row 1 — Security correctness

- Wrong-audience synthetic acceptance (target zero).
- Forbidden/broad scope synthetic acceptance (target zero).
- Inactive/revoked synthetic token acceptance (target zero).
- Missing-scope / wrong-tenant denials.
- Probe coverage by region/resource/release cohort.

### Row 2 — Authentication path

- Logical resolutions/s by source L1/L2/AS.
- Active/inactive/error outcomes.
- AS attempts/s and retry amplification.
- Resolution p50/p95/p99.
- AS p95/p99 and HTTP error classes.

### Row 3 — Cache/revocation

- L1/L2 hit, miss, expired, invalid, error.
- Positive cache remaining TTL/age distribution.
- Invalidation consumer lag.
- Revoke commit-to-last-acceptance and commit-to-first-denial.
- Cache namespace/policy version by release cohort.

### Row 4 — Dependency/resilience

- AS caller-auth failures, 429, 5xx, timeouts, TLS errors.
- Redis connections/pools/latency/errors.
- Circuit breaker state, in-flight calls, queue/pool saturation.
- Fallback sources and fail-closed outcomes.

### Row 5 — Privacy/telemetry

- Export failures, scrape gaps, collector queues.
- Redaction test status.
- Metric cardinality growth.
- Audit sink durability/lag.
- Log access audits and retention status.

Dashboards should not mix production metrics with synthetic fixtures without tagging. Separate probe series or add a bounded label like `probe=true/false` so production traffic is not misread.

## 27. Alerts: prioritize invariants and impact

| Condition | Suggested severity | Action |
| --- | --- | --- |
| Wrong-audience synthetic token accepted | Critical | Stop rollout, security incident |
| Broad/forbidden scope creates authority or is accepted | Critical | Stop rollout, contain issuance and RS |
| Revoked token accepted outside freshness budget | Critical | Revoke/cache incident, check entire fleet |
| AS caller HTTP 401/403 spikes after rotation | High | Check client registration/secret/cert version |
| AS 429/5xx/timeouts spike and latency breaches SLO | High | Cut retries, check AS/network/pools |
| Redis errors/invalidation lag spike | High/Medium per revoke policy | Cache owner + RS owner |
| p95/p99 rises while security probes pass | Medium | Capacity/dependency investigation |
| Telemetry scrape/export down | Medium or Inconclusive | Do not promote if release gate needs evidence |
| Sudden metric cardinality growth | Medium | Find unbounded label |
| Sensitive header/body appears in logs/traces | Critical | Privacy/security incident, restrict access |

**Do not page solely because cache hit rate is low.** Short TTLs protecting revocation can intentionally lower hit rates. Combine hit rates with AS load, latency, token churn, and revoke freshness.

## 28. Illustrative alert rules

Example Prometheus rules:

```yaml
groups:
  - name: opaque-token-security
    rules:
      - alert: IntrospectionCallerAuthenticationFailures
        expr: |
          sum(rate(oauth_introspection_as_http_attempts_total{
            outcome="caller_auth_error"
          }[5m])) > 0
        for: 2m
        labels:
          severity: high
        annotations:
          summary: "Resource Server cannot authenticate to introspection endpoint"

      - alert: IntrospectionDependencyLatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, resource) (
              rate(oauth_introspection_as_duration_seconds_bucket[5m])
            )
          ) > 0.5
        for: 5m
        labels:
          severity: high
        annotations:
          summary: "Introspection p95 latency is above the example threshold"
```

The 0.5-second threshold is illustrative only; set thresholds based on AS SLOs, network topology, and API latency budgets. Security invariants such as synthetic wrong-audience acceptance require alerting via dedicated probe outcomes/CI gates, not just sparse rate metrics.

## 29. Choosing sampling, retention, and storage by purpose

| Data class | Where stored | Retention/controls |
| --- | --- | --- |
| Metrics | Time-series backend | Retention per SLO/capacity; bounded labels |
| Application logs | Central log platform | Short/medium retention, redaction, role-based access |
| Traces | Trace backend | Sampling, restricted access, no credential attributes |
| Security audit | Immutable/restricted audit store | Retention per compliance/security policy |
| Synthetic probe results | SLO/probe store | Long enough for trends/revoke freshness |
| Secret/certificate rotation events | Secret manager audit | Never record secret values |

There is no single retention number right for every system. Determine it by purpose, legal obligations, investigation capability, privacy policy, and cost. Metrics can usually be kept longer than detailed traces; audits may need different integrity/retention than application logs.

## 30. Telemetry pipelines must also be protected

Telemetry backends are dependencies that can fail or suffer unauthorized access:

- TLS/mTLS between apps, collectors, and backends where appropriate.
- Authenticated exporters and least-privilege service identities.
- Network segmentation for Actuator/Prometheus scraping.
- Bounded collector queues/batches/retries to prevent memory growth.
- Observable backpressure and drop policies; never block request threads.
- Redaction in SDKs/collectors; verified with synthetic canary secrets.
- RBAC, access auditing, encryption at rest, and retention.
- Alerts when scrape gaps occur, exporter queues fill, or audit outbox lag exceeds budget.

If telemetry exporters go down, application metrics/logs may drop partially per policy; however, **authorization must continue failing closed per AS/cache policy**. Mandatory audit events require their own delivery contract: durable queues/outboxes, bounded retries, alerts, and explicit rules on whether business actions proceed when the audit sink is unavailable.

## 31. Choosing the observability tier by maturity

Not every system needs the same stack. Choose by sensitivity, RS count, traffic, revocation SLO, incident response, and operational capability.

| Tier | Fits | Minimum required |
| --- | --- | --- |
| Foundation | One RS, moderate traffic, no distributed tracing yet | AS/cache metrics, safe structured auth logs, health, redaction tests, positive/negative synthetic probes |
| Standard | Multiple RSs/regions, Redis cache, on-call rotation | Full metrics catalog, AS/cache hop traces, issuance/revocation audits, SLOs and alerts, per-resource dashboards |
| High assurance | Payment/identity/health/critical APIs, tight revoke budget | Durable audits, end-to-end revoke probes across all regions, tail sampling, tamper-evident audits, access audits, privacy scanning, strict release gates |

### Decision criteria

- **Tight revocation budget:** needs more frequent synthetic revoke probes and cache invalidation telemetry.
- **Multiple RSs:** needs bounded resource/caller isolation labels, cross-resource tests, and per-resource dashboards.
- **Multiple regions:** needs per-region probes and commit-to-last-acceptance measurements, not just fleet averages.
- **High traffic:** prioritize aggregated metrics, tail sampling, and log rate limits.
- **Sensitive audits:** needs a dedicated store with clear retention/integrity/access policies.
- **Constrained budget:** start from critical questions, keep labels bounded, and avoid payload capture.

**Do not buy extra tools to compensate for an unclear metric contract.** A small stack with clean event schemas, right alerts, and trustworthy synthetic tests is usually far more useful than many unowned dashboards.

## 32. Attaching instrumentation to the Spring Security filter chain

Instrumentation must sit inside the exact chain processing Bearer tokens. Illustrative example:

```java
@Bean
SecurityFilterChain api(
        HttpSecurity http,
        OpaqueTokenIntrospector observedIntrospector) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/refund")
                .hasAuthority("SCOPE_orders.refund.request")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(observedIntrospector)))
        .build();
}
```

Here observedIntrospector can be a chain combining the remote AS introspector, audience/scope guards, cache decorator, and metrics decorator. The order must be explicitly defined:

1. Cache lookup returns only context-checked, freshness-verified projections.
2. Cache miss calls remote introspection using RS caller credentials.
3. Validate response schema, active status, and trusted issuer/expected audience.
4. Check scope registry/broad-scope policies.
5. Build principal/authorities after mandatory guards pass.
6. Record outcome metrics/logs by reason enum.

**Never instrument a bean unused by the filter chain.** Verify with integration tests sending raw Bearer headers through real endpoints, rather than merely autowiring and calling the introspector directly.

## 33. Error mapping: preserving accurate security meaning

Telemetry must reflect both internal exceptions and client-facing responses. A mapping table prevents services from interpreting outcomes inconsistently:

| Internal outcome | Token/auth meaning | Suggested response | Alert/owner |
| --- | --- | --- | --- |
| Missing bearer | No credential supplied | 401 or public route per contract | Client/API |
| Inactive/expired token | Invalid credential | 401 | Client; security signal on abnormal spikes |
| Wrong audience/issuer | Token not intended for RS | 401/deny per contract | RS security owner |
| Missing scope | Authenticated yet insufficient permission | 403 | Client/authorization policy |
| Wrong tenant/object | No permission on the resource | 403/404 per anti-enumeration policy | Domain owner |
| AS caller HTTP 401/403 | RS not permitted to introspect at AS | 503/controlled 5xx or separate contract | Identity + RS credential owner |
| AS timeout/5xx/429 | No fresh verdict | 503/controlled 5xx or bounded cached evidence per policy | AS/platform owner |
| Malformed introspection response | AS contract/serialization error | Fail closed, controlled 5xx | Identity/RS owner |
| Redis error, AS fallback success | Cache degraded, token still verified | Normal auth outcome | Cache/platform owner |
| Required revoke authority unavailable | Insufficient evidence to verify | Fail closed, controlled 5xx | Security/platform owner |

Final HTTP status depends on the gateway/API contract and Spring exception mapping. **Never expose internal AS responses, exception messages, secret references, or token metadata** in error bodies. Use safe error codes/correlation IDs so support can investigate.

## 34. Synthetic probes: verifying end-to-end behavior

Synthetic probes should use dedicated monitoring issuers/clients/subjects/tokens with least privilege and non-side-effecting routes.

### Probe lifecycle

```mermaid
flowchart TD
    A["Issue synthetic token"] --> B["Verify positive Bearer request"]
    B --> C["Warm L1/L2 cache"]
    C --> D["Verify wrong-scope / wrong-audience negatives"]
    D --> E["Revoke synthetic token at AS"]
    E --> F["Poll every RS region"]
    F --> G{"All regions deny?"}
    G -- "No" --> H["Record lag / alert / runbook"]
    G -- "Yes" --> I["Record freshness and retire fixture"]
```

### Probe operation rules

- Maintain distinct fixtures for positive, inactive, wrong-audience, missing-scope, and revoked cases.
- Positive routes cause no mutations; if mutations must be tested, use an isolated test environment and roll back fixtures.
- Use synthetic tokens with expiry/rotation/cleanup; never use real user tokens or workload tokens.
- Record fixture ID, release cohort, region, resource, outcome, and duration; never record raw tokens.
- Use low rates, jitter, and budgets so AS load stays negligible.
- Poll revocation per SLO; timeouts/connection errors are inconclusive.
- Separate probe results from real user traffic in dashboards.
- If the AS issues synthetic tokens, audit the issuer/client policy as a separate client.

### Positive and negative controls

| Probe | Expectation |
| --- | --- |
| Active, right audience/scope | Protected route allows |
| Active, wrong audience | Reject |
| Active, missing scope | 403 |
| Inactive/revoked | 401/deny |
| AS unavailable | No principal created; controlled dependency error |
| Cache hit with revoked token within budget | Rejected per freshness contract |

**Never reuse one synthetic token forever.** Tokens can expire, get revoked, hit stale caches, or leak; enforce a lifecycle of issue → verify → warm → revoke → verify denial → retire.

## 35. Defining SLOs and illustrative thresholds

Do not copy example thresholds straight into production. Choose SLOs from API latency budgets, AS contracts, cache policies, revoke requirements, and risk tiers.

| Metric | Example initial target | How to verify |
| --- | --- | --- |
| AS introspection p95 | Under 150 ms | Histogram by resource/region |
| AS introspection p99 | Under 400 ms | Histogram and dependency traces |
| Logical token resolution p95 | Under 100 ms on cache hit; per AS budget on miss | Split L1/L2/AS sources |
| AS caller-auth failures | Zero in normal state | Dedicated counter after rotation |
| Revocation commit-to-last-acceptance | Per approved risk budget, e.g., max 30 seconds | Synthetic lifecycle per region |
| Wrong-audience synthetic acceptance | Zero | Negative probes, release gates |
| Forbidden-scope synthetic acceptance | Zero | Negative probes, release gates |
| Telemetry export errors | Below set operational budget | Exporter/collector metrics |

Numbers above are only illustrative starting points for discussion. For payment or critical identity systems, revoke budgets may need to be substantially lower; less sensitive systems may tolerate different budgets if threat models and policies allow. Never alter cache TTL just to hit p95 if doing so violates revocation freshness.

## 36. Runbook: AS introspection slow or unavailable

### Step 1 — Determine scope

- Resource/RS, region, pod cohort, release, and policy version.
- AS cluster/endpoint and DNS/TLS/connect/read timeout errors.
- Cache hit/miss/fallback ratios.
- HTTP status classes and retry attempts.

### Step 2 — Separate invalid tokens from dependency failures

- AS HTTP 200 active false is an inactive token.
- AS HTTP 401/403 likely indicates wrong RS caller credentials/registration.
- AS timeouts/5xx/429 mean dependency unavailable/overloaded.
- Malformed JSON is a contract/serialization error.

Never lump these outcomes into one token-invalid counter. Never negative-cache caller-auth failures, timeouts, or malformed responses as though the AS confirmed the token inactive.

### Step 3 — Shed load without weakening security

- Check bounded retries, exponential backoff/jitter, and deadlines.
- Check connection pools, pending acquires, DNS/TLS, and AS saturation.
- Use still-fresh cached evidence only within approved policy limits.
- Never serve stale positives indefinitely when circuit breakers open.
- Never disable hostname/certificate validation.
- Never fall back to authenticated guests or permitAll.

### Step 4 — Recover and verify

- Confirm AS caller authentication/TLS from every region.
- Run positive/negative synthetic probes.
- Check AS attempts, p95/p99, circuit states, and cache freshness.
- Document incident timeline, root cause, owners, and corrective actions.

## 37. Runbook: revocation freshness exceeds SLO

1. Obtain revoke commit timestamp from the AS/authoritative event source.
2. Identify the last region/pod still accepting the synthetic token.
3. Isolate L1/L2 hits, remaining TTL, invalidation lag, AS replica lag, and in-flight requests.
4. Check whether positive caches suffered sliding TTL resets or late fills after revocation.
5. Per policy, invalidate caches, lower TTLs, or force re-introspection; avoid unplanned shared cache flushes that could overload the AS.
6. If the revoke ledger is a mandatory dependency and its state is untrusted, fail closed or switch to an approved alternate authority.
7. Re-run probes across all regions and record polling intervals/uncertainty.
8. Close only when revoke lag returns within budget and stale acceptances cease.

**Never count timeouts as denials.** If a probe cannot reach an RS, the result is inconclusive; another observation channel or probe recovery is needed before concluding.

## 38. Runbook: token/secret detected in telemetry

This is a privacy/security incident:

1. Identify data sources, collectors, indices, trace backends, dashboards, and timeframes.
2. Restrict read access to affected logs/traces; never copy raw credentials into tickets.
3. Identify exposed data types: access tokens, Basic credentials, client secrets, PII, DPoP proofs, session cookies.
4. If bearer tokens/credentials could be abused, coordinate with AS owners to revoke tokens/rotate credentials per incident policy.
5. Locate copies in downstream sinks, backups, exports, and alert payloads.
6. Execute retention/deletion/containment per organizational procedures; preserve required audit evidence.
7. Add redaction at source/SDK before exporters; do not merely mask dashboard UI views.
8. Run canary-secret scans and regression tests across logs, traces, exceptions, proxy access logs, and support tooling.
9. Verify no raw credentials remain in new telemetry; record owners and follow-ups.

Do not reprint the exposed token to “prove” the incident. Use event IDs, sources, timestamps, and secret version references.

## 39. Matrix of 40 observability test cases

Every case should record fixture ID, release/region, expected signal, actual signal, decision, and side effects. Never use raw tokens/secrets as test evidence.

| ID | Scenario | Mandatory outcome |
| --- | --- | --- |
| **OBS-01** | Active token from AS | Active resolution counted exactly once |
| **OBS-02** | Inactive token | Outcome inactive, no principal created |
| **OBS-03** | Wrong audience | Reason wrong_audience, no claims logged |
| **OBS-04** | Missing scope | Authorization deny, separated from inactive token |
| **OBS-05** | Expired token | Expired outcome per policy |
| **OBS-06** | AS caller HTTP 401 | Caller-auth error, not token-inactive |
| **OBS-07** | AS caller HTTP 403 | Separate caller authorization error |
| **OBS-08** | AS timeout | Dependency error, fail closed |
| **OBS-09** | AS HTTP 429 | Rate-limit outcome, bounded retries |
| **OBS-10** | AS HTTP 5xx | Dependency error and alert |
| **OBS-11** | Malformed introspection JSON | Invalid response, no principal |
| **OBS-12** | L1 cache hit | Source l1, no AS attempt counted |
| **OBS-13** | L2 cache hit | Source l2, L2 lookup metric incremented |
| **OBS-14** | Cache miss | AS attempt recorded separately |
| **OBS-15** | Cache expired | Expired lookup, no usable hit |
| **OBS-16** | Cache backend error, AS fallback succeeds | Cache degradation + auth success |
| **OBS-17** | Required revoke ledger unavailable | Verification unavailable, fail closed |
| **OBS-18** | Cache key wrong resource context | Invalid-context outcome/security alert |
| **OBS-19** | Late positive cache write after revoke | Stale positive not resurrected |
| **OBS-20** | Sliding TTL reset | Test detects breach of absolute deadline |
| **OBS-21** | Revoke synthetic token | Commit-to-last-acceptance measured |
| **OBS-22** | Revoke probe timeout | Inconclusive, not counted as denied |
| **OBS-23** | Probe all regions | Per-region/resource coverage |
| **OBS-24** | Wrong-audience synthetic accepted | Critical alert/release gate fails |
| **OBS-25** | Broad-scope synthetic accepted | Critical alert/release gate fails |
| **OBS-26** | Metric label contains raw token | Redaction/cardinality test fails |
| **OBS-27** | Metric label contains subject/tenant | Privacy/cardinality test fails |
| **OBS-28** | Trace auto-captures Authorization header | Redaction test fails |
| **OBS-29** | Trace captures introspection body | Redaction test fails |
| **OBS-30** | Exception message contains credential | Log/trace redaction test fails |
| **OBS-31** | Client sends overly long Correlation ID | Validated/normalized at trust boundary |
| **OBS-32** | Baggage contains PII/token | Stripped/rejected before propagation |
| **OBS-33** | Security audit issuance event | Durable record matching schema |
| **OBS-34** | Security audit revoke event | Actor/action/time/policy version present |
| **OBS-35** | Audit sink unavailable | Durable outbox/alert per contract |
| **OBS-36** | Metrics exporter unavailable | Auth flow does not fail open; export errors measured |
| **OBS-37** | Prometheus scrape gap | Dashboard shows no-data, not false green |
| **OBS-38** | High-cardinality attack traffic | Label cardinality bounded, logs rate-limited |
| **OBS-39** | Spring raw Bearer request | Trace passes through actual SecurityFilterChain/introspector |
| **OBS-40** | Denied mutation | No DB/outbox/payment/queue side effects |

## 40. Checklist for designing and implementing observability

- [ ] Specific operational questions exist for every metric/log/trace/audit event.
- [ ] Threat model mapped to token, audience, scope, cache, revocation, and dependency signals.
- [ ] Logical resolutions separated from physical AS HTTP attempts.
- [ ] Separate outcomes exist for inactive, expired, wrong audience, missing scope, caller-auth errors, timeouts, and malformed responses.
- [ ] Metrics have types, units, owners, increment points, and bounded labels.
- [ ] No tokens, fingerprints, subjects, emails, tenant IDs, trace IDs, or arbitrary exceptions in metric labels.
- [ ] Structured logs use reason enums and route templates.
- [ ] Never log Authorization headers, Basic headers, introspection bodies, or raw claims.
- [ ] Traces include AS/cache/policy spans without credentials/PII/proofs.
- [ ] Correlation IDs/trace contexts are validated at trust boundaries and never used as identity.
- [ ] Security audits are separated from application logs, with integrity/access/retention.
- [ ] Mandatory audit events are never sampled.
- [ ] Log sampling/rate limiting does not hide critical security events.
- [ ] Spring Boot Actuator/Prometheus are exposed only on protected management boundaries.
- [ ] Instrumentation wraps the exact introspector attached to the real SecurityFilterChain.
- [ ] Cache metrics distinguish hit/miss/expired/invalid/error.
- [ ] Revocation freshness is measured via synthetic lifecycles and trusted commit timestamps.
- [ ] Probe timeouts are treated as inconclusive.
- [ ] SLOs separate availability, latency, revoke freshness, and policy correctness.
- [ ] Dashboards cover security correctness, auth paths, cache/revoke, dependencies, and privacy panels.
- [ ] Alerts have severities, owners, runbooks, and escalation.
- [ ] Telemetry exporter failures never cause token validation to fail open.
- [ ] Audit sinks have durable delivery contracts.
- [ ] Redaction tests run across log, trace, proxy, and exception paths.
- [ ] Retention, encryption, RBAC, and access audits are defined by data class.
- [ ] Positive/negative, cross-region, cache, AS outage, and no-side-effect tests exist.

## 41. Self-check questions

1. Why is an HTTP 2xx/4xx/5xx dashboard insufficient for opaque token security?
2. How do metrics, logs, traces, security audits, and synthetic probes differ?
3. Why must logical resolutions and physical AS attempts be counted separately?
4. How does AS HTTP 401 differ from AS introspection returning active false?
5. Why is missing scope an authorization denial rather than an invalid token?
6. Why not put raw tokens or token fingerprints into metric labels?
7. Which labels should be bounded?
8. Why not record full introspection responses in traces?
9. Can a Correlation ID be used as identity?
10. Why should security audits not rely on sampled traces?
11. How do you measure cache hit rate with the right denominator?
12. Why must cache errors be separated from cache misses?
13. Which timestamps are needed to measure revocation freshness?
14. Why must probe timeouts not be counted as denials?
15. How do scope-change freshness and revocation freshness differ?
16. Why do Actuator endpoints need a dedicated management boundary?
17. How do liveness, readiness, and synthetic auth probes differ?
18. Why should an AS outage not restart all pods?
19. How do you instrument the right OpaqueTokenIntrospector in Spring Security?
20. Why is inbound trace baggage not a security context?
21. When should tail sampling be used?
22. Which metric helps detect wrong RS caller credentials after rotation?
23. Why is wrong-audience synthetic acceptance a security invariant?
24. When might an unavailable audit sink block business operations?
25. How should you respond when tokens/secrets appear in logs?
26. Why should you not hash tokens and log fingerprints?
27. Which metrics help detect retry amplification?
28. How do you separate synthetic probes from production traffic?
29. Why can an auth-success-ratio SLO create perverse incentives?
30. When is high-assurance observability needed?

## 42. Takeaways and references

**Designing observability starts from security decisions and operational questions.** Use metrics to track trends/SLOs, traces to see dependency paths, structured logs to record reasons, audit stores to preserve action evidence, and synthetic probes to verify end-to-end behavior. Separate AS caller failures from inactive tokens; separate cache hits from AS attempts; measure revoke freshness instead of inferring from TTL; protect tokens/secrets/PII at the source before exporters. **Never let telemetry outages cause authorization to fail open, and never let telemetry become a store for bearer credentials.**

**Standards and technical references:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9110 — *HTTP Semantics*: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Authorization Architecture*: https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html
- Spring Boot — *Actuator Endpoints*: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- Spring Boot — *Actuator Metrics*: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Micrometer — *Meters and Registries*: https://docs.micrometer.io/micrometer/reference/concepts/registry.html
- Micrometer — *Timers*: https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- Prometheus — *Query Functions*: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — *Histograms and Summaries*: https://prometheus.io/docs/practices/histograms/
- OpenTelemetry — *Semantic Conventions for HTTP*: https://opentelemetry.io/docs/specs/semconv/http/
- OpenTelemetry — *Sampling*: https://opentelemetry.io/docs/concepts/sampling/
- OpenTelemetry — *Context Propagation*: https://opentelemetry.io/docs/concepts/context-propagation/
- JUnit 5 — *User Guide*: https://docs.junit.org/current/user-guide/
