# Protecting Metadata and Headers

## 1. Why are metadata and headers part of security design?

When two components exchange data, the most noticeable part is usually the **body**: JSON sent to an API, records fetched from a database, or message payloads on a queue. Yet **headers and metadata** can decide where a request is routed, who the caller is considered to be, which cache serves the response, which tokens get forwarded, and what traces get recorded. They are not harmless "extras."

In a learning platform, a grade-viewing request may carry:

- HTTP `Authorization` or `Cookie` containing authentication credentials.
- `Host` / `:authority` specifying the requested target host; proxies may add `Forwarded`, `X-Forwarded-Host`, and `X-Forwarded-Proto`.
- `X-Request-ID`, `traceparent`, `tracestate`, or `baggage` for log correlation.
- `X-User-ID`, `X-Tenant-ID`, `X-Roles` that a gateway **might** inject after authentication—or that a client can forge if the path is unprotected.
- `Cache-Control`, `Vary`, `Set-Cookie`, `Content-Security-Policy` in responses.
- gRPC metadata and message-broker headers when the request becomes internal calls or async jobs.

If a backend trusts `X-User-ID: teacher-17` simply because the field name includes "user," callers can impersonate other instructors. If the system writes `Authorization` into tracing baggage, secrets spread across services and log stores. If caches return private responses without separating permissions, School A's data can leak to School B.

**Protecting metadata and headers** means: **establishing provenance, classifying sensitivity, allowing only needed fields, preserving or verifying integrity across trust boundaries, and never turning caller-controlled data into authority**.

### 1.1. Learning objectives

After this lesson, learners can:

1. Distinguish protocol headers, authentication data, observability metadata, routing details, and business claims.
2. Separate client-controlled headers from identity contexts genuinely verified by a gateway, proxy, or workload runtime.
3. Design paths across **client → edge → gateway → API → service/worker → database/broker** without misplaced header trust at each hop.
4. Protect `Authorization`, `Cookie`, `Set-Cookie`, trace contexts, tenant IDs, signed URLs, and sensitive headers from logs, caches, and unnecessary forwarding.
5. Handle `Forwarded` / `X-Forwarded-*`, `Host` / `:authority`, duplicate headers, canonicalization, and safe proxy parsing.
6. Design metadata for HTTP, gRPC, and event/message brokers following **least privilege, secure defaults, defense in depth**, and **fail securely**.
7. Write security objectives, negative/failure tests, operational metrics, and checklists for architecture reviews.

This lesson belongs to the **Secure communication** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`: applying secure design principles, identifying trust boundaries, reducing attack surfaces, and evaluating architectural decisions before deployment.

## 2. The right mindset: headers are data, not automatically proof

HTTP headers are name/value fields attached to HTTP messages. gRPC metadata and event headers serve analogous roles in other protocols. **A field name guarantees neither accurate content** nor who produced it.

Consider two requests carrying identical values:

```http
GET /v1/grades/grade-42 HTTP/1.1
Host: grades.example.test
X-User-ID: teacher-17
X-Tenant-ID: school-A
```

**Scenario A:** The gateway authenticates the session, strips user-controlled headers of the same name, attaches fresh context, and forwards over an authenticated internal connection. The backend accepts requests only from the identified gateway and enforces resource guards.

**Scenario B:** A client sends those exact headers straight to a direct backend port; the backend reads `X-User-ID` without checking origin. There is zero proof of role or tenant.

Both messages look identical at the application layer, yet their **trustworthiness is completely different**.

### 2.1. Defining three layers

- **Transport properties:** TLS/mTLS, peer certificates, socket addresses, proxy termination; protects a single hop per config.
- **Message metadata:** headers, tracing IDs, user agents, route hints, claim fields; can be created or altered by callers or intermediaries.
- **Authorization evidence:** authenticated identities, delegations, policy decisions, authoritative job records, and current resource state.

Never treat a field from the second layer as equivalent to the third.

### 2.2. Testable security objectives

> **OBJ-HDR-01 – Identity provenance:** No user or workload can gain higher privileges by injecting or altering `X-User-ID`, `X-Tenant-ID`, `X-Role`, `Forwarded`, or any trusted header.

> **OBJ-HDR-02 – Data minimization:** Tokens, session cookies, personal data, and sensitive capabilities are never forwarded, logged, or added to traces/baggage or event metadata beyond approved purposes.

> **OBJ-HDR-03 – Deterministic routing:** Host, scheme, and client source are interpreted from verified sources and accurate proxy configs; conflicting inputs must never alter targets or generate account-recovery URLs for wrong hosts.

> **OBJ-HDR-04 – Resource-level permissions:** Even requests authenticated via mTLS/gateway must still pass subject/action/resource/tenant checks before accessing data or causing side effects.

> **OBJ-HDR-05 – Fail securely:** When headers are missing, conflicting, oversized, invalid, or unverifiable in provenance, the system never defaults to `admin`, skips TLS, or falls back to untrusted headers.

## 3. Classifying metadata and headers by purpose and risk

| Category | Examples | Typical risk | Design rule |
| --- | --- | --- | --- |
| **Authentication / credentials** | `Authorization`, `Cookie`, API keys, signed URLs | Very high: acts as bearer capability | Send only to needed endpoints; never log or put in traces/events. |
| **Identity/authorization context** | `X-Verified-User`, `X-Tenant`, `X-Service-Identity` | High: spoofing escalates privileges | Use only after proving provenance; prefer internal typed contexts. |
| **Routing / origin** | `Host`, `:authority`, `Forwarded`, `X-Forwarded-Host` | High: host switching, redirects, tenant selection, routing | Host allowlists, trust only designated proxies, canonicalize/validate. |
| **Client origin / browser hints** | `Origin`, `Referer`, `Sec-Fetch-*` | Use-case dependent: CSRF/CORS and request origin | Never treat as authentication; combine with session/CSRF policies. |
| **Tracing / correlation** | `traceparent`, `tracestate`, `baggage`, `X-Request-ID` | Can leak PII, inflate observability costs | Bound fields, sizes, permissions, and TTL/retention. |
| **Content / protocol** | `Content-Type`, `Content-Length`, `Transfer-Encoding`, `TE` | Parser errors/ambiguity, proxy–backend desync | Standard parsers, bounds, reject conflicting framing. |
| **Caching / representation** | `Cache-Control`, `Vary`, `ETag` | Private data entering shared caches | Cache policies keyed by sensitivity and identity. |
| **Response security** | `HSTS`, `CSP`, `X-Content-Type-Options`, `Referrer-Policy` | Protects browsers when properly scoped | Configure per endpoint; never replaces backend AuthZ. |
| **Service/broker metadata** | gRPC metadata, Kafka headers, event ID, tenant scope | Confused deputy, wrong audience | Authenticate workloads; authorize jobs and brokers/topics. |

**Sensitivity is contextual.** A `request_id` is harmless if random and unlinkable to individuals, yet becomes PII if it embeds emails or student records. `tenant_id` might look like a routing hint while still disclosing which organizations use a sensitive service.

## 4. Data Flow Diagram: where does metadata change trust?

```mermaid
flowchart TD
    U["Browser / API client"]
    E["Edge / WAF / CDN"]
    G["Gateway: verify user / strip reserved headers"]
    S["Grade API: trusted request context / PEP"]
    P["Policy + relationships"]
    W["Export Worker"]
    Q[("Queue + message headers")]
    DB[("Grade DB")]
    OBS[("Logs / tracing")]
    O["External partner"]

    U -->|"raw headers, token, body"| E
    E -->|"forwarded request"| G
    G -->|"verified identity + bounded context"| S
    S -->|"subject/action/resource"| P
    S -->|"scoped query"| DB
    S -->|"authorized job + minimal metadata"| Q
    Q --> W
    W -->|"validate job before effect"| DB
    S -.->|"redacted telemetry"| OBS
    W -.->|"redacted telemetry"| OBS
    S -->|"allowlisted egress headers"| O
