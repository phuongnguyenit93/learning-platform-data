# Tracing Request Validation

> **Chapter:** Observability  
> **Lesson:** Trace request validation  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Learning Context:** Understand the opaque access token mechanism in OAuth 2.0, distinguish it from JWT, and see how a Resource Server verifies tokens via introspection; manage scope, audience, expiration, revocation, caching, and fault tolerance.  
> **Objectives:** Design and test distributed tracing for the verification journey of a request containing an **opaque access token** through the Gateway, Spring Security Resource Server (RS), cache, Authorization Server (AS), scope/tenant/object policy, and business handler. Know how to classify **invalid token, insufficient scope, AS unavailable, stale cache**, locate bottlenecks and correlation across services, **without exposing bearer tokens, refresh tokens, Client secrets, or sensitive user data**. Master the OpenTelemetry (OTel) model, W3C Trace Context, Micrometer Observation, safe spans/events/attributes, sampling, cardinality, redaction, alerting, test coverage, and runbooks.

## 1. Why trace request validation separately?

A Resource API may return **401 Unauthorized**, **403 Forbidden**, or **503 Service Unavailable**. Looking only at the HTTP status does not answer **at which step it was rejected**:

- Did the Gateway fail to forward the Authorization header?
- Did Spring Security fail to extract the Bearer credential?
- Did AS introspection return active=false?
- Is the AS slow, rate-limited, or experiencing a TLS error?
- Did the introspection cache hit, yet the metadata has already expired?
- Is the token active, yet has the wrong audience or token type?
- Does the token have the scope orders:read, yet the endpoint requires orders:cancel?
- Did the domain policy deny due to tenant or ownership?
- Did the caller send an invalid DPoP proof even though the access token is still valid?
- Did the request reach the controller, and did any illegal side effects occur?

**Trace request validation** is the chronological tracing of the above stages to distinguish **authentication failure, authorization failure, dependency failure, and application error**, while providing investigative evidence without collecting raw tokens.

### 1.1. Opening scenario

The Client calls:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

The RS may call the AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: as.example.vn
Authorization: Basic <RS_INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The AS returns:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

The HTTP request may succeed if the audience and expiry match the test time, the scope is granted, and the user has permission to view Order 123. However, another request may fail right at the AS, the scope check, or the database policy. Tracing must show **which branch** and **the latency level of each branch**.

### 1.2. Two competing requirements to balance

- **Observability:** see which steps the request went through, how long it took, where the error started, and which policy denied it.
- **Data security:** do not collect bearer tokens, introspection Client secrets, credential headers, raw response bodies, proof keys, confidential tenant IDs, or out-of-policy PII.

**Complete tracing does not mean collecting the entire request/response**. The closer to the authentication path, the more minimal the recorded information needs to be.

## 2. Drawing system boundaries and trust boundaries

~~~mermaid
flowchart LR
    C["OAuth Client"] --> G["Ingress / API Gateway"]
    G --> R["Spring Security Resource Server"]
    R --> F["Bearer credential extraction"]
    F --> Q["Token validation and verified-cache lookup"]
    Q -->|"miss"| A["Authorization Server /introspect"]
    A --> Q
    Q --> V["Audience / exp / token-class checks"]
    V --> Z["Scope / method authorization"]
    Z --> D["Tenant, owner and business policy"]
    D --> B["Order domain operation"]
    R -.-> T["Telemetry pipeline"]
    G -.-> T
    A -.-> T
    D -.-> T
    T --> O["Collector / Backend"]
~~~

### 2.1. Trust boundaries

| Boundary | Who can control the data | Tracing risks |
|---|---|---|
| Client → Gateway | Client controls HTTP headers, URI, traceparent | Spoofing/correlation, token in URL |
| Gateway → RS | Proxy may rewrite headers/paths | Risk of logging Authorization and identity headers |
| RS → Cache | Sensitive cache key/token state | Leaking key, scope, tenant, stale decisions |
| RS → AS | RS carries token and introspection caller credential | Leaking form body/Basic auth, cross-organization traces |
| RS → Domain service | RS passes verified identity/context | Leaking subject/tenant and object access details |
| App → Telemetry collector | Auto-instrumentation may capture metadata | Centralizing sensitive data, retention/export |
| Collector → Vendor/backend | Third parties or operations teams have viewing access | Data residency, RBAC, leakage, legal hold |

### 2.2. Why might the AS have a different trace from the RS?

The RS may call an AS operated by two different administrative teams. Preserving one continuous trace across this boundary is not always safe or permitted. Options include:

- Propagate W3C traceparent through the AS per contract and access controls;
- Or create a new trace at the AS, using a **credential-free correlation ID** for controlled correlation;
- Or keep the RS internal trace and track the AS dependency span without an AS-side trace.

Do not put raw tokens, token hashes, or tenant secrets into traceparent/tracestate to achieve correlation.

### 2.3. AS introspection is a separate request

An HTTP 401/403 on RS → AS may indicate that **the RS caller credential is invalid/unauthorized to introspect**, not that the end-user token lacks scope. In the trace, record the boundary and error class; do not blindly copy the AS status as the client-facing error code.

## 3. Sequence diagram of request validation and spans

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant R as Resource Server
    participant K as Verified token cache
    participant A as Authorization Server
    participant P as Authorization policy
    participant B as Business service

    C->>G: GET /orders/123 with Bearer token
    G->>R: Forward request and permitted trace context
    R->>R: Extract credential (no secret recorded)
    R->>K: Lookup by protected token identity
    alt Valid cache hit
        K-->>R: Verified metadata within hard TTL
    else Miss / expired
        R->>A: POST /introspect (secret request body)
        A-->>R: active + verified metadata
        R->>K: Cache bounded verified result
    end
    R->>R: Validate aud, exp, token type, binding
    R->>P: Evaluate required scopes
    P->>B: Check tenant and owner
    alt Approved
        B-->>R: Domain result
        R-->>G: 2xx
    else Not authorized
        P-->>R: Deny by policy
        R-->>G: 403 or concealment 404
    end
    G-->>C: HTTP response
~~~

### 3.1. Which spans might a trace be missing?

On a **cache hit**, there should be no remote introspection HTTP span; that is a good sign for latency, not missing data. With a missing Bearer credential, the request usually stops before the cache/AS. With a scope denial, the business operation is not executed. The span graph must be interpreted according to the **conditional execution path**, without requiring every request to have the exact same list of spans.

### 3.2. The diagram does not mean the AS sees the token as a trace attribute

The AS receives the token in the HTTP form body to introspect, but RS/AS telemetry must not record the raw token. The message content in the diagram only describes the protocol, not a logging specification.

## 4. Defining “validation” for an opaque token

A token is considered usable for a Resource API when it passes all checks required by the AS–RS contract:

1. **Bearer credential present and syntactically acceptable:** the token is extracted properly, without duplicate credential presentation methods.
2. **Introspection trust:** the AS or a valid verified cache confirms the token state.
3. **Active/lifetime:** active=true, exp/nbf, and freshness policy satisfy the profile conditions.
4. **Audience/resource:** the token is intended for the right Resource Server.
5. **Token type:** it is an acceptable access token, not an abused refresh token or ID token.
6. **Sender binding:** DPoP/mTLS proof matches if the token belongs to a sender-constrained profile.
7. **Scope/authority:** grants are sufficient for the HTTP/method operation.
8. **Application authorization:** tenant membership, object ownership, and business policy allow it.

### 4.1. active=true is not yet allow

The AS may return active=true with orders:read; a POST /orders/123/cancel request requiring orders:cancel must still be denied. The trace should record:

~~~text
validation.outcome = "valid" (token accepted for RS)
authorization.outcome = "deny"
authorization.reason = "missing_required_scope"
http.response.status_code = 403
~~~

In this example, the names validation.* and authorization.* are **application-defined attributes**, not described as standard OTel semantic conventions.

### 4.2. active=false is different from an AS outage

~~~text
AS returned HTTP 200, body {"active": false}
    => authoritative inactive result;
       protected API generally 401 invalid_token.

AS timed out / TLS connection failed
    => validation unavailable;
       fail closed, handle as dependency failure;
       do not record invalid_token without evidence.
~~~

### 4.3. Domain denial is different from missing scope

If the scope is sufficient but the tenant/owner is wrong, it may return 403 or concealment 404. The internal trace may record a policy-compliant reason enum; the external response does not disclose protected tenant/object identities.

## 5. Telemetry has three pillars, but they are not the same

| Type | Used to answer | Safe example |
|---|---|---|
| **Traces** | Which request was slow, at which step an error occurred, which dependency | Span introspection 240ms, outcome=as_timeout |
| **Metrics** | Error rate, p95/p99 latency, trends by service/route | auth.validation.duration, auth.denial.total |
| **Structured logs** | Detailed events, applied policy conditions, request ID | reason=audience_mismatch, policy_version=v4 |
| **Security audit** | Who/what permission/what action per audit requirements | Controlled subject reference, decision, rule version |

**Audit** is a data stream with separate tamper-resistance, retention, and access-control requirements; a sampled trace does not replace audit by default.

### 5.1. Why not just logs?

Logs can record many events, yet lack parent-child relationships, whether time was spent in the network or DB, and which route was slowed down because of the AS. Traces show the critical path.

### 5.2. Why not just traces?

Tracing is usually **sampled**; the total number of 401/403 across all traffic can be misestimated if sampled trace counts are used directly as KPIs. Metrics with full coverage and separate audit are necessary.

### 5.3. Correlation without exposing secrets

Use trace_id/span_id and a **random request ID**. A Trace ID is neither an access token nor a token fingerprint, and must not be used to authenticate users.

## 6. Core OpenTelemetry concepts

### 6.1. Trace

A trace represents the overall work related to a transaction across multiple components, following W3C trace context when boundaries allow.

### 6.2. Span

A span is a unit of work with a name, start/end time, parent context, attributes, events, and status. Example:

~~~text
SERVER GET /api/orders/{id}                 420 ms
  INTERNAL oauth2.opaque.validation          310 ms
    INTERNAL oauth2.introspection.cache         2 ms
    CLIENT POST /oauth2/introspect           283 ms
    INTERNAL oauth2.token.profile_check       1 ms
  INTERNAL authorization.scope_check           1 ms
  INTERNAL authorization.object_check         14 ms
  CLIENT SELECT orders                        25 ms
~~~

These INTERNAL span names are illustrative application-defined names; HTTP CLIENT/SERVER spans can be created by auto-instrumentation.

### 6.3. Span attributes

Structured metadata used to filter and group traces: outcome enum, component, route template, status source, cache outcome, policy version. Not a place to store raw headers/bodies.

### 6.4. Span events

Milestones within a span, for example:

~~~text
cache_miss
introspection_started
introspection_completed
authorization_denied
~~~

Do not create events containing the token string or the entire introspection result. Avoid creating too many events on every request.

### 6.5. Span status

OTel SpanStatus is the state of the **observed operation**, not a copy of the HTTP status or authorization result. A 403 due to expected policy is still a denied request; whether to set span ERROR should follow semantic conventions, framework instrumentation, and operational practices, rather than automatically marking ERROR for every 4xx.

### 6.6. Span links

Links allow correlating work outside a parent-child relationship, such as an audit/export batch triggered by multiple requests. Do not use them to hold secrets or create improper links between tenants.

### 6.7. Baggage

W3C baggage is data **that can propagate across services** via headers. Never include access tokens, raw claims, emails, sensitive user IDs, tenant memberships, refresh tokens, or secrets. Traces and baggage have different propagation and risk profiles.

### 6.8. Tracestate

tracestate can carry tracing vendor-specific metadata. Do not put credentials or internal authorization decisions in it, and do not arbitrarily trust tracestate from the Client.

## 7. W3C Trace Context: traceparent and tracestate

Example request:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

W3C traceparent carries version, trace-id, parent-id, and flags. It is **not** a bearer credential and does not verify access rights.

### 7.1. Trace context coming from the Client is untrusted

