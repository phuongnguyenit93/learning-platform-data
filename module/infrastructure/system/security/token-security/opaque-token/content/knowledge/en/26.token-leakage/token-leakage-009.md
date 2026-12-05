# Stripping Tokens from Diagnostics

> **Chapter:** Token leakage  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Goal:** Design mechanisms **keeping opaque access tokens, refresh tokens, and related credentials out of logs, traces, metrics, APM, crash dumps, HARs, support bundles, and diagnostic archives**. Know how to detect, isolate, delete, or mask exposed data, handle copies, retention, access permissions, and **revoke/rotate credentials** still in effect. Understand why deleting records, masking in dashboards, and invalidating tokens are distinct actions.

## 1. Why must tokens be stripped from diagnostics?

Diagnostic data helps investigate incidents and measure performance: HTTP access logs, application logs, distributed traces, APM spans, error reports, metrics, crash dumps, packet captures, or support bundles. This data is often replicated, indexed, retained long-term, and shared with more teams than direct request payloads.

In OAuth 2.0, a **Bearer access token** is a credential letting anyone holding the token string present it to a Resource Server (RS). With **opaque access tokens**, the token is usually a hard-to-guess string; the AS manages state while the RS verifies via introspection. Yet **opaque does not mean safe to publish**.

Dangerous log example:

~~~text
2026-12-05T09:00:00Z INFO GET /orders/123
Authorization: Bearer <REAL_OPAQUE_ACCESS_TOKEN>
http_status=200
~~~

If log readers or the observability system is compromised, they can grab the credential while it remains valid. A high-entropy random token resists guessing, **not direct copying from logs**.

### 1.1. Three independent goals

1. **Prevent new leaks:** do not collect credentials into events/traces/dumps when not genuinely needed.
2. **Handle exposed data:** inventory, restrict access, delete or sanitize wherever supported, inspect replicas and exports.
3. **Invalidate dangerous credentials:** evaluate revoking access/refresh tokens or rotating Client secrets/keys; deleting logs does not recover secret copies an attacker may have already downloaded.

### 1.2. Data flows can spread wide

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"AT trong request"| G["Gateway"]
    G --> R["Resource Server"]
    R -->|"Token introspection + RS credential"| A["Authorization Server"]
    G --> L["Proxy logs"]
    R --> T["App logs / spans"]
    A --> U["AS diagnostics"]
    L --> Q[("Collector / queue")]
    T --> Q
    U --> Q
    Q --> S[("SIEM / APM")]
    S --> B[("Exports / backup")]
    S --> H["Dashboards / support"]
~~~

If tokens are logged at the **Gateway**, fixing only the RS logger does not solve it. If tokens enter **agent buffers** before collector filters, dashboards may look masked while raw data still sits at an earlier stage.

## 2. Proper understanding: not recording, masking, deleting, and revoking

| Action | Goal | Limitation |
|---|---|---|
| **Do not collect** | Producers never emit events with raw credentials | Must be applied to every producer |
| **Source-level redaction** | Drop fields or replace with [REDACTED] before export | Must verify no raw copies in buffers |
| **UI masking** | Viewers see partial/no values | Raw data may remain in storage/API exports |
| **Purge/deletion** | Delete stored records, fields, objects | Replicas, snapshots, archives may remain |
| **Revoke token** | AS removes credential's usage authority | Does not delete diagnostic records |
| **Rotate secret/key** | Issue replacement credential and invalidate old one | Does not automatically remove secrets from exports |
| **Restrict access permissions** | Reduce ability for others to read data | Secrets still exist within protected scope |

**The best goal is never collecting raw tokens at the outset.** If tokens were already collected, you must typically **restrict access, purge where feasible, and evaluate revoking/rotating** simultaneously.

### 2.1. Why is [REDACTED] in the UI insufficient?

~~~text
Dashboard:
  Authorization: [REDACTED]

Backend raw index:
  Authorization: Bearer <RAW_SECRET>
~~~

Someone with API access or object storage read rights can still grab the token. Checking only through the UI **does not prove data was deleted**.

### 2.2. Should expired tokens still be deleted?

**Possibly yes.** A record can hold other sensitive data; moreover, there is no guarantee the value is only a short-lived access token—it could be a refresh token, session cookie, Client secret, or private key. Never make an exception to log raw tokens just because introspection once returned active=false.

## 3. Types of credentials that must be protected

| Credential or sensitive data | Common appearance points | Risk |
|---|---|---|
| **Bearer access token** | Authorization header, introspection request | Replay while token active and permitted |
| **DPoP-bound access token** | Authorization: DPoP | Still a credential; worse if leaked with private key |
| **DPoP proof JWT** | DPoP header | Leaks metadata; may face replay attempts in window |
| **Refresh token** | POST /token, Client storage | Mint more access tokens if binding is bypassed |
| **Client secret** | Client auth, config, HTTP form | Impersonate confidential Client within credential rights |
| **Client assertion** | Token endpoint | Leaks still-valid credential/assertion |
| **Authorization code** | Redirect callback and token request | Single-use credential, sensitive before consumption |
| **PKCE code_verifier** | Token request | Risk when combined with authorization code |
| **RS introspection credential** | RS–AS header/mTLS identity | Impersonate RS querying metadata per caller rights |
| **Revocation request token** | POST /revoke body | Leaks credential currently being revoked |
| **Session cookie** | Cookie/Set-Cookie | Session hijacking per cookie policy |
| **API key, workload credential** | Proxy/env/HTTP | Access other systems |
| **DPoP/mTLS private key** | Keystore, crash dump | Bypass sender constraints if token obtained |

### 3.1. Access tokens differ from refresh tokens

Access tokens may live only minutes per policy, whereas refresh tokens can mint many new access tokens unless expired, revoked, or stopped by replay protections. **Never treat an RT leak like an expired AT leak.**

### 3.2. Do not log raw tokens even when authentication fails

For example, a wrong-audience token at orders-api may still be valid for payments-api. Therefore, never log:

~~~python
logger.warning("invalid token: %s", raw_authorization_header)
~~~

Simply log:

~~~python
logger.warning(
    "token_validation_denied",
    extra={"reason": "audience_mismatch", "request_id": request_id}
)
~~~

### 3.3. Metadata can also be sensitive

Even in an introspection response lacking the raw token, **sub, client_id, scope, aud, tenant, cnf** fields can expose customer info or system architecture. Data minimization still applies.

## 4. Threat model of telemetry and log platforms

### 4.1. Who can read?

- Developers, operators, support, and incident responders.
- Log platform, SIEM, APM, and tracing administrators.
- Vendors/third parties receiving data exports.
- CI/CD agents and service accounts accessing logs.
- Backup administrators and object storage readers.
- Attackers compromising dashboards, log export APIs, or endpoints.

**Telemetry read permissions are usually broader than token usage permissions.** Putting tokens into telemetry dramatically widens the OAuth secret boundary.

### 4.2. Risk scenarios