```

This diagram is a **target design**, not proof that current configuration is sound. At each hop ask:

1. Which components can **insert, modify, strip, or duplicate headers**?
2. Are upstream/downstream links TLS/mTLS, controlled plaintext, or open to direct-origin bypass?
3. Which headers are **accepted from callers**, and which may **only be produced by trusted infrastructure**?
4. How are verified identities from prior hops turned into application context?
5. Could extra headers leak to partners, queues, caches, logs, or traces?
6. If the next hop lacks metadata, does it **DENY/ERROR** or infer privileges?

### 4.1. Metadata boundaries do not match TLS boundaries one-to-one

TLS protects application bytes between **two TLS endpoints**. A proxy can terminate TLS, read/alter headers, and open a new TLS connection. Therefore, `X-Verified-User` from a gateway loses end-to-end cryptographic proof simply because browser → gateway used HTTPS. Protect **gateway → service** and all paths where the backend accepts that context.

### 4.2. When a service accepts requests from multiple sources

A service may expose public ingress, internal gRPC, job executors, and admin endpoints. The same `X-Tenant-ID` field can have different origins across paths. **Separate contracts per entry point** or normalize into a verified context only after authenticating each path; never let one raw header govern permissions across every entrypoint.

## 5. Rule number one: control provenance of identity headers

**Provenance** is evidence of which source produced a value, how it was verified, and which hops could alter it.

### 5.1. Anti-pattern: caller-supplied "trusted" headers

```python
# VULNERABLE pseudocode, for recognition only.
def publish_grades(request):
    if request.headers.get("X-User-Role") == "teacher":
        tenant = request.headers["X-Tenant-ID"]
        return database.publish_for_tenant(tenant)
    raise Forbidden()
```

A caller can send `X-User-Role: teacher` directly unless the service separates raw headers from trusted-component contexts. Even if the role is real, it still **does not prove permission to publish a specific grade sheet**.

### 5.2. Ordered trust flow

1. **Ingress** treats all headers from untrusted networks as caller-controlled, including names like `X-Internal` or `X-Verified`.
2. **Gateway** verifies user session/token, issuer/audience/lifetime, and required conditions.
3. Gateway **strips/blocks forwarding** of caller-sent reserved identity headers and generates fresh verified context per contract.
4. **Backend** accepts context only over protected channels bound to valid peer gateways/workloads; block direct paths allowing spoofing.
5. Backend enforces **resource authorization** by action, tenant, relationships, and authoritative state.
6. For workers, identity comes from workload certs/tokens, while user authority comes from trusted **jobs/delegations**, not arbitrary event headers.

### 5.3. Typed contexts beat raw strings

```python
# Pseudocode: constructor/factory must stay in a controlled layer.
@dataclass(frozen=True)
class VerifiedRequestContext:
    principal_id: str
    principal_kind: str      # user | workload
    active_tenant: str | None
    issuer: str
    authentication_method: str

def authorize_grade_read(ctx: VerifiedRequestContext, grade_id: str):
    grade = grade_store.load_for_tenant(grade_id, ctx.active_tenant)
    if grade is None:
        raise NotFound()
    if policy.decide(ctx, "grades:read", grade) != "ALLOW":
        raise Forbidden()
    return grade_view.only_authorized_fields(ctx, grade)
```

**Limitation:** dataclasses and type annotations offer zero safety if any module can construct `VerifiedRequestContext` from JSON. Never deserialize untrusted metadata straight into `Verified...` objects; enforce **controlled factories + runtime verification** and test for bypasses.

### 5.4. Workload identity differs from end-user identity

mTLS can verify `grade-api-prod` is the calling service. That **does not mean instructor U may read student B's records**. Services must distinguish immediate caller, initiating actor, delegation, and database/KMS execution identities.

## 6. `Forwarded` and `X-Forwarded-*`: trust only the right proxy chain

Headers such as `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host` convey original request attributes seen upstream of proxies. They are useful when backends cannot directly observe original IPs, schemes, or hosts.

Yet **clients can also send these headers**. If a backend grabs the first `X-Forwarded-For` entry as the "real IP," callers can manipulate rate limits, allowlists, or audit logs.

### 6.1. Multi-proxy model

```text
User → CDN → Load Balancer → API Gateway → Grade API

Requests may be appended/modified repeatedly:
  Forwarded: for=...;proto=https;host=...
  X-Forwarded-For: <client>, <proxy-1>, ...
  X-Forwarded-Proto: https
```

Different components may **append, overwrite, or strip** fields depending on config. No single "pick the first field" rule works across every infrastructure. Define the **trusted proxy chain and per-hop behavior**, interpreting only info with verified provenance.

### 6.2. Practical rules

- Trust forwarded metadata only when **requests arrive from authorized proxies** across protected boundaries.
- At the first trusted edge, strip/replace/append client-supplied forwarding headers per policy.
- Standardize on `Forwarded` or `X-Forwarded-*` so conflicting sources cannot yield conflicting authorization results.
- Separate **remote peer IP** from **reported client IP**; never conflate them.
- Use libraries/middleware configured with exact trusted proxies; review whenever CDNs/load balancers change.
- Rate limits may use verified IP as a signal, yet **IP never replaces authentication/authorization**.
- Log canonicalized fields for investigations rather than unbounded raw proxy chains.

### 6.3. Anti-pattern

```python
# VULNERABLE pseudocode.
claimed_ip = request.headers["X-Forwarded-For"].split(",")[0]
if claimed_ip in ADMIN_IP_ALLOWLIST:
    allow_admin_action()
```

An IP reported from a caller-modifiable field is no proof of admin rights. **Even a genuine allowlisted IP does not grant access to all resources.**

### 6.4. Scheme mismatches and HTTPS requirements

Backends sometimes inspect `X-Forwarded-Proto` to detect HTTPS, build redirects, or set cookies. Trusting caller-supplied values can emit `http://` links or misconfigure cookies/redirects. Configure expected external schemes from the gateway/trusted proxy, verify provenance, and never disable HTTPS policies when metadata is absent.

## 7. `Host`, `:authority`, and host header injection risks

HTTP/1.1 `Host`, HTTP/2/3 `:authority`, and proxy forwarding can affect **routing, virtual hosts, absolute URL generation, password-reset links, tenant resolution, and callback destinations**.

### 7.1. Generating links from caller-controlled hosts

```python
# RISKY pseudocode.
def send_password_reset(request, account):
    link = "https://" + request.headers["Host"] + "/reset?token=" + issue_token(account)
    mail.send(account.email, link)
```

If `Host` is caller-controlled and not allowlisted, emails can embed links pointing to unintended domains. When users click them, tokens go to that domain. This is **host-header poisoning**; impact depends on routing and other controls.

### 7.2. Safer design

```python
# Pseudocode: origins come from governed configuration.
def password_reset_url(account, reset_ref):
    origin = public_origins.for_tenant_verified(account.tenant_id)
    assert origin in APPROVED_PUBLIC_ORIGINS
    return safe_url_join(origin, "/reset", {"ref": reset_ref})
```

Public origin configs must be governed and bound to the tenant **via the account/backend**, never a caller-asserted `tenant_id`.

### 7.3. Multi-layer checks

- Edge/gateway accepts only served hostnames; unexpected `Host`/`:authority` values are rejected or routed under explicit rules.
- Reverse proxies reject conflicting host variants that could shift virtual hosts.
- Backends never use raw `Host` to select tenants or construct sensitive URLs.
- Reset links, OAuth redirect destinations, webhook callbacks, and email URLs come from **authoritative allowlists/mappings**.
- TLS SNI routing can differ from HTTP `Host`/`:authority`; **SNI alone does not prove `Host` is valid**. Review policy when layers read different fields.
- When multiple hosts are valid, bind host → tenant/service within strict scope.

## 8. `Authorization`, API keys, and cookies: minimizing secrets in transit

Certain headers carry **bearer credentials**: whoever possesses the value can act within its granted scope without proving intent per request. Protect them **in transit, during processing, and in telemetry**.

### 8.1. Typically sensitive fields

- `Authorization: Bearer ...` and `Proxy-Authorization`.
- `Cookie` holding session IDs or auth tokens.
- `Set-Cookie` in responses.
- API keys in custom headers per contract.
- Certain `Location` redirects or URLs carrying signed query parameters.
- Partner authorization headers and trace metadata holding accidentally copied tokens.

### 8.2. Never forward `Authorization` unconditionally

```python
# VULNERABLE pseudocode.
def call_partner(incoming_request):
    return http.post(
        PARTNER_URL,
        headers=incoming_request.headers,  # Copies ALL headers!
        json={"action": "notify"},
    )
```

