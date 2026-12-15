# Client Dashboards: Per-Client Monitoring of HMAC Authentication

## 1. Objectives and Context

The **Client Dashboards** lesson belongs to the **Monitoring** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. In this module, clients sign HTTP requests using HMAC with a **shared secret**. Gateways or backends use a **canonical request** contract (method, URI, headers, and/or body) to verify signatures, check **timestamps/nonces** against replay, manage **key rotation**, monitor proxies/gateways, and separate **authentication** from **authorization**.

When a system serves many partner clients, high request volume, and multiple gateway/backend instances, looking only at total HTTP 401s cannot answer: which client is failing, which change triggered the errors, whether it is clock skew or canonical mismatch, how far key migration has progressed, or whether the nonce-checking infrastructure is causing false rejections. **Client dashboards** convert these signals into meaningful, actionable metrics with clear boundaries around identity and sensitive data.

After this lesson, learners will be able to:

- Identify **dashboard audiences**: operations teams authorized to monitor multiple clients and clients viewing their own telemetry.
- Design metrics for HMAC authentication, nonce replays, clock skew, key rotation, authorization errors, latency, and gateway/backend faults.
- Distinguish events with **verified identity**, **only request-claimed key ID**, and **unattributable** events to avoid misreporting or letting attackers manipulate dashboards.
- Define controlled per-client aggregation and querying without putting millions of client IDs, nonces, or request IDs directly into metric labels.
- Architect the data pipeline from verifier → metrics/event pipeline → aggregate store → dashboards and alerts.
- Test metric accuracy, per-tenant access control, multi-hop behavior, and infrastructure failure scenarios.

## 2. Which Decisions Do Dashboards Serve?

Before picking charts, understand **who uses the metrics and what actions they take**.

| User | Common Questions | Data Access |
|---|---|---|
| Client/partner integration owner | Are my HMAC requests working? When should I switch keys? | Only data belonging to clients/tenants they are authorized for |
| Integration support team | Does the client have signing errors, clock drift, or proxy issues? | Scope of assigned support clients |
| Security/SRE | Are there attack patterns, nonce replays, key compromises, Redis downtime, or stale credential caches? | Internal data per RBAC, audit, and security policies |
| API/backend owner | How do verify latency, 401s, 403s, and 5xxs affect routes? | Metrics by service, route template, and access permissions |

**Two dashboard types are not necessarily identical:**

1. **Client self-service dashboard** shows only metrics reliably attributed to that client, viewable credential statuses, disclosable API outcomes, and a limited set of support request IDs. It does not expose other clients' key lists, expected MACs, raw bodies, third-party IPs, or detailed reasons that could form an oracle.
2. **Internal operations dashboard** may additionally show `invalid_mac`, `unknown_key`, `claimed_revoked_key`, node health, gateway/proxy locations, propagation lag, and suspected attacks. Such data requires proper authorization, retention, and access logs.

For unauthenticated HMAC failures, it is vital **never to treat the sender-claimed `X-Key-Id` as proof that the sender belongs to that client**. Attackers can deliberately flood invalid-signature requests bearing a partner's key ID to pollute dashboards.

## 3. Tracking Model for an HMAC Request

In gateway architectures, a request can pass through two distinct verifications:

```mermaid
flowchart LR
    A["Client: signs request"] --> B["Gateway ingress: verify client HMAC"]
    B --> C["Gateway rewrite / route"]
    C --> D["Gateway re-signs with internal key"]
    D --> E["Backend: verify gateway HMAC"]
    E --> F["Authorization"]
    F --> G["Business handler"]
    B --> H["Auth decision events"]
    E --> H
    F --> H
    G --> I["HTTP outcome / latency"]
    H --> J["Event stream and metrics"]
    I --> J
    J --> K["Aggregates per client / per hop"]
    K --> L["Dashboards and alerts"]
```

One request can emit multiple **per-hop events**, yet there is only **one request entering the system at ingress**. Never sum verifications at the gateway and backend to report "total client requests," as that double-counts.

Example:

- Ingress gateway verifies client `partner-a` → `AUTH_SUCCESS` on hop `client-to-gateway`.
- Backend verifies the signature created by the gateway → `AUTH_SUCCESS` on hop `gateway-to-backend`. This authenticates the **gateway**, not a second client signature.
- Backend determines the client cannot modify another tenant's order → `AUTHORIZATION_DENIED` / HTTP 403.

If a dashboard naively sums every `AUTH_SUCCESS`, it reports **two successes** for one client request. Separate the measurement layers:

| Measurement Layer | Unit of Count | Example |
|---|---|---|
| **Ingress request** | One HTTP attempt reaching the defined entry point | 1 request from client to gateway |
| **Authentication decision** | One verification decision at one hop | Gateway verifies client; backend verifies gateway |
| **Authorization decision** | One permission decision on a resource | Allow / deny order update |
| **Business operation** | One executed business action or idempotency-deduplicated attempt | One payment created |
| **Outbound attempt** | One actual dispatch from gateway to backend, including retries | Attempt 1 timed out; attempt 2 re-signed |

Dashboards must state the **unit of count and hop scope** on every chart.

## 4. Three Levels of Identity Attribution

