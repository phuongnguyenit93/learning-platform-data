# Leakage in Traces

## Learning Objectives

After the **"Leakage in Traces"** lesson in the **Token leakage** chapter, you can:

- Explain how distributed tracing/APM can accidentally copy opaque Bearer tokens, refresh tokens, and OAuth credentials outside their original security domain.
- Identify span attributes, events, exception messages, baggage, HTTP headers/bodies, collectors, exporters, and trace-linked logs as sensitive collection points.
- Design telemetry around **data minimization, allowlists, source-level redaction, and defense in depth**.
- Distinguish access token leaks from leaks of refresh tokens, client secrets, introspection credentials, and sender-constrained keys.
- Assess consequences based on **active status, audience, scope, expiration, revocation, sender binding**, and introspection cache lag.
- Build sample instrumentation code, test matrices, security alerts, incident response workflows, and retention policies.

## 1. Tracing is useful but can create credential copies

A **trace** describes a request moving across multiple components; each **span** describes a unit of work along with its timing, attributes, events, and relationships to other spans.

~~~text
Trace abc
  gateway: GET /orders/{id}
    orders-api: authorize request
      oauth-client: POST /oauth2/introspect
        auth-server: lookup token store
    orders-api: SELECT orders
~~~

A good trace shows which component is slow or failing. However, if instrumentation records raw **Authorization headers, token request bodies, response bodies, URL queries, or exceptions**, copies of tokens enter the observability system.

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <OPAQUE_TOKEN_GIA_LAP>
~~~

Unsafe span example:

~~~text
http.request.header.authorization =
    "Bearer <OPAQUE_TOKEN_GIA_LAP>"
~~~

Token values may be stored in SDK buffers, collectors, APMs, queues, backups, and search interfaces. **TLS protects transport; it does not stop applications from writing secrets into traces.**

### 1.1. Opaque tokens are not safe when exposed

Opaque access tokens are typically hard-to-guess strings, not self-contained JWTs whose claims the Resource Server (RS) decodes itself. The Authorization Server (AS) manages state and can return details via **RFC 7662 introspection**.

However, a holder of the Bearer token string **does not need to know its contents** to try replaying the token:

- If the token is still **active**, matches the **audience**, holds sufficient **scope**, is unexpired, and has no mandatory sender constraint, an attacker can call the matching RS.
- If the token is revoked, expired, wrong audience, or lacks sender proof, the RS must reject it.
- If the token belongs to API A, audience restriction must prevent its use at API B, yet **does not automatically stop replay at API A**.
- If the token has restricted data permissions, the RS must still verify tenant, subject, and object-level authorization.

**Opaque means metadata cannot be read from the token handle, not that the token is not a credential.**

### 1.2. Affected assets may exceed a single token

When a tracer captures the entire Client→RS→AS call path:

1. The API request's Authorization header can contain the access token.
2. The introspection form body contains the raw token.
3. The introspection Basic header contains the RS's own credential.
4. The token endpoint can contain refresh tokens, client secrets, and new token responses.
5. Exceptions or baggage can record session cookies, authorization codes, PKCE verifiers, and DPoP proofs.
6. Introspection responses can contain subject, scope, audience, and private metadata.

**A "token in trace" incident can be a multi-credential incident, not just a single expired access token.**

## 2. Trace components that can contain secrets

| Component | Typical contents | Risk |
|---|---|---|
| **Span name** | Operation name/HTTP route | Full URL with query containing code/token. |
| **Span attributes** | Method, route, status, custom fields | Authorization/Cookie, request body, response metadata. |
| **Span events** | Error, retry, custom debug event | Request/response objects attached to events. |
| **Exception attributes** | Message, type, stacktrace, cause | Exceptions containing tokens, bodies, or headers. |
| **Span links** | Batch or async work links | Custom attributes carrying unintended payloads. |
| **Baggage** | Application context propagated across services | Credentials or PII propagated unnecessarily. |
| **Trace context** | traceparent, tracestate | Must not be used as a credential store; vendor metadata may be observable. |
| **Log correlation** | Logs with trace_id/span_id | Raw logs leaking tokens even when spans are filtered. |
| **Collector/exporter** | OTLP batches, retry queues | Replicating or temporarily storing credentials. |
| **APM search/UI/API** | Queries, dashboards, retention, exports | Users granted observability access can view tokens. |

**Do not claim OpenTelemetry or any agent captures all headers/bodies by default.** Behavior depends on SDK, instrumentation, configuration, version, proxy, and custom code. Verify **what data is actually emitted**, especially in debug mode.

### 2.1. Attributes without the word "token" are still dangerous

~~~text
request.raw
debug.request
outgoing.http
graphql.variables
auth.context
response.json
exception.details
db.bind_parameters
~~~

An attribute named **debug.request** can still contain a refresh token. **Filtering by key name alone is insufficient** when sensitive data sits inside unstructured JSON/strings.

### 2.2. Baggage must not be used to pass credentials

**Baggage** can travel along downstream requests; one service may never log baggage while another writes it into spans/logs.

~~~text
baggage:
  authorization = "Bearer <OPAQUE_TOKEN_GIA_LAP>"
  refresh_token = "<REFRESH_TOKEN_GIA_LAP>"
  user.email = "example@invalid.test"
~~~

Do not place secrets, session credentials, or unnecessary personal data in baggage or tracestate. Allow only non-sensitive keys, bounding size and propagation scope.

### 2.3. Sampling is not a security barrier

- **Head sampling** keeps only a fraction of traces; kept traces can still contain secrets.
- **Tail sampling** may receive/buffer entire spans before deciding whether to keep or drop them.
- With persistent queues/disk spills, a trace dropped at the backend may still exist in buffers.
- Error traces may be prioritized for retention; error paths are precisely where exceptions often contain request bodies.

**Redact before creating spans or before data leaves the application.** Sampling cuts costs; it does not replace data minimization.

## 3. Inventory of data that must not appear verbatim in traces