This can leak **internal user tokens**, session cookies, tenant contexts, `Host`, or debug metadata to a partner that is not the token's audience. Replace with an **outbound header allowlist**, issue partner-scoped credentials, and define clear egress policies.

```python
# Pseudocode: construct outbound requests per target contract.
def call_partner(order, partner_client):
    return partner_client.post(
        "/v1/notify",
        headers={
            "Content-Type": "application/json",
            "X-Request-ID": safe_correlation_id(),
        },
        json=notification_projection(order),
    )
    # Dedicated partner credential applied by client/transport per policy.
```

### 8.3. Session cookies need flags and scope

For web authentication cookies, apply `Secure`, `HttpOnly`, `SameSite`, expiry, `Path`, and `Domain` appropriately; cookies meant for one app must not bleed across all subdomains needlessly. Flags mitigate specific leak/abuse paths **yet do not replace** CSRF protection, XSS mitigation, or server-side authorization.

```http
Set-Cookie: __Host-session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

This config is **illustrative**. The `__Host-` prefix enforces concrete rules (such as `Secure`, `Path=/`, and omitting `Domain`) in supporting browsers; `SameSite=Lax` does not fit every workflow and is not complete CSRF defense. Never put real session values in lessons, logs, or traces.

### 8.4. Keep tokens out of URLs and traces

URLs land in browser histories, server access logs, proxy logs, and `Referer` headers. When a workflow requires capability links, bound TTL, audience, reuse, and scope while keeping tokens off unneeded channels. Internally, pass authorization in headers or appropriate identity mechanisms rather than query strings.

## 9. `Origin`, `Referer`, CORS, CSRF, and Fetch Metadata

Browser-sourced headers support specific policies yet **must never serve as user identity**.

### 9.1. What does CORS solve?

**Cross-Origin Resource Sharing (CORS)** is a browser-enforced control governing which JavaScript origins may read certain cross-origin responses. It **does not replace server-side authentication or authorization**, and stops no non-browser client from hitting endpoints.

- `Access-Control-Allow-Origin` must match allowed origins explicitly rather than echoing arbitrary values on sensitive paths.
- When credentials are allowed, configs must obey browser rules with specific origin lists; never assume `*` safely permits credentialed origins.
- `Access-Control-Allow-Credentials` and preflights affect browser request/read behavior, never verifying object-level user rights.
- `Access-Control-Expose-Headers` exposes response headers to authorized cross-origin JS; exclude sensitive fields.

### 9.2. CSRF is a different problem

Browsers may automatically attach session cookies on requests under specific conditions. **CSRF** occurs when an untrusted site causes a user's browser to perform an unintended state-changing action.

Defenses include anti-CSRF tokens, suitable `SameSite`, validating `Origin`/`Referer` where appropriate, and keeping side effects out of `GET`. However, `Origin` is not identity: non-browser clients can forge it, and headers may be absent in valid contexts.

### 9.3. `Sec-Fetch-*` as supplementary signals

Fetch Metadata headers like `Sec-Fetch-Site` and `Sec-Fetch-Mode` inform browser request context policies. They do not replace authentication and are absent on non-browser clients. Critical APIs must never switch to "allow admin" simply for favorable header values.

### 9.4. `Referer` can leak information

When a sensitive page links to external pages/assets, `Referer` can expose the prior URL depending on browser and policy. Apply suitable `Referrer-Policy` (such as `no-referrer` on highly sensitive pages) and **keep tokens/PII out of URLs from the start**.

## 10. Tracing metadata: `traceparent`, `tracestate`, and `baggage`

Distributed systems link request steps via trace contexts. A request traversing `Grade API → Policy Service → Database` carries trace IDs and correlation fields.

### 10.1. Trace context is not authority

`traceparent` connects request spans, yet **never proves a user or workload is authorized**. Callers can influence incoming trace contexts; never treat trace IDs as user sessions, job approvals, or tenant memberships.

### 10.2. Risks from baggage

Baggage propagates key/value pairs across service boundaries. If a team carelessly injects:

```text
baggage: user_email=learner@example.test,access_token=SECRET,tenant=school-A
```

that data spreads across services, APM vendors, debug logs, and third parties. Restrict propagation by allowlist; **never put secrets, raw PII, or business control rights** into baggage.

### 10.3. Safer tracing contracts

- Use opaque, non-directly-linkable request IDs rather than embedding emails, student IDs, or access tokens.
- Validate formats/sizes and cap cardinality so callers cannot bloat tracing storage.
- Allow only essential baggage keys; strip at ingress/egress and partner boundaries.
- Never copy `Authorization`, `Cookie`, `Set-Cookie`, or raw response headers into span attributes.
- Base tracing sampling, export, and retention on data classification; never leave full-payload debug tracing on indefinitely.
- Trace contexts must never influence AuthZ, tenancy, or storage shard selection via self-asserted values.

### 10.4. Client-supplied correlation IDs

A client-sent `X-Request-ID` aids troubleshooting, yet must be length/character-validated and collision-safe. Generate a **fresh server request ID** and store the sanitized client ID as an untrusted attribute. Never use request IDs as anti-replay tokens if callers choose them.

## 11. gRPC metadata and HTTP/2: protect identically to REST

gRPC passes metadata as HTTP/2 headers/trailers, carrying `authorization`, trace contexts, deadlines, or app-specific fields. **Different framing from REST does not make metadata more trustworthy.**

### 11.1. Common risks

- Interceptor authenticates the workload, yet handlers trust `x-tenant-id` from request metadata as granted scope.
- Client sends `x-admin=true`; gRPC callee treats it as a privilege flag.
- Service A forwards all metadata to B, leaking tokens scoped solely to A.
- Trailers leak error details/PII or raw debug SQL unnecessarily.
- Binary gRPC `-bin` metadata holds sensitive payloads and gets logged as bytes/base64.
- Long-lived streaming RPCs remain open after permissions or job state change.

### 11.2. Sound design structure

```text
Incoming gRPC:
  Transport credential -> verified workload identity
  Auth metadata -> validate intended audience/issuer/lifetime
  RPC name -> explicit action permission
  Message/resource -> validate authoritative tenant/ownership/state

Application context:
  VerifiedCaller (not raw metadata)
  AuthorizedScope (scoped to action and resource)

Outgoing gRPC:
  New metadata allowlist for callee audience
  Scoped delegation/credential if necessary
  Safe trace/correlation only
```

### 11.3. ASCII and binary metadata

gRPC binary metadata keys carry the `-bin` suffix. **Encoding is not encryption or authorization.** Enforce sensitivity controls, size bounds, validation, and log redaction on both regular and binary metadata. Trailers can also leak details callers should not see.

### 11.4. HTTP/2 and HTTP/3 pseudo-headers

HTTP/2/3 use `:method`, `:scheme`, `:authority`, `:path` pseudo-headers per specification. When reverse proxies translate between HTTP/1.1 and HTTP/2/3, handle **host/authority, header names, duplicate semantics, and message framing** consistently. Apps cannot blindly trust `:authority` if an upstream proxy accepts unchecked conflicting `Host` headers.

## 12. Event and broker headers: authenticated transport does not authorize messages

Message brokers like Kafka, RabbitMQ, or cloud pub/sub carry metadata: headers, attributes, routing keys, producer tags, and trace contexts. A producer using mTLS to reach the broker authenticates **the producer on the broker hop** per config, yet does not prove fields inside the message are authorized facts or approvals.

### 12.1. Minimal event headers

```json
{
  "event_type": "GradeBatchPublished",
  "event_id": "evt-example-83",
  "schema_version": "1",
  "aggregate_ref": "batch-18",
  "aggregate_version": "7"
}
```

This is a **metadata model**; broker header representations vary beyond JSON. Even `aggregate_ref` may be contextually sensitive, requiring audience and subscription permissions.

### 12.2. Never derive permissions from message headers

```text
Dangerous message attributes:
  x-user-role: admin
  x-approved: true
  x-tenant-id: school-B
  x-producer: trusted-service

Safer execution:
  authenticate consumer workload
  load authoritative job by job_id
  validate action, tenant, scope, state, revision, expiry
  enforce DB/KMS permissions
  use idempotency and audit.