This is the single most important design decision when building per-client dashboards.

### 4.1. `UNATTRIBUTED`: Sender Not Proven

Requests missing a key ID, referencing a nonexistent key, or failing the MAC check. `X-Key-Id`, `X-Tenant-Id`, IP, and User-Agent can all be spoofed by the sender. Systems may record them in secure logs for investigation, yet **must never attach them to a real client's metrics** or count them as errors caused by that client on a self-service dashboard.

### 4.2. `MAC_VERIFIED_CREDENTIAL`: MAC Proven for a Credential

The server verified the MAC with a specific credential's secret, yet may **not have completed authentication** because the timestamp was stale or the nonce was already used. Attempts tied to that credential can be counted for its owner—for example, **replays observed against this credential**. However, a replayed request may be sent by someone who captured an old request; it cannot prove the legitimate client resent it.

Note: exact validation ordering matters. If the verifier rejects timestamps **before computing the MAC**, the event only has a claimed key; never label it `MAC_VERIFIED_CREDENTIAL`. Dashboards must only display verified causes rather than "upgrading" identity after rejection.

### 4.3. `AUTHENTICATED_CLIENT`: All Checks Completed

Active key, valid canonical/body digest/MAC, timestamp in window, atomic nonce claim succeeded; principal built from trusted credential/tenant/scope. Only from here onward are **authenticated client** metrics—such as successful authentications, authorization denials, or route usage—meaningful.

| Attribution Level | Condition | Safe to Attribute Errors to Client? |
|---|---|---|
| `UNATTRIBUTED` | Lacks valid MAC proof | No; viewed from internal security perspective |
| `MAC_VERIFIED_CREDENTIAL` | Valid MAC, though freshness/replay may fail | Can show by credential labeled "associated attempts," without claiming actor identity |
| `AUTHENTICATED_CLIENT` | All checks passed and principal created | Yes; scoped to authenticated owner and view permissions |

If a credential was revoked, verifiers normally reject **before creating a principal**. A request sending a revoked key ID is merely a **claimed key**, unless additional evidence verification exists. Never log an unauthenticated request as "client X used a revoked key."

### 4.4. Explicit Attribution Event Samples

Example successful authentication event at ingress:

```json
{
  "schemaVersion": 1,
  "eventId": "ev-98c1",
  "requestId": "req-7af0",
  "observedAt": "2026-11-28T04:00:15.250Z",
  "hop": "client-to-gateway",
  "routeTemplate": "/partner/orders/{id}",
  "attribution": "AUTHENTICATED_CLIENT",
  "verifiedClientId": "partner-a",
  "verifiedTenantId": "tenant-a",
  "verifiedCredentialRef": "cred-072",
  "decision": "AUTH_SUCCESS",
  "internalReason": "ok",
  "credentialVersion": 12,
  "latencyMs": 7
}
```

Example MAC failure, **without** self-attributing a client:

```json
{
  "schemaVersion": 1,
  "eventId": "ev-98c2",
  "requestId": "req-7af1",
  "observedAt": "2026-11-28T04:00:16.120Z",
  "hop": "client-to-gateway",
  "routeTemplate": "/partner/orders/{id}",
  "attribution": "UNATTRIBUTED",
  "verifiedClientId": null,
  "verifiedTenantId": null,
  "verifiedCredentialRef": null,
  "decision": "AUTH_FAILURE",
  "internalReason": "invalid_mac",
  "httpStatus": 401
}
```

Never put shared secrets, raw signatures, expected HMACs, full canonical requests, or sensitive bodies into events. If analyzing sender-claimed key IDs is needed, use a dedicated restricted-access `claimedKeyRef` field with length/format controls; **never mix it with `verifiedCredentialRef`**.

## 5. Selecting Actionable Indicators

### 5.1. Authentication Status

| KPI / Chart | Definition | How to Read |
|---|---|---|
| Ingress request attempts | Edge attempts over time | Total system load; includes unauthenticated traffic |
| Auth success count/rate | Successful verifications and ratio over published denominator | Health of the HMAC layer; pick the right hop |
| Auth failure by reason | `missing_credentials`, `invalid_mac`, `timestamp_outside_window`, `nonce_replay`... | Spot integration bugs or attack signals |
| Authentication dependency errors | Redis nonce store, secret/credential lookup timeouts | Infrastructure failures, typically 503/5xx; do not label as invalid signature |
| 401 by route template and hop | Public 401 responses; not all 401s share one cause | Detect incidents after deploys or route changes |
| Authorization denied | 403 count after valid HMAC | Distinct from invalid signature; relates to scopes/tenants/resources |
| Rate limiting | 429 by verified route/client or ingress policy | Indicates quotas/abuse protection, not bad signatures |

Formulas must be documented explicitly. For example, **success rate on the client→gateway hop**:

```text
auth_success_rate =
  AUTH_SUCCESS /
  (AUTH_SUCCESS + AUTH_FAILURE + AUTH_DEPENDENCY_ERROR)
```

This formula applies only if all three groups are recorded **exactly once per verification attempt** and cover all evaluated attempts. State whether requests blocked by body limits/rate limits **before the verifier runs** enter the denominator. Never let 403 authorization results alter `AUTH_SUCCESS`: HMAC may have succeeded while authorization denied access.