A Client can craft an arbitrary traceparent. The Gateway/RS must parse/validate per W3C, apply a policy to accept or start a new trace at the trust boundary, and limit tracestate/baggage. Do **not** use a Client-chosen trace-id as user identity or permission.

### 7.2. Propagation across RS → AS

If permitted:

~~~text
Incoming CLIENT traceparent
  -> RS SERVER span
     -> RS outbound AS CLIENT span
         -> AS SERVER span (if AS accepts and propagates)
~~~

Ensure the AS also redacts HTTP bodies/Authorization and only receives minimal trace context. Do not automatically forward user baggage to a partner AS.

### 7.3. When not propagating

Some AS implementations do not allow the RS or Client to link traces. In that case, the RS still has a CLIENT span measuring the outbound call duration. The AS uses its own trace; correlation requires a controlled support workflow without requesting raw tokens in tickets.

### 7.4. trace_id is not a security context

Trace IDs are useful for finding events, but are not access grants and may be known or guessed in various contexts. Avoid using a trace ID as a CSRF token, session key, or bearer authentication.

## 8. Designing spans by request validation stage

A reasonable design:

| Stage | Suggested span name | Kind | What to record |
|---|---|---|---|
| HTTP inbound | GET /api/orders/{id} | SERVER | method, route template, response status |
| Bearer extraction | oauth2.bearer.extract | INTERNAL or event | present/absent, malformed enum |
| Verified cache lookup | oauth2.introspection.cache | INTERNAL | hit/miss/expired enum, duration |
| AS HTTP call | POST /oauth2/introspect | CLIENT | safe endpoint identity, HTTP status, duration |
| Profile validation | oauth2.token.profile_check | INTERNAL | active/audience/exp outcome enums |
| Sender proof | oauth2.sender_proof.check | INTERNAL | applicable/valid/invalid enum |
| Scope authorization | authorization.scope_check | INTERNAL | allow/deny, policy ID/version |
| Tenant/object policy | authorization.object_check | INTERNAL | allow/deny, rule reason class |
| Business operation | orders.read | INTERNAL | operation and duration, no order ID |
| Error response mapping | http.error_mapping | event | category and final status |

### 8.1. Avoiding duplicate spans with auto-instrumentation

Spring Boot/Micrometer and the OTel Java agent can automatically create SERVER/CLIENT spans. If we also create a manual HTTP CLIENT span wrapping the same WebClient call, the backend will see **double-counting**. Only create manual stage spans for steps that the framework does not fully observe (cache decision, profile and authorization), preserving the right parent context.

### 8.2. Are tiny stages worth tracing?

If each authority string comparison takes only microseconds, creating a span for every scope can add huge overhead. An event/attribute can be attached to the overall scope_check instead. Measure overhead and sampling before expanding.

### 8.3. Do not let tracing replace security checks

Instrumented code must still fail closed, and must not swallow exceptions or alter the principal. Tracing is observing the **decision**, not a source of authority.

## 9. Recommended attributes: controlled vocabulary and trust

**Application-specific** attributes that can be used for trace request validation:

~~~yaml
# Minh họa attribute schema nội bộ; không phải OpenTelemetry Semantic Conventions.
oauth2.validation.stage: "introspection"
oauth2.validation.outcome: "valid"
oauth2.authn.error_class: "none"
oauth2.introspection.cache_result: "miss"
oauth2.introspection.dependency_outcome: "success"
oauth2.policy.version: "orders-2026-12-v3"
oauth2.authorization.outcome: "allow"
oauth2.authorization.reason: "none"
oauth2.sender_constraint.kind: "bearer"
deployment.environment.name: "staging"
service.name: "orders-api"
~~~

### 9.1. Controlled enums

| Attribute | Example safe values |
|---|---|
| oauth2.validation.outcome | valid, invalid, unavailable, not_attempted |
| oauth2.authn.error_class | none, missing, malformed, inactive, expired, wrong_audience, wrong_type, proof_invalid |
| oauth2.introspection.cache_result | hit, miss, expired, bypass, unavailable |
| oauth2.introspection.dependency_outcome | success, timeout, connect_error, tls_error, throttled, http_5xx, caller_unauthorized |
| oauth2.authorization.outcome | allow, deny, not_evaluated |
| oauth2.authorization.reason | none, missing_scope, tenant_denied, owner_denied, business_rule, unspecified |
| oauth2.sender_constraint.kind | bearer, dpop, mtls, unknown |

### 9.2. HTTP attributes follow versioned OTel semantic conventions

Common names in modern versions include http.request.method, http.route, http.response.status_code, server.address, and url.scheme. Convention structure/migration may change across OTel SDK/instrumentation versions; **do not manually set all HTTP attributes if auto-instrumentation already does so**.

### 9.3. Never attach raw tokens

~~~text
DO NOT EMIT:
  oauth2.token = <raw token>
  http.request.header.authorization = "Bearer ..."
  url.full = "https://...?access_token=..."
  http.request.body = "token=..."
  oauth2.introspection.client_secret = "..."
  auth.user.email = "..."
  auth.tenant.name = "..."
~~~

### 9.4. Do not record full endpoint URLs with sensitive queries

Introspection URIs usually do not have tokens in the query, yet a misconfigured Client might use a URI containing credentials. Record a safe template/path or an allowlisted **target AS ID** instead of an uncontrolled full URL.

### 9.5. Permitted attributes still depend on policy

Even subject/tenant pseudonyms or policy IDs can be sensitive depending on industry/context. Apply data classification, RBAC, and retention across **all telemetry sinks**, rather than assuming “hashed means safe”.
## 10. Trace of a successful request: reading the critical path

An allowed transaction may produce a trace:

~~~text
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
SERVER GET /api/orders/{id}                 198 ms
  INTERNAL oauth2.bearer.extract              1 ms
  INTERNAL oauth2.opaque.validation         145 ms
    INTERNAL verified_cache.lookup            1 ms  [miss]
    CLIENT POST /oauth2/introspect          133 ms  [HTTP 200]
    INTERNAL token.profile_check              2 ms  [valid]
  INTERNAL authorization.scope_check          1 ms  [allow]
  INTERNAL authorization.object_check         4 ms  [allow]
  CLIENT SELECT orders                       33 ms
Final HTTP status = 200
~~~

Durations are illustrative, not actual measurements.

### 10.1. Value of the trace

AS introspection takes up most of the total duration. When API p95 increases, check AS latency/cache-hit ratio before optimizing an authority check that takes around 1ms.

### 10.2. On a cache hit

~~~text
SERVER GET /api/orders/{id}                  42 ms
  INTERNAL oauth2.opaque.validation           3 ms
    INTERNAL verified_cache.lookup            1 ms [hit]
  INTERNAL authorization.scope_check          1 ms [allow]
  INTERNAL authorization.object_check         4 ms [allow]
  CLIENT SELECT orders                       26 ms
~~~

Not having an AS CLIENT span on a cache hit is **expected** and does not mean telemetry is broken.

### 10.3. Do not use span count as a correctness oracle

For the same token, the first request (cache miss) has an AS span; the next request (cache hit) has no AS span. Security remains sound as long as the verified cache entry is unexpired and profile/authorization checks are applied.

### 10.4. Durations may overlap

With reactive/parallel work, do not sum all span durations to infer total latency; parent/root duration and critical path differ from the sum of individual child spans.

## 11. Missing credential and malformed Bearer

A protected request without Bearer:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.vn
~~~

Typical response:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

Trace:

~~~text
SERVER GET /api/orders/{id}
  EVENT authn_rejected: reason=missing_credential
  Final status=401
No AS dependency call.
No domain service call.
~~~

### 11.1. Do not call the AS when there is no token

Without a bearer token, the request is challenged immediately at the authentication entry point. If the AS introspection rate rises alongside tokenless requests, a filter/adapter might be calling the AS unnecessarily.

### 11.2. Malformed Authorization

~~~http
Authorization: Bearer
~~~

Record only a reason enum such as malformed_credential. Do not copy the entire header, length, prefix/suffix, or URL-decoded string. Under RFC 6750, malformed Bearer usage patterns may take the invalid_request/400 branch depending on the situation; test against the actual framework/contract.

### 11.3. One token sent via multiple methods

If a Client sends the token via both header and query/body simultaneously, the Bearer scheme has rules to reject with invalid_request. Do not enable full-query access logs to find the cause. Record the event enum multiple_credential_transports.

### 11.4. Avoid automatic HTTP body capture

An agent that automatically captures inbound/outbound bodies can expose tokens even when app code does not log them. Disable body/header capture at SDK, middleware, proxy, and collector paths according to sensitive data policies.

## 12. active=false, expired, and wrong audience: traces need classification

The AS returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

The RS may return:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

Trace:

~~~text
SERVER GET /api/orders/{id}                     110 ms
  INTERNAL opaque.validation                   105 ms
    CACHE lookup                                 1 ms [miss]
    CLIENT POST /oauth2/introspect             100 ms [HTTP 200]
    EVENT credential_invalid                  [inactive]
  Final HTTP 401
No authenticated principal.
No object lookup.
~~~

### 12.1. AS HTTP 200 does not mean the token is valid

HTTP 200 confirms that the AS endpoint processed the request. The active field is what indicates the token state. Keep dependency_outcome=success and validation.outcome=invalid separate.

### 12.2. Expiration

When active=true but exp does not match the contract, the RS must handle it according to a profile that disallows expired tokens. Trace reason=expired without needing to log the exact exp timestamp; use histograms/buckets if analysis is needed.

### 12.3. Wrong audience

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 4102444800
}
~~~

orders-api must reject this credential if aud is not for the current resource. Trace reason=wrong_audience and expected_resource=orders-api from an allowlist; do not copy the raw audience array into tags.

### 12.4. Wrong token class

token_type_hint=access_token is only a hint to the AS. If an ID token/refresh token reaches the RS, a strict token profile must reject it. Trace reason=wrong_token_type is sufficient.

### 12.5. Telemetry error status does not equate to HTTP errors

An HTTP 401 due to an invalid credential is an expected policy outcome and does not necessarily turn the dependency CLIENT span into ERROR when the AS HTTP call actually succeeded. Record a clear classification, following OTel semantic conventions/version when setting span status.

## 13. 403 insufficient_scope and domain authorization denial

Token has active=true, valid aud, and scope orders:read, yet the POST cancel request requires orders:cancel.

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
~~~

Trace:

~~~text
SERVER POST /api/orders/{id}/cancel
  opaque.validation            outcome=valid
  authorization.scope_check   outcome=deny
    EVENT access_denied        reason=missing_scope
  Final status=403
No cancellation side effect.
~~~

### 13.1. Sufficient scope, wrong owner

~~~text
opaque.validation             valid
authorization.scope_check    allow
authorization.object_check   deny [owner_denied]
Final status                 403 or 404 concealment
~~~

Do not label insufficient_scope when the token already has the scope. If Spring Security's generic AccessDeniedHandler does not distinguish scope vs. domain reasons, the application needs a typed denial/handler to preserve accurate semantics.

### 13.2. Record rule ID instead of free-form scopes

A fixed, non-sensitive scope name may appear in telemetry after review, yet policy_rule_id=orders.cancel with a fixed set of values is safer. Do not put dynamic tenant/client-specific raw scope strings into labels/baggage.

### 13.3. Avoid resource IDs and PII

Use http.route=/api/orders/{id}, not the full URL /api/orders/123 if the order ID is user information. Object-specific auditing should reside in a separate security-controlled log.

### 13.4. 403 may come from Gateway, WAF, or CSRF

Record the deny_source enum when actually known; do not infer solely from status. A trace with only a Gateway span and no RS span may indicate the request was blocked upstream.

## 14. Tracing AS timeout, TLS, and caller credential errors

When the AS has not responded:

~~~text
Client -> RS: Bearer T
RS -> AS /introspect: timeout
RS verified cache: no acceptable entry
~~~

There is neither evidence that the token is inactive nor evidence that the token is valid.

### 14.1. Classification at the right boundary