| Scenario | Possible consequence |
|---|---|
| Token in reverse proxy access log | Proxy log readers obtain AT |
| Refresh token in APM body capture | Leaks RT or next RT after rotation |
| Authorization header in exception | Secrets enter error reporter/vendor |
| Token used as metric label | Secrets appear in time-series DBs, alerts, exports |
| Full HAR in support ticket | Tokens, cookies, codes, or PII shared |
| Heap dump in incident storage | Secrets and app data can appear |
| Tracing baggage contains token | Secret spreads across multiple services |
| Collector scrubs after agent spill-to-disk | Raw tokens remain in buffers or archives |

### 4.3. Security objective

~~~text
Mục tiêu:
  Raw access/refresh token và secrets không được đi vào
  các diagnostic sinks theo logging contract.

Có thể quan sát:
  request_id, route, status, latency, auth outcome,
  issuer/resource category, cache hit/miss.

Không cần quan sát:
  Authorization, DPoP proof, refresh_token,
  client_secret, token request/response bodies.
~~~

## 5. Design principles: data minimization and schema allowlists

### 5.1. Record only approved fields

Wrong:

~~~python
logger.info("http_request=%s", request)
logger.debug("headers=%s", dict(request.headers))
logger.error("token_response=%s", token_response)
~~~

Better:

~~~python
logger.info(
    "request_completed",
    extra={
        "request_id": server_generated_request_id,
        "method": trusted_method,
        "route_template": trusted_route_template,
        "status_code": response_status,
        "duration_ms": duration_ms,
    },
)
~~~

Never pass whole request/response objects to formatters or serialization libraries: **repr/toString/toJSON** methods can inject raw credentials into events.

### 5.2. Why are allowlists usually stronger than denylists?

A denylist recognizes **authorization, access_token** yet can miss new names like **service_credential** or nested fields. An allowlist containing only non-secret fields actively constructed by the application prevents that class of bugs.

Denylists remain useful as a **supplementary protective layer** at collectors when unexpected data slips through.

### 5.3. However, allowlisted fields also need validation

A field named **route** is unsafe if taken from a raw URL containing a token. A client-supplied **request_id** can carry control characters or secrets. Validate length, characters, source, and cardinality for every field.

## 6. Authorization, DPoP, and HTTP headers

A Resource API request:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

With DPoP:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

Headers that must not appear verbatim in logs:

~~~text
Authorization
Proxy-Authorization
Cookie
Set-Cookie
DPoP
X-API-Key
X-Auth-Token
X-Access-Token
X-Refresh-Token
X-Client-Secret
~~~

**This list does not cover every application.** Custom headers can also hold credentials; best practice is **never capturing headers except explicitly allowlisted fields**.

### 6.1. Header names are case-insensitive

~~~text
Authorization
authorization
AUTHORIZATION
aUtHoRiZaTiOn
~~~

Sanitizers must handle all casing variants and multi-value cases. Never rely on one framework's specific casing.

### 6.2. Do not dump headers on 401/403/500 statuses

Many SDKs increase debug verbosity when requests fail. Yet a request returning 401 at one RS can still carry a token valid for another RS. **There are no redaction exceptions on error branches.**

### 6.3. Do not echo tokens in API errors

Wrong:

~~~json
{"error": "invalid_token", "presented_token": "<RAW_ACCESS_TOKEN>"}
~~~

Since Clients can log this body, echoing creates another credential copy. Use **error category + request_id**, never raw secrets.

## 7. Full URLs, queries, callbacks, and Referers

Query strings routinely enter reverse proxy logs, analytics, browser history, or APM URL spans.

Do not pass Bearer tokens in URLs:

~~~http
GET /orders?access_token=<OPAQUE_ACCESS_TOKEN> HTTP/1.1
Host: api.example.vn
~~~

An access log may automatically record the raw request line. Record **route templates** and bounded fields:

~~~text
method=GET
route_template=/orders/{order_id}
status=200
duration_ms=31
~~~

### 7.1. Authorization code flow callback URLs

Callbacks can carry code and state:

~~~text
/callback?code=<AUTHORIZATION_CODE>&state=<STATE_VALUE>
~~~

Do not send full callback URLs to third-party analytics, error reporters, or tracing without sanitization; authorization codes are short-lived/single-use credentials. PKCE code_verifiers appearing at the token endpoint must also be protected.

### 7.2. Query, path, and fragment

- Queries may hold tokens or codes.
- Path segments may hold secrets placed intentionally or mistakenly by Clients.
- Browser fragments can enter JavaScript telemetry in legacy flows.
- Redirects/Referers can disseminate URLs unintentionally.

**Log route templates, not raw URLs**, and avoid passing credentials across cross-host redirects.

## 8. Token endpoint: form bodies and JSON responses

Refresh request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <CLIENT_AUTH_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<OPAQUE_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<NEW_REFRESH_TOKEN>"
}
~~~

If request/response body capture is turned on to debug the **token endpoint**, the system can record **the used RT, the next RT, and the new AT**.

### 8.1. Fields needing protection

~~~text
access_token
refresh_token
client_secret
client_assertion
code
code_verifier
assertion
password (nếu legacy flow tồn tại)
Authorization / DPoP headers
~~~

A safe policy usually **does not log raw token endpoint bodies at all**, instead of trying to strip individual fields after the body has been captured.

### 8.2. Log token issuance outcomes via dedicated schema

~~~json
{
  "event": "oauth_token_issued",
  "grant_type": "refresh_token",
  "client_category": "confidential",
  "token_type": "Bearer",
  "access_token_ttl_seconds": 900,
  "result": "success",
  "latency_ms": 34
}
~~~

Metadata must also be approved and access-restricted; for instance, not every user-facing dashboard needs Client/grant details.

### 8.3. Restrict direct debugging

Do not run **curl -v** or HTTP wire logging with production secrets if output is saved to shell history, CI logs, or support tickets. Use test credentials, rate/timeout metrics, and correlation IDs.

## 9. Opaque token introspection also has two leak paths

RS → AS introspection request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Response per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

### 9.1. Introspection requests

Two credentials exist:

- The raw access token to verify.
- The **RS credential calling the AS**.

Do not log request bodies, Authorization headers, or whole HTTP objects on either AS or RS sides.

### 9.2. Introspection responses

Contain sensitive metadata such as **sub, client_id, scope, aud**, and potentially DPoP/mTLS confirmation bindings. Do not dump response bodies indiscriminately into logs.

Log instead:

~~~json
{
  "event": "introspection_completed",
  "request_id": "req-8f1d",
  "issuer_id": "trusted-as",
  "resource_id": "orders-api",
  "result": "active",
  "latency_ms": 21,
  "cache_hit": false
}
~~~

### 9.3. active=false does not make raw tokens public

The AS may return active=false because the token is genuinely inactive, because the caller lacks introspection permission, or per AS policy. **Never use that status as a reason to log the raw token.**

### 9.4. Token class must be controlled

A raw refresh token must not be accepted as an access token at the RS. Log the **validation reason**; never log credential contents to analyze token classes.

## 10. Distributed traces and OpenTelemetry