Similarly, **authentication service availability** should be defined separately so client signature errors are never mistaken for server downtime:

```text
auth_dependency_availability =
  (eligible_verify_attempts - dependency_failures) /
  eligible_verify_attempts
```

This is a scoped illustrative indicator: `eligible_verify_attempts` are attempts reaching verification steps requiring dependencies; define exact dependencies and counting points. Never count invalid client signatures as service downtime.

### 5.2. Anti-Replay and Time

**Nonce replay rate** can climb due to buggy client retries (resending the exact same request and nonce), asynchronous nonce store issues, or third-party replays. Replay counts **alone do not prove an attack**.

**Timestamp rejection rate** can rise after client runtime changes, node clock drift, confusing epoch milliseconds with seconds, or overly tight skew thresholds. When plotting clock skew, separate:

- `rawTimestampDifference`, which is untrusted data if the MAC has not passed.
- `verifiedTimestampDifference`, which carries stronger investigative value once the MAC is verified. Record only as **safe buckets/summaries** (e.g., `<-5m`, `-5m..-1m`, `±1m`, `1m..5m`, `>5m`); avoid exact values if they could leak timing/device details.

If the server validates timestamps before MAC checks for optimization, charts must not blindly attribute all timestamp rejections to a client via `X-Key-Id`. Either verify the MAC prior to attribution if cost and threat model allow, or display only aggregate **unattributed timestamp rejects** on operations dashboards.

### 5.3. Key Rotation and Revocation

| KPI | Meaning | Alert / Response |
|---|---|---|
| Active credential versions | Eligible key IDs per authorized registry | Spot missing new keys / track lifecycle |
| Verified traffic by key version | Share of verified requests using old/new keys | Monitor client migration progress |
| Last verified use of old key | Last valid MAC + successful auth with old key | Decide when safe to revoke per policy |
| Time to adoption | Elapsed time from new key activation until valid traffic uses it | Assist integration if lagging |
| Revocation propagation lag | Commit of revocation until verifiers enforce that state version | Detect stale caches, un-updated gateways |
| Success using stale credential state | Investigative signal when verifier succeeds with old state | High-priority security alert |

Separate **credential key ID** from **rotation group/client**. When a client holds multiple active keys during cutover, new-key adoption share can be:

```text
new_key_share =
  successful_ingress_verifications_with_new_key /
  successful_ingress_verifications_with_old_or_new_key
```

The denominator must exclude internal gateway-key traffic and unauthenticated requests. **Last verified use** does not guarantee clients deleted the old secret everywhere; confirm migration schedules and fallbacks before revoking. Revoked keys must never be accepted merely because a MAC still matches.

### 5.4. Verification Performance and Business Impact

Separate:

- **Verification latency:** time spent looking up credentials, checking canonical/body digest/MAC, and claiming nonces. Measured from verification start to auth decision, excluding waiting on the final API response.
- **Dependency latency:** Redis, credential cache/DB, KMS, or vault where present; isolated for diagnosis.
- **End-to-end request latency:** from gateway ingress to HTTP response; includes routing, authz, and business logic.
- **Business success/error:** post-auth API 2xx/4xx/5xx; never roll business handler 500s into "HMAC failure."

Use histograms for P50/P95/P99 **given sufficient sample counts**; never average per-instance P95s to represent cluster-wide P95. Dashboards must display sample counts and calculation windows to prevent drawing conclusions from 1–2 stray requests.

## 6. Recommended Dashboard Layout

A per-client dashboard should answer: **What is wrong? When did it start? What is the scope? What should we do next?**

```text
┌──────────────────────────────────────────────────────────────────┐
│ Client dashboard: partner-a                                      │
│ Range: Last 24h  | Time zone: UTC+7 | Ingress only               │
├─────────────────────┬─────────────────────┬──────────────────────┤
│ HMAC verified       │ Auth failures       │ Dependency errors    │
│ Count / rate        │ By reason           │ 503 and latency      │
├─────────────────────┴─────────────────────┴──────────────────────┤
│ Timeline: auth success / 401 / 403 / 429 / 5xx per minute        │
├───────────────────────────────┬──────────────────────────────────┤
│ Rotation old/new share        │ Clock skew / nonce replay trend  │
├───────────────────────────────┴──────────────────────────────────┤
│ Route breakdown / P95 verify latency / gateway release markers   │
├──────────────────────────────────────────────────────────────────┤
│ Support request IDs + permitted credential status                │
└──────────────────────────────────────────────────────────────────┘
```

This is a text wireframe; sample figures in this lesson are **assumed for practice**, not live system data.

### 6.1. Overview Components

**KPI cards:** show absolute counts, denominators/rates where applicable, time range, hop, and attribution level. For example, "HMAC success (client→gateway, authenticated)" is far clearer than "Success."

**Time-series charts:** stack outcome groups or plot separate lines. Allow toggling markers for gateway deploys, client SDK version changes, route updates, key rotations/revocations, and Redis incidents. Temporal correlation gives leads without proving causation.

