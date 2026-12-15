# Auditing Gateway Decisions: Recording and Tracing Decisions at the API Gateway

## 1. Objectives and Scope

In multi-service architectures, the **API Gateway** is typically where client requests arrive and security-critical decisions are made: is the token valid, which route may the request enter, are scopes sufficient, should rate limits block it, and may credentials be forwarded downstream? **Auditing gateway decisions** is the process of generating structured evidence of **the decision evaluated and enforced at the gateway**, sufficient to explain later *who or what component requested what, under which policy, whether the gateway allowed or denied it, and why*.

This lesson belongs to the **API gateway** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, tied to trust models and the token lifecycle in OAuth 2.0/OpenID Connect (OIDC). Topics such as JWTs, opaque tokens, access tokens, refresh tokens, issuer validation, claims, scope, audience, issuance, storage, revocation, and preventing token theft or replay all directly affect **producing truthful and secure audit records**. The focus here is **gateway decisions**; final business auditing remains downstream's responsibility.

After this lesson, you will be able to:

1. Distinguish **security audit events**, application logs, access logs, metrics, and distributed traces.
2. Identify when and where to emit audit events for **ALLOW**, **DENY**, and **INDETERMINATE** decisions.
3. Design an audit event schema carrying sufficient evidence without recording access tokens or unnecessary sensitive claims.
4. Correlate events across the gateway, authorization server, and downstream services while preserving trust boundaries.
5. Establish integrity controls, queryability, pipeline reliability, and a test suite for the auditing system.

## 2. What Does Auditing a Decision Mean?

Suppose a client calls `GET /api/orders/123` with a bearer access token. The gateway checks the JWT signature or opaque token status via introspection, matches `iss`, `aud`, expiration, and `scope` against route requirements, and may enforce rate limits. If valid, the gateway lets the request proceed to Orders API; otherwise, the gateway blocks it at the perimeter.

A useful audit record must answer:

| Question | Typical Data | Why It Matters |
| --- | --- | --- |
| **When?** | `occurred_at`, `event_id`, `request_id` | Reconstruct event ordering, spot duplicate requests, and investigate incidents. |
| **Where?** | Gateway instance, environment, route ID, downstream logical service | Know which policy and location handled the request. |
| **Who / from where?** | **Verified** subject, OAuth client ID, verified tenant if needed | Attribute identity on solid evidence. |
| **Doing what?** | HTTP method, route template, mapped action | Identify the requested operation without logging raw paths or sensitive payloads. |
| **What decision?** | `ALLOW`, `DENY`, `INDETERMINATE`; HTTP status; `enforced` | Separate policy evaluation results from enforcement on live traffic. |
| **Based on what?** | Policy ID/version, token-validation outcome, audience/scope check, reason code | Explain the decision against active policies. |
| **Was it forwarded?** | Selected route, dispatch status, downstream response in a separate event | Separate permission to forward from whether upstream actually received and handled the request. |

**Audits differ from ordinary logs** in that audits represent meaningful security events with stable schemas and integrity protection for long-term lookup. A debug line like `JWT invalid` fails to capture the request, route, rejection reason, or applied policy.

| Signal | Primary Purpose | Notes |
| --- | --- | --- |
| **Security audit event** | Evidence of security decisions and who enforced them | Records reason codes, policy version, verified actor, and enforcement outcome; restrict edit/delete access. |
| **Access log** | Track HTTP traffic, latency, response codes | May contain raw URLs, user agents, or IPs; should not serve as complete authorization proof. |
| **Application log** | Troubleshoot implementation bugs | Variable log levels, contains stack traces; must scrub secrets. |
| **Metric** | Count `allow/deny` totals, error rates, latency | Aggregated data; never replaces individual records of critical decisions. |
| **Distributed trace** | Follow requests across services | Trace IDs link audits, yet spans/tags must never contain bearer tokens. |

## 3. Trust Model: Who Decides and Who Records?

In a common architecture:

- **Client** presents an access token; any self-declared identity headers (`X-User-Id`, `X-Roles`, etc.) sent by the client are untrusted input.
- **Authorization Server** issues tokens and may verify opaque tokens via introspection. It maintains its own logs for issuance, refresh, revocation, token exchange, and logins.
- **Gateway** authenticates credentials, enforces route-bound policies, applies rate limits, and decides whether to forward the request. This is where **gateway decision audits** originate.
- **Downstream Resource Server** checks audience, scope, tenant, and permissions on real objects. It emits its own **business/access-decision audits**.
- **Audit collector / SIEM** ingests, stores, and indexes events under strict access control; it must never become a repository of copied credentials.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway (PEP)
    participant V as Token verifier / AS
    participant P as Policy evaluator (PDP)
    participant A as Audit collector
    participant D as Orders API

    C->>G: GET /api/orders/123 + access token
    G->>V: Verify credential / introspection if needed
    V-->>G: Validation outcome and verified claims
    G->>P: Evaluate(route, principal, action, context)
    P-->>G: ALLOW or DENY + reason + policy version
    G->>A: Audit enforced decision (secrets stripped)
    alt ALLOW
        G->>D: Forward request to trusted route
        D->>D: Verify token and permissions on order 123
        D-->>G: Response
        G-->>C: Response
    else DENY / INDETERMINATE
        G-->>C: 401 / 403 / appropriate error code
    end