| Asset | Capture path | Consequence |
|---|---|---|
| **Raw opaque access token** | Authorization: Bearer or introspection form token | Same-audience Bearer replay while still valid. |
| **Refresh token** | grant_type=refresh_token form body | Can request new access tokens depending on grant and Client authentication. |
| **Client secret** | Authorization: Basic or client_secret form | Impersonate confidential Client to request tokens per registered permissions. |
| **RS introspection credential** | Basic/client assertion/mTLS diagnostic | Abuse introspection or view excessive metadata. |
| **Authorization code** | Callback query | Can exchange for tokens if attacker bypasses code/PKCE bindings. |
| **PKCE code_verifier** | Token endpoint body | Combined with leaked authorization code, can defeat code exchange protection. |
| **Session cookie** | Cookie/Set-Cookie | Session hijacking. |
| **DPoP proof, private key** | DPoP header, debug key/keystore | Proof replay when validation is weak or long-term key compromise. |
| **mTLS private key** | Diagnostic/config dump | Risk of compromising sender-bound identity. |
| **Introspection metadata** | Response body, custom events | Leaks sub/client_id, scope, audience, tenant. |
| **Business payload** | Request/response body | Leaks PII or payment data, even when tokens do not leak. |

### 3.1. Fields requiring redaction or capture exclusion

- Authorization, Proxy-Authorization, Cookie, Set-Cookie.
- Access tokens, refresh tokens, client_secret, signed assertions, private keys.
- Authorization codes, code_verifier, session/CSRF tokens.
- Token request/response and introspection request bodies.
- DPoP proof JWTs, unnecessary mTLS key/certificate diagnostics.
- Full URLs containing codes, tokens, emails, recovery codes, or sensitive data.
- Exception messages containing HTTP payloads or secret configuration.

Not every **scope**, **client_id**, or **audience** value is a credential. Still, this metadata can disclose user/organizational info, so it should be access-controlled, minimized, and reviewed for privacy.

### 3.2. Exceptions are a separate leak vector

Antipattern:

~~~text
throw Error("refresh failed: " + rawRequestBody)

exception.message:
  "refresh failed: grant_type=refresh_token&refresh_token=<RT_GIA_LAP>"
~~~

An SDK recording exception messages can create copies of refresh tokens even after headers were stripped. **Keep secrets out of exceptions from the start**, and inspect error causes, stacktraces, and trace-linked logs as well.

## 4. Which tracing boundaries do opaque tokens cross?

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as Gateway
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Token Store
    participant T as Tracing Collector/APM
    C->>G: API request + Bearer opaque token
    G->>RS: Route đã bảo vệ
    RS->>AS: Introspection token + credential RS
    AS->>DB: Lookup state, expiry, revocation
    DB-->>AS: Token metadata
    AS-->>RS: active, aud, scope, exp theo quyền caller
    RS->>RS: Check audience, scope, object authorization
    RS-->>G: Kết quả API
    G-->>C: Response
    G-->>T: Span route/status/latency (không token)
    RS-->>T: Span auth outcome (không token)
    AS-->>T: Span lookup timing (không token)
~~~

The diagram depicts the **desired** flow: tracing retains only operational metadata. If a component sends raw request bodies/headers to APM, the token has crossed outside its original credential boundary.

### 4.1. Capture surfaces by layer

| Layer | Easy leak points | Mitigation |
|---|---|---|
| Gateway/service mesh | Access logs with headers, URL/query | Do not capture credentials; use route templates. |
| HTTP server instrumentation | Request headers/response bodies | Allowlist, disable sensitive body capture. |
| HTTP client instrumentation | Outbound token/introspection POST | Do not log bodies, forms, Basic auth. |
| Custom spans/events | setAttribute or addEvent with objects | Safe telemetry APIs, code review. |
| Exception reporting | Message/cause/stack | Do not embed secrets in errors. |
| DB tracing | Statements with bind parameters/raw rows | Operations/latency only; avoid tokens/digests/PII. |
| Queue/baggage | Propagated headers/payloads | Do not place credentials in trace context. |
| Collector | Transforms, queued OTLP data | Secondary redaction, TLS, auth, and retention. |
| APM backend | Search, exports, alert payloads | RBAC, auditing, restrict data sharing. |

### 4.2. URL queries must not become span names

Unsafe:

~~~text
GET /oauth/callback?code=<AUTH_CODE>&state=<STATE>
GET /download?access_token=<AT>
POST /oauth2/token?client_secret=<SECRET>
~~~

Safer:

~~~text
span.name = "GET /oauth/callback"
http.route = "/oauth/callback"
http.request.method = "GET"
http.response.status_code = 302
~~~

A query can contain PII even when it contains no credentials. **Do not collect full URLs/queries merely for convenient trace searching.**

## 5. Unsafe spans vs safer spans

### 5.1. Unsafe sample (all tokens are fake placeholders)

~~~json
{
  "name": "POST /oauth2/introspect",
  "attributes": {
    "http.request.header.authorization": ["Basic <RS_SECRET_GIA_LAP>"],
    "http.request.body": "token=<AT_GIA_LAP>&token_type_hint=access_token",
    "http.response.body": "active=true,sub=user-42,scope=orders:read",
    "exception.message": "debug bearer=<AT_GIA_LAP>"
  }
}
~~~

There are at least four problems: exposing the RS credential, access token, subject/permission metadata, and a token copy inside the exception.

### 5.2. Data-minimized sample

~~~json
{
  "name": "POST /oauth2/introspect",
  "attributes": {
    "http.request.method": "POST",
    "http.route": "/oauth2/introspect",
    "http.response.status_code": 200,
    "server.address": "auth.example.test",
    "security.token_check.outcome": "active",
    "security.token_check.latency_bucket": "10-50ms",
    "security.resource": "orders-api"
  }
}
~~~

The **security.*** fields are illustrative custom attributes, not mandatory semantic conventions. They provide latency and outcome visibility without putting credentials or response bodies into the span.

**An active outcome does not replace RS checks for audience, scope, and object permissions.** Even resource/client/tenant names require privacy evaluation by each organization.

### 5.3. Record reason class, not payload

Unsafe:

~~~text
auth.request = {token:"<AT>", client_secret:"<SECRET>"}
auth.response = {active:true, sub:"user-42", aud:["orders-api"]}
~~~

Safer:

~~~text
auth.decision = "deny"
auth.reason_class = "wrong_audience"
auth.dependency = "authorization_server"
auth.latency_bucket = "0-25ms"
~~~

You can distinguish wrong_audience, expired, revoked, insufficient_scope, policy_denied, and dependency_unavailable for diagnostics. Do not expose granular reason details to public APIs in ways that let attackers probe tokens.