**Route table:** use route **templates**, such as `/partner/orders/{id}`. Never display raw URIs containing user IDs, query tokens, or personal data as labels/rows on general dashboards.

**Credential panel:** restricted to authorized viewers; displays controlled `keyId`, `ACTIVE`/`REVOKED` status, planned rotation time, and last valid traffic timestamp. Never show shared secrets, expected MACs, or raw bodies.

**Action panel:** clock-skew warnings, links to signing docs, rotation request workflows, and support request IDs. A chart should never trigger automatic key revocation from a single 401 or replay; revocation requires its own policy and audit trail.

### 6.2. Filters Must Have Clear Semantics

Support filtering by:

| Filter | Rule |
|---|---|
| Time range | Show display timezone; store UTC timestamps; support 1h/24h/7d comparisons |
| Client / tenant | Restricted server-side to viewer's identity |
| Hop | `client-to-gateway` or `gateway-to-backend`; never summed by default |
| Route | Server-defined route template |
| Outcome | `auth_success`, `auth_failure`, `dependency_error`, `authorization_denied`... |
| Key version | Only for users authorized to view their own credentials |
| Gateway release / region | Only when scope is disclosable and sample size is sufficient |

"Compare previous period" must compare equal-length intervals with matching timezone, hop, attribution, and measurement semantics. If a release changes instrumentation logic, mark a **metric definition change annotation** or notice to avoid mistaking it for a traffic spike.

## 7. Data Architecture Design: System-Wide Metrics, Per-Client Events

A practical operational rule: **low-cardinality labeled metrics** for overall system health; **access-controlled per-client events/aggregates** for granular analysis.

```mermaid
flowchart LR
    V["HMAC verifier"] --> M["Micrometer/OpenTelemetry metrics"]
    V --> E["Structured security decision events"]
    M --> P["Prometheus-compatible TSDB"]
    E --> Q["Event bus / durable queue"]
    Q --> D["Protected event store"]
    D --> A["Per-client materialized aggregates"]
    P --> S["SRE dashboards / alerts"]
    A --> C["Authorized client dashboard API"]
    C --> U["Client self-service UI"]
```

**Why not make `clientId` a label on every metric?**

Imagine 100,000 clients × 20 routes × 8 reasons × 3 hops × 10 status/region combinations. Time-series counts explode, exhausting memory and slowing queries; moreover, client IDs can contain sensitive info. `nonce`, `signature`, `requestId`, and raw paths/queries have cardinality near request count and must **never** become metric tags.

A small system with a fixed, strictly bounded client set can use client labels under policy, provided cardinality budgets are measured and alerted. The general architecture in this lesson **keeps `clientId` out of Prometheus metrics**.

### 7.1. Permitted Metric Dimensions

Example finite label set:

```text
hmac_auth_decisions_total{
  hop="client_to_gateway",
  outcome="success|failure|dependency_error",
  reason="ok|missing_credentials|invalid_mac|timestamp_window|nonce_replay|unknown_key|registry_unavailable|nonce_store_unavailable",
  route="/partner/orders/{id}",
  region="ap-southeast"
}

hmac_verify_duration_seconds_bucket{
  hop="client_to_gateway",
  route="/partner/orders/{id}",
  le="..."
}

hmac_nonce_store_operations_total{
  result="claimed|replayed|error",
  hop="client_to_gateway"
}

hmac_revocation_propagation_seconds_bucket{
  credential_kind="client|gateway",
  hop="client_to_gateway",
  le="..."
}
```

These are **illustrative names and labels**; Prometheus applies standardized names from instruments. Restrict `route` to declared route templates, never converting raw failing paths into labels. For errors occurring before routing, use `route="unmatched"` or another safe bucket.

### 7.2. Java/Micrometer: Recording Outcomes Exactly Once

Simple instrumentation sitting at the **final verifier decision point**:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.Set;

enum AuthOutcome { SUCCESS, FAILURE, DEPENDENCY_ERROR }

record AuthObservation(
        String hop,
        String routeTemplate,
        AuthOutcome outcome,
        String reason,
        Duration verifyDuration) {}

final class HmacAuthMetrics {
    private static final Set<String> SAFE_REASONS = Set.of(
            "ok",
            "missing_credentials",
            "invalid_mac",
            "timestamp_window",
            "nonce_replay",
            "unknown_key",
            "registry_unavailable",
            "nonce_store_unavailable",
            "other");

    private final MeterRegistry registry;

    HmacAuthMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void record(AuthObservation observation) {
        // Only route templates/hops allowlisted in application config.
        String route = allowedRoute(observation.routeTemplate());
        String hop = allowedHop(observation.hop());
        String reason = SAFE_REASONS.contains(observation.reason())
                ? observation.reason()
                : "other";

        Counter.builder("hmac.auth.decisions")
                .tag("hop", hop)
                .tag("route", route)
                .tag("outcome", observation.outcome().name().toLowerCase())
                .tag("reason", reason)
                .register(registry)
                .increment();

        Timer.builder("hmac.verify.duration")
                .tag("hop", hop)
                .tag("route", route)
                .register(registry)
                .record(observation.verifyDuration());
    }