| AS observation | Validation meaning | Safe outcome enum |
|---|---|---|
| HTTP 200, active=true | Proceed to profile checks | success |
| HTTP 200, active=false | Credential inactive | inactive |
| HTTP 401/403 | RS caller auth/permission issue may have occurred | caller_unauthorized |
| HTTP 429 | AS throttling | throttled |
| HTTP 500/503 | Dependency failure | http_5xx |
| Connection/read timeout | No authoritative response | timeout |
| TLS trust/handshake failure | Connection not trusted | tls_error |
| Malformed JSON/missing active | AS–RS response contract violation | invalid_response |
| Circuit breaker open | AS request not sent | circuit_open |
| Bulkhead limit reached | No capacity available | capacity_rejected |

### 14.2. 503 is an application-specific HTTP mapping

An API may return 503 when unable to verify a token, yet Spring does not guarantee by default that every introspector exception becomes 503. Test the error boundary. **Do not create a new principal**, do not execute domain side effects, and do not turn the error into 403 insufficient_scope.

### 14.3. Do not fall back to a principal by subject or Client

Incorrect:

~~~java
return delegate.introspect(token)
    .onErrorResume(error ->
        Mono.just(lastKnownPrincipalForSubject()));
~~~

With an unverified token, looking up by sub/client_id can borrow privileges from another token: authentication bypass.

### 14.4. Do not record arbitrary exception messages

An HTTP client exception may include URI/headers/response body, sometimes containing secrets due to misconfiguration. When a trace event is needed, use an enum safeCategory(error); avoid recordException/error.getMessage without a verified sanitizer.

### 14.5. Distinguish dependency success from token validity

AS HTTP 200 active=false has dependency_outcome=success, validation_outcome=invalid. AS timeout has dependency_outcome=timeout, validation_outcome=unavailable. These are two different failure classes for alerts/incident response.

## 15. Introspection cache: hit/miss/stale risk

Positive caching helps reduce AS latency, yet carries the risk of retaining old scopes after revocation or grant changes.

### 15.1. Cache outcomes

~~~text
hit         verified positive entry within hard TTL
miss        no entry
expired     entry exists but security TTL elapsed
bypass      policy disables caching
unavailable cache backend failed
~~~

If negative-caching invalid tokens, rely only on **authoritative active=false** for a short, controlled duration. A timeout is not inactive and must not be negative-cached under the same category.

### 15.2. Token fingerprint is not a safe trace attribute by default

A cache key may use:

~~~text
fingerprint = HMAC-SHA256(cacheSecret, rawAccessToken)

cacheKey = encodeUnambiguously(
    trustedAS,
    introspectionCaller,
    expectedAudience,
    mappingPolicyVersion,
    fingerprint
)
~~~

The HMAC secret must be protected. Do **not** log raw tokens, fingerprints, cache keys, or secrets in trace/metric labels; they still carry the risk of linking requests and creating high cardinality.

### 15.3. Hard TTL and revoke lag

~~~text
t0 AS active=true with orders:cancel
t3 AS revokes token
t4 RS cache hit, may use cached authority
t8 cache hard TTL expires
t9 RS must revalidate
~~~

Using stale cached authority within a **bounded positive TTL** can be a tradeoff per risk budget. However, the cache must not slide its deadline indefinitely on each hit.

### 15.4. Traces do not need raw exp

An event cache_result=expired and a metric cache_age_seconds buckets are usually sufficient for diagnosis. Using token exp directly in traces should only be done when approved, while still considering fingerprinting/privacy.

### 15.5. Cache hit has no remote CLIENT span

This is a normal characteristic. One can create a cache.lookup span with outcome=hit or record an event, without requiring all requests to have POST /introspect.

### 15.6. Cache does not replace authorization

A cached verified scope must still pass through current tenant/owner/business policies. The trace should have an authorization stage after a cache hit, rather than interpreting a cache hit as allow.

## 16. Latency breakdown and SLO investigation

| Signal | Where measured | Helps answer |
|---|---|---|
| HTTP request duration | RS SERVER | What is API p95/p99? |
| Bearer extraction duration | Authn filter | Is parsing abnormal? |
| Verified cache lookup duration | Cache decorator | Is the cache slow? |
| AS HTTP duration | CLIENT span | Is AS network/dependency slow? |
| Token profile check duration | Validation | How much time do aud/exp/type checks take? |
| Scope/tenant authorization duration | Policy | Is the policy DB/delegation bottlenecked? |
| AS dependency errors | AS client adapter | Timeout/TLS/429/5xx rates? |
| Validation outcomes | RS token stage | Invalid vs unavailable? |
| Cache hit ratio | Cache metrics | How much AS load is saved? |

### 16.1. Illustrating two latency groups

~~~text
Cache-hit traffic:
  API p95 = 52 ms
  AS calls = none on hits

Cache-miss traffic:
  API p95 = 224 ms
  AS HTTP p95 = 178 ms
~~~

Illustrative figures for explanation, not default SLOs.

### 16.2. Distinguish total latency from sum of spans

Spans can overlap, especially in reactive pipelines. Do not sum span durations to explain total duration without critical-path analysis.

### 16.3. Deadlines and timeout budgets

AS calls have connect/response timeouts and may have bounded retries. The RS must have an overall request deadline; do not configure layers to wait longer than the Client deadline. During an outage, traces should show the timeout budget ending early without generating a retry storm.

### 16.4. Metrics must not be taken blindly from sampled trace counts

Trace sampling typically drops many requests. KPIs for 401/403 rates, invalid/unavailable rates, and p95 require metrics/histograms with appropriate measurement coverage, not just counting traces in the UI.

## 17. ReactiveOpaqueTokenIntrospector decorator with Micrometer Observation

Spring Boot + Micrometer can turn Observations into traces when a tracing bridge/exporter is configured. A custom decorator measures the validation stage **without recording the token**.

### 17.1. Illustrative Java code

~~~java
package example.security.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import reactor.core.publisher.Mono;

public final class ObservedReactiveIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;
    private final ObservationRegistry registry;

    public ObservedReactiveIntrospector(
            ReactiveOpaqueTokenIntrospector delegate,
            ObservationRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return Mono.defer(() -> {
            Observation observation = Observation.createNotStarted(
                "oauth2.opaque.validation", registry);
            observation.lowCardinalityKeyValue(
                "oauth2.component", "introspector");
            observation.start();

            return Mono.defer(() -> delegate.introspect(token))
                .doOnSuccess(principal -> {
                    observation.lowCardinalityKeyValue(
                        "oauth2.validation.outcome",
                        principal != null ? "valid" : "empty");
                })
                .doOnError(error -> {
                    observation.lowCardinalityKeyValue(
                        "oauth2.validation.outcome", "failed");
                    observation.lowCardinalityKeyValue(
                        "oauth2.error.class", safeCategory(error));
                })
                .doOnCancel(() -> observation.lowCardinalityKeyValue(
                    "oauth2.validation.outcome", "cancelled"))
                .doFinally(signal -> observation.stop());
        });
    }

    private static String safeCategory(Throwable error) {
        // Explicit allowlist: do not emit error.getMessage()
        // or the raw token.
        if (error instanceof org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException) {
            return "invalid_token";
        }
        return "validation_failure";
    }
}
~~~

### 17.2. Value and limitations

- The outer Mono.defer creates one Observation per subscription; the inner Mono.defer converts even synchronous errors from delegate.introspect(token) into a reactive onError so doFinally can still stop the observation.
- doFinally stops the observation on success, error, or cancel.
- Data contains only enums/constant attributes, no token.
- Do not catch errors and return a default principal.
- Mono.empty is recorded as outcome=empty, yet **must not default to an authenticated principal**; a strict higher-level contract should handle it.
- **Parent spans in Reactor Context are not automatically right in every environment.** To ensure proper parent-child linkage, check the context propagation bridge/observation integration for the Spring Boot/Micrometer version and test the actual trace tree.

### 17.3. Do not call recordException unconditionally

Do not attach error.getMessage or full stacktraces to spans on sensitive paths if the application/library may throw exceptions containing tokens/URIs. Typed categories are a safer default defense line.

### 17.4. Do not create duplicate HTTP spans

Spring WebClient or the OTel Java agent can automatically create the CLIENT POST /introspect span. The decorator should only observe the custom stage. Avoid having one AS request produce two identical CLIENT spans due to auto + manual instrumentation.

### 17.5. Servlet uses a different interface

Servlet Resource Servers use the synchronous OpaqueTokenIntrospector, not ReactiveOpaqueTokenIntrospector. It can be measured inside try/finally and the corresponding Observation scope; do not copy Mono.defer code into Servlet.

### 17.6. Scope of the observed operation

If the decorator sits **after the cache** (cache on the outside), each cache hit can bypass the decorator and not create a validation span. If you want to observe both cache hits and misses, the placement of the decorator relative to the cache is crucial; test both branches according to the actual composition order.

## 18. AS HTTP instrumentation: do not capture credentials

Outbound introspection:

~~~http
POST /oauth2/introspect HTTP/1.1
Authorization: Basic <RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

### 18.1. Safe attributes

~~~text
span.kind = CLIENT
http.request.method = POST
server.address = as.example.vn (trusted allowlist)
url.path = /oauth2/introspect (if allowed by policy)
http.response.status_code = 200
oauth2.introspection.dependency_outcome = success
duration = 124ms
~~~

OTel HTTP attributes depend on semantic conventions/version; oauth2.* are custom fields.

### 18.2. Unsafe captures

~~~text
http.request.header.authorization = "Basic ..."
http.request.body = "token=opaque-token"
http.response.body = full AS introspection JSON
http.request.header.cookie = sensitive session
url.full = "https://as/?token=..."
exception.message = "request failed for Bearer ... "
~~~

### 18.3. AS returns 401/403

Record dependency_outcome=caller_unauthorized and HTTP status; do not record the Client secret or return the raw AS response to the Client. Do not infer that the end-user token lacks scope.

### 18.4. AS HTTP 200 with active=false

The outbound HTTP span succeeded, while the token validation stage is invalid. Do not log an AS availability incident because active=false is authoritative and the endpoint is running normally.

### 18.5. Collector redaction does not replace never-collect

Prioritize **never collecting** sensitive headers/bodies right at the SDK/agent. A Collector sanitizer is only a supplementary defense line; raw data may already have entered memory buffers, queues, crash dumps, or exporters before reaching the collector.

## 19. Propagation from Gateway to AS: defining who is trusted

A trace can originate from the Client, Gateway, or RS. W3C Trace Context supports technical correlation; it does not provide authentication by itself.

### 19.1. Client-supplied traceparent

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <OPAQUE_TOKEN>
traceparent: 00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-bbbbbbbbbbbbbbbb-01
tracestate: vendor=opaque-value
~~~

A Client can generate arbitrary trace IDs and tracestate. Do not trust traceparent as Client ID, tenant ID, user session, role, or evidence of a valid token.

### 19.2. Gateway policy

Depending on the trust level:

- **Trusted internal callers:** Gateway may accept a valid traceparent and create a child span.
- **Untrusted Internet callers:** Gateway may start a new root trace; still retain a safe external request ID for support if needed.
- **Cross-organization AS:** propagate context when contract, privacy, and sampling policies allow; otherwise, use an isolated trace.

There is no universal rule requiring that receiving a valid traceparent means continuing it. A threat model and policy for tracestate/baggage are needed.

### 19.3. Do not propagate user-derived baggage to the AS

A baggage header sent by the Client:

~~~http
baggage: tenant=beta,user_email=example%40invalid.test,access_token=SECRET
~~~

is not trustworthy metadata and could be copied to the AS/vendor. Block or scrub it at the edge; ideally **do not send sensitive baggage** outside the trust boundary, especially tokens, emails, custom user claims, specific IPs, and grant details.

### 19.4. When the AS does not support traceparent

The RS still has an outbound CLIENT span measuring request/response duration; the AS does not need to return a trace ID to know latency. Only AS-internal spans are missing; coordination with the AS is possible via a credential-free request ID.

### 19.5. Do not use trace ID as a token cache key

Trace context is diagnostic metadata and can change across requests for the same token. Verified introspection caching must be keyed by protected token identity and trust context, not by traceparent.

### 19.6. Trace propagation can affect sampling