```

**PEP** (*Policy Enforcement Point*) is where the outcome is enforced; **PDP** (*Policy Decision Point*) is where policies are evaluated. They may coexist inside the gateway or be separate components. If the PDP returns `ALLOW` yet the gateway fails to send the request, never record that downstream succeeded. Conversely, an HTTP `200` from downstream does not replace proof of which policy the gateway evaluated.

## 4. Classifying Decisions and Instrumentation Points

### 4.1. Separating Decision, Enforcement, and Outcome

Audit design should separate three concepts:

1. **Decision:** the evaluator returns `ALLOW`, `DENY`, or `INDETERMINATE` (unable to evaluate reliably, e.g., due to introspection or PDP timeout).
2. **Enforcement:** whether the gateway actually let the request proceed or denied it. When unable to evaluate safely, **deny access by default**; map HTTP status by failure type.
3. **Outcome:** whether downstream received/processed successfully, returned an error, or was never called; this is a transport/request-completion event distinct from the authorization decision.

For example, `ALLOW` + `forward_dispatched=false` + `502` means the gateway permitted per policy while upstream failed. `DENY` + `forward_dispatched=false` + `403` means the gateway actively blocked it. Never collapse both into the same failure category.

| Check Point | When Accepted | When Denied or Indeterminate | Sample Reason Code |
| --- | --- | --- | --- |
| Bearer credential | Valid access token present per config | Missing/malformed syntax, forged token | `MISSING_TOKEN`, `MALFORMED_TOKEN` |
| JWT / opaque token | Issuer, signature/introspection, expiry valid | Expired, revoked, bad signature, introspection error | `TOKEN_EXPIRED`, `TOKEN_INACTIVE`, `TOKEN_INVALID`, `INTROSPECTION_UNAVAILABLE` |
| Audience / token type | Token targets current resource/route | ID token, refresh token, or another API's token used | `WRONG_TOKEN_TYPE`, `INVALID_AUDIENCE` |
| Scope / role / client | Permissions and client match action | Missing scope, disallowed client | `INSUFFICIENT_SCOPE`, `CLIENT_NOT_ALLOWED` |
| Tenant / object context | Verified context satisfies gateway-evaluable policy | Tenant mismatch; record-level rights checked downstream | `TENANT_MISMATCH` |
| Route / rate limit | Route valid and within quota | Route disabled, quota exceeded | `ROUTE_DISABLED`, `RATE_LIMITED` |
| PDP / policy system | Returns trusted decision per policy version | No safe policy, timeout, evaluation error | `POLICY_UNAVAILABLE`, `POLICY_EVALUATION_ERROR` |

`INDETERMINATE` is an **evaluation outcome**, not a state letting the gateway pass the request through. It can map to HTTP `503` when authn/authz subsystems are temporarily unavailable; missing/invalid credentials usually return `401`, missing permissions `403`, and rate limits `429`. HTTP status codes returned to clients need not expose detailed internal reasons.

### 4.2. Recommended Event Types

- `gateway.security_decision.v1`: the authentication/authorization result **actually enforced** at the perimeter, containing `decision`, `reason_code`, `policy_version`, and `enforced`.
- `gateway.upstream_dispatch.v1`: which downstream was attempted, whether dispatch succeeded or hit a connection error; never includes bearer token values.
- `gateway.request_completed.v1`: final HTTP completion status and latency, correlated with prior decisions.
- `gateway.audit_pipeline_health.v1` or dedicated metrics: publish errors, latency, backlog, drop counts; detects audit loss.

Not every request needs all four events emitted separately. Smaller systems can fold dispatch/completion into supplemental records while keeping **decision** cleanly separated from **downstream outcome**. One request may trigger multiple checks and events; each event needs its own `event_id` while sharing normalized `request_id` or `trace_id`.

### 4.3. Critical Note on Instrumentation Placement

In some frameworks, authentication middleware can block requests **before** they reach gateway routing filters. For instance, in Spring Security WebFlux, bearer failures may be handled by `ServerAuthenticationEntryPoint` or `ServerAccessDeniedHandler` without ever invoking a Spring Cloud Gateway `GlobalFilter`. Auditing only inside route filters will **miss many 401/403 events**.

Therefore, instrument directly at authentication/authorization rejection points as well as route/rate-limit and dispatch decision points. Avoid duplicate `DENY` records by establishing **a single source of truth** per decision type and using `event_id`/`decision_id` for linking and retry deduplication.

## 5. Designing a Safe Audit Event Schema

Events should use versioned schemas. Below is a **hypothetical record** for a valid token lacking `orders:write` on `POST /api/orders`:

```json
{
  "schema_version": "1.0",
  "event_type": "gateway.security_decision.v1",
  "event_id": "evt_01JZ4T6B55C9KDQ1A5MEZ4N7RB",
  "occurred_at": "2026-11-23T09:30:01.456Z",
  "environment": "production",
  "gateway_id": "edge-gw-a",
  "request_id": "req_8d13c4",
  "trace_id": "6f3e7cd949d74a07a96a83987dfb238b",
  "route": {
    "id": "orders-write",
    "target_service": "orders-api",
    "http_method": "POST",
    "path_template": "/api/orders"
  },
  "actor": {
    "kind": "user",
    "subject_ref": "user-ref-4f2d",
    "oauth_client_id": "web-client",
    "tenant_ref": "tenant-ref-a19"
  },
  "credential": {
    "kind": "access_token",
    "token_format": "jwt",
    "issuer_id": "trusted-issuer-1",
    "validation": "VALID",
    "audience_check": "PASS",
    "scope_check": "FAIL"
  },
  "policy": {
    "id": "orders-write-policy",
    "version": "2026.11.23-2",
    "required_scope": "orders:write"
  },
  "decision": {
    "result": "DENY",
    "reason_code": "INSUFFICIENT_SCOPE",
    "enforced": true,
    "forward_dispatched": false,
    "http_status": 403
  }
}
```

`subject_ref` and `tenant_ref` are **system-managed reference identifiers** derived from verified identities or mapped per policy; this example does not prescribe a specific cryptographic algorithm. If token verification fails, never pull unverified `sub`, `client_id`, `tenant`, or `iss` from the JWT payload to populate `actor` as trusted facts. Record `actor.kind=unknown` and the verification reason code, plus normalized connection metadata if needed.

### 5.1. What to Include vs. Avoid

| Include (When Substantiated) | Avoid Recording in Audit Events |
| --- | --- |
| Event ID, UTC timestamp, route ID, method, path **template** | Raw paths containing emails, access codes, account numbers, or secret identifiers |
| **Verified** issuer or logical issuer ID | Raw JWT/bearer tokens, opaque tokens, refresh tokens, ID tokens |
| **Verified** subject/client/tenant with protected reference IDs | Session cookies, `Authorization`, `Set-Cookie`, DPoP proofs, private keys |
| Audience-check and scope-check **outcomes**, standardized reason codes | Full claim sets or unnecessary sensitive scope/role literals |
| Policy ID/version, decision/enforcement, response status | Request/response bodies, passwords, OTPs, API keys, verification codes |
| Trusted or normalized trace/request IDs | Raw query strings, arbitrary client-sent headers, stack traces holding credentials |

**Do not hash tokens with bare SHA-256 and assume it is safe.** A stable fingerprint still enables activity correlation and poses risks if credentials have low entropy or data leaks. If identifying repeated tokens during investigations is genuinely necessary, consider **HMAC with a protected secret key**, key rotation policies, retention limits, and access controls. The default posture is **storing no representation of the token at all**.

Fields such as `sub`, email, IP, `jti`, tenant, or client ID may constitute personal or contextually sensitive data. Retain only fields serving a defined audit purpose, apply pseudonymization where feasible, restrict access, and enforce retention/deletion schedules.

### 5.2. Normalizing Identity and Metadata

In OIDC, user identifiers (`sub`) are scoped **per issuer**; two issuers can assign the same `sub` to different people. Thus, audit correlation keys should use `(issuer, subject)` or a normalized internal mapping ID. For client-credentials tokens, the actor can be a **service/workload** and must never be falsely attributed to an end user.

Never blindly trust `X-Forwarded-For`, `Forwarded`, `traceparent`, `X-Request-ID`, or `X-Tenant-ID` passed by clients. The gateway must define trusted proxies, strip/normalize headers from outside the trust boundary, and mint internal request IDs when needed. If storing IPs for investigations, derive them from trusted proxy chains and consider precision reduction per data policy.

All timestamps should use UTC in standard format (e.g., ISO 8601). Synchronize node clocks (NTP or equivalent); timestamps give approximate ordering and **never replace** causal links from `request_id`, `decision_id`, `trace_id`, and linked events.

## 6. Auditing Token and Policy Checks

### 6.1. Validating JWTs and Opaque Access Tokens

For **JWT access tokens**, the gateway must verify the signature using keys/algorithms configured for a trusted issuer, expiration (`exp`), not-before (`nbf`), `iss`, `aud`, and relevant token type/profile constraints. Fetch JWKS from trusted sources and manage cache/rotation lifecycles. Audits record the verification **outcome**, never a parsed JWT treated as verified before signature checks pass.

For **opaque access tokens**, the gateway generally queries the authorization server via introspection (RFC 7662) over a secure connection with proper credentials. An `active=false` result differs from an introspection **timeout/unavailable** event: neither may proceed as authenticated, yet their audit reason codes differ for operational response. Introspection caches must have bounded TTLs and account for revocation lag.

**Refresh tokens** exist solely to obtain new access tokens in authorized flows; **ID tokens** serve OIDC clients and never substitute for API access tokens. Presenting the wrong token type must trigger a denial decision with an appropriate reason code while avoiding logging the token itself. For sender-constrained tokens like DPoP or mTLS-bound access tokens, also audit the proof/certificate-binding check outcome without logging raw proofs or full certificates unless explicitly required.

### 6.2. Audience, Scope, and Route

A valid JWT signature **is not enough** for the gateway to allow traffic. Route `/api/orders/**` accepts only tokens whose audience matches `orders-api` (or an agreed resource profile). A token issued for `payments-api` is denied on the Orders route even if issuer and signature are valid. `scope=orders:read` is insufficient for `POST /api/orders`, which requires `orders:write`.

Audits must show the **actual target route**, `audience_check`, `scope_check`, `policy_version`, and enforcement result. If the gateway uses OAuth 2.0 Token Exchange (RFC 8693) to get a downstream-specific token, audit the **exchange decision**, requested audience, and issuance outcome; keep `subject_token` and `issued_token` out of logs.

### 6.3. Two-Tier Authorization

The gateway checks coarse-grained access: whether the client may call the endpoint, and whether audience, scope, or tenant context are valid. However, permission to **view/edit a specific order** must be decided by Orders API against live data. Hence both can happen:

1. Gateway: `ALLOW` because the token is valid and holds `orders:read`.
2. Orders API: `DENY` because order `123` belongs to a different tenant.

Both audit events are accurate. During investigation, link them via `request_id`/`trace_id` rather than collapsing them into a misleading "gateway DENY."

### 6.4. Revocation and Token Replay

With offline-validated JWTs, a revoked token may still pass signature and `exp` checks unless the system implements revocation detection. Audits should record the **validation mode applied**, such as `validation_mode=jwt_local` or `validation_mode=introspection`, rather than claiming tokens are "irrevocable." Use short-lived access tokens, revoke/denylist checks when needed, and monitor anomalous failure spikes to detect retries or token replay.

Auditing does not prevent replay on its own. DPoP (RFC 9449), mTLS-bound tokens, sender-bound keys, and proof nonce/`jti` checks (where applicable) are **preventive controls**; auditing tracks whether those controls permitted or rejected requests.

## 7. Practical Implementation Workflow

A processing pipeline can be split into steps:

```text
1. Receive request; generate request_id, capture route template and method.
2. Extract credential per protocol; never log credential strings.
3. Validate token: issuer/signature or introspection, exp/nbf/type.
4. Check audience/scope/client/tenant against route and policy version.
5. Decide ALLOW, DENY, or INDETERMINATE; define error handling.
6. Emit decision and enforcement audit per durability policy.
7. If ALLOW and conditions pass, forward to configured trusted upstream.
8. Emit dispatch/completion events if full-journey tracing is required.
```

### 7.1. Framework-Agnostic Pseudocode

```java
// Pseudocode: types here are illustrative contracts, not specific library APIs.
GatewayResult handle(Request request) {
    String requestId = requestIds.newTrustedId();
    Route route = routes.matchConfiguredRoute(request); // never take arbitrary client URLs

    ValidationResult validation = tokenVerifier.verifyAccessToken(
        request.getAuthorizationHeader(), route.expectedAudience());

    Decision decision;
    if (validation.isInvalid()) {
        decision = Decision.deny(validation.safeReasonCode(), 401);
    } else if (validation.isUnavailable()) {
        decision = Decision.indeterminate("TOKEN_VERIFIER_UNAVAILABLE", 503);
    } else {
        // Principal and claims here are already verified.
        decision = policy.evaluate(
            validation.verifiedPrincipal(), route.id(), request.method());
    }

    AuditEvent event = AuditEvent.fromVerifiedContext(
        requestId, route.id(), route.pathTemplate(), request.method(),
        validation.verifiedMetadataOrEmpty(),
        policy.activeVersion(), decision,
        /* enforced */ true,
        /* forwarded */ false);

    auditPipeline.record(event);  // allowlisted data; excludes raw tokens

    if (!decision.isAllow()) {
        return responses.fromDecision(decision); // 401 / 403 / 503 ...
    }

    // Access permitted, though downstream must still verify independently.
    GatewayResult result = downstream.forwardToTrustedRoute(route, request);
    auditPipeline.recordDispatchOutcome(requestId, route.id(), result.safeMetadata());
    return result;
}
```

The pseudocode illustrates **data flow and event semantics**, not a complete solution for transactions or durability. `auditPipeline.record` needs an explicit contract: synchronous or asynchronous, whether it waits for durable ACK, and how failures are handled. `fromVerifiedContext` must never consume claims from an unverified token. Token verification might occur **before** the route is fully resolved; real implementations must design step ordering and audit reasons for unmatched routes.

### 7.2. Integration Points in Spring Security and Spring Cloud Gateway

In Java/Spring WebFlux applications, clearly assign observation points:

| Integration Point | Events to Observe |
| --- | --- |
| Spring Security authentication (`ServerAuthenticationEntryPoint` and token validation failure handlers) | Missing/invalid/expired tokens, wrong issuer/audience per validator; `401` responses or categorized infrastructure errors. |
| Spring Security authorization (`ServerAccessDeniedHandler` or authorization components) | Authenticated principal lacking permission, typically `403` responses. |
| Spring Cloud Gateway route policies/`GlobalFilter` | Route-bound audience, method-level scopes, rate limits, disabled routes, and permitted forwards. |
| HTTP routing/client filters and completion hooks | Dispatch to logical upstream, HTTP status, timeouts; never confuse with authorization outcomes. |

When configuring Spring Resource Server JWT with `issuer-uri`, **never assume** it enforces per-route audiences; add matching validators/policies. A single `GlobalFilter` will miss requests blocked early by Spring Security. If using Spring Cloud Gateway `TokenRelay`, note it usually works with OAuth2 authorized clients; token relay must be designed around explicit audiences and trust scopes. Build auditing at **the exact point where decisions are enforced**, not merely where attaching a logger is convenient.

### 7.3. Never Let Audit Failures Skew Security Decisions

If the collector slows down or disconnects, enforce a **pre-approved policy** per operation class:

- For routine read requests, a **bounded buffer + durable queue** with drop metrics and alerts may be acceptable to avoid overloading the gateway, provided it meets system audit requirements.
- For high-risk actions (e.g., admin privilege changes, money transfers), policy may mandate **durable audit persistence before execution**; if unavailable, block the operation per application rules.
- If audit persistence uses ACKs, define whether ACK means **durably written** or merely buffered in memory. Retries must keep the same `event_id` and support idempotency/deduplication to avoid fabricating records on retries.

Never turn an audit-write failure into **relaxing** token or policy checks. Likewise, writing an `ALLOW` event does not prove downstream received the request. When audits and business mutations must succeed atomically, design outbox/commit patterns suited to transaction boundaries; gateways do not provide automatic ACID transactions spanning all downstreams.

## 8. Audit Pipeline, Reliability, and Integrity

```mermaid
flowchart LR
    G[Gateway: decision] --> S[Sanitizer + schema validator]
    S --> Q[Protected queue or audit transport]
    Q --> C[Audit collector]
    C --> I[Immutable / restricted-edit audit store]
    I --> R[SIEM / access-controlled search]
    Q --> M[Metrics: backlog, retry, drop]