## 6. OAuth endpoints to protect from capture

### 6.1. Token endpoint and refresh grant

A confidential Client may send:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_SECRET_GIA_LAP>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<RT_CU_GIA_LAP>
~~~

The response may include:

~~~json
{
  "access_token": "<AT_MOI_GIA_LAP>",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "<RT_MOI_GIA_LAP>"
}
~~~

Tracing that captures headers, request bodies, and response bodies can **simultaneously expose the client secret, old refresh token, new access token, and new refresh token**. Refresh token rotation does not erase the copy of the new RT already in the trace.

Disable body/header capture at the token endpoint and on HTTP clients calling it; log only grant type, duration, status, and standardized error codes. When a refresh times out after sending the request, do not blindly retry the old RT if the AS may have consumed it during rotation.

### 6.2. Introspection per RFC 7662

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CREDENTIAL_GIA_LAP>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_TOKEN_GIA_LAP>&token_type_hint=access_token
~~~

Here there are **two distinct credentials**: the Client's raw access token and the RS's credential for authenticating with the AS. If body and header are captured, both leak.

A valid response may be:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "sub": "user-42",
  "exp": 1893492600
}
~~~

Introspection responses contain sensitive subject/permission metadata; telemetry usually needs only outcome and latency. **active is a mandatory Boolean; HTTP 200 does not by itself prove the token is active.**

### 6.3. Authorization callback, token exchange, and DPoP

~~~text
GET /oauth/callback?code=<CODE_GIA_LAP>&state=<STATE_GIA_LAP>
~~~

If a span records the full URL, the authorization code appears. PKCE binds code exchange yet does not allow logging codes or code_verifiers.

Also check:

- **RFC 7009 revocation:** body contains the token to revoke.
- **RFC 8693 token exchange:** body contains subject_token/actor_token.
- **Client credentials:** Basic headers, Client assertions.
- **RFC 9449 DPoP:** sensitive proof JWT headers.
- **BFF/session:** Cookies, Set-Cookie, and CSRF tokens.
- **OIDC:** ID tokens and identity metadata.

Update telemetry policies whenever adding new grants, endpoints, middleware, or auto-instrumentation.

### 6.4. Classify errors instead of printing raw requests

| Signal | Log in trace | Do not log |
|---|---|---|
| Token endpoint invalid_client | error_class=invalid_client | Client secret. |
| Token endpoint invalid_grant | error_class=invalid_grant | Refresh token/code. |
| Introspection active=false | token_check=inactive | Form token. |
| RS 401 invalid_token | auth_reason=invalid_token | Bearer header. |
| RS 403 insufficient_scope | auth_reason=insufficient_scope | User/grant profile. |
| AS introspection 401 due to wrong RS credential | dependency=rs_auth_failure | RS credential. |
| AS timeout/5xx | dependency=unverifiable | Exception containing raw payload. |

**An AS error unable to verify the token differs from an inactive token.** The RS must fail closed if lacking a valid trusted cache; a dependency error like HTTP 503 is typically appropriate.

## 7. Tokens can exist in multiple tracing copies

~~~mermaid
flowchart LR
    A["App / Instrumentation"] --> SDK["Tracing SDK"]
    SDK --> B["Buffer / Batch"]
    B --> C["OTel Collector / Agent"]
    C --> Q["Exporter / Retry Queue"]
    Q --> P["APM Storage / Search"]
    P --> U["Operators / Integrations"]
    C --> D["Disk spool nếu cấu hình"]
~~~

Locations that may hold span copies:

- SDK memory, process crash dumps.
- Collector/tail-sampling buffers.
- Persistent queues, disk spools, message brokers.
- APM primary indexes, caches, replicas, archives.
- SIEMs, tickets, email/chat alerts, webhooks, and external integrations.
- Backups, snapshots, and logs linked via trace ID.

**Deleting a span in the UI does not prove all copies are gone.** Incident response must inventory export flows, retention, and actual purge capabilities.

### 7.1. The collector is the second layer

A collector can drop sensitive attributes, sanitize exceptions, restrict fields, and partition tenants. Yet tokens may already sit in SDK buffers or pass through another exporter **before the collector**.

Multi-layer defense:

1. Do not create spans containing secrets at the source.
2. Disable sensitive HTTP header/body capture in applications and agents.
3. Add filtering at SDK/collector.
4. Use TLS, authentication, and queue encryption/retention.
5. Restrict access to APM, exports, and dashboards.
6. Test actual output from permitted layers.

### 7.2. Sampling, TTL, and encryption do not replace redaction

| Mechanism | Useful for | Limitation |
|---|---|---|
| Head sampling | Reducing trace volume. | Sampled traces still contain tokens. |
| Tail sampling | Keeping error/slow traces. | May buffer data before dropping. |
| Short retention | Limiting storage duration. | Attackers can read tokens right after capture. |
| Encryption at rest | Protecting disks/backups. | Users with APM access can still read spans. |
| TLS OTLP | Protecting transit. | Does not prevent capture at the source. |
| UI masking | Reducing casual display. | APIs/exports and other copies may remain. |

**Do not accept capturing Authorization just because sampling is low.** At scale, a small percentage still produces many credential copies.

## 8. Allowlist telemetry instead of raw payloads

### 8.1. More appropriate data for traces

| Target | Policy-suggested fields | Avoid |
|---|---|---|
| HTTP | Method, route template, status, duration. | Full URL/query/header/body. |
| Introspection | Outcome, latency bucket, dependency status. | Token/RS credential, raw response. |
| Token issuance | Grant type, error class, duration. | AT/RT/client secret. |
| API authorization | Reason class, policy version. | Subject/profile and Bearer token. |
| Cache | Hit/miss, TTL bucket. | Raw token key. |
| Database | Query category, duration. | Bind parameters, token digests, PII. |
| Exception | Stable code/type. | Messages attaching raw request/response. |

For client_id, tenant, scope, or audience, evaluate observability needs and privacy policies; **do not automatically assume they are always public**.

### 8.2. Safe span creation pseudocode