An untrusted incoming sampled flag has no authority to force the backend to store every trace. The Collector/SDK must apply its own sampling/rate limits per security/privacy policy.

## 20. Sensitive-data inventory: which data must be strictly avoided?

Before enabling tracing, identify where each type of information can appear:

| Data | Common appearance points | Default policy |
|---|---|---|
| Raw opaque access token | Authorization header, introspection form | Never collect |
| Refresh token | Token endpoint, session/client store | Never collect |
| Authorization code / PKCE verifier | OAuth redirect/token exchange | Never collect |
| Introspection caller secret | Authorization Basic/private_key_jwt | Never collect |
| DPoP proof/JWK private material | DPoP header/key store | Do not capture raw proof/private key |
| mTLS private key/cert identifiers | TLS/handshake context | Never collect private key, limit cert metadata |
| Cookies/session IDs | Browser/session middleware | Never collect |
| Full introspection response | AS HTTP response | Do not collect wholesale |
| Subject/email/phone | AS attributes | Minimize; controlled audit only |
| Tenant memberships | Verified metadata/policy | Enum/allowlisted policy status, not raw list |
| OAuth scopes | AS/RS grants | Prefer policy ID/outcome; reviewed fixed scope IDs only |
| Audience/issuer | AS/RS profile | Prefer static configured resource/AS ID |
| Resource ID (order/user) | URL/path/database | Route template, not full path |
| Client IP | HTTP transport | Privacy classification, minimize/retention policy |
| Exception stacktrace/message | Failures | Sanitized category unless reviewed |
| Trace ID/span ID | Telemetry metadata | Allowed for correlation, not as credentials |

### 20.1. A common mistake: HTTP body capture

The RS sends POST /introspect with a form body containing the raw token. Enabling HTTP client body capture even just “to debug 401” can copy the credential into tracers, collectors, queues, vendors, backups, and support bundles.

### 20.2. Header names may be normalized automatically

Redaction configuration must handle all casing forms: Authorization, authorization, AUTHORIZATION. Beyond HTTP, tokens may also appear in WebSocket handshakes, exception contexts, query/body, or URL fragments in Client logs.

### 20.3. Span events are not a safe zone by default

An event may contain error.description, db.statement, message.payload, request.headers. Auto-added fields must also pass through data classification; do not review only developer-set attributes.

### 20.4. HMAC fingerprints do not make telemetry anonymous

An HMAC token fingerprint may protect the token value against brute force better than a plain hash, yet it can still **link all requests of one credential**. Use it only in internal caches if needed; do not export it to traces or dashboards by default.

### 20.5. Pay special attention to sampled error traces

Error traces are typically retained longer and shared with more people than success traces. Do not think “only capturing full headers on errors” is safe; that is exactly when credentials risk entering tickets/incident threads.

## 21. Sampling: keeping enough signal without storing credentials

Sampling decides **which traces are kept**, and does not replace the decision to redact data.

### 21.1. Head sampling

Decided early when creating the trace, before knowing whether the request errors. Advantage: reduces CPU/telemetry volume at the source; disadvantage: may miss rare AS timeout/validation bugs.

### 21.2. Parent-based sampling

Can inherit the sampled flag from a trusted caller or root sampler. For untrusted Internet traffic, a policy is needed so callers cannot force every request to sampled=1 and cause tracing cost/DDoS.

### 21.3. Tail sampling

The Collector decides to keep a trace based on outcome: latency, error category, span attributes. For example, prioritizing **AS timeouts**, **scope policy regressions**, and p99 latency. However, tail sampling must buffer spans temporarily, increasing memory/retention and data exposure; redaction at the source remains essential.

### 21.4. Do not treat all HTTP 401/403 as errors to keep 100%

A service may receive huge volumes of invalid-token requests or WAF blocks from scanners. Keeping all traces incurs high cost and risk, while statistical metrics still provide signal. Apply bounded sampling by reason/rate, and do not let attackers control trace cardinality.

### 21.5. Illustrative policy suggestion

~~~yaml
trace_sampling_policy_concept:
  successful_low_latency: "low probability"
  unexpected_dependency_errors: "higher bounded probability"
  validation_unavailable: "higher bounded probability"
  scope_denials: "bounded sampling + unsampled counter"
  invalid_random_tokens: "aggressively bounded"
  security_audit: "separate controlled pipeline"
~~~

This is a logical description, **not** an executable SDK/Collector config; thresholds depend on traffic, cost, privacy, and SLOs.

### 21.6. Sampling coverage must be measurable

If only 1% of traces are kept, a dashboard counting “2 invalid tokens” does not indicate whether there were actually 2 or 200. Use metrics for counts/rates; exemplars/trace links can be used to open a sample when needed.

### 21.7. Sampling and compliance

If audit regulations require keeping all security decisions, do not use sampled traces as audit. Record audit events independently through a system with appropriate RBAC, retention, and tamper-evidence.

## 22. Cardinality, cost, and privacy per attribute

An attribute with millions of distinct values makes search/metrics/backends expensive, increases data leakage, and can become an attacker-controlled signal.

### 22.1. Good low-cardinality attributes

~~~text
service.name = orders-api
http.route = /api/orders/{id}
oauth2.validation.outcome = valid|invalid|unavailable
oauth2.authorization.reason = missing_scope|tenant_denied|owner_denied
oauth2.introspection.cache_result = hit|miss|expired
oauth2.policy.version = v4
~~~

### 22.2. High-cardinality attributes to avoid

~~~text
http.target = /api/orders/123456789
oauth2.access_token = opaque-random-abc123
oauth2.subject = user-42
oauth2.tenant = arbitrary-tenant-id
oauth2.token_hash = HMAC(... raw token ...)
http.request.header.user-agent = arbitrary entire string
http.request.header.x-request-id = untrusted long string
~~~

For request IDs, use them only in limited trace correlation if policy allows, not as a **metric label** or baggage to all services.

### 22.3. Proper cardinality differs from span count

A trace with 12 spans can be cheaper than a trace with 3 spans containing megabytes of HTTP bodies/stacktraces. Cap value length, attribute count, event count, and payload size at the SDK/collector.

### 22.4. Rate limiting untrusted requests

Attackers can send countless malformed tokens to force invalid-token trace creation. Limit instrumentation overhead and trace ingestion; authentication denial must continue to fail closed when the telemetry pipeline slows down.

### 22.5. Avoid per-tenant dashboards without controls

If ops wants a breakdown by tenant, use separate approved analytics/audit data with field-level controls or aggregated groups; do not arbitrarily attach tenant IDs to every span and metric label.

## 23. Collector pipeline, sanitization, and access controls

A defense-in-depth model:

~~~mermaid
flowchart LR
    A["App instrumentation: safe allowlist"] --> B["OTel SDK buffers"]
    B --> C["Collector receiver"]
    C --> D["Attribute filter/transform"]
    D --> E["Sampling & batching"]
    E --> F["Export to approved backend"]
    F --> G["RBAC, retention, audit access"]
    H["Sensitive headers/bodies"] -.-> X["Never collect at source"]
~~~

### 23.1. Block at the source

- Do not capture Authorization/Cookie/Set-Cookie headers.
- Do not capture the introspection POST body or AS response body.
- Do not record raw tokens in exception text.
- Do not record URL queries containing tokens.
- Do not use telemetry request decorators to inject bearer secrets into spans.
- Do not expose token fingerprints via span attributes.

### 23.2. Collector defense-in-depth

The Collector can use filter/transform processors to strip sensitive keys if any leak through. Before applying, verify the syntax of the **actual OpenTelemetry Collector version** (OTTL syntax, processor IDs, pipeline order) and run synthetic canaries; do not assume all attribute names are identical across SDK versions.

### 23.3. Conditional processor pseudoconfig

~~~yaml
# PSEUDOCONFIG — review against deployed Collector version.
collector_sanitization_policy:
  remove_attributes:
    - "http.request.header.authorization"
    - "http.request.header.cookie"
    - "http.response.header.set_cookie"
    - "http.request.body"
    - "http.response.body"
    - "oauth2.token"
    - "oauth2.client_secret"
  deny_dynamic_prefixes:
    - "oauth2.raw_claim."
    - "auth.user."
  retain_only_approved_attributes_for_sensitive_spans: true
  avoid_export_on_sanitization_failure: true
~~~

Do not put this pseudoconfig directly into a production OTel Collector config; translate it into real processors supported by the project and write tests proving they run in the trace pipeline.

### 23.4. The Collector cannot cure every leak

If the SDK has already placed the token into an in-memory batch, local spool, crash dump, or debug endpoint before the Collector, stripping it at the Collector does not remove those copies. Audit diagnostics, support bundles, HARs, CI artifacts, and vendor exports as well.

### 23.5. Telemetry access permissions

Restrict who can view raw traces, query, or export; separate dev/staging/prod; use minimal retention, organizational data residency, access auditing, and regular reauthorization.

### 23.6. When a token is discovered exported to telemetry

This is a **credential leakage incident**, not merely a data quality issue. Stop the capture source, restrict access, assess the scope/token TTL, revoke/rotate appropriately, purge per lineage/retention limits, investigate AS/RS cache lag, and verify all sinks have stopped leaking.

## 24. Spring Security and Micrometer: where to attach instrumentation?

Applications may use Spring Boot Actuator + Micrometer Observation + OpenTelemetry bridge/SDK, or the OTel Java agent. Understand **auto-instrumented spans** vs. **manual security spans** to avoid double-counting.

### 24.1. Built-in telemetry points

- Inbound HTTP SERVER span.
- Outbound WebClient/RestClient CLIENT spans (if auto-instrumented).
- Database CLIENT spans.
- Caching observations depending on the adapter.
- Exception/status per HTTP instrumentation.

### 24.2. Points needing application-defined events

- Why Bearer token extraction failed.
- Cache verified result hit/miss/expired.
- AS authoritative active=false vs AS unavailable.
- Audience/expiration/token type rule failed.
- Scope authorization denied vs tenant/owner denial.
- Revocation freshness budget considered.
- Sender-bound proof failure.
- Policy version/rule used.

### 24.3. Do not rely on controller-only tracing

Bearer authentication can fail **before the Controller**. If instrumentation resides only in @RestController, a 401 invalid token trace will lack stage details. Attach safely in filters/introspectors/authorization handlers or sufficiently early Observation instrumentation.

### 24.4. Decorator placement relative to cache changes spans

~~~text
Option A:
  ObservationDecorator(
      CacheDecorator(
          RemoteIntrospector))
  => Every request has validation observation, cache hit included.

Option B:
  CacheDecorator(
      ObservationDecorator(
          RemoteIntrospector))
  => Cache hit bypasses ObservationDecorator.
~~~

The two approaches are not entirely identical. Choose based on measurement goals; test hit/miss spans and avoid creating duplicate spans around remote HTTP auto-instrumentation.

### 24.5. Reactive context propagation

In WebFlux, Reactor Context carries security and tracing context; do not assume ThreadLocal always works. Observation.start()/stop() does not guarantee child spans sit under the incoming SERVER span if the SDK/bridge is not configured for proper context propagation; verify the context graph via integration tests.

### 24.6. Blocking is an operational bug

A wrapper using synchronous HTTP introspection, Mono.block(), or Thread.sleep() on the event loop can collapse throughput. Instrument async latency without blocking; use StepVerifier/virtual time and appropriate load tests.

## 25. Trace error mapping and response semantics

The RS typically must classify:

| Validation state | Authorization state | Typical final response | Trace reason |
|---|---|---|---|
| No credential | Not evaluated | 401 challenge | missing |
| Inactive/expired/revoked | Not evaluated | 401 invalid_token | inactive/expired |
| Wrong audience/type | Not evaluated | 401 invalid_token contract | wrong_audience/type |
| Valid token | Missing required scope | 403 insufficient_scope | missing_scope |
| Valid token | Wrong tenant/owner | 403 or 404 | tenant_denied/owner_denied |
| AS unavailable | Not evaluated | 5xx per API contract | dependency_unavailable |
| All checks pass | Allowed | 2xx / domain outcome | allow |