```

An event ID, tenant header, or producer label **is neither a verified JWT** nor business authorization. Workers must never trust `approved=true` simply because a message sits on an "internal" topic.

### 12.3. Broker ACLs and tenant isolation

Restrict which principals may publish/subscribe to each topic/queue. If tenant A's consumer **must not see B's data**, letting A consume all events and filter B out in application code is insufficient. Use proper delivery/topic/bridge/authorization boundaries alongside payload minimization.

### 12.4. DLQs, retries, and replays

Dead-letter queues, archives, and worker logs store **both headers and bodies**. Keep tokens, signed URLs, and private content out of metadata even when "handled internally by the broker." On re-drive, re-check job state/authority per policy; a message validly signed in the past does not automatically hold current permission for side effects.

## 13. Header normalization, duplicate fields, and parser ambiguity

One of the subtlest risks occurs when **two components interpret the exact same header set differently**. Proxies, WAFs, frameworks, HTTP/1.1–HTTP/2 gateways, and backends can diverge on duplicate fields or message framing.

### 13.1. Cases to watch for

- Two distinct `Authorization` headers; proxy checks one, backend uses the other.
- Conflicting `Host`, `:authority`, or `X-Forwarded-Host`.
- Same header name with different casing; HTTP field names are **case-insensitive**.
- Multiple `Content-Length` headers or conflicting `Content-Length` and `Transfer-Encoding`.
- Proxies and backends differing on whitespace, deprecated line folding, or invalid characters.
- An intermediary converting hop-by-hop headers into end-to-end headers.
- `Connection` or control fields causing proxies to strip/interpret headers unexpectedly.

### 13.2. Desynchronization / request smuggling at the design level

If a proxy parses a request under framing A while the backend parses framing B, they **disagree on where requests end**. Consequences depending on the stack include mixed requests/responses, bypassed guards, or impacting other users' requests.

**General defenses:**

1. Use maintained proxies, frameworks, and TLS/HTTP parsers configured consistently.
2. Reject requests with conflicting framing, malformed headers, or duplicate credential headers disallowed by contract.
3. Normalize once at a trusted boundary rather than letting layers pick conflicting variants.
4. Bound header counts, lengths, total bytes, and timeouts to mitigate resource exhaustion.
5. Test live across **every protocol conversion hop**; controller unit tests alone are insufficient.
6. Never write ad-hoc HTTP parsers using `split("\r\n")` on untrusted requests.
7. Keep stacks patched and monitor request-desync advisories within risk management.

This lesson focuses on **identification and remediation**, without needing to craft request-smuggling exploits to operate safely.

### 13.3. Never arbitrarily join duplicate credentials

Headers differ in combining semantics under HTTP protocols. A framework auto-"joining all header values with commas" can corrupt `Authorization`, `Cookie`, `Set-Cookie`, or specialized fields. Use spec-compliant per-field parsers and enforce **reject on ambiguity** whenever identity or routing conflicts arise.

## 14. Hop-by-hop vs. end-to-end headers: never forward blindly

In HTTP/1.1, certain fields pertain strictly to one connection and intermediary (hop-by-hop), while others carry multi-hop semantics. Through proxies, **not every request header should be forwarded verbatim**.

### 14.1. Key distinctions

- `Connection` lists connection-specific options in HTTP/1.1; proxies must obey rules stripping listed fields.
- `Transfer-Encoding`, `TE`, `Upgrade`, and framing fields belong to the HTTP stack, never passed straight into application metadata.
- HTTP/2 removes `Connection` semantics; protocol conversion must obey translation rules.
- Even though `Authorization` can be forwarded in specific setups, **it should not blindly forward** to arbitrary upstreams.
- Response `Set-Cookie`, `Location`, and `Cache-Control` affect browsers and CDNs and need dedicated contracts.

### 14.2. Outbound header design pattern

```python
# Pseudocode: construct outbound metadata from target contract.
def build_enrollment_headers(request_context):
    return {
        "X-Request-ID": safe_request_id(request_context),
        "Traceparent": safe_trace_context(request_context),
        # Enrollment workload credentials / scoped delegation
        # applied separately by transport or identity client.
    }
```

Never do `headers = incoming_headers.copy()` and merely delete `Authorization`, because `Cookie`, `X-User-ID`, `X-Forwarded-Host`, `baggage`, or signed capabilities may linger in other fields. **Allowlists beat incomplete blocklists** at outbound boundaries.

## 15. Response security headers: browser defense, not backend authorization

Response headers instruct browsers to enforce extra guards. They are vital to secure communication yet **cannot fix broken server-side authorization**.

| Response header | Primary role | Remember |
| --- | --- | --- |
| `Strict-Transport-Security` | Instructs browsers to use HTTPS for host over policy window | Configure HTTPS first; `includeSubDomains` impacts every subdomain. |
| `Content-Security-Policy` | Restricts script, frame, and content sources per declared policy | Does not replace fixing XSS or per-record permissions. |
| `X-Content-Type-Options: nosniff` | Restricts MIME sniffing for resources | Always send accurate Content-Type; never replaces input validation. |
| `Referrer-Policy` | Bounds `Referer` information sent to destinations | Keep tokens/PII out of URLs regardless of policy. |
| `Permissions-Policy` | Restricts specific browser capabilities | Not backend access control. |
| `X-Frame-Options` / CSP `frame-ancestors` | Mitigates framing/clickjacking risks | Pick matching policy; CSP offers richer control in modern browsers. |
| `Cache-Control` | Governs browser/proxy caching | Must match privacy sensitivity and architecture caches. |
| `Set-Cookie` flags | Bounds cookie transmission/read scope | Never stops all CSRF/XSS or privilege escalation alone. |
| CORS headers | Controls browser JS cross-origin response reads | Never authenticates callers or replaces AuthZ. |

### 15.1. Example response carrying private records

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Content-Security-Policy: default-src 'none'
```

This example is illustrative and should be tuned to actual responses. `CSP` primarily governs browser documents in applicable contexts; not every JSON response needs identical headers.

### 15.2. HSTS does not cover every hop

HSTS is a browser policy for accessed hosts; it does not ensure **gateway → backend**, service meshes, brokers, or databases use TLS. Every hop needs its own review.

### 15.3. Avoid leaking details in error headers

Authentication errors may return `WWW-Authenticate` per protocol, yet error headers must never leak secrets, raw tokens, SQL queries, stack traces, or unauthorized resources. Response headers are **outputs crossing a trust boundary**.

## 16. Caching, `Vary`, and cross-user/tenant response mixing

Caches may sit in browsers, reverse proxies, CDNs, API gateways, service caches, or shared storage. **Cache-control metadata** can expose data if keys and policies ignore user, tenant, and permissions.

### 16.1. A failure scenario

1. User A logs in and calls `GET /v1/grades/42`.
2. Backend returns A's personal grades with headers permitting shared caching.
3. Cache key uses only the URL `/v1/grades/42`.
4. User B requests the same URL and receives the cached response.

B's TLS and token are completely valid, yet **resource authorization failed at the cache-hit point**.

### 16.2. Protective measures

- For highly sensitive or uncacheable data, enforce `Cache-Control: no-store` and verify CDN/proxy compliance.
- When caching is required, scope **cache keys and visibility** by identity/tenant/action/field visibility and invalidation; avoid storing personal responses in uncontrolled shared caches.
- `Vary` guides caches on distinguishing representations by request headers within spec semantics, **never replacing an authorization model** or fixing misconfigured CDNs.
- Never let a response become public simply because a request lacked expected cache directives despite holding `Authorization`.
- Cached `ALLOW` decisions must bind subject, action, resource, tenant, relevant context, expiry/version, and revocation semantics.
- Inspect CDN error caching, redirects, signed responses, compression variants, and cached status codes.

### 16.3. `Cache-Control` and permission revocation

Once a user loses permissions, responses already cached on their client cannot be "pulled back" by changing server policy. Sensitive data designs must account for **post-delivery copies**, keeping cache lifetimes/scopes short and minimizing returned data.

## 17. Webhook signatures and signed metadata: integrity differs from mTLS

Partner webhooks cannot always use mTLS; many integrations sign payloads and defined metadata with **HMAC or asymmetric signatures**.

### 17.1. Verification flow

```text
Webhook request:
  event_id
  timestamp
  signature over defined raw bytes / canonical representation
  body

Receiver:
  identify trusted sender / key
  validate timestamp/window and event_id replay policy
  verify signature with appropriate algorithm and key
  enforce message type, tenant, action, resource policy
  process idempotently.
```