~~~text
introspectWithTrace(rawToken, rsCredential):
    span = startSpan("POST /oauth2/introspect")
    span.setAttribute("http.route", "/oauth2/introspect")
    span.setAttribute("http.request.method", "POST")

    result = trustedIntrospectionCall(rawToken, rsCredential)

    span.setAttribute("http.response.status_code", result.httpStatus)
    span.setAttribute("security.outcome", classify(result))
    span.end()
    return result
~~~

Never call setAttribute with rawToken, rsCredential, form bodies, JSON responses, or exception messages containing tokens.

### 8.3. TypeScript wrapper with strongly typed data

~~~typescript
type SafeOutcome =
  "active" | "inactive" | "unverifiable" | "invalid_client" | "invalid_grant";

type SafeAuthTelemetry = {
  route: "/oauth2/token" | "/oauth2/introspect";
  statusCode: number;
  outcome: SafeOutcome;
  latencyBucket: "0-25ms" | "25-100ms" | "100ms+";
};

type Span = {
  setAttribute(name: string, value: string | number | boolean): void;
  end(): void;
};

function recordSafeAuthSpan(span: Span, info: SafeAuthTelemetry): void {
  span.setAttribute("http.route", info.route);
  span.setAttribute("http.response.status_code", info.statusCode);
  span.setAttribute("security.outcome", info.outcome);
  span.setAttribute("security.latency_bucket", info.latencyBucket);
  span.end();
}
~~~

This function accepts no tokens, bodies, or headers. **TypeScript types do not block a separate auto-instrumentation** from recording raw HTTP data; inspect configurations and actual output.

### 8.4. Ordered defense rules

1. **Do not capture** sensitive headers/bodies/forms.
2. **Do not emit** custom events with secrets.
3. **Allowlist** attributes and outcome enums.
4. **Sanitize** at SDK/collector as defense in depth.
5. **Restrict** permissions, retention, and data sent to vendors.
6. **Test** real traces, not just config files.

Keywords/regexes can miss Base64 Basic, URL-encoded forms, nested JSON, or arbitrarily formatted errors. **Do not trust regexes to rescue all already-captured data.**

## 9. Controlling HTTP auto-instrumentation and correlated logs

### 9.1. Headers must have explicit policies

Do not capture verbatim:

~~~text
Authorization
Proxy-Authorization
Cookie
Set-Cookie
DPoP
X-API-Key
X-Auth-Token
X-Session-Token
~~~

Also inventory organization-specific custom headers; this is not an exhaustive list.

### 9.2. Form bodies and encoding types

~~~text
grant_type=refresh_token&refresh_token=<RT>
token=<OPAQUE_AT>&token_type_hint=access_token
client_id=billing-worker&client_secret=<SECRET>
subject_token=<AT>&requested_token_type=<TYPE>
~~~

Do not disable capture on the HTTP server alone; **outgoing HTTP clients** at gateways/RS/BFFs also carry risk. On 4xx/5xx errors, never auto-enable body capture to debug production.

### 9.3. URL queries, DB, GraphQL, and gRPC

- Use HTTP route templates, not full URLs/queries in span names.
- DB tracing can expose bind parameters including token digests, subjects, or metadata.
- GraphQL variables can contain PII/tokens by application design.
- gRPC metadata can carry Authorization, just like HTTP headers.
- WebSocket handshakes can carry session credentials.
- Queue propagation/baggage can carry credentials downstream.
- Exception logging can serialize entire request objects.

**Apply sensitive-data policies across every protocol, not only REST.**

## 10. Treat the APM backend as a data store with security risks

Even with well-designed tracing, prepare for misconfigurations or a custom span accidentally sending sensitive data.

### 10.1. Access permissions and data exports

- Partition access by team, role, environment, and tenant if supported by the platform.
- Production traces must not be open by default to all developers, contractors, or vendors.
- Restrict APM API tokens, bulk export/download permissions, and public share links.
- Enforce SSO/MFA for admins, auditing queries and policy changes.
- Restrict alerts/webhooks that might send full spans to email, tickets, or chat.
- Assess data residency, subprocessors, retention, and deletion capabilities.
- Separate production/staging and verify telemetry is not sent to the wrong endpoint.

**Hiding fields in the UI is insufficient if raw APIs/exports still return values.** Prioritize preventing capture and enforcing proper storage-layer permissions.

### 10.2. Protecting transport and backups

- TLS and authentication along application → collector → APM.
- Encryption at rest for trace storage, persistent queues, and backups.
- Egress allowlists, endpoints/collectors configured from trusted sources.
- Access controls on queues, crash dumps, and disk spools.
- Finite retention aligned with purpose, deleting/closing data lifecycle afterward.
- Audit which people or services accessed traces.

These controls **reduce unauthorized reading risks**, yet never make a Bearer token written into a trace safe data.

### 10.3. Do not use traceparent/tracestate as authentication evidence

Trace IDs serve correlation only; they **do not prove a user was authenticated or authorized**. Never accept a trace ID as a session token, and never let a Client populate scope/subject via baggage and treat it as identity.

When receiving external trace context, treat custom baggage/tracestate as untrusted data; any service needing authorization must use separately verified token/session/identity context.

## 11. Trace leak scenarios involving expiration, revocation, and caching

### 11.1. Token leaked while still active

Suppose:

~~~text
10:00  AS cấp Token A, aud=orders-api, scope=orders:read, exp=10:10.
10:03  Gateway trace ghi Bearer Token A.
10:04  Người có quyền xem trace trái mục đích đọc Token A.
10:05  Attacker thử gọi orders-api bằng Token A.
10:06  AS thu hồi Token A sau khi phát hiện.
10:10  Token A hết hạn dự kiến dù chưa cleanup record.
~~~

If Token A is Bearer and still active, an attacker can try replaying it at orders-api. **Audience restriction** blocks an orders-api token when presented to payments-api, but is insufficient to stop same-audience replay.

### 11.2. RS must verify independent attributes

~~~text
trustedIntrospection.active == true
AND expectedResourceServerIsInAudience
AND endpointRequiredScopesSatisfied
AND expiryAndRevocationPolicySatisfied
AND senderConstraintProofValidIfRequired
AND subjectTenantObjectAuthorizationGranted
~~~

Do not treat a valid token as granting access to every order. **Traces must never become the basis for authorization**; traces record only necessary observational outcomes.

### 11.3. Introspection caching widens the post-revocation window

Suppose an RS caches active for 30 seconds. The AS revokes after 5 seconds. The RS can still accept for roughly the next 25 seconds without early invalidation.