### 25.1. Choose status matching the true failure source

AS caller HTTP 401/403 is an RS→AS integration failure. Do not copy the AS code verbatim into the Client HTTP response and do not label invalid_token or insufficient_scope if the AS has not verified the token.

### 25.2. Test response and trace simultaneously

A regression test can assert HTTP 403 + reason=missing_scope, no controller invocation. If the reason differs despite the same status (e.g., CSRF), the test must fail to warn that the policy was not enforced.

### 25.3. Response body is not a place to debug internal AS details

External errors should use neutral messages, with optional Problem Details containing safe type/status. Internal traces use enums/IDs; do not expose the AS hostname, private policies, token grants, or user/tenant IDs in the response.

### 25.4. Do not auto-retry on receiving 403

An OAuth Client refreshing tokens infinitely after a 403 missing scope will generate load without resolving the grant. Trace correlation can detect client_retry_loop with bounded metrics without storing access token identity.

## 26. Unit testing instrumentation: right outcome, no token leakage

A test that only asserts the introspector returns the right Principal does not prove the trace contains safe data.

### 26.1. Invariants to verify

~~~text
Given synthetic raw token = "TEST_ONLY_SECRET_LIKE_TOKEN"
When observed introspector returns verified principal
Then:
  trace has operation oauth2.opaque.validation
  outcome = valid
  no attribute contains synthetic token
  no event contains synthetic token
  no stacktrace contains synthetic token
  no Authorization header appears
  Mono completes normally
~~~

### 26.2. Testing success and failure separately

| Delegate behavior | Expected observation |
|---|---|
| Returns verified principal | validation.outcome=valid |
| Throws BadOpaqueTokenException | validation.outcome=failed, error.class=invalid_token |
| AS HTTP client times out | validation.outcome=failed, error.class=dependency_unavailable if mapper classifies it |
| Mono.empty() | validation.outcome=empty; higher layer rejects per contract |
| Subscription cancelled | validation.outcome=cancelled |
| Retry then succeeds | Count child AS calls, but do not double-count business operation |

### 26.3. Use an appropriate test ObservationRegistry and exporter

Micrometer ObservationRegistry can be attached to TestObservationRegistry or an OTel SDK in-memory exporter in unit/integration tests depending on dependency/BOM. Avoid asserting vendor-specific classes if the project may switch tracing backends.

Conceptual model:

~~~java
// PSEUDOCODE: adapt APIs to Micrometer/OTel version used by project.
TestObservationRegistry registry =
    TestObservationRegistry.create();

var observed = new ObservedReactiveIntrospector(
    token -> Mono.just(verifiedReadPrincipal()),
    registry);

StepVerifier.create(
    observed.introspect("TEST_ONLY_SECRET_LIKE_TOKEN"))
    .expectNextCount(1)
    .verifyComplete();

// Assert captured observation:
// name = oauth2.opaque.validation
// outcome = valid
// attributes/events contain no raw token.
// Add a test tracer/exporter when verifying actual spans.
~~~

The name verifiedReadPrincipal() is a test fixture, not a Spring built-in.

### 26.4. Testing cancellation and cleanup

A reactive Publisher can be cancelled by a Client timeout. If the Observation does not stop on cancel, the exporter has incomplete spans or memory leaks. doFinally handles multiple signal types; test with Reactor StepVerifier cancellation.

### 26.5. Testing nested AS spans do not double-count

When the delegate uses WebClient with auto-instrumentation, assert exactly **one HTTP CLIENT span** per AS request, plus one validation stage span if designed. If retries occur, there may be one CLIENT span per actual HTTP attempt; the validation stage remains a single logical operation.

### 26.6. Testing low-cardinality tags

Use multiple random synthetic tokens; all must produce the same outcome/route enum labels under identical conditions. No token, subject, or order ID becomes a new tag value. For metric labels, the number of combinations must have a clear upper bound.

## 27. WebFlux end-to-end test: HTTP status, spans, and no side effects

A useful test sends a **raw Bearer header** through Spring Security WebFlux Resource Server and uses an AS HTTP stub/fake introspector matching the assurance level to verify.

### 27.1. Test diagram

~~~mermaid
flowchart TD
    T["WebTestClient with synthetic Authorization: Bearer"] --> F["SecurityWebFilterChain"]
    F --> I["ReactiveOpaqueTokenIntrospector"]
    I --> A["Mock AS HTTP /introspect"]
    A --> V["Verified metadata"]
    V --> P["Scope/tenant/owner policy"]
    P --> C["Controller / Domain"]
    F --> R["In-memory trace exporter / test registry"]
    I --> R
    P --> R
    T --> X["Assert status, headers, body"]
    R --> Y["Assert spans, safe attrs, parent-child links"]
    C --> Z["Assert side effects only when authorized"]
~~~

### 27.2. Testing an inactive token

~~~java
// Test outline using WebTestClient and an AS stub.
client.get()
    .uri("/api/orders/123")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_INACTIVE")
    .exchange()
    .expectStatus().isUnauthorized();

// Then examine captured telemetry through test exporter:
//  - AS returned HTTP 200, active=false
//  - Validation outcome = invalid
//  - Reason = inactive
//  - No business call
//  - No raw token anywhere
~~~

Use synthetic markers and configure the AS stub with active=false. WebTestClient mockOpaqueToken() is unsuitable for testing the HTTP introspection path because it bypasses authn.

### 27.3. Testing insufficient scope

~~~java
client.post()
    .uri("/api/orders/123/cancel")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_READ_TOKEN")
    .exchange()
    .expectStatus().isForbidden();

// After controlling CSRF and domain fixtures:
// trace: token.valid, scope.denied, no business mutation.
~~~

If CSRF is enabled, the request might hit CSRF 403 **before the scope guard**. A valid CSRF fixture or production-equivalent stateless API config is required; a positive control with the cancel scope must pass.

### 27.4. Testing AS unavailable

Mock the AS to delay past the timeout or return 5xx. Assert the request does not reach the business controller, validation outcome=unavailable; HTTP status matches the application contract; no valid principal/fallback exists and no token leaks.

### 27.5. Verifying real parent-child IDs

If exact trace linkage is required, use a test exporter to verify the HTTP SERVER span is the parent of the validation/internal stage, and the outbound AS HTTP CLIENT span has the right context. With Reactor Context propagation, this test is especially important; merely seeing spans exist does not prove they belong to the same trace.

### 27.6. Sampling in tests

To inspect the full graph, use an SDK/test configuration with appropriate sampling (e.g., always-on in an isolated test environment). Do not enable always-on in production just to make tests easy to assert, and do not set 100% volume as a production target.

## 28. Testing leak-proof traces with synthetic canaries

A direct security test: use synthetic tokens/secrets with easily recognizable values and verify **none of those values appear in any inspectable telemetry sink**.

### 28.1. Canary examples

~~~text
Synthetic token: TEST_ONLY_DO_NOT_EXPORT_AT_7fa2
Synthetic RS client secret: TEST_ONLY_RS_SECRET_94cd
Synthetic refresh token: TEST_ONLY_REFRESH_3c19
Synthetic DPoP marker: TEST_ONLY_PROOF_MARKER_af08
~~~

Do not use live tokens, Client secrets, or real private keys as canaries.

### 28.2. Places prone to leakage to check

- In-memory traces after SDK instrumentation.
- OTel Collector receiver/export test backend.
- Attribute keys/values, span events, status descriptions.
- Auto-captured HTTP request/response headers and bodies.
- Exception event/error fields.
- Gateway access logs, Envoy/Nginx telemetry.
- APM trace details and vendor exports.
- Sampling/tail buffers, queue/spool files if accessible in the test environment.
- CI build/test output and HTTP HAR/support bundles.

### 28.3. Unit redaction is not enough

A custom span may not record the token, yet HTTP client instrumentation might automatically capture the Authorization header. Tests must run through the **whole pipeline** with production-equivalent app + auto-agent + collector configuration.

### 28.4. Checking canonicalized variants

A test token can appear in raw form, URL-encoded, Base64 (RS Basic credentials), case-changed header keys, or nested JSON fields. Do not generate encoded strings in logs; test them as sensitive patterns in an isolated environment.

### 28.5. If a leak is detected

Do not keep trying to “fix” it merely by hiding the field in the dashboard UI. Stop the producer, inspect the lineage across all sinks, restrict access, revoke/rotate impacted secrets per the exposure window, and verify purge/retention/backups. Dashboard masking does not mean deletion from storage.

### 28.6. Canaries are bounded evidence

Not seeing a synthetic marker in a test environment does not prove a leak can never happen across all framework versions/rare exception paths. Include negative tests for unusual headers, errors, and sampling, plus config reviews, least privilege, and periodic checks.

## 29. Sampling/Collector integration tests

A safe trace at the source does not guarantee the Collector processes it properly; conversely, the Collector dropping an attribute on the happy path does not guarantee all export paths are safe.

### 29.1. Required tests

| Test | Expected |
|---|---|
| Success trace through collector | Safe attrs remain, no credentials |
| Error 401/403 trace | Classified, no token/PII |
| AS timeout trace | Dependency unavailable, not invalid_token |
| Incoming baggage contains fake secret | Secret stripped/not propagated |
| Incoming tracestate unusually long | Parsed/limited according to W3C policy |
| Auto-captured Authorization header | Excluded at source and/or scrubbed |
| Response body contains AS metadata | Not exported |
| Queue/export retry | No secret in retries/logs |
| Collector transform fail | Safe failure behavior; no unfiltered export |
| Tail-sampling burst | Bounded buffers/memory |
| Untrusted sampled flag 01 flood | Rate/sampling policy still enforced |
| Exporter unavailable | App authn remains fail closed, request handling independent |

### 29.2. Tracing failure must not affect security decisions

If the Collector is unreachable, the RS must still verify opaque access tokens normally and reject invalid tokens. Telemetry exporting should be asynchronous/bounded and not create a fail-open condition; depending on the app, telemetry export can be throttled/closed to protect latency.

### 29.3. Do not store credentials in test artifacts

If a test detects a secret, report pass/fail + a sanitized explanation; do not print the entire span payload containing the secret to CI output. A secret-testing pipeline itself can become a leak.

### 29.4. Measure memory/throughput under tail sampling

Tail sampling holds traces to make decisions later; test peak memory, number of trace buffers, pressure during a 401 flood, and exporter backpressure. Security telemetry must not become a DDoS vector.

### 29.5. Vendor backend limitations

Each backend handles span retention, indexing, retention policies, and RBAC differently; do not assume transform/ingestion behavior is identical. Synthetic end-to-end query assertions on a real backend in staging with appropriate permissions may be needed.

## 30. Dashboards: combining traces and metrics to read problems accurately

A good dashboard separates authentication from authorization and dependency health.

### 30.1. Minimum dashboard panels

| Group | Signal | Question |
|---|---|---|
| API latency | p50/p95/p99 by route template | Which API is slow? |
| Validation success | valid / total attempts | What is the usable credential rate? |
| Invalid token | inactive, expired, wrong_audience | What are the authentication failures? |
| Validation unavailable | timeout, TLS, AS 429/5xx | To what extent can fresh tokens not be checked? |
| Authorization denials | missing_scope, tenant/owner denied | What is policy blocking? |
| AS dependency | request rate, latency, errors | Is the AS bottlenecked? |
| Verified cache | hit ratio, hard-TTL expirations | Is AS load reasonable, and is revoke lag controlled? |
| Saturation | Bulkhead rejects, queue depth | Is the RS overloaded? |
| Distributed traces | Representative sampled traces | Where is the critical path of an anomalous request? |
| Security | Credential leak canary alerts | Does telemetry contain sensitive data? |

### 30.2. Clear metric denominators

If validation_success_rate only counts requests with credentials that reach the introspector, do not divide by total traffic including public health/404. Define numerators/denominators at the exact stage.

Example:

~~~text
validation_success_rate =
  count(validation_outcome="valid")
  /
  count(validation_outcome in {"valid", "invalid", "unavailable"})

dependency_availability =
  AS_calls_without_transport_or_server_failure
  /
  total_AS_calls