Traces can carry full URLs, headers, bodies, exception details, and **baggage** from one service to another.

Risky attributes:

~~~text
url.full
http.request.header.authorization
http.request.header.cookie
http.request.header.dpop
http.response.header.set-cookie
http.request.body
http.response.body
exception.message
tracestate / baggage values
~~~

Semantic attribute names depend on SDK/collector versions; inspect actual configurations instead of assuming every instrumenter shares one schema.

### 10.1. A span with sufficient diagnostic info

~~~json
{
  "name": "GET /orders/{order_id}",
  "attributes": {
    "http.request.method": "GET",
    "http.route": "/orders/{order_id}",
    "http.response.status_code": 200,
    "auth.outcome": "allowed",
    "introspection.cache_hit": true
  }
}
~~~

Do not log raw URLs, Authorization, DPoP proofs, token responses, or user payloads.

### 10.2. Tokens in baggage are dangerous

Baggage values can propagate across service boundaries. If a token is added to baggage, it can pass through many processes, edge services, and vendor endpoints. **Tracestate/baggage is not a place for credentials.**

### 10.3. Filters at the collector are not enough

~~~mermaid
flowchart LR
    A["Application instrumentation"] --> B["SDK batch queue"]
    B --> C["Agent/sidecar buffer"]
    C --> D["Collector scrubber"]
    D --> E["APM/SIEM"]
~~~

If the app captured tokens at A, data can be persisted at B/C before step D. **Prioritize disabling capture right at the SDK/producer**, keeping collector scrubbers as guardrails.

## 11. Exceptions, stack traces, and APM error reporting

Error-reporting SDKs sometimes attach automatically:

- Request headers/bodies.
- Token endpoint responses.
- Environment variables and local stack variables.
- URLs holding codes/secrets.
- HTTP client exceptions with full requests.
- Cookies, DPoP proofs, or introspection credentials.

Wrong:

~~~python
try:
    info = introspect(raw_token)
except Exception as exc:
    logger.exception("introspection failure %s token=%s", exc, raw_token)
    raise
~~~

Better:

~~~python
try:
    info = introspect(raw_token)
except IntrospectionTimeout:
    logger.warning(
        "introspection_unavailable",
        extra={"request_id": request_id, "reason": "timeout"}
    )
    raise TokenValidationUnavailable()
~~~

### 11.1. Do not fix only the message

An APM agent can automatically collect **local variables** from stack frames; raw_token may still appear. Disable or govern this feature per data policy.

### 11.2. Exception text is not safe by default

HTTP clients, database drivers, or proxy libraries can place URLs, request bodies, or headers into exception messages. Never blindly log **str(exc)** when raised by credential-handling libraries. Record standardized error codes/types.

### 11.3. Do not enable unbounded production-wide debug

Elevated diagnostics need an owner, approval, time limit, audit trail, and **must still forbid raw secrets**. When debugging, expand non-secret fields: route, status, latency, cache hit/miss, auth result.

## 12. Metrics and high-cardinality labels

Wrong:

~~~text
oauth_request_total{access_token="<RAW_TOKEN>",status="401"} 1
~~~

Consequences:

- Tokens enter time-series DBs and alerts.
- Cardinality explodes since every token differs.
- Data may be exported to vendors.
- Metrics become a credential lookup store.

Good:

~~~text
oauth_auth_decision_total{
  service="orders-api",
  result="denied",
  reason="expired"
} 1
~~~

### 12.1. Labels must be bounded

Use finite-set values: **service, route category, outcome, reason, environment**. Restrict token IDs, user IDs, session IDs, or raw tenant IDs according to sensitivity and cardinality.

### 12.2. Alerts should not attach full events

If an alert sends raw access log lines to email/chat, the token is copied into yet another system. Alerts should contain **safe event ID, service, route, status, timestamp, and access-controlled dashboard link**.

## 13. Crash dumps, heap snapshots, and profilers

Crash dumps can contain plaintext tokens, Client secrets, private keys, session cookies, and customer data in memory.

### 13.1. Why is verifying complete removal difficult?

Secrets can sit in binary buffers, fragmented data, GC'd objects whose memory has not been overwritten, or multiple copies/encodings.

**Regex scanning cannot prove all raw tokens were removed from a dump.**

### 13.2. Appropriate controls

- Restrict or disable default dump generation in production.
- If dumps are mandatory, require approvals and restricted storage.
- Encrypt in transit/at rest, restrict IAM, and audit accessors.
- Never upload dumps into ordinary tickets/chats.
- Inventory where crash dumps are produced: hosts, containers, orchestrators, profilers, and vendors.
- Define retention, purging, and valid evidence preservation.

### 13.3. Zeroization is supplementary

Clearing token-holding buffers after use reduces leftover copies, yet garbage collectors/frameworks may have made other copies. **Do not treat zeroization as a replacement for dump policies and access controls.**

## 14. Gateways, CDNs, WAFs, service meshes, and packet captures

| Layer | Easy leak point | Mitigation |
|---|---|---|
| **Reverse proxy** | Request line, query, headers | Safe log format and header redaction |
| **CDN/WAF** | Request samples, security analytics | Protect exports and disable secret capture |
| **API Gateway** | HTTP body/header debug | Disable full capture on OAuth routes |
| **Service mesh** | Access logs, tracing baggage | Safe telemetry policies at proxies |
| **HTTP client SDK** | Wire logs and exception dumps | Never enable verbose secret logging |
| **Packet capture** | Plaintext payloads after TLS termination | Capture only when approved |
| **Browser HAR** | Cookies, headers, token responses | Sanitize before sending to support |
| **Load balancer** | Full URL/query | Log route/category instead of raw URL |

### 14.1. TLS does not hide tokens from endpoint loggers

TLS protects the connection. After TLS termination, applications/proxies see Authorization headers to process requests. Thus log policies must cover **inside trusted endpoints**, not just the network.

### 14.2. Protect both inbound and outbound

~~~text
Client -> RS:
  Authorization: Bearer <AT>

RS -> AS introspection:
  Authorization: Basic <RS_CREDENTIAL>
  token=<AT>
~~~

An RS may avoid logging ingress headers yet still log full **outbound HTTP requests** when the AS returns 500. Both directions need redaction.

## 15. Browser HARs, screenshots, and support bundles

HAR exports can record token endpoint responses, Authorization headers, Cookies, callback codes, DPoP proofs, and API responses.

### 15.1. Safe HAR intake

1. Never ask users to send full HARs over broad-access channels.
2. Provide instructions for sanitized HAR exports.
3. Provide protected upload channels with access controls and retention.
4. Scan/sanitize before support views them.
5. Do not use unapproved extensions/tools to open sensitive files.
6. If a HAR contains live credentials, evaluate revocation/rotation per risk.
7. Delete local files and attachments per retention policy.

### 15.2. Diagnostic bundles must have manifests