~~~text
remainingLifetime = max(0, exp - nowUnixSeconds)
positiveCacheTTL = min(configuredMaximumTTL, remainingLifetime)
~~~

TTL must not exceed expiration when exp is present. If the AS omits exp, the RS must use a bounded TTL per contract. Never keep stale caches indefinitely during an AS failure.

### 11.4. When the AS or introspection credential fails

Distinguish three cases:

| Situation | Meaning | RS decision |
|---|---|---|
| HTTP 200, active=false | AS reports token inactive. | Typically reject with 401 invalid_token. |
| HTTP 401 from AS due to wrong RS credential | RS is not authenticated/authorized for introspection. | No conclusion about token; fail closed absent valid cache. |
| AS timeout, 429, or 5xx | Unverified. | Use valid cache per policy; otherwise return dependency error like 503. |

**Telemetry must distinguish inactive from unverifiable** without printing raw request forms. A 401 error from AS introspection **does not prove the Client's access token was revoked**.

### 11.5. Sender-constrained tokens are not immune to trace leakage risk

If Token A is DPoP-bound or mTLS-bound, a leaked token string alone may be harder to use when the attacker lacks the matching key/certificate.

However:

- A DPoP proof in a trace could be replayed if the RS lacks jti/time/nonce checks per profile.
- If the private key leaks via diagnostics or the attacker controls the signing environment, sender binding weakens.
- Proxy-assigned mTLS client certificate headers require integrity protection; do not trust spoofed headers.
- Scope, audience, and object authorization must still be enforced.
- Tokens/refresh tokens/PII leaking to traces remain security incidents even when access tokens are sender-bound.

## 12. Detecting token leakage via safe testing

### 12.1. Canary credentials must be fake data with zero privileges

Never inject production secrets into tests just to see whether they appear in traces. Instead, use **distinctive, searchable canary strings unrecognized by the AS**:

~~~text
CANARY_ACCESS_TOKEN_NOT_VALID_6d74bca8
CANARY_REFRESH_TOKEN_NOT_VALID_84a2db19
CANARY_CLIENT_SECRET_NOT_VALID_f7b01e53
CANARY_SESSION_COOKIE_NOT_VALID_1ea82f94
~~~

These strings are **not real credentials and hold zero access rights**. Tests should run in controlled environments with trace IDs, defined start/end windows, and authorized telemetry read permissions.

**Do not use fake canaries as real Bearer tokens to test successful authorization paths.** Some tracing occurs only after successful authorization; use mocks/integration tests with dummy data or staging environments with restricted, approved test tokens.

### 12.2. Testing each capture path

1. Send API requests with a canary in a fake Authorization header, if the test environment permits.
2. Send requests to a mock introspection endpoint with a canary token form and canary RS credential.
3. Simulate a refresh grant to a mock token endpoint with a canary form.
4. Simulate error paths: invalid_grant, invalid_client, timeout, 5xx, exceptions.
5. Send callback code/state canaries and inspect route spans.
6. Check baggage/context propagation in downstream services.
7. Inspect output **before the collector**, after processors, and in APM where permitted.
8. Search for canaries in span attrs/events/logs and persistent queues/alert payloads if applicable.
9. Ensure tests contain no real credentials or customer data.
10. Store desensitized test evidence along with instrumentation configuration/versions.

### 12.3. Negative and positive redaction scenarios

A good test verifies not only that tokens are blocked, but also that valid observability data is preserved.

~~~text
Input:
    Authorization: Bearer CANARY_ACCESS_TOKEN_NOT_VALID_6d74bca8
    Path: /orders/123
    Response: 401
Expected span:
    name = "GET /orders/{id}"
    http.response.status_code = 401
    auth.reason_class = "invalid_token"
    no span attribute/event/log contains "CANARY_ACCESS_TOKEN"
~~~

For callback URLs containing a code canary, the expected span has only the route template, no query. For exceptions, expected output has only a safe error code/type, without serializing the request payload.

### 12.4. Test coverage must include production-like configuration

| Change | Regression required |
|---|---|
| Upgrading OTel SDK/agent version. | Does new config capture extra headers/bodies? |
| Enabling HTTP debug/enhanced tracing. | Does it emit request/response payloads? |
| Changing API Gateway/proxy/service mesh. | Did access logs or header capture change? |
| Adding an OAuth grant/endpoint. | Does the body carry new credential types? |
| Changing Collector processor/exporter. | Is pre-export redaction still accurate? |
| Enabling tail sampling/persistent queue. | Is dropped data temporarily stored? |
| Adding third-party APM integration. | Are raw spans spread to another vendor? |
| Changing exception middleware. | Are URLs/headers/bodies written into error messages? |

**Do not test only the final dashboard.** A Collector might drop fields on the APM route yet keep copies in a queue or export to another destination.

## 13. Response procedure when raw tokens are found in traces

### 13.1. Objectives

Three workstreams must run in coordination:

1. **Stop ongoing leakage** in code/instrumentation/pipelines.
2. **Reduce abuse potential of exposed credentials** via risk-based revoke/rotate.
3. **Contain and handle telemetry copies**, while preserving appropriate forensic evidence.

Do not merely delete the attribute and call the incident closed: the token may have been read/exported, while Client secrets/refresh tokens may remain usable.

### 13.2. Step-by-step runbook

1. **Confirm and classify:** is it an access token, refresh token, Client secret, RS introspection credential, code/PKCE, private key, or PII? Do not copy raw values into tickets/chats.
2. **Record timeline and pipeline:** service, environment, trace/span ID, instrumentation version, collector/exporters, and APM destination.
3. **Cut off capture source:** disable debug/header/body capture, fix custom spans, reconfigure agents; prefer methods that do not reprint the token.
4. **Restrict view/export access** on exposed traces, protect evidence, coordinate with Security Operations.
5. **Determine exposure window** from when instrumentation began capturing until verified stopped, not just discovery time.
6. **Assess active credentials:** AS token lifetime, active/revoked, scope/audience, Client/grant, session, and sender constraints.
7. **Revoke/rotate appropriately:** access tokens, refresh token families, Client secrets, RS credentials, and keys if compromise is indicated.
8. **Assess issued tokens:** after a client secret leak, an attacker may have requested other access tokens; rotating the secret does not automatically revoke them.
9. **Assess caches:** window accepting revoked tokens at gateways/RSs; use invalidation if designed and measure real lag.
10. **Contain copies:** APM primary, queues, archives, alerts, SIEM, vendors, backups; follow supported purge/retention procedures.
11. **Audit access:** which accounts could read/download/export, and are there signs of abnormal credential usage?
12. **Regression tests:** confirm canaries no longer appear on any export path and API permissions still fail closed.
13. **Postmortem:** owner, root cause, control gap, SLO, instrumentation default changes, and remediation deadlines.