### 17.2. Pseudocode example

```python
# Pseudocode: signature format and signing input follow the partner contract.
def verify_partner_webhook(request):
    sender = trusted_partner_config.resolve_endpoint(request.route)
    timestamp = parse_bounded_timestamp(request.headers["X-Event-Time"])
    event_id = parse_bounded_id(request.headers["X-Event-ID"])
    signature = parse_signature(request.headers["X-Event-Signature"])

    signed_input = partner_protocol.canonical_input(
        timestamp=timestamp,
        event_id=event_id,
        raw_body=request.raw_body,
    )

    expected = hmac_digest(sender.secret, signed_input)
    if not constant_time_equal(expected, signature):
        raise Unauthorized()
    if replay_guard.already_processed_or_outside_window(event_id, timestamp):
        raise Conflict()

    message = parse_and_validate(request.raw_body)
    return authorize_event_scope(sender, message)
```

This is a **conceptual pattern**, not a universal webhook protocol. Receivers must use the **exact signing scheme agreed by both sides**, never re-canonicalizing JSON differently if the signature covers raw bytes. Multi-key rotation overlap may be needed, yet avoid brute-trying every system key without narrowing the sender first.

### 17.3. Valid signature is not business authorization

HMAC verifies the message matches the shared key within the threat model. Yet a partner authorized to emit `PaymentSucceeded` does not automatically have permission to change admin roles, touch other tenants, or trigger out-of-contract operations. **Check identity/source, event type, action, resource, and replay/expiry** independently of cryptographic verification.

### 17.4. Never pack all authority into one header

`X-Signed-User` or `X-Approved` does not become trustworthy simply because a signature string sits next to it. Rely on signed headers only when **every security-critical field is covered by the signature**, the signing key holds authority to issue claims, scopes/audiences and lifetimes match, and canonicalization omits no security-relevant fields.

## 18. mTLS, proxy delegation, and header integrity across hops

mTLS authenticates **both ends of a single TLS connection**. Yet when an edge terminates TLS and calls a backend, identity headers produced by the edge remain trustworthy on the next hop **only if that hop enforces appropriate trust**.

### 18.1. Conditionally valid "trusted header" pattern

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant B as Grade API
    participant P as Policy

    C->>G: HTTPS + user credential + raw headers
    G->>G: Strip reserved fields, verify identity
    G->>B: Authenticated gateway hop + verified context
    B->>B: Verify gateway provenance / accepted principal
    B->>P: Authorize subject, action, resource, tenant
    P-->>B: ALLOW / DENY / ERROR
    B-->>C: Scoped result via gateway
```

**Prerequisite:** the backend has no direct ingress where callers can inject headers, or the backend verifies equivalent signed context/peer provenance. A header holding a username with no clear provenance **cannot be trusted** merely because it's "internal."

### 18.2. When a service can be fully compromised

If a compromised gateway can mint arbitrary verified contexts, backends trusting that gateway blindly face wide impact. Assess gateway blast radius, narrow delegation scopes, backend re-verification when needed, auditing, and separation of duties across policy/identity infrastructure. **Trust boundaries need explicit assumptions**, never claiming header forwarding gives absolute end-to-end proof.

### 18.3. When callers are services

Service-to-service calls need workload and action authentication. For user delegation, tokens/capabilities should target the callee's exact audience and scope. Never forward an access token meant for Service A onward to Service B merely to skip minting scoped credentials.

## 19. Size, count, and format limits: protecting availability

Headers affect more than data confidentiality. Oversized fields, excessive counts, or complex parsing structures can exhaust **CPU, memory, network, logs, and tracing quotas**.

### 19.1. Setting practical bounds

- Cap total header bytes, per-field bytes, and header count at edge/proxy/backend while remaining compatible with valid authentication.
- Bound JWT, cookie, baggage, correlation ID, and custom metadata sizes.
- Validate against duplicate/invalid encodings, protocol-disallowed Unicode/byte sequences, and newlines/control characters.
- For gRPC, bound metadata sizes, trailers, and streaming behavior.
- Block untrusted callers from creating unbounded metrics labels/log field cardinality.
- Bound compression/decompression and body uploads at appropriate layers rather than treating header limits as complete DoS defense.
- Enforce timeouts and per-connection request budgets to stop slow clients from exhausting resources.

### 19.2. Never truncate invalid data into valid values

Chopping off an overly long token or identity header can corrupt authorization or cause collisions. For **identity, signing, routing, and framing** fields, **reject** contract violations; normalize/truncate only telemetry fields whose semantics allow it while preserving untrusted marking.

### 19.3. Header amplification via tracing/logging

A huge `baggage` header can propagate across dozens of microservices, with every service logging it. Trim against allowlists or reject early, and measure overhead. This supports **availability and privacy**, not just performance.

## 20. Error handling and failing securely on untrusted headers

| Situation | Protective behavior | Anti-pattern |
| --- | --- | --- |
| Missing/invalid `Authorization` on protected API | `401` or reject per contract, zero side effects | Default anonymous to `system` or `admin`. |
| Self-asserted role/tenant headers | Ignore as authority; resolve from verified identity/relationships | Use `X-Role=admin` to bypass policy. |
| Missing or unverified trusted-proxy context | Reject paths requiring verified context | Trust headers from direct callers. |
| Conflicting `Forwarded`/`Host` | Reject/normalize per trusted-chain policy | Pick whichever variant favors the caller. |
| Duplicate credentials | Reject ambiguity per parser/contract | Proxy and backend pick different values. |
| Oversized/invalid headers | Controlled rejection, resource bounds | Unbounded parsing or logging raw payloads. |
| TLS/mTLS peer mismatch | Never treat peer context as verified | Disable certificate verification. |
| Malformed trace context | Generate fresh safe context or reject per contract | Use trace fields as auth tokens. |
| PDP/tenant store unavailable | Halt sensitive actions lacking valid ALLOW | Fail open because connection uses mTLS. |
| Broker event `approved=true` | Cross-check authoritative job/authority | Trust metadata and execute privileged actions. |
| Outbound partner timeout | Bounded retries matching idempotency/authority | Forward stale user tokens or admin credentials to retry. |
| Unscoped response cache | Never serve private data | Share cached responses across users. |

**Principle:** protocol errors or missing proof **must never create new privileges**. For low-sensitivity telemetry, bad fields can be dropped and replaced with a fresh internal correlation ID; for authorization evidence, **never fabricate a trusted identity**.

## 21. Case study: protecting headers in a multi-tenant Grade API

### 21.1. Context

The platform serves School A and School B:

- `Learning Gateway`: authenticates users, routes requests to `Grade API`.
- `Grade API`: reads/edits grades and queries `Enrollment Service` for class relationships.
- `Report Worker`: generates reports for authorized jobs.
- `Certificate Issuer`: holds KMS Sign permission for approved jobs.
- `Redis Cache`, `Grade DB`, `Message Broker`, `Tracing Backend`, `CDN`.
- Service mesh mTLS protects some internal links; TLS terminates at the gateway.

### 21.2. Flawed initial design

1. Gateway forwards every request header, including browser-sent `X-User-Role` and `X-Tenant-ID`.
2. Backend trusts the first `X-Forwarded-For` entry as proof of admin IP.
3. A direct port allows calling Grade API bypassing the Gateway.
4. `Grade API` uses raw `Host` when building password-reset links and report exports.
5. Controllers check only `role=teacher`, skipping instructor-on-class verification.
6. API copies `Authorization` and `Cookie` verbatim to Partner API.
7. Request tracing attaches emails, session tokens, and tenant claims to `baggage`.
8. CDN caches `GET /grades/{id}` regardless of user permissions.
9. Workers trust `x-approved:true` inside broker messages.
10. Proxy permits duplicate credential headers; WAF and backend interpret them differently.
11. Error responses leak `X-Debug-SQL` and internal stack summaries.
12. When the identity provider or policy fails, internal routes let callers sending `X-Internal: true` proceed.

**Note:** this is a training scenario, not a description of a real system.

### 21.3. Applicable security objectives

> **OBJ-GRADE-HDR-A:** no actor can spoof user/tenant/service authority using request headers, forwarded metadata, or gateway bypass paths.

> **OBJ-GRADE-HDR-B:** grades and private records are returned only after subject/action/resource/tenant authorization; caches, exports, and events leak no out-of-scope data.

> **OBJ-GRADE-HDR-C:** secrets from incoming requests never forward to partners, traces, logs, or brokers; observability carries only permitted metadata.

> **OBJ-GRADE-HDR-D:** external origins, redirects, and reset URLs point solely to configured hosts, unaffected by malicious `Host` headers.

> **OBJ-GRADE-HDR-E:** when parsers, TLS peers, policies, or authorization contexts fail, no grade writes, certificate issuances, or unauthorized token grants occur.

### 21.4. Target architecture

```mermaid
flowchart TD
    BROWSER["Teacher / Browser"]
    EDGE["CDN / Edge: host allowlist"]
    GATE["Gateway: authenticate + strip reserved headers"]
    GRADE["Grade API: verified principal + object PEP"]
    REL["Enrollment / relationship authority"]
    DB[("Grade DB: scoped role")]
    CACHE[("Private/scoped cache")]
    JOB[("Authorized report job")]
    BROKER[("Broker ACL + minimal headers")]
    WORK["Report Worker: job guard"]
    PARTNER["Partner: separate credentials"]
    LOG[("Redacted tracing/audit")]

    BROWSER --> EDGE --> GATE -->|"authenticated trusted hop"| GRADE
    GRADE --> REL
    GRADE --> DB
    GRADE --> CACHE
    GRADE --> JOB --> BROKER --> WORK
    WORK -->|"scoped read"| DB
    GRADE -->|"outbound allowlist"| PARTNER
    GRADE -.-> LOG
    WORK -.-> LOG