~~~yaml
support_bundle:
  include:
    - service_version
    - safe_route_statistics
    - status_code_counts
    - latency_histograms
    - sanitized_request_ids
  exclude:
    - authorization_headers
    - dpop_headers
    - cookies
    - token_endpoint_bodies
    - introspection_request_bodies
    - private_keys
    - environment_secrets
    - raw_heap_dumps
~~~

**Schema is illustrative only**, not a standard framework configuration. DevTools or browser console screenshots can also contain tokens and must be masked before uploading.

## 16. CI/CD, test output, and local debugging

### 16.1. Test failure snapshots

A test might accidentally print:

~~~text
Expected: {"status":"success"}
Actual:   {"access_token":"<RAW_AT>","refresh_token":"<RAW_RT>"}
~~~

Tests should assert only types/field presence and needed states, never snapshotting full token responses.

### 16.2. Shell verbose mode

Do not print commands containing secrets or full HTTP requests from **curl -v** in CI logs. CI masking is a secondary guardrail; many formats/encodings can bypass masks.

### 16.3. Never use live production tokens to reproduce bugs

Use staging ASs and low-privilege test credentials with narrow audience/scope. Never paste real tokens into issue trackers, chats, paste services, or unapproved tools.

### 16.4. Build artifacts and test reports are also sinks

Consider screenshots, test attachments, XML reports, debug artifacts, pipeline console logs, and local files. These locations may have longer retention and different read rights than production logs.

## 17. Designing a multi-layer defense pipeline

~~~mermaid
flowchart TD
    A["Request có token"] --> B["Ứng dụng tạo safe structured event"]
    B --> C["SDK: bỏ unsafe attributes"]
    C --> D["Collector: schema/secret guard"]
    D --> E["Log/APM: RBAC, encryption, retention"]
    E --> F["UI/export: secondary masking"]
    F --> G["Sanitized support output"]
    A -.-> H["Cấm raw dump mặc định"]
~~~

| Layer | Control | Why are other layers still needed? |
|---|---|---|
| Producer | Emit no secret fields | New instrumentation might add data |
| SDK | Sensitive attribute filtering | Collector might receive from other producers |
| Collector | Reject/scrub unsafe events | Agents may buffer before scrubbing |
| Storage | RBAC, encryption, retention | Already-leaked sources still need purging |
| Dashboard/export | Secondary masking | Does not prove raw storage is clean |
| Incident response | Purge and revoke/rotate | Does not stop new leaks if producers stay broken |

### 17.1. Fail-safe when sanitizers fail

Never use a **"if the scrubber fails, write the raw event for easier debugging"** fallback. Drop dangerous events, maintain safe counters, and alert on sanitizer failures.

### 17.2. Easy-to-miss places

- SDK batching queues.
- Sidecar/local agent spill-to-disk.
- Dead-letter queues when collectors fail.
- Retry buffers and exporter backpressure.
- Object storage archives and snapshots.
- Vendor telemetry ingestion.
- Alert/ticket/email/chat attachments.
- Demo/test dashboards and data exports.

**Audit the actual data path, not just producers and the final screen.**

## 18. Allowlists, denylists, and nested data

**Allowlists** permit only approved fields in events; **denylists** remove known dangerous fields. Prefer allowlists at producers, then use denylists/secret detection at other layers as guardrails.

### 18.1. Commonly useful diagnostic fields

~~~text
event_name
timestamp
request_id
trace_id
service_name
environment
http_method
route_template
http_status
duration_ms
auth_outcome
auth_reason_category
introspection_cache_hit
introspection_latency_ms
~~~

Validate each field: raw routes may hold secrets; client-declared request_ids may carry control characters; auth_reason must never be arbitrary exception text.

### 18.2. Supplementary denylist

~~~text
authorization
proxy-authorization
cookie
set-cookie
dpop
access_token
refresh_token
client_secret
client_assertion
code
code_verifier
assertion
password
api_key
x-api-key
private_key
~~~

A denylist alone can miss **nested request.headers.Authorization** or new field names, so it never replaces schema allowlists.

### 18.3. Nested JSON

~~~json
{
  "request": {
    "headers": {"Authorization": "Bearer <SECRET>"},
    "body": {"refresh_token": "<SECRET>"}
  },
  "response": {
    "body": {"access_token": "<SECRET>"}
  }
}
~~~

A filter deleting only top-level access_token mishandles the payload above. If scrubbing nested structures is unavoidable, use depth/size-bounded parsers, avoiding free-text regexes as proof "all tokens were handled".

Opaque tokens can be arbitrary AS-issued strings appearing in URL encodings, JSON strings, form values, or buffers. **There is no universal regex matching all opaque tokens.**

### 18.4. Never log raw payloads when sanitizers fail

Wrong: parser error → logger.dump(original_payload). This makes the error branch itself write secrets. Log **error category, schema version, bounded payload size**, never raw bodies.

## 19. Pseudocode: structured safe logging at a Resource Server

~~~python
SAFE_AUTH_OUTCOMES = {"allowed", "denied", "unavailable"}
SAFE_REASONS = {
    "ok",
    "inactive",
    "expired",
    "audience_mismatch",
    "insufficient_scope",
    "sender_proof_invalid",
    "introspection_timeout",
    "internal_error",
}

def safe_enum(value, allowed, fallback="unknown"):
    return value if value in allowed else fallback