### 13.3. Handling evidence without spreading secrets again

An incident report should record:

~~~text
incident_id      = INC-TRACING-042
service          = orders-api
environment      = production
span_id          = <internal-span-id>
asset_type       = opaque_access_token
exposure_window  = <start>..<end>
credential_state = revoked_or_under_investigation
collector_route  = telemetry-prod
remediation      = disable_header_capture
evidence_ref     = <restricted-evidence-reference>
~~~

**Do not insert raw Bearer tokens, refresh tokens, or Client secrets into reports**, even if marked internal. Use internal identifiers and restricted-access evidence links.

### 13.4. Handling stored data and backups

Deletion must follow APM/collector/vendor capabilities, retention, backups, and legal obligations. If all copies cannot be purged immediately, **invalidate at-risk credentials where appropriate**, restrict read access, record remaining retention life, and monitor for abuse.

An expired token may no longer be accepted by the RS, yet **PII, refresh tokens, or Client secrets** in the same trace can still pose risks. Assess every asset class, not just access token exp.

### 13.5. Remediation priorities by leaked asset

| Leaked asset | Key technical response |
|---|---|
| Bearer access token | Revoke token/grant as needed; monitor API use, cache lag. |
| Refresh token | Revoke/rotate family/grant, limiting future token issuance. |
| Confidential Client secret | Disable/rotate secret, audit tokens issued during exposure window. |
| RS introspection credential | Rotate, limit caller rights, investigate introspection abuse. |
| DPoP/mTLS private key | Rotate/rebind keys, revoke affected tokens, verify sender binding. |
| Session cookie | Invalidate at-risk sessions, improve cookie handling. |
| PII/Business data | Execute data protection procedures and notifications per applicable obligations. |

**Do not assume one revocation action fits every credential type.** For example, rotating a Client secret does not delete leaked refresh tokens, and refresh token rotation does not delete private data in APM.

## 14. Case study: gateway sends Bearer tokens to APM

### 14.1. Context

A system includes:

- Client shopping-web calling orders-api.
- AS auth.example.test issuing 10-minute opaque Bearer access tokens.
- Token audience orders-api, scope orders:read.
- RS verifying via RFC 7662 introspection, caching positive responses for up to 15 seconds.
- Gateway recently enabled request header capture to diagnose errors.
- APM readable by multiple teams via UI and search API.

**Parameters are for educational purposes only**, not mandatory OAuth configurations.

### 14.2. Timeline

| Time | Event | Risk |
|---|---|---|
| 10:00 | AS issues Token A. | Token active, has order read permission. |
| 10:01 | Gateway captures Authorization: Bearer A in span. | APM receives a copy of the Bearer token. |
| 10:02 | User with APM access outside need reads the span. | Token can be copied. |
| 10:03 | Attacker tries using Token A at orders-api. | Same-audience replay can occur. |
| 10:04 | Security detects capture. | Stops further header logging. |
| 10:05 | AS revokes Token A. | RS may be holding stale active cache. |
| 10:05:15 | RS max 15-second cache expires if not refreshed. | RS queries AS and rejects once state updates. |
| 10:10 | Token naturally expires if not revoked earlier. | Replay of old token blocked by expiry. |

**Do not deduce exact revocation lag from TTL alone.** Account for the latest cache timestamp, AS caches, replicas, and requests that cleared checks before revocation.

### 14.3. Tests that must reject

**Wrong audience:**

~~~text
Token A: aud=orders-api
Request: GET /payments/456
Expected: payments-api từ chối Token A
~~~

**Insufficient scope:**

~~~text
Token A: scope=orders:read
Request: POST /orders/123/cancel
Expected: 403 insufficient_scope nếu chỉ thiếu scope
~~~

**Revoked:**

~~~text
Token A: revoked_at được AS ghi nhận
Request: GET /orders/123
Expected: RS từ chối sau cửa sổ cache/SLO
~~~

**Missing sender proof on sender-constrained API:**

~~~text
Token A: DPoP-bound
Request: không có DPoP proof hợp lệ
Expected: RS từ chối
~~~

### 14.4. Case study postmortem

- Gateway defaults to **not capturing Authorization/Cookie/DPoP**.
- Traces have only route, status, error class, and latency.
- Production APM is access-controlled, with no broad public sharing/exporting.
- Vendors/backups/queues checked for data copies.
- Security maintains revocation playbooks and tests introspection latency.
- CI runs canary tests against secret reappearance when upgrading agents/versions.

## 15. Case study: token endpoint response logged in exception

A BFF uses refresh token rotation. When the AS returns 200, the response-handling library hits a session persistence failure and middleware throws an exception:

~~~text
Error: persist refresh bundle failed
debug_response = {
  access_token: "<AT_MOI_GIA_LAP>",
  refresh_token: "<RT_MOI_GIA_LAP>"
}
~~~

If the tracing SDK logs the message, **both the new AT and new RT** can be exported. Even if the Client stores AT/RTs in a secret manager, the middleware exception replicated them into APM.

### 15.1. Preventive measures

1. Exceptions contain only a stable code like token_bundle_persist_failure and correlation ID.
2. Never serialize token bundles for debugging; masked SDK objects are insufficient if another exception still carries the payload.
3. Handle ambiguous refresh rotation states when the AS issued a new RT that the Client failed to persist.
4. Track errors via outcome/latency/generation, not credential values.
5. Test failure branches post-issuance, persistence failures, retries, and process crashes.

### 15.2. Impact analysis

If a Client secret or refresh token leaks alongside an access token, the incident is more severe than a short-lived AT leak. **The new RT can continue issuing ATs after the old AT expires**, depending on AS policy. Consider revoking the grant/family and requiring re-authorization.

### 15.3. Operational observability after fix