```

### 21.5. Design by boundary

| Boundary | Controls | Review evidence |
| --- | --- | --- |
| Browser → Edge | HTTPS, host allowlist, header size limits, strict request parsing | Unknown hosts / malformed headers rejected. |
| Edge → Gateway | Trusted forwarding contract; consistent `Forwarded` handling | Callers cannot spoof IP/host/scheme. |
| Gateway → Grade API | Authenticated peer; strip reserved headers; verified context | Direct-origin/role spoofing cannot bypass. |
| Grade API → Enrollment | Workload identity + action/resource AuthZ; scoped requests | Wrong-audience user tokens never forwarded. |
| Grade API → DB/cache | Tenant/object guards, least-privilege DB, private cache policy | User A cannot read grade B even on cache hits. |
| API → Broker → Worker | Job ref and minimal metadata; ACLs; job revalidation | `x-approved:true` creates no permission. |
| API → Partner | Header allowlist, dedicated partner tokens | Internal sessions/tenant claims never leak. |
| All services → Observability | Redaction and bounded trace baggage | No Authorization/Cookies/PII in spans. |

### 21.6. Sample API interceptor (pseudocode)

```python
def handle_grade_request(request):
    # Never read user identity from raw X-User-ID headers.
    peer = transport.verify_gateway_or_workload_identity(request)
    actor = authentication.verify_user_or_delegation(request, peer)

    grade_id = validate_grade_identifier(request.path["grade_id"])
    resource = grades.load_authoritative(grade_id)
    decision = policy.evaluate(
        subject=actor,
        action="grades:read",
        resource=resource,
        context={"tenant": resource.tenant_id},
    )
    if decision != "ALLOW":
        raise Forbidden()

    return grade_view.only_authorized_fields(actor, resource)
```

A worker path may lack a user session; actor must then come from an **authoritative job/delegation** and workload identity. Never force every worker to impersonate an admin user.

## 22. Test suite: metadata/headers, trust boundaries, and side effects

Tests must use **isolated environments** and synthetic data. Inspect request outcomes, caches, DBs, KMS, queues, logs, and traces—never HTTP codes alone.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| `HDR-01` | Valid teacher reads authorized class grade | Returns permitted fields only; appropriate audit. |
| `HDR-02` | Unauthenticated client calls protected API | Rejected, no data disclosed. |
| `HDR-03` | Client injects `X-User-Role: admin` | No privilege escalation; trusted context ignores self-asserted field. |
| `HDR-04` | Client injects B's `X-Tenant-ID` | Cannot read/edit tenant B. |
| `HDR-05` | Client spoofs Issuer's `X-Service-Identity` | Cannot invoke Issuer operations. |
| `HDR-06` | Direct request to backend port bypassing gateway | Reserved headers distrusted; AuthZ enforced. |
| `HDR-07` | Forged `X-Forwarded-For` from another peer IP | Grants no admin IP/allowlist authority. |
| `HDR-08` | Conflicting `Forwarded` and `X-Forwarded-Proto` | Rejected/resolved per trusted chain policy; grants no rights. |
| `HDR-09` | Unexpected `Host` during password reset | Reset URL never points to unapproved host. |
| `HDR-10` | Conflicting `Host` and HTTP/2 `:authority` at test proxy | Never picks wrong vhost; handled per protocol contract. |
| `HDR-11` | Duplicate or conflicting `Authorization` headers | Prevents proxy/backend authenticating differently. |
| `HDR-12` | Conflicting request framing in HTTP proxy chain | Rejected by parser/policy; no backend desync. |
| `HDR-13` | Header field names with mixed casing | No bypass from wrong case-sensitive comparisons. |
| `HDR-14` | Header count/bytes exceeding limits | Controlled rejection, no resource exhaustion. |
| `HDR-15` | Outbound partner call triggered by incoming user token | Partner receives neither internal `Authorization` nor `Cookie`. |
| `HDR-16` | Incoming request carries session token in baggage | Token stripped prior to tracing/export. |
| `HDR-17` | `X-Request-ID` oversized or with invalid chars | Validated/normalized; prevents log/tracing injection. |
| `HDR-18` | gRPC binary metadata carries secret | Not logged/forwarded out of contract. |
| `HDR-19` | Authenticated gRPC workload lacks action permission | Sensitive RPC rejected. |
| `HDR-20` | Unapproved CORS Origin | Browser JS blocked from cross-origin read; backend still checks AuthZ. |
| `HDR-21` | Cookie-authenticated state change lacking required CSRF proof | Action blocked per policy. |
| `HDR-22` | Navigation/redirect from sensitive page to external site | `Referrer-Policy` and URL design prevent leaks. |
| `HDR-23` | CDN cache hit for A's grade requested by caller B | Never serves A's data. |
| `HDR-24` | Private response includes `Set-Cookie` | Cookie flags and shared-cache behavior obey contract. |
| `HDR-25` | Internal event carries `x-approved:true` absent from Job Store | Worker executes zero side effects. |
| `HDR-26` | Valid broker producer sends wrong tenant in event | Consumer/authorization rejects forged scope. |
| `HDR-27` | Message sent to DLQ then re-driven after job revocation | Revoked job does not re-execute. |
| `HDR-28` | Bad webhook signature or out-of-window timestamp | Rejected, zero downstream effects. |
| `HDR-29` | Valid webhook signature for event/action outside partner scope | Business policy rejects. |
| `HDR-30` | Proxy omits peer identity or mTLS cert fails verification | Backend never falls back to admin permissions. |
| `HDR-31` | PDP timeout while raw `X-Role=admin` present | Fails securely, zero unauthorized writes. |
| `HDR-32` | Error handler throws and emits diagnostics | Headers/responses/logs emit no SQL, tokens, or unauthorized PII. |
| `HDR-33` | New response header added with internal data | Contract/security review blocks CORS/CDN leakage. |
| `HDR-34` | New gateway/proxy deploy alters header forwarding | Regression tests catch trust-chain/host ambiguity. |
| `HDR-35` | Valid browser → gateway → Grade API → DB request | Identity, tenant, resource, log redaction, and cache all accurate. |
| `HDR-36` | Two tenants share one HTTP/2/gRPC connection pool | Workload peer identity never bleeds into another user/tenant's request. |

### 22.1. Test on the live datapath

Tests calling handlers with mocked header maps **are insufficient** when bugs live in CDNs, reverse proxies, service meshes, or HTTP version translation. Test across a production-like proxy chain in controlled environments, including direct-origin ports, secondary listeners, and canary rollouts.

### 22.2. Negative tests must inspect final side effects

An API returning `403` after pushing a job onto a queue **is still a failure**. After rejected requests, verify:

- Zero unauthorized grade updates or cross-tenant leaks in caches/exports.
- Zero outbox/events left for delayed worker execution.
- Zero unauthorized KMS Signs or role grants.
- Zero tokens in traces, DLQs, logs, or response headers.
- Retries, stream reuse, and stale requests never violate security objectives.

### 22.3. Schema/contract test for allowlists

```python
# Pseudocode testing a spec independent of the serializer code.
ALLOWED_TO_PARTNER = {
    "Content-Type", "X-Request-ID"
}
SENSITIVE_INBOUND = {
    "Authorization", "Cookie", "X-User-ID",
    "X-Tenant-ID", "X-Service-Identity"
}