def build_safe_resource_event(request, response, auth_decision):
    method = safe_enum(
        request.method,
        {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"},
    )

    return {
        "event": "resource_request_completed",
        "request_id": trusted_server_request_id(),
        "http_method": method,
        "route_template": trusted_router_template(request),
        "http_status": int(response.status_code),
        "auth_outcome": safe_enum(
            auth_decision.outcome, SAFE_AUTH_OUTCOMES
        ),
        "auth_reason": safe_enum(
            auth_decision.reason, SAFE_REASONS
        ),
        "duration_ms": bounded_duration_ms(request),
    }

def log_safe_resource_event(logger, request, response, auth_decision):
    event = build_safe_resource_event(request, response, auth_decision)

    # KHÔNG thêm:
    # request.headers, request.url, request.body, response.body,
    # access_token, refresh_token, introspection request/response.
    logger.info("resource_request_completed", extra=event)
~~~

### 19.1. Why does this work?

You can still answer:

- HTTP status, route, and processing time?
- Was the token rejected as expired, inactive, or audience mismatch?
- Did error rates shift after deployment?

No raw tokens needed. Code is illustrative, not replacing complete production middleware.

### 19.2. Formatters or agents can break guarantees

A safe event can still have full request objects appended by middleware/APM instrumentation. Inspect logging formatters, automatic exception capture, and HTTP clients.

## 20. Pseudocode: logging only safe headers

~~~python
SAFE_HEADER_NAMES = {
    "accept",
    "content-type",
}

def diagnostic_headers(headers):
    safe = {}

    for name, values in headers.items():
        normalized_name = str(name).strip().lower()

        if normalized_name not in SAFE_HEADER_NAMES:
            continue

        cleaned_values = []
        for value in normalize_multivalue_header(values):
            if is_bounded_printable_text(value, max_chars=128):
                cleaned_values.append(value)

        if cleaned_values:
            safe[normalized_name] = cleaned_values

    return safe
~~~

Still guard against duplicate headers, unusual encodings, log injection, and untrusted values. **Do not automatically allow all User-Agent or X-Request-ID headers**, as they can hold client-supplied data.

### 20.1. Why not mask just a few characters of a token?

~~~text
Bearer **************9A2C
~~~

Though less dangerous than an intact token, suffixes/prefixes create unintended correlation. It is best to **omit the field** or write the fixed value **[REDACTED]**.

## 21. When token correlation is needed: controlled fingerprints

Sometimes operations teams need to know whether two events relate to the same token without keeping raw tokens. A design can use HMAC under a dedicated key:

~~~text
token_ref = HMAC-SHA256(
    diagnostic_correlation_secret,
    raw_access_token
)

safe_event:
  request_id=req-123
  token_ref=<RESTRICTED_PSEUDONYMOUS_ID>
  auth_result=expired
~~~

### 21.1. Does HMAC solve everything?

No. It makes it hard for someone knowing only logs to match tokens externally without the HMAC key, yet token_ref remains a pseudonymous identifier capable of linking activity. It requires RBAC, clear purpose, and appropriate retention.

Plain hashes of high-entropy tokens may resist inversion, yet let anyone holding a token compute the digest to search logs. HMAC limits that matching path when the key is protected.

### 21.2. Designing token_ref

- Generate only when genuinely needed for investigations.
- Never use raw tokens, token prefixes, or refresh tokens as log IDs.
- Keep the HMAC secret separate from lookup keys and signing keys.
- Protect and rotate keys, using domain separation per system/tenant if needed.
- Never emit fingerprints to broad-access dashboards/vendors.
- Never use fingerprints as authorization evidence.
- Never log the token while computing its fingerprint.

### 21.3. Fingerprints do not verify tokens

A token_ref appearing in logs does not prove the token is still active. The RS still requires AS introspection, expiration, audience, scope, and sender proofs.

## 22. Detecting credentials in diagnostic data

### 22.1. Detection layers

- Schema validators blocking disallowed fields.
- Detectors recognizing sensitive HTTP/OAuth fields.
- Secret scanners checking known patterns.
- Canary tests using uniquely identifiable dummy strings.
- Config reviews detecting enabled raw header/body capture.
- Audits of export permissions and logging instrumentation changes.

**Regex/entropy scanners are supplementary**; they do not prove all opaque tokens are caught.

### 22.2. Appropriate metrics

| Metric | Meaning |
|---|---|
| **telemetry_unsafe_field_blocked_total** | Producer/collector attempted to log forbidden field |
| **diagnostic_canary_detected_total** | Canary appeared at unintended sink |
| **sanitizer_error_total** | Scrubber/validator failed |
| **raw_http_capture_enabled** | Config captures headers/bodies |
| **sensitive_export_job_total** | Active log exports needing control |
| **purge_verification_pending** | Copies not yet processed |
| **credential_exposure_incident_total** | Recorded incidents |
| **revocation_after_leak_total** | Actions taken on credentials |
| **agent_spill_to_disk_total** | Agent had to spill buffers to disk |

Never put raw secrets into metric labels or alert bodies.

### 22.3. Non-privileged OAuth canaries

~~~text
TEST_ONLY_OPAQUE_CANARY_ACCESS_74A1D
TEST_ONLY_OPAQUE_CANARY_REFRESH_82E6F
~~~

These fake values are **not AS-issued** and must never be used as production tokens. Their purpose is testing whether SDKs, collectors, SIEMs, and support exports accidentally capture raw credential-shaped inputs.

Seeing no canary in dashboards is insufficient; inspect raw ingests, agent buffers, and exports within authorized scope.

### 22.4. Do not create more copies while searching for leaked tokens

Avoid pasting raw tokens into SIEM searches, tickets, emails, or chat: query history and notifications may retain the secret. Prefer **event IDs, time ranges, field paths, or HMAC references in restricted workflows**.

## 23. When tokens are already in logs

Example sanitized incident report:

~~~text
2026-12-05T10:05Z
service=orders-api
Authorization: Bearer <REDACTED_IN_REPORT>
~~~

At this point, fixing the logger stops only new copies. Old events may have already traveled across many places.

### 23.1. Data lineage

~~~mermaid
flowchart LR
    A["App stdout"] --> B["Agent / node buffer"]
    B --> C["Message queue"]
    C --> D["Central SIEM index"]
    D --> E["Exported reports"]
    D --> F["Backups / snapshots"]
    D --> G["Alert / ticket copies"]
    C --> H["Dead-letter queue"]
    E --> I["Vendor / support"]
~~~

For each location, document owner, data class, exposure window, read/export permissions, retention, replicas, and purge capability.

### 23.2. Do not hunt bugs by pasting tokens elsewhere

~~~text
Không paste full leaked token vào:
  - Search bar của SIEM
  - Support ticket rộng quyền
  - Team chat
  - Email hoặc external portal
~~~

This action can replicate the secret. Use correlation IDs and secure incident evidence workflows.

## 24. Token leakage handling playbook

### 24.1. Step 1 — classify

- Token class: Bearer AT, DPoP-bound AT, refresh token, Client secret, RS introspection secret, cookie, or key?
- Resource audience, scope, and expiration?
- Is the credential still active, with sender binding?
- When did the token first appear?
- Where have logs/traces been exported?
- Is there evidence of unauthorized token use?

### 24.2. Step 2 — stop new leaks

- Disable raw header/body capture at producers.
- Block outbound exporters spreading secrets.
- Restrict access to datasets, dashboards, and exports.
- Stop alerts from sending full raw events.
- Fix source logging and re-test with canaries.

### 24.3. Step 3 — evaluate credential response

- For active Bearer AT: consider revoking token/grant based on risk.
- For RT: revoke/rotate refresh family, review reuse detection.
- For Client/RS secrets: rotate/revoke credential and restrict scopes.
- For DPoP/mTLS private keys: handle key compromise and bound tokens.
- For session cookies: invalidate sessions per policy.

### 24.4. Step 4 — inventory and purge

- Build a manifest: producer → agent → collector → store → vendor → backups.
- Handle raw logs, queues, dead-letters, exports, tickets, and support bundles.
- Retain minimal protected evidence if needed for IR/legal holds.
- Record verified/pending/technical-limit status per location.
- Ensure verification queries do not emit new token copies.

### 24.5. Step 5 — verify recovery

- Run synthetic traffic across success/error paths.
- Inspect raw exports, not just viewers.
- Confirm AS/RS authz remains accurate after logging changes.
- Measure revocation propagation and replay signs.
- Write closure report separating **credential invalidation** from **data purge**.

## 25. Deleting persisted data and purge limits

| Storage location | Typical handling | Limitation |
|---|---|---|
| Searchable log index | Delete/reindex sanitized records | Segments/replicas may linger temporarily |
| Object storage | Delete/rewrite objects | Versioning and object locks |
| Message/dead-letter queue | Purge per manifest | Consumers may have already copied |
| Agent local buffer | Stop producer and handle buffer | Data on nodes/sidecars |
| APM/SIEM vendor | Purge API or support ticket | Needs vendor confirmation |
| Support/HAR attachment | Delete/sanitize, restrict access | Email/download copies |
| Backup/snapshot | Restrict/lifecycle/crypto erase if suitable | Not always selectively deletable |
| Immutable audit/WORM | Access restrictions and retention handling | Cannot/must not be deleted immediately |

### 25.1. Do not claim "completely wiped" without evidence

~~~text
PRODUCER_FIXED=VERIFIED
SEARCH_INDEX_PURGED=VERIFIED
COLLECTOR_BUFFERS=VERIFIED
VENDOR_PURGE=AWAITING_CONFIRMATION
BACKUPS=RESTRICTED_UNTIL_RETENTION_END
EXPORTED_COPIES=UNDER_INVESTIGATION
CREDENTIALS=REVOKED_OR_ROTATED_PER_ASSESSMENT
~~~

A successful deletion job **does not prove all replicas/snapshots/downloads vanished**. Report limitations clearly.

### 25.2. Immutable logs and legal holds

If records sit in immutable audits, retention, or legal holds, do not arbitrarily destroy evidence. Coordinate with security/legal policy, restrict read/export permissions, evaluate crypto erasure if permitted, set remediation deadlines, and **revoke at-risk credentials**.

### 25.3. Never test purges with production secrets

Generate synthetic records carrying non-privileged OAuth canaries and run tests in authorized environments. Never copy production tokens into test datasets.

## 26. Why does log purging not replace token revocation?

Suppose:

~~~text
09:00  AS cấp opaque Bearer access token, exp=09:15.
09:02  Proxy vô tình ghi token trong access log.
09:03  Một người không được phép tải bản log.
09:05  Đội bảo mật phát hiện sự cố.
09:08  Log index đã được purge.
09:09  Bản token đã tải vẫn tồn tại ngoài hệ thống.
09:15  Token hết hạn nếu chưa bị revoke sớm.
~~~

**Deleting logs at 09:08 cannot recall the copy downloaded at 09:03.** Whether the token remains usable depends on AS state, expiration, audience, scope, and sender constraints.

### 26.1. Introspection and revocation

For opaque tokens, RSs typically query the AS per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662). If the AS revokes the token, fresh introspection can return:

~~~json
{"active": false}
~~~

However, an RS may cache positive results briefly. Positive cache TTL must be bounded by exp and the revocation-lag budget. **Purging logs does not automatically invalidate introspection caches**, and AS revocation does not prove every RS immediately received the new state.

### 26.2. Priorities by leaked credential class

| Leaked credential | Action to evaluate |
|---|---|
| Unexpired Bearer AT | Revoke token/grant based on scope, audience, and risk |
| DPoP-bound AT leaked alone | Assess lower risk when private key unexposed; still handle leak |
| Refresh token | Revoke family/rotation, review active descendants |
| Client secret | Rotate/revoke and evaluate issuance rights |
| RS introspection credential | Rotate/revoke, AS authorization limiting caller |
| Session cookie | Invalidate session per policy |
| DPoP/mTLS private key | Key compromise response and reauthorization/bound token revocation |

Never let lengthy purging delay handling high-impact active credentials.

### 26.3. Do not assume all tokens share one lifetime

Access tokens may live minutes, whereas refresh tokens and Client secrets have different lifecycles. A diagnostic record holding a token response with **both new AT and new RT** can stay risky long after the old AT expires.

## 27. Sender-constrained tokens and contents to mask

### 27.1. DPoP-bound opaque tokens

DPoP-bound tokens bind to a public key; the RS must verify proof JWTs per [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449). If only the raw AT leaks while the Client private key stays safe, attackers cannot easily produce matching proofs to use the token on independent RSs.

However:

- Raw access tokens **remain sensitive data**.
- DPoP proof JWTs in headers should not be logged.
- Proofs may face replay attempts before expiry/jti marking.
- Private keys in dumps/bundles break sender-constraint guarantees.
- DPoP does not fix scope, audience, or tenant authorization bugs.

### 27.2. mTLS-bound tokens

mTLS certificate-bound access tokens bind to certificate thumbprints. Leaking the token alone can be less severe than Bearer tokens, yet **private keys/certificates and workload identities** still require protection.

Never export private keys, Client credentials, or raw TLS debugging dumps in support bundles.

### 27.3. Do not log DPoP proofs because they are "just JWTs"

Example proof claims:

~~~json
{
  "jti": "proof-unique-id",
  "htm": "GET",
  "htu": "https://api.example.vn/orders/123",
  "iat": 1893488460,
  "ath": "<HASH_OF_ACCESS_TOKEN>"
}
~~~

A signed proof with a short acceptance window can still face replay attempts under certain conditions. Logging it widens exposure surfaces and sensitive metadata.

## 28. Policy-as-code for diagnostic data

This is an **illustrative** schema, not an official config for a specific AS/SDK.

~~~yaml
diagnostics_security_policy:
  default:
    capture_request_headers: false
    capture_request_body: false
    capture_response_headers: false
    capture_response_body: false
    capture_full_url: false
    capture_stack_local_variables: false

  http:
    allowed:
      - method
      - route_template
      - response_status
      - duration_ms
      - server_generated_request_id
    forbidden:
      - authorization
      - proxy_authorization
      - cookie
      - set_cookie
      - dpop
      - api_key

  oauth:
    log_access_token_value: false
    log_refresh_token_value: false
    log_client_secret: false
    log_introspection_raw_request: false
    log_token_endpoint_raw_response: false
    log_authorization_code_and_verifier: false
    log_safe_result_categories: true

  telemetry:
    use_event_allowlist: true
    block_sensitive_fields: true
    forbid_token_metric_labels: true
    forbid_credential_in_baggage: true

  support:
    require_sanitized_bundle: true
    restrict_memory_dumps: true

  incident:
    require_credential_exposure_assessment: true
    require_data_lineage_inventory: true
    require_purge_verification: true
~~~

### 28.1. Owners by layer

| Layer | Typical appropriate owner |
|---|---|
| AS token endpoint, introspection logs | Identity/OAuth team |
| RS authentication middleware | API/service team |
| Gateway, WAF, CDN, proxy logs | Platform/Network team |
| SDK, APM, tracing, collector | Observability team |
| SIEM, secret detection, incident coordination | Security operations |
| HARs, support bundles, ticket attachments | Support/security |
| Backups, exports, retention, vendor contracts | Infrastructure/privacy |
| Token revocation/Client credential rotation | AS/Client owners with IR |

A policy without owners, testing, and enforcement is a real governance gap.

## 29. Case study 1: fixing 401 debugging at orders-api

### 29.1. Before fixing

~~~text
ERROR GET /orders/123?debug=true
Authorization: Bearer <RAW_ACCESS_TOKEN>
introspection_request: token=<RAW_ACCESS_TOKEN>
introspection_response: {"active":false}
status=401
~~~