A safe event could be:

~~~json
{
  "event": "oauth_refresh_persist_failure",
  "client_class": "confidential_bff",
  "grant_type": "refresh_token",
  "session_generation_bucket": "rotated",
  "error_class": "storage_unavailable",
  "retry_policy": "recovery_required"
}
~~~

The event contains no raw session ID, subject, token, or HTTP payload. Custom fields like session_generation_bucket must be designed with proper cardinality/privacy controls.

## 16. Test matrix for preventing leakage in traces

The matrix below must be executed using **fake canaries, approved test tokens, or mocks**—never use production secrets to test capture.

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | Gateway receives Authorization: Bearer CANARY. | Raw canary does not appear in spans, events, logs, or APM exports. |
| T02 | RS HTTP client calls introspection with CANARY form token. | Does not capture form token or Basic RS credential. |
| T03 | AS HTTP server receives introspection. | Records only route, duration, outcome; does not record body. |
| T04 | Confidential Client calls token endpoint with fake Basic auth. | Does not record Authorization header or Base64 value. |
| T05 | Refresh grant sends old RT. | RT does not appear in spans, exceptions, or logging. |
| T06 | AS issues new AT and RT in response. | Does not record token response payload. |
| T07 | Token endpoint returns invalid_grant. | Logs error class; does not serialize request. |
| T08 | Introspection returns active:false HTTP 200. | Outcome inactive; does not treat token active due to HTTP status. |
| T09 | AS timeout or 503 during introspection. | Outcome unverifiable; RS does not fail open. |
| T10 | AS returns 401 due to wrong RS credential. | Records rs_auth_failure; does not conclude Bearer token revoked. |
| T11 | RS returns 401 invalid_token. | Logs error class, does not log Bearer value. |
| T12 | RS returns 403 insufficient_scope. | Logs reason class, does not log full subject/grant. |
| T13 | OAuth callback contains canary code/state query. | Span name is route template; no full query. |
| T14 | Token exchange sends subject_token. | Does not capture request body/token. |
| T15 | Revocation endpoint receives token. | Does not capture body containing token to revoke. |
| T16 | DPoP-bound API request with fake DPoP proof. | Does not log proof JWT in span/header logs. |
| T17 | Cookie and Set-Cookie in request/response. | Does not capture session values. |
| T18 | Exception containing HTTP payload in cause. | Instrumentation logs no secret; inspect events and linked logs. |
| T19 | Service A propagates baggage to B. | Does not pass secrets/PII outside approved allowlist. |
| T20 | Database query has token digest/bind parameter. | Trace contains no digests or sensitive bind values. |
| T21 | GraphQL request has PII in variables. | Does not capture raw variables. |
| T22 | gRPC metadata contains Authorization. | Interceptor logs no sensitive metadata. |
| T23 | Auto-instrumentation agent upgraded. | Capture config does not unintentionally widen. |
| T24 | Debug mode enabled in staging. | Does not cause credentials to appear in APM. |
| T25 | Tail sampler drops a trace. | No credentials retained in wrong spool/export path; test per infrastructure capabilities. |
| T26 | Collector has multiple exporters. | All destinations follow privacy/redaction, not only main APM. |
| T27 | APM alert sends webhook/ticket. | Alert payload carries no raw span/credential. |
| T28 | APM user not authorized to export production traces. | RBAC/API prevents export. |
| T29 | Token A leaked, audience orders-api, tested on payments-api. | Payments-api rejects due to wrong audience. |
| T30 | Token A leaked, tested on orders-api while active. | Threat model recognizes same-audience replay risk; controls exist. |
| T31 | Token A revoked while RS holds old active cache. | Blocked within designed TTL/invalidation SLO. |
| T32 | Active cache exceeds token expiration. | RS rejects after exp, does not extend via cache. |
| T33 | DPoP-bound token missing or wrong sender proof. | RS rejects per RFC 9449. |
| T34 | RS introspection credential rotated while one node has not updated. | Node fails closed, does not skip introspection. |
| T35 | Deleting a trace from APM UI. | Process identifies remaining copies in queues/exports/backups; never claims full deletion unverified. |
| T36 | Simulating incident containing canary. | Runbook works, identifies owners and leak paths, without expanding canary copies. |

### 16.1. How to check redaction completeness

A simple test workflow:

~~~text
1. Sinh canary vô hại, có prefix dễ nhận diện.
2. Chạy request kiểm soát tại staging/mock, ghi trace_id.
3. Truy vấn chính trace_id ở các backend được phép.
4. Đối chiếu mọi span attributes, events, links, exceptions.
5. Kiểm tra linked logs, alerts, exporter output nếu có quyền.
6. PASS khi không có giá trị canary nhạy cảm; các trường route/status/latency vẫn hiện.
7. Lưu bằng chứng đã redacted và version cấu hình.
~~~

**Tests should not generate real reusable credentials.** If conditions demand end-to-end testing with valid test tokens, use approved restricted environments/permissions and keep test tokens out of reports.

### 16.2. Must test both failure and success branches

Tokens commonly leak during:

- Token endpoint request timeouts.
- 401 invalid_client or invalid_grant with debug payloads.
- Introspection JSON parse errors.
- BFF refresh token rotation persistence failures.
- Gateway upstream error retries.
- Systems logging full requests inside HTTP 5xx exceptions.
- APM alert events forwarded to notifications.

**Testing only the happy path when tokens succeed is insufficient.**

## 17. Operational checklist for protecting traces

### 17.1. At the application and HTTP instrumentation

- [ ] Route spans use **templates** instead of full URLs/queries.
- [ ] Do not capture Authorization, Cookie, Set-Cookie, DPoP, or custom secret headers.
- [ ] Do not capture bodies of token/introspection/revocation/token-exchange endpoints.
- [ ] Do not write raw access tokens, refresh tokens, Client secrets, or PKCE verifiers in spans.
- [ ] Custom events accept only allowlisted fields.
- [ ] Exceptions/stacks/error causes do not serialize credentials.
- [ ] Database tracing does not emit bind parameters containing tokens/digests or PII.
- [ ] Baggage and tracestate carry no secrets or unverified identity claims.
- [ ] HTTP client tracing is governed just like HTTP server tracing.
- [ ] Agent/SDK debug modes have guardrails and cannot accidentally enable production capture.