```

Essential controls:

1. **Authenticated ingestion:** events must come from gateways/collectors carrying workload identities (mTLS or equivalent); never let clients POST events treated as official security logs.
2. **Stable schema:** version schemas, standardize reason codes, and keep timestamp formats consistent. Add new fields compatibly and handle schema violations explicitly.
3. **Transport and storage security:** TLS in transit, appropriate encryption at rest, separated read/write roles; gateways hold append-only rights and cannot edit or delete submitted logs.
4. **Tamper evidence:** use append-only/WORM storage where required, digital signatures or managed-key hash chains to detect tampering, and protect key rotation/hash anchoring itself.
5. **Reliability:** durable queues, backoff retries, idempotency by `event_id`, congestion controls, and dropped-event alerts; distinguish confirmed durability from in-memory buffering.
6. **Data governance:** data minimization, explicit retention periods, purpose limitation, role-based access, query auditing, and deletion/anonymization per applicable regulations.
7. **Clock sync and correlation:** UTC clocks and consistent request/trace IDs across hops, never trusting unnormalized client headers.

### 8.1. During Traffic Spikes or Attacks

A brute-force wave can trigger millions of 401 requests. Collector designs must withstand bursts: bounded batches, queue quotas, backpressure, and backlog alerts. Metrics or aggregated events help track attack rates, yet if the system mandates **full decision-level auditing**, never silently sample 401/403 events. Where policy permits sampling, document which event types are sampled and expected loss; never mistake missing records for absence of attacks.

### 8.2. Querying and Incident Investigation

Suppose you need to explain why a client was blocked at 09:30 UTC. Investigation steps:

1. Search by `request_id` or `event_id`; otherwise filter by time window, route, reason code, and permitted actor reference.
2. Inspect `credential.validation`, `audience_check`, `scope_check`, `policy.version`, and `decision.enforced`.
3. Cross-check policy rollout history, JWKS/introspection/PDP health, and authorization server events (if authorized).
4. For `ALLOW` decisions where clients report errors, correlate with `gateway.upstream_dispatch` and downstream audits to distinguish network failures from resource server denials.
5. Record who accessed audit evidence and which sources support conclusions, avoiding querying/exporting sensitive data beyond the incident scope.

**Example:** `decision=DENY`, `reason_code=INVALID_AUDIENCE`, `route=orders-read`, `issuer=trusted-issuer-1` shows the token was not meant for Orders API. That gives solid evidence to fix token acquisition (resource/audience) or add token exchange—never "fix" it by disabling audience validation at the gateway.

## 9. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Logging only `200/401/403` | Cannot tell which policy decided or why | Emit decision event + reason code + policy ID/version. |
| Auditing only after route filters run | Misses authentication errors blocked earlier | Instrument entry points/denied handlers and policy evaluators. |
| Logging raw `Authorization` headers | Exposes credentials; enables replay | Allowlist audit fields; redact secrets before all loggers/traces/exporters. |
| Populating unverified claims | Attackers choose arbitrary `sub` or `tenant` in logs | Put only verified principals in `actor`; log `unknown` on token failures. |
| Checking only JWT signature | Validly signed wrong-audience/wrong-scope tokens slip through | Check `iss`, `aud`, expiry, type, and scope per route and policy. |
| Logging raw path/query/body | Leaks personal data or misplaced tokens | Log route template, action, and minimal metadata. |
| Treating `ALLOW` as upstream success | Misleading reports during timeouts/502s | Separate decision from dispatch/completion. |
| Merging gateway and downstream audits | Cannot tell which layer denied access | Emit events per enforcement point, linked by request/trace ID. |
| Treating introspection timeout as `active=true` | Lets unverified tokens into APIs | `INDETERMINATE`, fail closed, record operational reason. |
| Writing audits to mutable logs | Evidence cannot be trusted after incidents | Authenticated audit transport, append-only storage, strict permissions. |
| Unversioned policies | Hard to reconstruct decisions after rollouts | Attach active policy ID/version to every decision event. |
| Generating new event IDs on retry | Double-counts events, skews investigations | Generate event ID once; make retries idempotent. |

## 10. Test Scenarios

| Test Case | Input / Scenario | Expected Gateway and Audit Behavior |
| --- | --- | --- |
| Valid token, sufficient permissions | GET Orders; token `aud=orders-api`, `scope=orders:read` | `ALLOW`, matching route/policy; dispatches only to Orders API. |
| Missing bearer token | GET protected route | 401, `DENY`, `MISSING_TOKEN`, actor `unknown`, not forwarded. |
| Expired JWT | Bearer JWT with past `exp` | 401, `TOKEN_EXPIRED`; JWT never exposed in event or HTTP body. |
| Forged JWT | Signature mismatch | 401, `TOKEN_INVALID`, unverified `sub` omitted. |
| Wrong audience | `aud=payments-api` token calling Orders API | 401, `INVALID_AUDIENCE`, not forwarded. |
| Insufficient scope | `orders:read` calling `POST /api/orders` | 403, `INSUFFICIENT_SCOPE`, includes active policy version. |
| Inactive opaque token | Introspection `active=false` | 401, `TOKEN_INACTIVE`, not forwarded. |
| Introspection timeout | IdP unresponsive | `INDETERMINATE`, fail closed, records verifier error; never `ALLOW`. |
| Policy service timeout | PDP unavailable | Request blocked without valid decision; reason `POLICY_UNAVAILABLE`. |
| Client spoofs `X-User-Id` | Valid JWT for user A, header claims user B | Audit actor is user A from verified token; spoofed header stripped. |
| Gateway allows, downstream denies | Valid scope, caller does not own order | Gateway `ALLOW`; downstream separate audit `DENY`; correlation IDs match. |
| Upstream timeout | Gateway `ALLOW`, Orders API times out | Decision stays `ALLOW`; dispatch/completion records timeout/5xx. |
| Rate limit | Route quota exceeded | Decision `RATE_LIMITED`, 429 response, not forwarded. |
| Audit queue disconnects | Collector/transport outage | Alert raised and durability/fail-closed policy enforced for high-risk routes; no silent drops. |
| Credential leak sweep | Inspect all audits, access logs, traces, exceptions | Zero access tokens, refresh tokens, ID tokens, session cookies, or raw DPoP proofs. |
| Audit publish retry | Slow collector ACK triggers retry | Same `event_id` reused; storage deduplicates without double counting. |
| Policy change across requests | Roll out new policy version | Each audit decision reflects the exact policy version evaluated. |

Beyond HTTP responses, integration tests must verify **events are genuinely emitted** with the right schema and timing: no missed 401s from security filters, no duplicate events on retries, zero secret leaks, and `enforced`/`forward_dispatched` matching actual behavior. For high-risk routes, also test audit-transport outages to verify operational policy.

## 11. Pre-Operation Checklist

- [ ] Clearly define which gateway decisions require auditing and what belongs to downstream.
- [ ] Use versioned schemas for events, outcomes, reason codes, route IDs, and policy IDs/versions.
- [ ] Emit events at authentication entry points, authorization enforcement, route/rate limits, and dispatch as needed; avoid gaps or duplicates.
- [ ] Derive actor data solely from **verified** tokens/sources; distinguish JWT, opaque, bearer/sender-constrained tokens, and verification errors.
- [ ] Verify issuer, audience, scope, expiry, token type, and policies before forwarding; fail closed on errors.
- [ ] Never store access tokens, refresh tokens, ID tokens, DPoP proofs, raw queries, cookies, or sensitive request/response bodies in audits.
- [ ] Separate `decision`, `enforced`, `forward_dispatched`, and downstream outcomes.
- [ ] Generate trusted request IDs, normalize proxy metadata, and correlate with downstream.
- [ ] Protect collectors with workload identities, TLS, append-only permissions, and retention; verify storage integrity.
- [ ] Monitor backlog, drops, retries, and audit health; maintain runbooks for audit outages.
- [ ] Test 401/403/429/503 paths, wrong audience/scope, missing tokens, issuer/PDP errors, and token-leak resistance.

## 12. Summary and Reference Standards

Auditing gateway decisions is valuable when it reflects **the exact decision enforced** alongside verified context: *which request, which actor, which route, which policy, allowed or denied, and why*. To make this evidence trustworthy, bind auditing to real enforcement points, keep tokens out of logs, and separate gateway decisions from downstream business authorization. Auditing helps explain and detect incidents; it does not replace access token authentication, authorization, revocation, or token replay defenses.

Useful standards to reference during implementation:

- **RFC 6749 / OAuth 2.0:** roles of authorization server, client, access token, and resource server.
- **RFC 6750:** Bearer Token Usage; passing access tokens and API protection error codes.
- **RFC 7519:** JSON Web Token (JWT); claims such as `iss`, `aud`, `exp`, `sub`.
- **RFC 7662:** OAuth 2.0 Token Introspection for tokens not self-verifiable by claims.
- **RFC 7009:** OAuth 2.0 Token Revocation and revocation's impact on token validation.
- **RFC 8693:** OAuth 2.0 Token Exchange when gateways need downstream-specific tokens.
- **RFC 9068:** JWT Profile for OAuth 2.0 Access Tokens.
- **RFC 9449:** OAuth 2.0 Demonstrating Proof of Possession (DPoP) for sender-constrained tokens.
- **OWASP Logging Cheat Sheet:** security logging principles, data to exclude, and log protection.