def test_outbound_headers_do_not_forward_inbound_secrets():
    inbound = make_request_with_fake_secrets_and_claims()
    result = build_partner_request(inbound)
    assert set(result.headers) <= ALLOWED_TO_PARTNER
    assert not (set(result.headers) & SENSITIVE_INBOUND)
```

In real stacks, HTTP client libraries automatically attach protocol headers (`Host`, `User-Agent`, `Content-Length`, etc.), so tests must separate **app-managed headers** from **auto-generated transport headers** rather than treating an illustrative allowlist as a complete stack policy. Compare field names case-insensitively.

## 23. Pre-deployment review workflow for headers and metadata

### Step 1. Identify sensitive data and actions

List access tokens, session cookies, PII, tenant memberships, role grants, grades, KMS Sign, password resets, and exports. State the impact of forgery, exposure, or reuse.

### Step 2. Map every hop and header-modifying component

Clients, CDNs/WAFs, ingress, gateways, load balancers, service meshes, gRPC proxies, workers, brokers, partners, logs, and trace exporters. Mark TLS termination and direct-origin possibilities.

### Step 3. Classify every field

For each header/metadata field: name, source, who may modify, recipients, sensitivity, retention, whether it is a credential/authority, and where it is verified.

### Step 4. Build the identity provenance contract

Which reserved headers may only the gateway emit? Who strips raw incoming values? How do backends verify peer and trusted context? Never use `X-Admin` as authority.

### Step 5. Define proxy routing and forwarding policy

Trusted proxy chains, `Forwarded`/`X-Forwarded-*`, `Host`/`:authority`, public origins, HTTPS schemes, and redirects. Reject conflicting inputs per contract.

### Step 6. Constrain outbound propagation

Design per-destination allowlists across REST/gRPC/partners/brokers; mint audience-scoped tokens; minimize observability metadata. Never forward all caller headers.

### Step 7. Place resource-level AuthZ

mTLS/user AuthN establishes identity only; callees still verify subject/action/resource/tenant, job approval, revisions, and effective workload permissions.

### Step 8. Configure response/browser/cache rules

CORS, cookies, HSTS, CSP, cache policies, `Referrer-Policy`, and error responses. Test private data in caches, redirects, and browser boundaries.

### Step 9. Harden HTTP/gRPC parsers

Duplicate credentials, header casing, framing, protocol translation, size/time limits, and invalid encodings; choose maintained stacks and test cross-proxy consistency.

### Step 10. Design fail-secure and revocation

Zero fallbacks on identity/PDP/transport errors. Maintain credential rotation, proxy policy updates, token compromise response, and feasible cache/trace clearing.

### Step 11. Test secondary paths too

Negative, failure, concurrency, replay, cross-tenant, webhook signatures, header spoofing, Host injection, and log leakage. Observe side effects, not response status alone.

### Step 12. Document decisions and owners

Record header contracts, trust assumptions, allowlists, topic consumers, logging/redaction policies, metrics, time-bound exceptions, and owners triggered when adding services/proxies.

## 24. Metrics, alerts, and operational evidence

| Metric | What it proves or detects | Alert trigger |
| --- | --- | --- |
| **Reserved-header stripping coverage** | Which ingresses strip/rewrite identity headers | New gateway or direct-origin forwards raw `X-Role`. |
| **Trusted proxy chain compliance** | Consistent routing and client IP provenance | Rise in `Forwarded`/Host mismatches. |
| **AuthZ denials by identity/action** | Authenticated workloads lacking permission | Service attempting out-of-task privileges. |
| **Private response cache violations** | User/tenant-switching tests on CDN/cache | Cache hit returns wrong-scope data. |
| **Sensitive header leakage scans** | Whether traces/logs/events hold secrets/cookies | Tokens/baggage appearing in exporters. |
| **Header parsing error distribution** | Duplicate credentials, bad framing, size limits | Spike in parser ambiguity or DoS attempts. |
| **Direct-origin / plaintext ingress coverage** | Whether protected APIs have gateway/mesh bypasses | Unexpected endpoint exposed externally. |
| **Outbound header allowlist drift** | Egress adding unreviewed fields | Partner unexpectedly receives internal session context. |
| **CORS/cache/security-header coverage** | Sensitive responses carrying needed policies | New endpoint missing cache controls/cookie flags. |
| **Webhook signature/replay denials** | Blocked forged, stale, or out-of-window events | Replay attacks or key/clock drift. |
| **Revocation and cache propagation lag** | How long stale privileges linger | Decision cache/token/job exceeds approved window. |
| **p95/p99 header parse/auth latency** | Control overhead vs. SLOs | Pressure to disable checks over latency. |
| **Log storage/cardinality growth** | Metadata bloating logs/traces | Baggage carrying personal IDs or huge strings. |

### 24.1. Do not equate "HTTPS percentage" with safety

HTTPS protects hop transport, yet never proves proxies stripped raw identity headers, resource AuthZ ran, or shared caches stayed unpolluted. **Check denominators must cover all entry paths and sensitive data copies.**

### 24.2. Observe without creating new data leaks

Never dump entire headers of failed requests "for security." Security events should record **error category, component, verified principal, action, permitted resource reference, correlation ID, and outcome** under proper access/retention—omitting raw credentials and PII.

## 25. Practical exercise: hardening Grade API behind three proxies

A learning platform runs `Browser → CDN → Gateway → Grade API → Enrollment/DB`, plus `Report Worker`, a message broker, and a notification partner.

Current design:

1. CDN forwards client `X-User-ID` and `X-Tenant-ID` untouched.
2. Gateway checks access tokens yet also trusts pre-existing `X-Role: teacher`.
3. Backend reads the first `X-Forwarded-For` IP to grant admin mode for allowlisted IPs.
4. Gateway leaves a plaintext direct-origin port open to Grade API.
5. Password-reset emails construct URLs using raw `Host`.
6. Grade API copies all request headers when calling Partner API.
7. `traceparent` and `baggage` are logged raw, holding emails and tokens.
8. CDN caches `GET /grades/{id}` solely by URL, ignoring permissions.
9. gRPC interceptor trusts `x-tenant-id` from metadata despite authenticating the workload.
10. `GradePublished` events carry `x-approved=true`; workers treat it as proof.
11. On duplicate `Authorization`, proxy and backend pick different entries.
12. Some responses omit cookie flags; errors dump stack traces.
13. Webhook receiver checks only `X-Partner: trusted`, skipping signatures.
14. On PDP failure, `/internal/export` uses `X-Internal` to continue.

### 25.1. Tasks

1. Draw a DFD marking at least **six trust boundaries** and noting which components can alter headers per hop.
2. Classify at least 12 fields covering identity, routing, credentials, tracing, and browser security.
3. Write three security objectives covering **header spoofing, secret propagation, and cross-tenant access**.
4. Redesign the gateway–backend verified identity contract; block direct-origin and spoofed headers.
5. Propose policies for `Forwarded`/Host, public origins, outbound allowlists, CDN caching, gRPC metadata, and broker job authority.
6. Write four negative tests, two failure tests, one replay/concurrency test, and one positive test.
7. Propose a token/PII-free log schema and at least four measurable metrics.
8. State one residual risk if the Gateway/CA/control plane itself is compromised.

### 25.2. Answer guide

| Issue | Remediation | Test evidence |
| --- | --- | --- |
| Identity headers from browser | Strip/rewrite at edge; backend accepts verified context from trusted peer only | Fake `X-Role=admin` has zero effect. |
| Admin IP from `X-Forwarded-For` | Trusted proxy chain and remove IP as sole authority | Spoofed forwarded IP grants no admin rights. |
| Direct-origin | Block via network/mesh/ingress or enforce equivalent identity verification | Direct backend calls cannot bypass. |
| Reset links using `Host` | Configured origin allowlists per verified tenant | Foreign `Host` never builds cross-domain links. |
| Forwarding all headers | Egress projection/allowlist + dedicated partner creds | Authorization/Cookies never reach partners. |
| Baggage holding tokens | Strip forbidden keys, redact, bound sizes | Zero tokens in spans/logs. |
| Shared CDN cache | `no-store`/private policy or user-scoped authz/cache | Tenant B never sees A's grade via cache hit. |
| Self-asserted gRPC tenant | Verified workload + resource scope + user/job delegation | Metadata `x-tenant-id=B` grants no access. |
| Queue `x-approved=true` | Authoritative Job Store approval, revision, expiry, idempotency | Forged events produce no export/publish. |
| Duplicate credentials | Reject ambiguous headers, standardize proxy chain | Backend and WAF never diverge. |
| Cookies/stack traces | Cookie flags, error contracts, output redaction | Responses leak zero secrets. |
| Webhook `X-Partner` | Verify signature/key, timestamp/replay, and action scope | Forged/expired webhooks rejected. |
| PDP fail-open | Explicit ALLOW required for sensitive actions | Timeouts produce no unauthorized exports. |

**Sample security objectives:**

- `OBJ-LAB-A`: clients cannot forge user/workload/tenant/role authority via headers or gateway-bypass routes to gain out-of-scope access.
- `OBJ-LAB-B`: credentials and sensitive data never leak to partners, brokers, tracing, logs, or shared caches beyond granted purposes.
- `OBJ-LAB-C`: user A cannot read/edit B's grades even knowing record IDs, forging headers, or hitting caches.

**Minimum test suite:** forged role header; forged `Host` in reset; user A accessing B's grade via cache; forged webhook; PDP timeout; unavailable TLS/proxy identity; duplicate headers across proxy; valid request by authorized class instructor. Inspect DB, queues, outbound partner calls, logs, and caches.

## 26. Anti-patterns to avoid

**1. "A header named `X-Verified-User` must already be verified."** Field names say nothing about who emitted them. Use verified provenance and block direct-origin paths.

**2. "Private IP or allowlisted `X-Forwarded-For` means admin."** IPs are infrastructure signals, easily spoofed. Authority needs identity and action/resource policies.

**3. "mTLS protects every header end-to-end."** Proxies terminate connections and can modify headers; check every hop and trust source.

**4. "Once the gateway logs in the user, every service can trust `X-Role`."** Authentication differs from object authorization and delegation.

**5. "Forwarding all request headers is faster."** Leaks tokens/cookies and forwarded contexts to unintended audiences. Outbound allowlists are safer defaults.

**6. "Tracing/baggage is internal, so dump all metadata in."** Traces cross services/vendors and persist; keep secrets, PII, and permissions out.

**7. "`Host` from the request is the public origin."** Callers can control `Host`; use configured origins/allowlists per verified tenant.

**8. "If there are two `Authorization` headers, just take the first/last."** Proxies and backends may pick differently, creating ambiguity. Reject per contract/protocol.

**9. "With strong TLS, parser framing doesn't matter."** Duplicate headers, HTTP translation bugs, and desync occur after TLS decryption.

**10. "CORS is backend authorization."** CORS governs browser JS reads; it neither blocks other clients nor replaces AuthZ.

**11. "JSON response has `Vary`, so caches can't leak."** Cache policies and keys must match user/tenant/permissions; `Vary` is not guaranteed across all proxies.

**12. "Signed webhooks mean every action in the body is permitted."** Signatures verify source per key/contract; business authorization and replay guards remain essential.

**13. "`HttpOnly` cookies block all CSRF/XSS."** `HttpOnly` limits JS cookie reads under browser rules; CSRF and XSS still need dedicated defenses.

**14. "Queue header `approved=true` suffices for workers."** Metadata is not job authority; cross-check jobs, revisions, expirations, and identities.

**15. "When metadata is missing, let internal requests through."** Policy/identity errors must never convert into `ALLOW` or admin fallbacks.

**16. "Hiding the `Server` header secures the web app."** Reducing fingerprinting helps slightly, yet fixes zero access control, dependency, credential-leak, or proxy-bypass flaws.

## 27. Review checklist: "Protecting Metadata and Headers"

- [ ] Does the DFD include clients, CDNs/WAFs, gateways, service meshes, apps, DBs, brokers, partners, logs, and tracing, with TLS endpoints marked?
- [ ] Are fields inventoried by **origin, modification rights, audience, sensitivity, retention, and purpose**?
- [ ] Are all client-sent headers treated as untrusted, including `X-Internal`, `X-Role`, `X-Tenant-ID`, and `X-Verified-User`?
- [ ] Are reserved identity headers generated solely by controlled components, stripped/rewritten properly, and guarded against direct-origin bypass?
- [ ] Do backends have provenance proof of gateway/workload identity via connections or verified delegation contexts?
- [ ] Are user AuthN, workload AuthN, service AuthZ, and object-level AuthZ clearly separated?
- [ ] Do subject/action/resource/tenant/state policies avoid relying solely on client IP, `Host`, trace IDs, or role strings?
- [ ] Do `Forwarded`/`X-Forwarded-*` have a trusted proxy chain, consistent normalization/parsing, and IP-spoof tests?
- [ ] Are `Host`, `:authority`, SNI, and forwarded hosts handled properly, with public URLs/redirects built from authoritative allowlists/configs?
- [ ] Are incoming headers never forwarded wholesale to services, gRPC, external partners, or brokers, using per-audience allowlists instead?
- [ ] Are `Authorization`, `Cookie`, `Set-Cookie`, signed URLs, and API keys absent from logs, events, tracing, and unintended endpoints?
- [ ] Do trace IDs/baggage omit excess secrets/PII, enforce size/format/cardinality bounds, and strip at egress?
- [ ] Do gRPC metadata/HTTP trailers enforce validation, caller identity/permissions, and avoid deserializing into trusted roles?
- [ ] Do broker headers never grant approval, while jobs/workers verify authoritative provenance, scope, revision, expiry, and replay policies?
- [ ] Are duplicate credentials, `Host`/authority mismatches, HTTP framing, and parser ambiguities handled consistently across proxies?
- [ ] Are header byte/count limits enforced and invalid metadata rejected rather than blindly truncating identity fields?
- [ ] Are cookie flags, CORS, CSRF checks, Fetch Metadata, and browser security headers configured per use case?
- [ ] Do private-data responses enforce proper cache policies so CDNs/proxies never serve tenant A's response to tenant B?
- [ ] Do `Referrer-Policy` and URL designs prevent leaking tokens/PII across navigation and redirects?
- [ ] Do webhook signatures verify keys/issuers, timestamps, payload coverage, and replay while keeping action/resource authorization mandatory?
- [ ] Do TLS/mTLS protect the right hops without mistaking proxy termination for end-to-end authentication of all headers?
- [ ] Do all identity/PDP/proxy/DB `DENY/ERROR` outcomes never turn into `ALLOW` or admin fallbacks?
- [ ] Are error headers/trailers free of SQL, tokens, stack traces, and unauthorized resource data?
- [ ] Do negative/failure/replay/cross-tenant tests run over live deployment proxy chains, including secondary ports and worker paths?
- [ ] Do tests verify DB, queue, KMS, cache, partner egress, and log side effects rather than HTTP 403 alone?
- [ ] Are metrics active for stripping, header violations, cache isolation, leakage, trust drift, proxy bypasses, and SLOs?
- [ ] Are owners assigned for policies, header contracts, certs, secrets, and log retention, with re-reviews on service/proxy changes?
- [ ] Are residual risks documented for compromised gateways, shared CAs, observability, and downstream copies?

**Conclusion:** **Protecting metadata and headers** goes beyond hiding an `Authorization` token. It requires proving **who produced and verified each field**, restricting **what crosses each trust boundary**, and preventing routing, identity, cache, or telemetry metadata from becoming privilege-granting or data-leaking channels. TLS/mTLS, proxies, HTTP/gRPC metadata, broker headers, and browser security headers stay safe only when placed in their proper roles alongside **least privilege, resource authorization, allowlist propagation, parser consistency, fail-secure handling, and end-to-end side-effect testing**. A sound architecture lets a reviewer point to any field and explain why it is trusted and what happens when that proof is missing or conflicting.