~~~

These formulas describe principles; adjust for cache-hit requests, AS active=false responses, retry-attempt vs. logical operation, and traffic sampling.

### 30.3. Do not lump invalid tokens into AS failures

If an attacker sends 1000 fake tokens, the AS can return active=false successfully. That is not an AS availability incident. Separate the HTTP CLIENT error rate from the RS validation invalid rate.

### 30.4. Support drill-down

From an AS latency metric spike → filter representative traces with cache_result=miss → inspect outbound AS CLIENT duration. There is no need to view raw tokens to diagnose.

### 30.5. Safety when sharing dashboards

Dashboards may be shared widely; restrict subject/tenant-level drill-down by RBAC and avoid public links containing trace IDs if trace details contain sensitive metadata.

## 31. Alerting: alerting on the right signal and reducing noise

**Illustrative** alert definitions; must be tuned to actual SLOs/traffic.

### 31.1. AS dependency outage

~~~text
WHEN:
  AS timeout/HTTP 5xx rate significantly above baseline
AND:
  validation_unavailable_total is increasing
FOR:
  sustained observation window
ACTION:
  page on-call for AS/RS dependency chain
~~~

Do not trigger “AS down” just because invalid tokens increase while AS HTTP 200 active=false is normal.

### 31.2. Authz denials increase after deploy

~~~text
WHEN:
  403 missing_scope increases sharply after policy version change
AND:
  401 invalid_token and AS dependency errors remain stable
CHECK:
  route matcher and SCOPE_ mapping regressions
~~~

### 31.3. High cache miss ratio

~~~text
WHEN:
  cache misses increase + AS request volume increases
AND:
  API p95 latency increases
CHECK:
  cache evictions, key cardinality, hard TTL policy,
  new token burst, AS throttling
~~~

### 31.4. High revoked-token acceptance lag

There is no direct metric for every revoked token if the AS/RS do not coordinate. Use synthetic revoke probes and tests measuring worst-case lag per TTL contract; do not treat the absence of traces as proof of instant revocation.

### 31.5. Privacy alert

If a synthetic canary appears in the trace backend or Collector queue, a security incident response is required rather than just adjusting sampling. The alert should only indicate sink + class, **without sending the credential value in the alert message**.

### 31.6. Noise control

Authentication failures from random token scanners can be huge; alert based on rates, baselines, service-level consequences, and threat intel rather than paging on every 401. Do not weaken security denials to reduce alert volume.

## 32. Runbook for investigating failed request validation

A standard on-call procedure:

1. Obtain a safe request ID/trace ID; do not ask the user to send raw Bearer tokens.
2. Identify the HTTP status at the Gateway and RS; is there an RS SERVER span?
3. Check the token extraction enum: missing/malformed/present.
4. Check the cache result: hit/miss/expired. If hit, check freshness budget/TTL.
5. If miss, check the AS CLIENT span and HTTP status/latency.
6. AS HTTP 200: distinguish active=false from active=true, without logging raw responses.
7. If active=true, check validation outcome: aud/exp/token class/sender proof.
8. Check scope authorization rule ID and policy version.
9. Check tenant/owner/business domain denial if scope passed.
10. Confirm HTTP error mapping matches 401/403/404/5xx.
11. Compare metrics before/after deploy, AS latency, cache ratio, Bulkhead rejects.
12. Reproduce with synthetic tokens in staging, without using production secrets.
13. Verify no side effects on the denied path.
14. If telemetry leaked, classify as a separate incident, stop collection/contain/revoke/purge appropriately.
15. Document remediation/regression tests and access-controlled dashboard links.

### 32.1. Short diagnostic tree

~~~mermaid
flowchart TD
    A["Unexpected 401/403/5xx"] --> B{"Reached RS?"}
    B -->|"No"| C["Gateway/WAF/CORS/route"]
    B -->|"Yes"| D{"Credential parsed?"}
    D -->|"No"| E["Missing/malformed Bearer: 401/400"]
    D -->|"Yes"| F{"Verified cache hit?"}
    F -->|"No"| G{"AS call successful?"}
    G -->|"No"| H["Timeout/TLS/429/5xx/caller credentials"]
    G -->|"Yes"| I{"AS active and profile valid?"}
    F -->|"Yes"| I
    I -->|"No"| J["401 invalid_token/profile failure"]
    I -->|"Yes"| K{"Scope granted?"}
    K -->|"No"| L["403 insufficient_scope"]
    K -->|"Yes"| M{"Tenant/owner allowed?"}
    M -->|"No"| N["403 or 404 domain denial"]
    M -->|"Yes"| O["Application/DB/business layer"]
~~~

### 32.2. When a trace is missing

The trace may not have been sampled or may have been dropped by the Collector/exporter. Use safe metrics/logs and check sampling/collector health; do not conclude the request did not happen just because the trace cannot be found.

### 32.3. Correlation technique when two systems have independent traces

If the AS does not accept traceparent, the RS has an internal outbound AS request ID and the AS has its own request ID. Timestamps/AS request metadata can be cross-referenced through a policy-compliant support workflow, without sending tokens or secrets as correlation keys.

### 32.4. Required outcomes

An incident report should distinguish: root cause in AS/RS/Gateway/domain, impacted routes, time window, error class, side effects/data leakage risk, fixes, verifying tests, and notification/revocation policies when needed.

## 33. Case study 1: HTTP 401 rises while AS remains healthy

### 33.1. Context

After deploying orders-api, the 401 rate rises manyfold. On-call suspects the Authorization Server is failing.

~~~text
API GET /api/orders/{id}: 401 rate up
AS POST /introspect HTTP 200 rate stable
AS latency p95 normal
Validation inactive count rising
~~~

### 33.2. Typical trace

~~~text
SERVER GET /api/orders/{id}             121 ms
  verified_cache.lookup                miss
  CLIENT POST /oauth2/introspect        98 ms [HTTP 200]
  token.validation.outcome              invalid
  token.validation.reason               inactive
  Final HTTP status                    401
~~~

### 33.3. Diagnosis

The AS is working and returning authoritative active=false. Possible causes are Clients sending old tokens/refresh tokens by mistake, the AS having just revoked tokens, or RS/AS routing to an incorrect issuer/caller context.

### 33.4. If using only final status

A dashboard lumping all 401s into AS failures would lead the ops team to scale up the AS uselessly. The trace shows networking is fine; tokens are being deemed inactive.

### 33.5. Safe checks

- Compare AS ID/introspection caller configuration via static config, without dumping secrets.
- Review change logs of AS token policy/revocation.
- Use synthetic tokens to check token class, audience, and issuer route.
- Measure invalid token rate by service/route, not token/user/tenant IDs.
- Check Client refresh/retry loops via aggregate metrics.
- Do not ask users to send raw access tokens for debugging.

### 33.6. Lesson

**HTTP 401 alone does not prove an AS outage**. Distinguish AS HTTP status from token active and profile validation outcomes.

## 34. Case study 2: AS outage causes latency and validation unavailable

### 34.1. Context

The RS→AS connection is slow. Cache hits still serve some requests, but new tokens or expired caches must introspect.

~~~text
API p95 rises on cache miss
verified_cache.hit_ratio = 0.72
AS timeout increases
validation_unavailable increases
invalid_token remains stable
~~~

### 34.2. Cache miss trace

~~~text
SERVER GET /api/orders/{id}              1050 ms
  opaque.validation                     1010 ms
    verified_cache.lookup                  2 ms [miss]
    CLIENT POST /oauth2/introspect      1000 ms [timeout]
  validation.outcome                   unavailable
  Final HTTP status                    503 [custom API contract]
  No domain operation
~~~

### 34.3. Mistake

A catch-all converts timeouts into AccessDeniedException, leading to HTTP 403 insufficient_scope. Clients may refresh/retry endlessly even though missing permissions are not the problem.

### 34.4. Handling approach

- Classify timeout/TLS/AS HTTP 5xx as dependency unavailable.
- Do not create a principal without a verified cache entry within hard TTL.
- Bound deadlines, retries, backoff, and Bulkheads.
- Circuit breakers have a dedicated outcome enum: circuit_open.
- Only use cache entries within the security TTL per the revocation risk budget.
- When the AS recovers, check expired/revoked tokens against fresh state.
- Alert on validation_unavailable alongside AS CLIENT latency/errors, not final status alone.

### 34.5. Testing no bypass

Mock the AS stub to delay past the timeout; assert no new authenticated principal, no controller/DB mutation calls, no raw token appearing in traces, and no extension of stale cache.

### 34.6. Lesson

**An AS outage is validation unavailable**, not 403 due to missing permissions. Availability must never be traded for authentication bypass.

## 35. Case study 3: 403 increases after scope permission change

### 35.1. Context

Before migration, the app allowed POST cancel with orders:write; the new version requires orders:cancel. The AS still issues tokens with only orders:write to many Clients.

### 35.2. Before/after traces

~~~text
Before:
  token.valid = true
  policy.version = v3
  scope_check = allow
  POST cancel = 200

After:
  token.valid = true
  policy.version = v4
  scope_check = deny
  reason = missing_scope
  POST cancel = 403
~~~

AS latency and active rates remain normal, so this is not an AS outage.

### 35.3. No need for the full granted scope list

An attribute policy_rule_id=orders.cancel and reason=missing_scope are enough to locate the changed rule. A user's list of capabilities/tenant-specific grants should not be broadcast in telemetry.

### 35.4. How is a domain 403 different?

Token has the right scope, yet the order belongs to another tenant: scope_check=allow, object_check=deny, reason=tenant_denied; external 403 or concealment 404. Do not attach insufficient_scope to a domain ownership failure.

### 35.5. Remediation

- Compare policy code v3/v4 and AS client allowed/granted scopes.
- Build a valid migration/consent/admin grant flow if needed.
- Do not add scopes arbitrarily just to eliminate 403s.
- Check cached principals holding old policy version mappings.
- Test read-only/write-only/cancel-only, tenant/owner.
- Alert on 403 missing_scope by policy_version after release.

### 35.6. Lesson

**Authz policy regressions have a different trace signature from invalid tokens or AS outages**. Accurate classification enables fixing the right place.

## 36. Case study 4: Token leaked in APM trace even though app did not log

### 36.1. Context

Developers did not log the Authorization header in the controller. However, newly enabled HTTP instrumentation captured outbound POST bodies to debug latency, causing the introspection form containing the raw token to be exported to the APM vendor.

### 36.2. Leak flow

~~~mermaid
flowchart LR
    R["RS introspection body: token=secret"] --> A["Auto HTTP body capture"]
    A --> B["SDK span buffer"]
    B --> C["Collector queue"]
    C --> D["APM backend raw storage"]
    D --> E["Dashboard / support export"]
~~~

### 36.3. Dashboard masking does not solve it

Credentials may reside in SDK buffers, Collector queues, raw storage, backups, and support exports. UI masking only hides display; it does not delete copies.

### 36.4. Incident response

1. Stop producer capture and block the exporter if needed.
2. Restrict RBAC/access and determine the exposure window.
3. Inventory affected token/Client secret classes.
4. Evaluate revoking access/refresh tokens and rotating the RS introspection caller secret.
5. Check RS positive introspection cache TTL/revoke lag.
6. Purge by data lineage, clarifying backup/immutable/legal hold limits.
7. Add synthetic canary tests across the entire telemetry pipeline.
8. Review collector/vendor configs and secure incident evidence.

### 36.5. Never collect beats redaction

Collector redaction is only defense-in-depth. If a token was ever captured at the source, one cannot conclude it has not been stored elsewhere.

### 36.6. Lesson

**Tracing token validation must not create additional bearer token leak points.** Use safe enum attributes and spans, not HTTP bodies/headers.

## 37. Anti-patterns in trace request validation