One request created at least two AT copies in the same event; more may exist in Gateway, HTTP client logs, and APM.

### 29.2. After fixing

~~~json
{
  "event": "oauth_authorization_denied",
  "service": "orders-api",
  "request_id": "req-54f9",
  "route_template": "/orders/{id}",
  "http_status": 401,
  "auth_result": "inactive",
  "issuer_id": "trusted-as",
  "introspection_duration_ms": 18,
  "cache_hit": false
}
~~~

Sufficient to answer that the AS returned inactive, which route failed, and whether introspection was slow.

### 29.3. Do not change authorization semantics

~~~text
AS returns active=false      -> reject.
Missing or wrong audience    -> reject.
Insufficient scope           -> reject operation.
AS timeout with no valid cache -> fail closed.
~~~

Stripping tokens from logs is a **diagnostics** change; it must never weaken active, exp, audience, scope, or resource permission checks.

## 30. Case study 2: refresh token in APM response capture

### 30.1. Context

A confidential OAuth Client sends:

~~~text
POST /oauth2/token
grant_type=refresh_token
refresh_token=RT-1
~~~

The AS may return AT-2 and RT-2 under a refresh token rotation policy. APM auto-captures request/response bodies to debug the token endpoint.

### 30.2. Danger point

RT-1 after refresh may already be marked USED; however, **RT-2 in the newly issued response** is still active. If APM logs the full response, attackers can grab the latest credential. Revoking only RT-1 **is not enough**.

### 30.3. Response

1. Disable raw body capture at token endpoints and agents.
2. Isolate log/APM indexes and restrict exports.
3. Inventory response bodies, refresh families, and exposure windows.
4. Revoke/rotate RT family and Client credentials per risk assessment.
5. Handle vendor/export/backup copies.
6. Run synthetic refresh canaries to verify the fix.
7. Monitor refresh reuse/invalid_grant and reauthorization capability.

**Lesson:** with token rotation, response logging can expose the **next active refresh token**, not just the already-used old credential.

## 31. Test matrix for stripping tokens from diagnostics

| Scenario | Expected result |
|---|---|
| RS receives Authorization: Bearer | Raw token does not enter app logs |
| RS receives Authorization: DPoP | Does not log raw AT/proof |
| lowercase or mixed-case authorization | Redacted identically |
| Duplicate/multi-value HTTP headers | No value leaks |
| Cookie and Set-Cookie with credentials | Not logged |
| Custom X-API-Key/X-Access-Token | Not logged per policy |
| AS POST token refresh body | Does not log raw RT |
| AS returns access_token/refresh_token response | Does not log raw body |
| Token endpoint returns 400/500 | Does not auto-enable raw request dump |
| Client assertion and code_verifier | Do not appear in diagnostics |
| Introspection request has token | Does not log token |
| Introspection Authorization Basic | Does not log RS caller credential |
| Introspection active=false | Does not log raw presented token |
| Introspection active=true | Allowlisted metadata only |
| Bearer token in URL query | Does not log full URL |
| OAuth callback has code/state | Does not log raw query |
| Percent-encoded token query | Does not slip through raw URL capture |
| Untrusted token in route path | Logs trusted route template only |
| Error reporter captures local variables | Disabled or properly controlled |
| HTTP exception has full request | Does not log raw exception dump |
| APM auto header capture | Sensitive attributes disabled |
| Trace url.full contains query | Does not export raw URL |
| Baggage has canary token | Stripped |
| Metrics have token labels | Not emitted |
| Alert from 401 authentication | Does not attach raw event/secret |
| Gateway/WAF request sample | Contains zero raw credentials |
| Service mesh access log | Contains zero tokens |
| SDK batching queue | Contains zero raw tokens per standard |
| Collector dead-letter queue | Retains zero raw secrets |
| Agent spill-to-disk | Protected configuration and tested |
| Support HAR file | Sanitized before upload |
| Browser network tab screenshot | Tokens masked |
| Crash dump | Restricted permissions, encrypted, bounded retention |
| CI test failure | Does not print token response |
| SDK/agent version upgrade | Canary regression test PASSES |
| Nested JSON token field | Cannot bypass event allowlist |
| New custom secret field | Not logged automatically |
| Sanitizer errors/timeouts | Never falls back to emitting raw events |
| Payload with newlines/control characters | Cannot create log injection |
| UI shows [REDACTED] | Raw exports verified clean too |
| HMAC token_ref in use | Logs neither raw token nor key |
| HMAC key rotation | Emits no raw token events |
| Purge SIEM index | Verified via queries/exports and replicas |
| Object store versioning | Versions/archives evaluated |
| Vendor purge request | Confirmation tracked |
| Backup cannot be selectively deleted | Access restricted and residual risk documented |
| Active raw AT in logs | Revocation evaluated |
| Refresh token in APM | Family/rotation evaluated |
| RS introspection credential leaked | Rotated/revoked at AS |
| Private key in dump | Key compromise response |
| AS revoked token while RS cache stale | Revocation lag bounded |
| Post-deploy producer fix | Synthetic traffic emits zero raw secrets |

### 31.1. End-to-end synthetic canary

~~~text
Given:
  TEST_ONLY_CANARY_ACCESS_74A1D
  TEST_ONLY_CANARY_REFRESH_82E6F
  Không token nào được AS cấp hoặc có quyền truy cập.

When:
  Gửi requests staging qua Gateway -> RS -> AS.
  Chạy paths thành công, 401, 403 và 5xx.
  Thu logs, traces, APM, alerts, queues, exports,
  bundle và buffers được phép kiểm tra.

Then:
  Không có raw canary tại sinks được quản lý.
  Safe diagnostic fields vẫn đầy đủ.
  Không chỉ dựa vào UI masking.
~~~

### 31.2. Testing synthetic data purging

~~~text
Given:
  Synthetic event chứa test-only canary đã được ingest.

When:
  Chạy approved purge workflow ở test environment.

Then:
  Event không còn query/export ở stores hỗ trợ.
  Replicas/buffers/archives được kiểm kê.
  Backup/immutable retention limitations được ghi minh bạch.
~~~

**Never use real production access/refresh tokens to test pipelines or deletion.**

## 32. Monitoring, SLOs, and periodic reviews

Example internal objectives:

- Zero intentional logging of raw credentials in approved diagnostic event schemas.
- All token-bearing endpoints maintain redaction regression tests.
- CI blocks releases when canary leak tests fail.
- Every producer/destination has an owner and access/retention policies.
- Debug mode requires approval, time limits, and never bypasses secret policies.
- Every token leakage incident records a revoke/rotate decision.
- Purge status is classified into verified, pending, or technically unavailable.

### 32.1. After upgrading SDKs/collectors

Re-verify:

- Did header/body capture turn back on?
- Does the exception reporter collect local variables?
- Do agent buffers and dead-letter queues hold raw events?
- Are APM/vendor exports and support bundles safe?
- Where do canaries appear across success/error paths?