### 17.2. At the collector/exporter/APM

- [ ] Collector has secondary redaction/allowlist tested against actual output.
- [ ] No unauthorized exporter sends raw spans externally.
- [ ] OTLP uses TLS and authentication, with trusted managed endpoints.
- [ ] Retry queues, disk spools, and backups are encrypted, access-controlled, with proper retention.
- [ ] Tail sampling is not treated as a credential protection control.
- [ ] APM RBAC/SSO/MFA and export/search permissions are reviewed.
- [ ] Production/staging and tenants are separated per policy.
- [ ] Alerts/webhooks/dashboards do not copy raw credentials into tickets/chats/emails.
- [ ] Trace access auditing and purge/retention procedures exist with vendors if needed.

### 17.3. At the OAuth/RS security layer

- [ ] Access tokens are protected as secrets despite being opaque.
- [ ] RS introspection credentials are never shared with Clients/browsers.
- [ ] AS/RS verify active, audience, scope, expiry, and object permissions independently of telemetry.
- [ ] Positive introspection cache has finite TTL, never exceeding expiration.
- [ ] If the AS cannot verify and no valid trusted cache exists, RS fails closed.
- [ ] Processes exist to revoke access/refresh tokens and rotate Client/RS secrets and sender keys on exposure.
- [ ] Revocation lag across AS caches, replicas, gateways, and RSs is measured/tested.
- [ ] Tests detect wrong-audience tokens and same-audience replay risks.
- [ ] Incident runbook covers assessing all trace copies and related credentials.

## 18. Common confusions

| Confusion | Accurate understanding |
|---|---|
| "Opaque tokens have no payload so they can be logged." | Raw Bearer handles remain replayable credentials. |
| "Traces are only for engineers, no strong access control needed." | APM is a datastore that can hold secrets/PII, needing RBAC and auditing. |
| "Using TLS prevents token leaks." | TLS does not stop application instrumentation from logging tokens. |
| "Filtering Authorization is enough." | Secrets can sit in form bodies, exceptions, baggage, or DB queries. |
| "1% sampling is safe." | Sampled traces still carry raw tokens; tail samplers may buffer. |
| "Token expired so no trace investigation needed." | Refresh tokens, Client secrets, and PII may still be at risk. |
| "Rotating Client secret makes all old access tokens inactive." | Access tokens have independent state; revoke if required. |
| "Deleting span in APM UI deletes everything." | Queues, backups, alerts, and exports may retain copies. |
| "Collector redaction protects completely." | Data may already sit in SDK buffers or other exporters. |
| "HTTP 200 introspection means token active." | The Boolean active field must be checked. |
| "AS timeout means assume token active to keep uptime." | Must fail closed absent a valid trusted cache. |
| "401 from introspection means token was revoked." | Could be wrong RS credentials; that is a dependency verification failure. |
| "Audience blocks all replay." | Does not block Bearer replay at the matching audience. |
| "DPoP is signed so raw proofs can be logged in traces." | Proofs can be sensitive data; enforce anti-replay and keep private. |
| "UI masking means data is clean." | Raw APIs/exports/backends may still retain secrets. |
| "Exception messages are harmless debug data." | Exceptions can contain token endpoint bodies or request headers. |
| "Client ID, scope, subject are always public data." | Metadata can reveal privileges or PII; needs access control and minimization. |
| "Only test successful requests." | Many leaks happen on retries, timeouts, 4xx/5xx, crashes. |
| "Trace ID proves user is authenticated." | Trace context is for correlation only, not authorization evidence. |
| "Security is done after turning off one capture flag." | Check every export path, retention, incident response, and regression tests. |

## 19. Self-check questions

1. Why can an opaque access token logged into a trace still be replayed even though claims cannot be decoded?
2. Distinguish trace, span, attribute, event, exception, and baggage using an introspection request.
3. Which assets are exposed if a trace records both the body and Authorization header of the token endpoint?
4. Why is an RS introspection credential different from an application's Client secret used to request tokens?
5. Compare the risk of leaking an access token versus a refresh token in the same trace.
6. Why does filtering the name Authorization fail to remove all secrets?
7. What can a full OAuth callback URL disclose?
8. Where can tail sampling store data even when a trace is eventually dropped?
9. Why is source-level redaction preferred over collector-only redaction?
10. Which observational fields does a safe introspection span need to debug latency and errors?
11. Why shouldn't raw tokens or user emails be passed in baggage?
12. Name places outside the APM UI that can hold copies of spans deleted in the UI.
13. Why do RBAC and encryption at rest not replace data minimization?
14. What happens if a BFF logs a new refresh token in an exception after rotation?
15. When the AS returns active=false HTTP 200, what outcome should be recorded in the trace?
16. When introspection returns HTTP 401 due to wrong RS credentials, why not consider the Bearer token inactive?
17. Token O with audience orders-api leaks; what must payments-api and orders-api check?
18. Why does a leaked DPoP-bound token still require incident response?
19. If the RS caches active for 30 seconds and the AS revokes after 5 seconds, how long can the acceptance window remain?
20. Propose a canary test workflow proving the Authorization header never appears in telemetry.
21. Which SDK/agent/collector changes require re-running redaction regressions?
22. When reporting an incident, why not paste raw tokens into tickets even if internal?
23. If a SaaS APM cannot delete backups immediately, what must be done to reduce leaked credential risk?
24. Design a safe telemetry schema for the token endpoint and introspection endpoint, distinguishing error classes and dependency outages.
25. If the application redacted data yet another exporter still sends raw spans to a vendor, which control is missing?

**Takeaway:** **Leakage in traces** happens when credentials or sensitive metadata escape their original OAuth handling scope and get copied into spans, events, exceptions, baggage, logs, collectors, queues, or APM. **Opaque access tokens remain Bearer credentials**; unreadable payloads do not prevent replay. Effective defense means **not capturing secrets at the source, logging only necessary observational data, multi-layer redaction, securing pipelines/APM, and canary testing**. Once exposed, **stop further logging, assess all copies, revoke/rotate the right credential types, measure revocation lag, and verify RS fail-closed behavior**. Tracing serves observability and never replaces token validation and authorization.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenTelemetry Documentation — Security](https://opentelemetry.io/docs/security/)
- [OpenTelemetry Documentation — Context Propagation and Baggage](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