    private String allowedRoute(String route) {
        // Minimal example: use configured route set in production.
        return "/partner/orders/{id}".equals(route)
                ? route : "other";
    }

    private String allowedHop(String hop) {
        return "client_to_gateway".equals(hop)
                || "gateway_to_backend".equals(hop)
                ? hop : "other";
    }
}
```

This code focuses on **counting and verification duration**, not the entire HMAC verifier. The counter must be called **exactly once per completed authentication decision**; never record both on the verify-success branch and a second time in a global error handler. When a request cancels before a verdict, record `cancelled`/`incomplete` under a separate contract; never treat it as invalid MAC.

To support percentile queries with histograms, configure `Timer` distribution settings (e.g., enabling histograms or SLO buckets per platform). In WebFlux, place instrumentation inside the pipeline using `doOnSuccess`/`doOnError`/`doFinally` with explicit state tracking; never call `block()` or manual `subscribe()`, and avoid emitting duplicate events on retries/resubscribes when measuring per outbound attempt.

### 7.3. PromQL: System-Wide View

PromQL examples using standardized names, assuming the exporter emits the corresponding metrics:

```promql
# Ingress auth failure rate over 5 minutes across all routes.
sum(rate(hmac_auth_decisions_total{
  hop="client_to_gateway",outcome="failure"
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
# P95 ingress verification duration across all instances/routes.
histogram_quantile(
  0.95,
  sum by (le) (
    rate(hmac_verify_duration_seconds_bucket{
      hop="client_to_gateway"
    }[5m])
  )
)
```

```promql
# Rate of authentication dependency errors.
sum(rate(hmac_auth_decisions_total{
  outcome="dependency_error",hop="client_to_gateway"
}[5m]))
```

These are **system/hop-level queries**. Never "solve" per-client visibility by adding `clientId` to every metric and hoping Grafana RBAC alone suffices; self-service dashboards require enforcement in the **data query API** and storage model from the ground up.

## 8. Event Store and Per-Client Aggregation Tables

A solid approach for per-client analytics is a tightly access-controlled event table paired with time-bucketed aggregates. Events should include:

| Field | Purpose | Control |
|---|---|---|
| `eventId` | Dedup, at-least-once delivery checks | Generated by trusted system |
| `requestId` | Correlate one ingress request | Not an authentication token |
| `observedAt` | Time-window ordering | UTC, with late-event handling |
| `hop` | Avoid conflating gateway/backend | Enum |
| `routeTemplate` | Per-API drilldown | Allowlist |
| `attribution` | Trust level of attribution | Enum from verifier |
| `credentialOwnerClientId` | Per-client aggregation once MAC is valid | Never taken from request headers |
| `verifiedClientId` | Principal upon full auth completion | Nullable |
| `tenantId` | Data access boundary | From trusted registry |
| `credentialRef` / `credentialVersion` | Rotation and auditing | Access-controlled |
| `decision`, `reason` | Auth success/failure/dependency | Enum, public vs internal separated |
| `durationMs`, `httpStatus` | Measure latency and response | HTTP response may be recorded in another layer |

If MAC verification has not succeeded, `credentialOwnerClientId` must be **null** in events used for client dashboards. For nonce replays, after a valid MAC, it can link the credential owner even while `verifiedClientId` stays null because authentication failed freshness/replay. Field names should ensure readers never equate "MAC-verified" with "authenticated caller."

### 8.1. SQL Aggregation Over Attributed Data

Assume an internal `hmac_auth_event` table with normalized fields. This PostgreSQL query builds per-minute buckets for **MAC-verified credentials**; unsubstantiated records are excluded from per-client error charts:

```sql
-- Assume auth_event is deduplicated by event_id prior to or during ingest.
-- Client/tenant fields here come from the registry after MAC verification.
SELECT
    date_trunc('minute', observed_at) AS bucket_start_utc,
    credential_owner_client_id AS client_id,
    tenant_id,
    route_template,
    COUNT(*) FILTER (
        WHERE decision = 'AUTH_SUCCESS'
    ) AS auth_success,
    COUNT(*) FILTER (
        WHERE reason = 'NONCE_REPLAY'
    ) AS replay_attempts_with_valid_mac,
    COUNT(*) FILTER (
        WHERE reason = 'TIMESTAMP_WINDOW'
    ) AS timestamp_rejections_with_valid_mac,
    COUNT(*) AS mac_verified_attempts
FROM hmac_auth_event
WHERE hop = 'client_to_gateway'
  AND attribution IN ('MAC_VERIFIED_CREDENTIAL', 'AUTHENTICATED_CLIENT')
  AND credential_owner_client_id IS NOT NULL
  AND observed_at >= :from_utc
  AND observed_at < :to_utc
GROUP BY 1, 2, 3, 4;
```

**Result meaning:** `mac_verified_attempts` includes valid-MAC requests that failed freshness/replay; **never call this total requests actually sent by the client**, because requests replayed by third parties are also included. `AUTH_SUCCESS` counts only completed authentications.

In production, use time-bucketed materialized/aggregate tables or streaming pipelines with dedup/versioning rather than scanning all raw events on every refresh. Handle **late events** and window finalization: the last 5 minutes may still increase when queues lag. Dashboards should display `lastUpdatedAt` and ingest lag.

### 8.2. Dashboard APIs Must Enforce Server-Side Authorization

Never trust a browser-sent `clientId` as an access control boundary. An API may accept parameters like:

```http
GET /dashboard/hmac/clients/partner-a?from=2026-11-27T00:00:00Z&to=2026-11-28T00:00:00Z
Authorization: Bearer <dashboard-access-token>
```

This is a **viewer-facing dashboard API**, separate from the HMAC API partners sign against. Dashboard authentication uses appropriate user/app auth; never use a client's HMAC secret as a dashboard login password. On the server:

1. Authenticate the viewer and look up **allowed client/tenant IDs** from the trusted authorization system.
2. Verify the requested client is in scope; if not, return 403 (or 404 per data-hiding policy).
3. Constrain queries by server-verified `tenant_id` and `client_id`; never filter only on the frontend.
4. Bound time ranges, page sizes, query rates, and drilldowns to prevent data scraping or overload.
5. Mask/exclude under-attributed events; show credential state only if the principal holds key-management permissions.
6. Audit views/exports of sensitive data per policy.

If the DB supports row-level security, use it as defense-in-depth; API authorization checks remain mandatory. Never let users alter the URL `clientId` to read another tenant's data.

## 9. From Charts to Actionable Alerts

A dashboard is only useful when **alert conditions**, recipients, and diagnostic steps are defined. Never set fixed alerts off a single 401 request.

| Alert | Illustrative Condition | Initial Action |
|---|---|---|
| Sudden auth failure spike | 401s exceed baseline by multiple factors plus minimum count | Check SDK releases, proxy rewrites, key rotations, and reason codes |
| Rising nonce replays | Replay rate exceeds threshold with sufficient MAC-verified attempts | Check client retries, nonce generators, replay store, replay signs |
| Rising clock-skew rejections | Many timestamp rejections with verified MACs | Check client/server NTP/clocks, seconds vs. milliseconds, timezones |
| Degrading dependency availability | `nonce_store_unavailable`/`registry_unavailable` climbs | Fix Redis/credential store; verify fail-closed |
| Slow key rotation | Old-key usage share fails to drop near deadline | Notify integration owner, check SDKs still using old key |
| Revocation propagation lag | Some gateways/backends have not applied state version | Inspect event consumers, cache invalidation, freshness guarantees |
| 403s rise after policy change | HMAC success steady, authorization denied climbs | Inspect scope/tenant policies; do not ask clients to rotate secrets |
| Gateway/backend mismatch | Ingress auth succeeds yet backend hop verification fails | Inspect re-signing, audience, URI rewrites, Content-Encoding, body bytes |

Thresholds in the table are examples of **condition patterns**, not universal SLOs. Calibrate to partner traffic, days of week, operating hours, and API criticality.

**Add statistical guardrails:** a client sending two requests where one fails shows a "50% failure rate" yet rarely merits paging. Require at least N attempts in the window and compare to baseline; for low-volume clients, use daily rollups or "last successful verification" rather than noisy percentiles.

### 9.1. Runbook for a 401 Surge

Practical triage order:

1. **Locate the failing hop:** gateway ingress or backend after gateway re-signing? Check `hop` and release markers.
2. **Classify internal reasons:** unknown key, invalid MAC, timestamp window, nonce replay, malformed credential, body digest mismatch. These are internal, not public error codes for clients.
3. **Check blast radius:** all clients or a single client/route/region? If all clients fail immediately after a deploy, prioritize gateway/canonicalization checks.
4. **Compare signing contracts:** method, raw path/query, canonical headers, body digest. Inspect proxy rewrites, percent-encoding normalization, decompression, and JSON whitespace changes.
5. **Check credential lifecycle:** new/old `keyId`, active/revoked status, expiration, and allowed audience.
6. **Check timestamp/nonce:** server clock, skew window, nonce uniqueness, Redis atomic claims, and multi-instance state.
7. **Cross-check infrastructure:** if Redis/KMS fails, responses should typically be 5xx and handled as an availability incident.
8. **Take action:** contact partners with redacted request IDs/stats, roll back bad configs, or restore dependencies; never paste secrets or expected MACs into tickets.

Never assume `401` is always a client bug: proxies can mutate URIs/bodies after a client signs validly. Dedicated audit logs for credential/revocation incidents need higher privilege controls than general dashboards.

## 10. Replays, Retries, and Counting Correctly

Suppose a client sends `POST /partner/payments` with nonce `N1`. The backend succeeds, but the gateway response times out. If the client retries with the **exact same signature and nonce `N1`**, the replay guard rejects with 401. If the client generates a fresh timestamp/nonce and re-signs, the request passes authentication again and creates a **second payment** unless the app enforces a business idempotency key.

Dashboards should keep three metrics distinct:

| Metric | Unit | Meaning |
|---|---|---|
| Authentication attempts | Per verification at a hop | Can rise from retries or replays |
| Business requests | Per ingress attempt reaching business logic | Counted only after passing security |
| Distinct business operations | Per valid idempotency key or business transaction per policy | Tracks real business impact; never inferred from nonces |

For multi-node replay prevention, nonce stores need atomic operations like `SET namespace:keyId:nonce 1 NX EX ttl`. `NX` succeeds once and fails when already present; Redis timeouts must be infrastructure errors, **never automatically treated as replays**.

If dashboards show surging `nonce_replay` right after enabling automatic HTTP retries on a gateway, check whether the gateway re-signs every **outbound attempt** or resends the exact same nonce/signature. Retries on the `gateway→backend` hop must not count as client-originated HMAC retries; label `hop` clearly.

## 11. Securing Dashboards and Pipelines

A security dashboard holds data that could aid attackers if it exposes key states or validation boundaries. Apply these controls:

- **Per-client/tenant RBAC/ABAC:** viewer principals are enforced in backend APIs; support staff see only assigned clients, admins have separated privileges.
- **No secret leaks:** never store/display shared secrets, raw HMAC signatures, expected signatures, full canonical requests, sensitive raw bodies, raw nonces, or KMS internals.
- **Separate internal vs. public data:** reasons like `unknown_key`, `revoked_key`, and `invalid_mac` serve operations, whereas public HMAC responses use generic auth errors.
- **Prevent IDOR:** enforce ownership checks on client ID, credential version, or request ID queries, including exports and deep links.
- **Prevent arbitrary queries:** clients must never supply raw SQL/PromQL or uncontrolled label selectors to read cluster-wide metrics.
- **Rate limits + pagination:** cap filter tables/drilldowns; block pulling all raw logs in one request.
- **Retention and purpose limitation:** retain aggregates longer than raw request events if needed, with explicit limits per policy, sensitivity, and regulations.
- **Untrusted input hygiene:** validate request IDs, URIs/filters, escape rendered outputs, and cap string lengths against log injection and XSS.
- **Access auditing:** log who viewed/exported sensitive data and when, without logging the exported payload itself.

Protect pipeline **integrity**: source events must bind to service identities with publish policies, schema versions, `eventId` deduplication, and consumer lag/drop alerts. If an attacker could inject fake `AUTH_SUCCESS` events, dashboards would report false health.

### 11.1. Sampling and Incomplete Counts

Detailed logs may be sampled to control costs, provided that:

- Raw sampled event counts are never presented as **total** attempts without proper weighting/sampling semantics.
- Anti-replay/security metrics may require **unsampled** counters or durable audits per threat model.
- "Sampled" labels and sample rates are displayed when sampling is active.
- **Zero events** are distinguished from **missing telemetry** caused by disconnects, queue backlogs, or bad permissions.

A dashboard showing "0 auth failures" while the event pipeline is dead creates operational risk. Add health panels for `events_ingest_lag`, `events_dropped_total`, `metrics_scrape_up`, and `lastUpdatedAt`.

## 12. Testing Client Dashboards

Do not merely check that the UI renders charts. Use targeted test data to prove counting, permission scoping, and attribution accuracy.

| Test Case | Expected Result |
|---|---|
| Valid HMAC, fresh nonce, active key | One `AUTH_SUCCESS` at ingress, accurately attributed to client |
| Same request traversing gateway then backend | Two decision events with different `hop`; ingress request count not doubled |
| Bad-MAC request claiming client A's keyId | Does not increment "client A errors" on self-service dashboard |
| Valid MAC but nonce replay | Recorded as `MAC_VERIFIED_CREDENTIAL`; no authenticated actor assigned; 401 per contract |
| Bad timestamp prior to MAC verification | Recorded only as `UNATTRIBUTED`, never fabricating client identity |
| Valid HMAC lacking resource permission | Separate `AUTH_SUCCESS` and `AUTHORIZATION_DENIED`, not changed to invalid MAC |
| Redis/credential store unavailable | `DEPENDENCY_ERROR` rises, public error is appropriate 5xx; key not marked revoked |
| Body digest mismatch from proxy rewrite | Ingress/backend diagnostics per hop; not mistaken for key rotation bug |
| Switching to new key, revoking old key | Verified usage by version matches reality; old key no longer accepted |
| Two gateway instances holding different revoke caches | Internal dashboard spots lag/stale state and tracks propagation SLO |
| Synchronous retry / lost response | Attempts counted separately; business operations not falsely deduplicated by nonce |
| Event bus redelivers same `eventId` | Client aggregates do not double-count |
| Late event arrives after time bucket finalized | Explicit update/watermark rule; neither silently dropped nor double-counted |
| Client A requests Client B's dashboard API | Server rejects even when altering URLs, exports, or filters |
| Client has 2 attempts, 1 failure | Chart displays sample size; alert does not fire on 50% ratio alone |
| Raw URI contains token/dynamic ID | Never becomes a metric label or leaks on dashboards |
| Metrics/event pipeline stops working | Displays stale/unavailable data status, never fake "0 errors" |
| 401 auth response from gateway | Contract challenge and public error preserved; internal reason hidden |
| Continuous random key IDs/client IDs | TSDB cardinality does not grow with untrusted inputs |

### 12.1. Synthetic Data Attribution Test Example

Construct a fixture set:

```text
A1: key=partner-a-k1, MAC valid, timestamp valid, nonce new
    hop=client_to_gateway → AUTH_SUCCESS, AUTHENTICATED_CLIENT A

A2: key=partner-a-k1, MAC invalid
    → AUTH_FAILURE, UNATTRIBUTED (not attached to A)

A3: key=partner-a-k1, MAC valid, nonce replay
    → AUTH_FAILURE, MAC_VERIFIED_CREDENTIAL (associated credential A)

A4: key=partner-b-k1, MAC valid, nonce new
    → AUTH_SUCCESS, AUTHENTICATED_CLIENT B

A5: gateway key MAC invalid on backend hop
    → AUTH_FAILURE at gateway_to_backend, not client HMAC signing error
```

Expected self-service dashboard results for **client A**:

- **Successful ingress authentication:** 1 (`A1`).
- **MAC-verified replay attempts tied to credential A:** 1 (`A3`), annotated that replay actor is unproven.
- **Unverified invalid-MAC requests for A:** no valid count claimed; `A2` appears only on security dashboards under `UNATTRIBUTED`.
- **Backend gateway-key failure:** never attributed as client A's bad HMAC signature, though it may affect A's requests from an availability standpoint.

Outcomes differ if an implementation assigns ownership from `keyId` before verifying MAC; that is an **attribution model bug** that unit/integration tests must catch early.

### 12.2. Acceptance Criteria

A client dashboard meets requirements when it proves:

1. Every widget defines numerator/denominator, hop scope, time range, and attribution level.
2. Metrics never create arbitrary label cardinality from requests; routes use templates.
3. Self-service APIs return only authorized client/tenant data, including exports and drilldowns.
4. Auth, authorization, replay, and infrastructure errors are classified accurately; unused nonces are never guessed when Redis fails.
5. Gateway/backend counts never double-count, and business retries have clear semantics.
6. Dashboards expose stale data, ingest lag, and sample counts; never disguising lost telemetry as "healthy system."
7. Key rotation and revocation report version/propagation stats aligned with policy without exposing secrets.
8. Contract tests catch changes to metric schemas, reason names, or event emission paths.

## 13. Practice Lab

Design a dashboard for a system with three clients: `partner-a`, `partner-b`, and `partner-c`. Clients call `POST /partner/orders` and `GET /partner/orders/{id}`; the gateway verifies HMAC-SHA256 over the canonical request, checks timestamps/nonces, and re-signs requests to the backend. The backend verifies the gateway's HMAC and enforces per-tenant authorization.

**Step 1 — Define events:** design `AuthDecisionEvent` containing `requestId`, `eventId`, `hop`, `routeTemplate`, `attribution`, `verifiedClientId`, `credentialOwnerClientId`, `credentialVersion`, `decision`, `internalReason`, and `durationMs`. Explain when client fields are populated vs. strictly null.

**Step 2 — Instrument:** at the authentication decision point, increment counters once and record latency histograms with finite labels. Publish structured events via a queue to a controlled store. Define deduplication when consumers retry.

**Step 3 — Aggregate:** write a query creating per-minute buckets for `AUTH_SUCCESS`, `MAC_VERIFIED_CREDENTIAL + NONCE_REPLAY`, and new/old key ratios; ensure server-side tenant/client filtering before API responses.

**Step 4 — Visualize:** build KPI rows, 401/403/5xx timelines, route tables, clock-skew/replay panels, rotation status, and pipeline-lag alerts. Annotate hop scope and time window on each chart.

**Step 5 — Simulate incidents:** a client SDK update switches timestamps to milliseconds; a proxy rewrites `%2F` to `/`; Redis nonce store times out; an operator revokes an old key mid-rotation. Observe each scenario in metrics/events, verify alerts, and classify 401/403/5xx statuses.

**Step 6 — Security testing:** send a bad-MAC request claiming client B's key ID from another sender; verify B's dashboard does not record it as B's error. Attempt to access/export another tenant's data and verify no secrets, nonces, signatures, or raw bodies appear in responses.

### Self-Assessment Questions

- Why cannot every request carrying `X-Key-Id: partner-a` be attributed to `partner-a`'s dashboard?
- What does the difference between `MAC_VERIFIED_CREDENTIAL` and `AUTHENTICATED_CLIENT` mean when detecting nonce replays?
- Why does a `401` surge after a gateway deploy not prove client keys were leaked?
- Why should `clientId`, raw URI, and request ID not be tags on all Prometheus counters?
- When the backend verifies an internal gateway key, why should you not add another "client authentication success"?
- Why can a retry with a new nonce pass HMAC yet still require a business idempotency key?
- When is a Redis failure a `503` instead of a `401 nonce replay`?
- How do dashboards prove accuracy when the event bus duplicates or delays deliveries?
- Why does publishing a revocation event not prove every verifier enforces the new state?
- Which metrics is Client A authorized to view, and which additional metrics does a security operator need?

**Expected outcome:** learners build an HMAC monitoring dashboard with clear KPI definitions, no gateway/backend double counting, separated authentication/authorization/infrastructure failures, tracking for nonce replays, clock skew, and key rotation, per-client/tenant data protection, bounded metric cardinality, and trustworthy telemetry for incident triage without exposing shared secrets or sensitive authentication data.