### 32.2. Do not infer "0 alerts = clean"

If scanners are disabled or cannot recognize opaque tokens, 0 alerts proves nothing about safety. Require **positive canary tests, schema validation, and periodic data lineage audits**.

## 33. Common mistakes

| Mistake | Why is it insufficient? | Remediation |
|---|---|---|
| Masking tokens in dashboards | Raw indexes/API exports may remain | Block at source, check sinks |
| Filtering only Bearer regex | Misses opaque/custom credentials | Schema allowlists |
| Logging full requests on HTTP errors | Increases token leaks on 401/500 | Safe error categories |
| Logging a few token chars to debug | Creates unintended correlation ID | Server request ID |
| Using tokens as metric labels | Leaks tokens, high cardinality | Enum labels |
| Putting tokens in tracing baggage | Spreads across many services | Safe trace context |
| Collector scrubs yet agent buffers first | Buffers hold raw events | Block at producer/SDK |
| Forgetting outbound introspection logging | Leaks AT and RS credential | Protect both ingress/egress |
| Error reporters dump local variables | Tokens in stack frames | Disable/limit capture |
| Unsanitized HAR sent to support | Leaks cookies/codes/tokens | Secure sanitized uploads |
| APM logs new token responses | Active refresh tokens leak | Forbid response capture |
| Regex-scanning heap dumps and declaring clean | Binary copies hard to detect | Restrict dump access |
| Deleting index and claiming full purge | Backups/exports/replicas remain | Manifest and verification |
| Purging without revoking AT/RT | Attackers hold copies | Independent credential response |
| Pasting tokens into search/tickets | Creates extra copies | Safe identifiers |
| Deleting legal-hold logs arbitrarily | Destroys evidence | Restricted retention handling |
| Only API team takes responsibility | Gateways/APMs/support missed | End-to-end ownership |

## 34. Prevention and response checklist

### 34.1. Pre-deployment

- [ ] Inventoried all producers/sinks capable of capturing tokens.
- [ ] AS does not log raw token endpoint requests/responses.
- [ ] AS does not log raw introspection tokens or caller credentials.
- [ ] RS does not log Authorization, DPoP, Cookie, and raw bodies.
- [ ] Gateways, CDN/WAFs, proxies, and service meshes apply safe log formats.
- [ ] Structured logging uses allowlists; never serializes full HTTP objects.
- [ ] Never stores raw callback queries, code/verifier, or tokens in URLs.
- [ ] Error reporting does not capture sensitive stack local variables.
- [ ] APM/SDKs/collectors do not store sensitive attributes.
- [ ] Trace baggage, metrics, and alerts contain zero tokens.
- [ ] Crash/heap dumps permitted only under strict policy.
- [ ] HARs and support bundles are sanitized.
- [ ] CI/debug artifacts contain zero production credentials.
- [ ] Synthetic canary tests cover success and error paths.
- [ ] Sanitizer failures do not cause raw payload logging.
- [ ] Log storage has RBAC, encryption, retention, and auditing.
- [ ] Vendor exports/backups have owners and deletion policies.
- [ ] If using HMAC fingerprints, purpose/retention/key protection are clear.

### 34.2. When credential exposure is discovered

- [ ] Classify credential, lifetime, audience/scope, and impact.
- [ ] Stop producers from generating secret events.
- [ ] Isolate affected diagnostic datasets and exports.
- [ ] Do not copy raw tokens into query history/chat/tickets.
- [ ] Evaluate AT revocation, RT families, Client secret/key rotation.
- [ ] Measure AS/RS revocation propagation and cache lag.
- [ ] Map data lineage across buffers, queues, SIEM, vendors, backups.
- [ ] Purge/sanitize per each system's capability.
- [ ] Do not violate evidence/retention obligations arbitrarily.
- [ ] Document what cannot be deleted yet and remaining access restrictions.
- [ ] Re-test using canaries with zero real privileges.
- [ ] Monitor token replay/refresh reuse post-incident.
- [ ] Closure report separates **credential invalidation** from **data purge**.

## 35. Self-check questions

1. Why is a hard-to-guess opaque token still a credential requiring secrecy?
2. How do not collecting, redaction, masking, purging, and revocation differ?
3. Why does a [REDACTED] dashboard not guarantee raw storage is clean?
4. Where can tokens be written outside application loggers?
5. Why must both token endpoint responses and introspection requests be protected?
6. Which credentials does an introspection request contain?
7. Why does active=false not justify logging raw tokens?
8. Why must 401/500 branches still obey redaction?
9. What credentials can callback queries contain?
10. Why must DPoP headers be masked even though proofs are signed JWTs?
11. How does trace baggage propagate tokens?
12. Why must tokens never be used as metric labels?
13. How can an exception reporter capture local variables?
14. Why is regex insufficient to confirm a heap dump is clean?
15. Can a gateway leak tokens even when RS logging is safe?
16. Why are allowlists usually stronger than denylists?
17. Under what conditions can a route template be unsafe?
18. Why is the new response in refresh rotation especially sensitive?
19. What benefits and residual risks do HMAC token fingerprints bring?
20. Do HMAC fingerprints replace introspection?
21. Why shouldn't raw tokens be pasted into SIEM searches?
22. Which layers comprise diagnostic event data lineage?
23. Why does purging an index not prove backups are gone?
24. How should immutable audits containing secrets be handled?
25. Why must revocation and purging be executed independently?
26. If an attacker downloaded a Bearer token before purging, what can still happen?
27. How does leaking a DPoP token alone differ from leaking token + private key?
28. How do introspection caches affect revocation lag?
29. Should synthetic canary tokens be valid production tokens?
30. Why does testing the UI differ from testing raw agent buffers?
31. How can an APM SDK upgrade break redaction?
32. Which metrics detect sanitizer failures?
33. Which statuses should an incident closure report record?
34. Who owns AS, RS, Gateway, SIEM, support, and backup controls?
35. Why is protecting diagnostic data not solely the API team's job?

**Takeaway:** **Stripping tokens from diagnostics** starts with **preventing raw tokens from entering logs, traces, metrics, APMs, dumps, and support exports**. With opaque access tokens, credentials can appear at Clients, Gateways, RSs, AS token endpoints, and introspection. Enforce **safe event allowlists, source-level redaction, telemetry pipeline controls, and canary tests**. Once leaked, **stop the leak source, evaluate and revoke active credentials, inventory all copies, purge where possible, and verify with evidence**. **Masking in the UI is not wiping raw storage; deleting logs does not strip token rights; and expired tokens do not automatically render all diagnostic data safe.**

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, access tokens, refresh tokens, and metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer access token leakage risks, TLS protection, and token transmission.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection requests/responses, caller authentication, and token metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking credentials before expiration.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security, refresh tokens, and sender constraints.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proofs, key binding, and replay handling.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate binding.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding logging credentials/PII, protecting logs.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lifecycle, rotation, and secret handling.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): API and data risks.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): observability, instrumentation, and collectors.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): incident handling and evidence protection.