| Anti-pattern | Consequence | Better practice |
|---|---|---|
| Log Authorization: Bearer into span | Exposes access token | Never collect |
| Capture full POST /introspect body | Exposes opaque token | Disable HTTP body capture |
| Record AS Basic credentials | Exposes RS Client secret | Only record caller auth outcome |
| Record full AS JSON response | Exposes sub/scope/tenant/metadata | Safe enums |
| Record raw token suffix/prefix | Correlation/credential leak | Do not record any part of raw token |
| Use plain SHA-256(raw token) as trace ID | Links credential requests | Separate random trace ID |
| Put HMAC token fingerprint on metrics | High cardinality/privacy | HMAC only in internal cache if needed |
| Pass token via baggage | Propagates secret across services | Baggage allowlist |
| Trust traceparent as user identity | Trace spoofing | AS verified authentication |
| Let Client decide sampling=100% | Telemetry DoS | Trusted sampling policy |
| Put tenant/owner IDs into tracestate | Cross-boundary data leak | Do not use tracestate to hold PII |
| Auto-capture HTTP Cookie | Session hijacking risk | Header exclusion |
| Full URL with token query into span | Credential leak | Token in header; route template |
| Record arbitrary error.getMessage | Exception may contain secret | Safe error category |
| Set trace attrs from X-Role/X-Tenant-ID | Fake diagnostic/metadata | Trusted decision only |
| Create spans for every scope/role string | CPU/backend overload | One authorization span/event |
| Duplicate AS HTTP CLIENT spans | False latency/call count | Use auto HTTP span + custom stage |
| Trace only controller | Misses 401 from auth filter | Instrument security boundary |
| Do not measure cache hits | Mistake missing AS span for bug | Cache outcome stage |
| Lump AS HTTP 200 active=false into AS outage | False alerts | Separate dependency/validation |
| Lump AS timeout into invalid_token | Wrong root cause | validation_unavailable |
| AS caller 403 => end-user insufficient_scope | Wrong trust boundary | RS–AS integration error |
| Every 403 => missing scope | Hides CSRF/WAF/tenant deny | Denial-source enum |
| Every HTTP 4xx span ERROR | Operational noise | Follow semantic conventions |
| Catch-all returning fallback principal | Authentication bypass | Fail closed |
| Cache hit => authorization allow | Skips tenant/owner | Apply authorization separately |
| Cache verified principal by subject | Authority bleed between tokens | Per-token trust-context key |
| Infinite sliding positive cache TTL | Revoked scope persists forever | Hard TTL |
| AS outage extends expired cache | Fail-open | No stale extension |
| Sampled traces used as complete audit | Loses mandatory events | Separate audit pipeline |
| Capture 100% invalid-token flood | Cost/memory DoS | Bounded sampling + counters |
| Scrub only dashboard UI | Raw storage still has secrets | Never collect + collector defense |
| Collector exporter failure blocks RS | Observability outage spreads to authn | Async bounded telemetry |
| Do not check Reactor tracing context | Orphan spans | Test parent-child graph |
| Do not test auto-agent headers | Credential leak outside app logs | End-to-end canaries |
| Label metrics by token/user/order | Cardinality and privacy | Enums/route templates |
| Store all traces indefinitely | Privacy/retention risk | RBAC + retention policy |
| Public dashboard trace detail | Sensitive metadata disclosure | Controlled access |
| Token appears in alert message | Widespread credential leak | Alert on sink/class, not value |

### 37.1. Design-level review checklist

Before production, reviewers must answer:

1. Can an AS timeout be explained without collecting tokens?
2. Is AS HTTP 200 active=false being counted as an AS error?
3. Does a cache-hit request still check audience/expiry and scope/tenant/owner?
4. Can credentials enter auto-instrumentation, debug HTTP clients, or agents?
5. Which Client traceparent/baggage is the AS permitted to see?
6. Which vendors/regions do traces go to, and who has access?
7. Do metrics remain accurate when sampling rates change?
8. Can a telemetry failure cause authn to fail open, hang requests, or bypass rules?
9. Which negative tests check cases where spans are absent due to sampling?
10. To what extent can a leaked token be revoked/purged from the entire pipeline?

## 38. Trace request validation test matrix

| Scenario | Trace / behavior to verify |
|---|---|
| Protected request without Bearer | 401; missing_credential; no AS call |
| Malformed Bearer | Error category, no raw header |
| Bearer sent via multiple methods | invalid_request semantics, do not log token |
| Credential present, active=false | AS HTTP 200; token invalid; 401 |
| Token revoked | 401 after freshness policy |
| Token expired | invalid profile; do not authorize |
| Token wrong audience | reason=wrong_audience; return no data |
| Token type refresh/ID token | Reject as invalid for RS |
| Token active, valid scope/tenant | Validation allow, policy allow, business response |
| Token active yet missing scope | 403 insufficient_scope, no operation |
| Sufficient scope yet wrong tenant | 403/404 domain denial |
| Sufficient scope, valid tenant, wrong owner | Domain owner denied |
| Sufficient scope yet invalid business state | Proper domain error classification |
| AS HTTP 200 active=true | Dependency success; profile checks proceed |
| AS HTTP 200 active=false | Dependency success; validation invalid |
| AS HTTP 401 due to bad RS caller secret | caller_unauthorized, not user invalid |
| AS HTTP 403 due to RS caller forbidden | caller_unauthorized, not insufficient_scope |
| AS HTTP 429 | throttled/unavailable, bounded retries |
| AS HTTP 500/503 | dependency error, no principal |
| AS DNS/connection timeout | validation_unavailable |
| AS TLS verification failed | tls_error, not accepted |
| AS malformed JSON | invalid_response, no principal |
| AS circuit breaker open | circuit_open, no remote call |
| Bulkhead capacity full | capacity_rejected, fail closed |
| Cache miss | Cache event plus AS CLIENT span |
| Cache hit | Cache hit, no AS CLIENT span expected |
| Cache expired | Fresh validation required |
| Stale cache extends after revoke | Security test must fail |
| Cache key by same sub/different tokens | Must not share authorities |
| Cache context wrong audience/AS | Must not share principal |
| Policy version changes | Current policy applied |
| DPoP proof invalid | proof_invalid, not missing scope |
| DPoP replay jti | Reject per sender-proof policy |
| mTLS cert mismatch | Reject despite active token |
| Client traceparent invalid | Safe reject/new root behavior |
| Untrusted incoming sampled flag | Cannot force unlimited storage |
| Incoming baggage contains fake token | No onward propagation |
| AS does not accept trace context | RS outbound CLIENT span still present |
| Cross-organization AS trace | Trust policy respected |
| Auto-captured Authorization header | Synthetic canary must not export |
| Introspection form body captured | Synthetic canary must not export |
| AS response full JSON captured | Sensitive fields absent from trace |
| Error exception message contains token marker | Safe category only |
| Long URL/query token marker | Not in url.full/span names |
| Different auth header casing | Redaction remains effective |
| Token HMAC fingerprint as trace attr | Test fails |
| Object ID as metric label | Test fails |
| Dynamic tenant ID metric label | Bounded cardinality / privacy policy |
| Duplicate HTTP CLIENT spans | Test detects double instrumentation |
| HTTP AS span on cache hit | Test detects incorrect instrumentation |
| Controller-only 401 | Test detects missing security tracing |
| Reactive parent-child propagation | Same correct trace and hierarchy |
| Mono cancellation | Observation finished without leak |
| AS response delayed | Duration captures timeout budget |
| Three concurrent tokens | No cross-principal context |
| Many unique fake tokens | Bounded trace/export and Bulkhead |
| Sampling 1% | Aggregate counters remain accurate |
| Tail sampler full queue | Bounded memory, redaction before buffering |
| Collector transform disabled | Synthetic canary test fails |
| Collector exporter unavailable | Authn remains fail closed, no hang |
| Vendor raw trace export | No canary/secret |
| Security audit events | Separate from sampled traces |
| AS 401 spike after deploy | Diagnosis distinguishes inactive from AS outage |
| 403 spike after policy v4 | reason=missing_scope; policy ID |
| AS outage + cache hit | Allowed only within verified hard TTL |
| AS outage + cache expired | No fresh principal, fail closed |
| WAF 403 before RS | Gateway source identifiable |
| CSRF 403 before authorization | Not wrongly classified missing_scope |
| HTTP response 401/403/5xx | Consistent trace reason and external contract |
| Denied business write | No DB update/outbound event |

### 38.1. Test layers and evidence

~~~text
UNIT / MICROMETER:
  observation name, outcome enum, no token tags,
  Mono success/error/cancel and cleanup.

SPRING SECURITY INTEGRATION:
  raw Bearer header through Resource Server,
  active=false, insufficient_scope, audience, tenant,
  HTTP status + internal policy outcome + no side effect.

AS HTTP STUB:
  AS call status, form body redaction, active response,
  timeout, 429/5xx, bad caller credentials, cache miss path.

COLLECTOR / EXPORT:
  synthetic canary does not reach any approved sink,
  drop unsafe headers/bodies, correct bounded sampling.

RUNTIME / INCIDENT:
  W3C propagation across trust boundaries, AS latency,
  cache TTL/revoke lag, vendor access, SLO dashboard and alerts.
~~~

### 38.2. Negative controls

A passing test must prove that what is being tested **was actually triggered**. For example, a 403 missing-scope test must have a valid token, right audience, valid CSRF if needed, and domain fixtures allowing the action, to avoid a 403 caused by CSRF producing a false-positive test.

### 38.3. Do not output canaries in test failures

Tests can assert the absence of secret markers in spans, but when failing, do not dump raw span JSON containing the marker to CI logs. Instead report the sink/attribute class name and a redacted diff, and inspect details in a restricted environment.

## 39. Production deployment checklist for trace request validation

### 39.1. Design and trust boundaries

- [ ] Clearly identify RS, AS, Gateway, cache, domain service, and telemetry sinks.
- [ ] Have a threat model for Client-supplied traceparent/tracestate/baggage.
- [ ] Do not use trace IDs as user identity, token ID, or access grant.
- [ ] Have a propagation policy for RS → AS, especially across organizations.
- [ ] Do not send subject/tenant/credentials in baggage/tracestate.
- [ ] All Client-supplied headers are parsed/limited per W3C policy.
- [ ] Have static, allowlisted AS/resource IDs when tags are needed.
- [ ] Aud/exp/token type/sender binding checks remain independent of tracing.
- [ ] No instrumentation alters the principal or authorization decision.
- [ ] Tracing an unknown token does not have to call the AS if the request is malformed.

### 39.2. Span graph and outcome taxonomy

- [ ] Have HTTP SERVER spans for protected requests per instrumentation setup.
- [ ] Have HTTP CLIENT spans for actual AS introspection calls.
- [ ] Have a validation stage or event sufficient to distinguish invalid/unavailable.
- [ ] Cache hit/miss/expired have safe outcomes.
- [ ] Do not require an AS span on a cache hit.
- [ ] Do not double-instrument AS CLIENT spans.
- [ ] Scope check and tenant/object policy have safe decision reasons.
- [ ] Missing Bearer yields 401, active=false yields 401 invalid_token, missing scope yields 403.
- [ ] AS caller HTTP 401/403 are distinguished from Client-facing statuses.
- [ ] AS HTTP 200 active=false is not counted as AS unavailable.
- [ ] AS timeout/TLS/429/5xx are not counted as invalid_token.
- [ ] Span parent-child relationships are tested across Reactor Context if using WebFlux.
- [ ] Mono completion/error/cancel all finish the Observation.
- [ ] Error attributes use enums, not raw exception messages.
- [ ] Route tags are templates, without object IDs.

### 39.3. Sensitive data, privacy, and retention

- [ ] Do not collect raw bearer access tokens.
- [ ] Do not collect refresh tokens, authorization codes, or PKCE verifiers.
- [ ] Do not collect introspection caller Client secrets/Basic Authorization.
- [ ] Do not collect private keys or raw sender proofs.
- [ ] Do not capture introspection form bodies or complete AS JSON.
- [ ] HTTP Cookie/Set-Cookie/Authorization headers are excluded at the source.
- [ ] Exception message/stacktrace capture is checked for secret leakage.
- [ ] Full URLs/queries containing tokens do not enter span names/tags.
- [ ] Do not put token fingerprints, user IDs, or tenant IDs in metric labels.
- [ ] Auto-instrumentation/agents are checked beyond custom code.
- [ ] Collector has defense-in-depth sanitization and regression tests.
- [ ] SDK buffers/collector queues/vendor raw exports are all under control.
- [ ] Have retention/data residency matching legal/privacy policies.
- [ ] RBAC and access auditing protect trace query/export.
- [ ] Synthetic canary tests do not dump secrets in CI on failure.
- [ ] Have an incident runbook to revoke/rotate/purge if a leak is detected.

### 39.4. Sampling, performance, and resilience

- [ ] Head/tail sampling policy has a clear budget by traffic.
- [ ] Untrusted sampled flag cannot force unlimited trace storage.
- [ ] Invalid-token floods do not cause unbounded memory/trace cost growth.
- [ ] Collector tail-sampling buffers are bounded.
- [ ] Metrics for counting errors have coverage independent of sampling.
- [ ] Audit events requiring completeness are stored in a separate pipeline.
- [ ] Telemetry exporter failures do not block token validation.
- [ ] AS dependency has appropriate timeouts/bounded retries/Bulkheads.
- [ ] No blocking HTTP/Mono.block on the WebFlux event loop.
- [ ] Cache hard TTL does not exceed exp/revoke lag budget.
- [ ] Cache does not self-extend stale authority during an AS outage.
- [ ] Cache key follows token/trusted AS/caller/resource/policy context.
- [ ] Have tests for concurrent same token and unique-token floods.
- [ ] High-cardinality attributes/counts/sizes are bounded.
- [ ] SLO latency is measured by hit/miss and route.

### 39.5. Tests, dashboards, and operations

- [ ] Have unit tests for decorator valid/invalid/unavailable/cancelled outcomes.
- [ ] Have integration tests for raw Authorization headers through the RS.
- [ ] Have AS HTTP stub tests for active=true/false, 429/5xx/timeout.
- [ ] Have 401 vs 403 vs 404 vs 5xx semantics tests.
- [ ] Have no-side-effects assertions for denied business writes.
- [ ] Have collector/vendor synthetic canary smoke tests.
- [ ] Have parent-child trace propagation tests.
- [ ] Have Gateway WAF/CSRF denial source tests when applicable.
- [ ] Dashboards distinguish AS health from invalid-token rates.
- [ ] Have missing_scope spike metrics by policy version.
- [ ] Have cache hit ratio and AS HTTP latency metrics.
- [ ] Have dependency unavailable alerts with reasonable thresholds/baselines.
- [ ] Have token leakage alerts that do not emit credential values.
- [ ] On-call runbooks do not ask users to send real tokens.
- [ ] Have a review process for SDK/instrumentation/collector changes.
- [ ] On every authn/authz deploy, the regression suite runs in CI.
- [ ] API/OTel/Spring docs match the deployed version/BOM.

## 40. Self-check questions and hands-on exercises

### 40.1. Theory questions

1. How does trace request validation for an opaque token differ from an HTTP access log?
2. Why should the Authorization header not be recorded in a span?
3. At which boundary does opaque token introspection create a dependency call?
4. Does AS HTTP 200 prove the access token is active?
5. How does active=false differ from an AS timeout on a trace?
6. Should an active=true token with the wrong audience be treated as valid?
7. Why is 403 missing_scope different from 403 tenant_denied?
8. Why is an AS CLIENT span unnecessary on a positive cache hit?
9. Does a cache hit replace the object/tenant authorization check?
10. Can W3C traceparent be used to prove identity?
11. Can tracestate and baggage carry PII or tokens?
12. When should a new trace root be started at the Gateway?
13. When the AS does not accept trace context, can the RS still measure latency?
14. How do traces and audit events differ when sampling is enabled?
15. Can a sampled trace count accurately measure the total number of 401s?
16. What risks does tail sampling pose regarding memory and data exposure?
17. Which trace attributes are application-defined and which belong to OTel HTTP conventions?
18. Why are route templates better than full URL paths?
19. Why should token HMAC fingerprints also not be exported to traces?
20. Does an AS caller HTTP 403 mean the Client lacks an OAuth scope?
21. When is it necessary to separate validation_outcome and dependency_outcome?
22. Why should HTTP 4xx not automatically turn every dependency span into ERROR?
23. On Spring WebFlux, why is Reactor Context propagation important?
24. How do Mono.defer and doFinally help instrument reactive introspection?
25. Why can an AS HTTP call produce two duplicate spans?
26. When should an internal event be used instead of creating a span for each scope?
27. What happens if the Collector exporter becomes unavailable?
28. Does Collector redaction guarantee a token was never collected?
29. When is it necessary to revoke/rotate secrets if a token is seen in an APM trace?
30. How does a positive cache hard TTL relate to revocation lag?
31. Why can caching principals by sub/client_id be a vulnerability?
32. Which trace helps distinguish an AS outage from a policy scope migration?
33. What is the method for testing telemetry leaks using synthetic canaries?
34. Why must canary tests check vendor raw exports rather than only the dashboard UI?
35. Is a request returning 403 while the domain still mutates the DB a security bug?
36. How is metric cardinality affected if labels contain token/user IDs?
37. When changing head sampling from 10% to 1%, which metrics still need to remain stable?
38. Where are trace backend privacy/retention/RBAC important?
39. When a cache hit has no outbound AS span, how should on-call investigate?
40. Who decides which trace context is propagated across a cross-organization AS?

### 40.2. Exercise 1 — construct the right span graph

Resource API GET /api/orders/123 receives a valid Bearer token. Cache miss, AS HTTP 200 active=true, valid aud, valid scope, tenant/owner policy passes, database query succeeds.

Construct a graph containing SERVER, INTERNAL, and CLIENT spans in order. For each span record an **outcome enum and duration**; do not record the token, full URL containing order ID, or subject identity. Then replace cache miss with cache hit and point out which span disappears.

### 40.3. Exercise 2 — classify errors

Given:

~~~text
A. AS HTTP 200, active=false.
B. AS HTTP 401 do RS caller Client secret sai.
C. AS read timeout.
D. Token valid, scope chỉ orders:read, route cần orders:cancel.
E. Token có scope đúng nhưng Order thuộc tenant khác.
F. Gateway/WAF từ chối request trước khi tới RS.
~~~

Specify: token validation outcome, dependency outcome, authorization reason (if any), HTTP status per API contract, and spans that must not appear. Do not call B/C end-user insufficient_scope.

### 40.4. Exercise 3 — fix a trace leaking tokens

Suppose HTTP client instrumentation records:

~~~text
span.name=POST /oauth2/introspect
http.request.header.authorization="Basic TEST_ONLY_RS_SECRET"
http.request.body="token=TEST_ONLY_OPAQUE_ACCESS"
as.response.body={"active":true,"sub":"user-42"}
~~~

Do the following:

1. Identify each sensitive field.
2. Remove capture at the producer and add collector defense-in-depth.
3. Replace with static HTTP method/path, HTTP status, duration, and outcome enums.
4. Design a synthetic canary test across exporter/collector/vendor.
5. Describe the incident plan if the field has already entered APM storage, without printing the token value in alerts.

### 40.5. Exercise 4 — implement an Observation decorator

Write a ReactiveOpaqueTokenIntrospector decorator:

- One Observation per subscription.
- No token/credential attributes.
- Outcome valid when delegate returns a trusted Principal.
- Outcome invalid for authoritative inactive exception.
- Outcome unavailable for typed AS timeout/TLS/HTTP 5xx.
- Stop observation on success/error/cancel.
- No fallback principal.
- Set up a collector/exporter test to prove proper parent-child traces and no duplicate AS CLIENT span.

### 40.6. Exercise 5 — trace cache revocation

AS confirms Token T has the cancel scope; RS caches for 8 seconds. AS revokes at t=3. Design the trace from t=0 to t=9 for cache fill, hit, expired, fresh introspection, and authorization denial. Use a fake Clock/Ticker, verify no sliding TTL, and verify the old principal is not used if the AS has an outage after the hard TTL.

### 40.7. Exercise 6 — sampling and cardinality

An RS receives 2 million requests/day, including many random invalid tokens. Propose:

- Metrics with full coverage to calculate 401/403 and AS unavailable rates.
- Bounded head/tail tracing policy, prioritizing AS timeouts.
- Cardinality budget and route template conventions.
- No capture of raw token/user/tenant IDs.
- Appropriate backend retention/RBAC.
- Tests with untrusted incoming sampled flags, high-rate invalid tokens, and Collector queue failures.

No need to calculate hypothetical monetary costs; just present trade-offs and risk boundaries.

### 40.8. Exercise 7 — build an incident runbook from traces

Right after a deploy, 403s spike rapidly while AS HTTP 200 active=true remains stable. Use trace outcomes/decision reasons/policy_version to find out whether:

- Scope mapping changed.
- A Gateway route matcher rewrote incorrectly.
- CSRF blocked POST before the OAuth scope check.
- Tenant/owner domain policy changed.
- Cache is holding old mapped authorities.

Provide a synthetic test reproducing each hypothesis, verifying no business side effects and requiring no raw credentials.

### 40.9. Exercise 8 — verify traceparent/baggage trust

An anonymous Client sends a traceparent with sampled flag 01 and baggage containing a fake token/email/tenant. Describe how the Gateway/RS parses/rejects/rotates context per policy; verify baggage is not sent to the AS and telemetry exporter; prove no user identity or grant is taken from trace headers.

### 40.10. Exercise 9 — design dashboards and alerts

Propose a dashboard including API p95 by route, AS HTTP latency, validation valid/invalid/unavailable, missing_scope/tenant_denied, cache hit/miss, Bulkhead rejections, and error budget. Distinguish:

- Increase in invalid_token with a healthy AS.
- Increase in validation_unavailable due to AS network.
- Increase in missing_scope after policy deploy.
- Increase in cache miss and AS load due to eviction.

Write trial thresholds with explanations on how to tune against actual baselines, without assuming a single value fits every system.

**Remember:** Good trace request validation must show **the path and decisions that occurred**, without collecting raw credentials. For opaque access tokens, distinguish **AS HTTP call**, **token state active/invalid/unavailable**, **audience/expiry/token type checks**, **scope authorization**, and **tenant/owner domain authorization**. Combine spans/traces for the critical path, metrics for rates and latency, and controlled logs/audits; protect W3C trace propagation, sampling, collector, retention, and RBAC. Use safe enum attributes, route templates, synthetic canaries, test no side effects, and fail closed without a verified token state. **Observability must never become a way to bypass authentication or a storehouse for bearer tokens.**

## References and standards

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scopes, token metadata, and the RS–AS trust boundary.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer, WWW-Authenticate, invalid_token, and insufficient_scope.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth Clients, tokens, scopes, and grants.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens and impact on cache/validation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource binding.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender proof and token binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS bound access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security guidance.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP statuses and request semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): safe structured error responses.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): traceparent and tracestate.
- [W3C Baggage](https://www.w3.org/TR/baggage/): baggage propagation and data sharing issues.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): traces, spans, events, attributes.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagation across process boundaries.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): standards for span/metric attributes; version-specific.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): head/tail sampling concepts and trade-offs.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/): receiving, processing, exporting telemetry.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): ObservationRegistry and observation lifecycles.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): StepVerifier and reactive tests.
- [Spring Security — Reactive OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): ReactiveOpaqueTokenIntrospector and scopes.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): in-process and HTTP integration tests.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): masking, logging controls, sensitive data.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): handling credentials and rotation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and domain authorization.

**Version and scope note:** The oauth2.* attributes and custom span names in this article are **internal proposals**, not mandatory OTel Semantic Conventions fields. OTel/Micrometer/Spring Boot/Spring Security APIs, semantic conventions, SDK sampling, Collector processor syntax, and Reactor context propagation may change across versions. Check Javadocs, BOMs, and test with a real exporter/Collector before production. The Java snippet and diagrams are illustrative and do not automatically build a complete trace hierarchy without a configured tracing bridge. This is a Knowledge article written at **STEP 4**; expert Content QA/refactoring of STEP 6 has not yet been performed.
