# Leakage Through Proxies

**Token leakage through proxies** occurs when an intermediary forwarding HTTP traffic or terminating TLS connections inadvertently **reads, logs, copies, misroutes, or stores credentials**. An access token may be well protected inside the application and Authorization Server (AS), yet still slip into reverse proxy access logs, WAF records, tracing spans, error reports, cache keys, or third-party monitoring systems. With **OAuth 2.0 Bearer tokens**, any party holding the token string can try exercising granted permissions while the token remains valid.

This lesson belongs to the **Token leakage** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The focus is **opaque access tokens**: Resource Servers (RS) typically verify tokens via **OAuth 2.0 Token Introspection (RFC 7662)** rather than reading claims themselves. Opacity **does not** protect a copied token; attackers need not decode scope, audience, or metadata to try replaying the raw bearer secret.

> **Principle:** Proxies must be treated as **secret-handling boundaries**, not mere load balancers. Using HTTPS is necessary but insufficient. The system must **minimize credentials visible to proxies, keep them out of logs/traces/caches, route them to the right targets, secure connections behind proxies, and revoke tokens when leaked**.

## 1. What is a proxy, and which proxies actually see tokens?

In an OAuth architecture, "proxy" can refer to multiple components with different observability capabilities.

| Component | Common position | Credential readability | Typical risk |
| --- | --- | --- | --- |
| **Forward proxy** | Client → Internet | Can see plaintext HTTP; with HTTPS `CONNECT` without TLS decryption, **usually cannot see** Authorization headers/bodies | Logs destinations, or exposes all HTTP if TLS interception is deployed |
| **L7 reverse proxy / load balancer** | Client → RS/AS | **Can read** headers, URLs, and bodies when terminating TLS | Access logs, debug dumps, forwarding to wrong upstream |
| **CDN/WAF** | Internet edge in front of APIs | Typically reads requests when TLS termination is enabled | Security events, request sampling, rule logs, caches |
| **API gateway** | In front of one or more RSs | Can read tokens to perform authentication/authorization | Credentials appearing in plugin logs, transformations, misroutes |
| **Service mesh / L7 sidecar** | Between services | Sees data when decrypting/routing HTTP at the sidecar | Traces, tap/debug, telemetry, sidecar compromise |
| **L4 TCP/TLS passthrough proxy** | Forwarding at connection layer | Typically does not read HTTP inside intact forwarded TLS | Network metadata leaks; final TLS endpoint still needs protection |
| **OAuth-aware introspection proxy** | RS ↔ AS | Can receive raw tokens in introspection **form bodies** | Logging request bodies, mis-scoped caching, exposing RS credentials |

**Do not assume every proxy can read Bearer tokens over HTTPS.** That depends on **where TLS is decrypted**, routing design, and inspection features. Conversely, saying "traffic uses HTTPS so proxies cannot see tokens" is also false if the proxy itself is the **TLS endpoint**.

### A realistic flow

```mermaid
flowchart LR
    C["OAuth client\nopaque token T1"] -->|"HTTPS + Authorization"| CDN["CDN/WAF\nTLS termination"]
    CDN -->|"HTTPS nội bộ"| GW["API gateway"]
    GW -->|"Authenticated channel"| RS["Resource Server"]
    RS -->|"POST introspection\nRS credentials"| AS["Authorization Server"]
    AS --> STORE["Token/grant store"]
    CDN -.-> LOG["Edge logs / WAF events"]
    GW -.-> TRACE["APM / tracing / request samples"]
    RS -.-> AUDIT["Security audit"]
    AS -.-> AUDIT
    LOG --> OBS["Observability và backup"]
    TRACE --> OBS
```

In the diagram, every point that **sees credentials in the clear** and every telemetry copy is a **potential secret exposure point**. Risk assessment must cover **CDN/WAF providers**, dashboard permissions, log retention periods, and copies exported to SIEMs or other archives.

## 2. Threat model for token leakage at proxies

### Assets to protect

- **Raw opaque access tokens** sent by clients to RSs.
- **Refresh tokens**, authorization codes, and client credentials when proxies sit before the AS/token endpoint.
- **DPoP proofs**, public-key confirmation metadata, and mTLS certificate identities when sender-constrained tokens are used.
- **Session cookies**, API keys, or other credentials accompanying OAuth in the same request.
- **Introspection results**, including `active`, client ID, subject, scope, audience, and expiration.
- **Audit evidence**, which can reveal paths, identifiers, or access targets even without raw tokens.

### Threat actors or failure modes

| Actor/scenario | Capability | Possible consequence |
| --- | --- | --- |
| Users with overly broad access log or dashboard permissions | Retrieve URLs, header dumps, or traces | Copy still-valid credentials |
| Proxy misconfiguration | Record request bodies, forward headers to another upstream | Token leaks outside the AS/RS boundary |
| WAF rules/debug taps | Save request samples for analysis | Credentials enter long-lived analysis environments |
| Compromised third-party log/backup systems | Read stored requests | Unexpired tokens can be replayed |
| Client-controlled URLs/headers | Inject query tokens, spoofed mTLS/forwarded headers | Secret exposure or bypassing binding if backends trust blindly |
| Redirects or application errors | Attach raw URLs/Authorization to responses or `Location` | Credentials spread to other clients/destinations |
| Caches using wrong keys/policies | Store authenticated data in shared caches | Expose **response data**, even without direct token copying |

**The primary asset is resource access authority**, not merely the token string itself. When a token leaks, assess **TTL length**, scope, audience, revocation state, token binding, and operations the RS may have executed.

## 3. Places where credentials accidentally appear

Credentials do not reside only in the `Authorization` header. An L7 proxy needs policies across multiple data layers:

| Appearance location | Example | Risk level and handling |
| --- | --- | --- |
| **Authorization header** | `Authorization: Bearer T1` | **Preferred transport** to RS, yet must be redacted from logs and forwarded only to the right upstream |
| **URI query** | `/orders?access_token=T1` | **Clients MUST NOT use** per RFC 9700; URLs routinely enter logs, bookmarks, analytics |
| **URI path** | `/download/T1/file` | Equally dangerous if path carries bearer secrets; dropping queries alone is insufficient |
| **Cookie** | `Cookie: session=...` | Session secrets can leak via header dumps; enforce proper cookie and CSRF policies |
| **Form body at token endpoint** | `refresh_token=R1` or `code=...` | Reverse proxies before the AS can see credentials in bodies |
| **Form body at introspection endpoint** | `token=T1&token_type_hint=access_token` | Standard **RS → AS** flow per RFC 7662; bodies/logs require protection |
| **Revocation endpoint body** | `token=T1` | RFC 7009 also sends tokens in form bodies, not URL queries |
| **DPoP header** | `DPoP: <signed-proof-jwt>` | Not an access token, yet contains metadata and replay value; avoid logging raw proofs |
| **Redirect/error responses** | `Location`, `error_description` containing secrets | Secrets can spread to apps, logs, or redirect recipients |
| **Custom headers** | `X-Access-Token: T1` | Avoid inventing undefined credential transports; easily missed by redaction |

**Using Authorization headers is better than queries**, yet **headers are not safe by default when proxies enable debug logging or forward to wrong targets**. Check transport, storage locations, access permissions, and copy lifecycles.

## 4. TLS termination: why HTTPS can still leak tokens at intermediaries

Consider an architecture terminating TLS at the gateway:

```text
Client
  -- HTTPS (TLS #1) -->
  Reverse proxy / API gateway [đã giải mã TLS #1]
  -- HTTPS hoặc mTLS (TLS #2) -->
  Resource Server
```

**TLS #1** protects data on the client → proxy connection. At the proxy, the HTTP request has been decrypted for routing or inspection; hence the proxy can read raw `Authorization`, `Cookie`, and form bodies.

**TLS #2** is **a separate connection**. If backends connect over plaintext HTTP on an untrusted network, credentials can be observed on the proxy → RS hop even though the client connected via HTTPS. Even with mTLS between gateway and RS, the proxy can still read credentials **before forwarding**.

| Model | What is protected | What is not automatically protected |
| --- | --- | --- |
| End-to-end TLS passthrough | L4 proxy normally does not read HTTP payloads | Final RS/TLS endpoint still sees and may log tokens |
| TLS termination at edge, HTTPS to backend | Both transport hops are encrypted | Edge proxy still processes plaintext HTTP in memory |
| TLS termination at edge, HTTP to backend | Client → edge hop | Edge → backend hop exposed on the network |
| mTLS edge → backend | Mutual auth and internal hop protection | Does not stop edge from writing tokens into logs |
| Enterprise HTTPS inspection | Middlebox decrypts per environment's trusted config | Middlebox can read and store credentials; requires data policy |

**Standard forward proxies using HTTPS CONNECT** only establish tunnels and do not read Bearer headers inside TLS unless TLS interception is performed. When a threat model states "proxies can see tokens", specify **whether the proxy decrypts TLS**.

## 5. Query parameters are an especially dangerous leak path

**Wrong** example:

```http
GET /v1/orders/42?access_token=opq_demo_T1&page=1 HTTP/1.1
Host: orders.example.test
```

Full URLs can appear in:

- NGINX/Apache access logs if formats use raw request lines or `request_uri`.
- Gateway/CDN/WAF events, APM spans, error trackers, or sampling.
- Browser history, bookmarks, link sharing, wherever browser profile access exists.
- `Referer` in **some** navigation/resource loading cases (depending on referrer policy, origin, and request type).
- Support reports, tickets, chat, URL previews, or analytics.

**RFC 6750 Section 2.3** once described passing bearer tokens in URI queries and advised **SHOULD NOT**. **RFC 9700 Section 4.3.2** updates security guidance: **OAuth clients MUST NOT pass access tokens in URI query parameters** using that legacy mechanism. Clients should use:

```http
GET /v1/orders/42?page=1 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
```

For new APIs, a sound design **rejects `access_token` in queries**, even when an Authorization header also has a value. Never "prefer the header if present" while keeping the secret-leaking query path open. If legacy clients remain, schedule deprecation instead of legitimizing it with a proxy rule.

### Inadequate risk-reduction measures

- `Cache-Control: no-store` and `Referrer-Policy: no-referrer` can reduce **some** storage/sharing paths, yet **cannot erase URLs already recorded by proxies**.
- TLS does not prevent URLs from being logged at decrypted endpoints.
- High-entropy opaque tokens prevent **guessing**, not **copying**.
- URL-encoded or Base64-encoded `access_token` remains a **recoverable credential**, not security encryption.
- JavaScript stripping queries from the address bar **after load** does not stop the initial request from traversing the gateway.

**Note on RFCs:** authorization codes and `state` may appear in Authorization Code flow redirect URIs under separate rules. They are **not** permission to put **access tokens** into protected resource queries.

## 6. How can Authorization headers leak through proxies?

For OAuth Bearer, the header is properly sent as:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Accept: application/json
```

**Do not claim every default access log records the Authorization header.** Many common access log configurations record method, URL, status, and user agent **without** raw Authorization. Header leaks typically stem from **custom log formats**, debug modes, body/header capture, request dumps, proxy taps, APM injection, exception handlers, trace sampling, or overly privileged support tools.

### Typical configuration mistakes

1. Adding `$http_authorization` or the entire header map to logs to "debug 401s".
2. Sending headers into **structured JSON logging** without an allowlist/redaction.
3. Using gateway/plugins that log full requests upon `5xx`.
4. Forwarding `Authorization` to an upstream **other than the designated RS/AS**.
5. Leaving tokens in headers when redirecting/sending requests to **another inspection service**.
6. Copying credentials to `X-Debug-Token`/response headers or writing them into exception text.
7. Using real tokens in test snapshots, log samples, or tech support.

**Best observability defense:** **allowlist logged fields** instead of trying to redact every possible secret naming convention. If request attributes must be logged, log only route template, method, status, latency, and correlation ID—never raw URLs/headers/bodies.

## 7. Introspection also traverses proxies: token leaks in request bodies

With opaque tokens, RSs typically call the AS per **RFC 7662**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-placeholder>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

Two groups of secrets coexist here:

- **The token being introspected** in the `token=...` body.
- **The introspection caller authentication credential** in the Authorization header (e.g., Basic, mTLS client auth, or another method per AS contract).

A reverse proxy in front of the AS can accidentally record **both** in debug logs or request body traces. If the RS credential leaks, an attacker can try using the introspection endpoint as a **token oracle** to probe tokens; even with AS authorization checks, this is a distinct risk requiring remediation.

**Note:** passing `token` in the **introspection form body** per RFC 7662 **is not the same** as a client passing `access_token` in a **protected API's URI query**. Do not mistakenly block introspection bodies due to anti-query-token policies; instead, **do not log bodies and authenticate RS callers**.

The AS may return:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Even without raw tokens, responses contain **sensitive metadata about subject, client, and scope**; disclose only to authorized RSs and govern proxy logging/retention. When inactive:

```json
{"active": false}
```

**DB errors/AS timeouts are not reliable `active: false` responses.** Proxies must never fabricate `active: true` responses, nor cache infrastructure errors as inactive tokens causing prolonged denials after system recovery.

## 8. Logging, APM, and tracing: leak paths can outlive tokens

Access logs are not the only hazard. One request can enter multiple pipelines:

```mermaid
flowchart TD
    R["Request chứa bearer credential"] --> P["Proxy/Gateway"]
    P --> A["Access log"]
    P --> B["WAF security event"]
    P --> C["Distributed trace/span attributes"]
    P --> D["Debug request/response dump"]
    A --> X["Log collector / SIEM"]
    B --> X
    C --> X
    D --> X
    X --> Y["Archive / backup / export / support ticket"]
    Y --> Z["Bản sao khó thu hồi hoàn toàn"]
```

### Layer-by-layer controls

| Layer | Common mistake | Design approach |
| --- | --- | --- |
| **Access logs** | Recording `$request`, `$request_uri` with query tokens | Log **route template/status/latency/request ID**, never raw URL/query |
| **Structured logs** | Serializing full `request.headers` or `body` | Allowlist attributes; redact Authorization, Cookie, Set-Cookie, and credential fields |
| **Tracing/APM** | Attaching full URL/query or HTTP headers to spans | Collect only **sanitized URL/route**; configure redaction **at source and collector** |
| **WAF/CDN events** | "Full request samples" including headers/bodies | Restrict or disable secret-bearing body capture, enforce retention/access/scrubbing |
| **Error reporting** | Exceptions dumping requests/responses | Keep raw secrets out of exception messages; use correlation IDs |
| **Business audits** | Logging tokens to reconcile requests | Use event IDs, verified principals/clients, protected token references if needed |
| **Backups/exports** | Sensitive data entered logs and got backed up | Retention, access controls, incident response, and controlled deletion |

**The best redaction occurs before data leaves the source.** If a log collector has a scrubber yet the proxy already sent raw records to a queue or another service, the secret **has already crossed the boundary**.

### Regex is not the only defense

A rule matching `access_token=...` can miss percent-encoding variants, inconsistent parameter names, path tokens, JSON bodies, custom headers, or malformed requests. Therefore:

1. Prioritize **not collecting full queries/headers/bodies** where unnecessary.
2. Use **normalized parsers** and schema-based redaction where data must be processed.
3. Test **multiple encoding variants, duplicate parameters, casing, and invalid requests** at gateways/backends.
4. Test the **earliest collection point**, not just the final dashboard view.

## 9. Authenticated responses and proxy caching

Proxies can leak **user data** even without recording raw tokens: for instance, caching an authenticated response and serving it to another user.

| Configuration | Risk | Mitigation |
| --- | --- | --- |
| Shared cache keyed by path alone | User A's response may be served to B | Do not cache personalized responses by default |
| Cache key includes full query with token | Token can appear in cache metadata/diagnostics | Do not pass tokens in URLs; exclude raw queries from telemetry |
| Edge ignores `Authorization` in cache logic | Breaks isolation of authenticated content | Respect HTTP cache semantics and application policies |
| Plugin caches introspection `active:true` too long | RS may accept revoked tokens | Align TTL/invalidation with revocation SLO |
| Caching error responses wrongly | AS outages misread as invalid/active tokens | Separate dependency errors from token states |

**Per RFC 9111**, shared caches have special restrictions on requests carrying `Authorization`, and may reuse responses only under explicit cache directives and conditions. Never assume arbitrary cache configurations comply automatically; for APIs with sensitive data, **disable shared caching unless explicitly designed**.

Illustrative headers for private responses:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Referrer-Policy: no-referrer
```

Headers do not stop **access logs** or **WAF samples** from storing credentials; they are **supplementary defenses**, not replacements for logging policies. Avoid caching introspection results in shared intermediaries lacking explicit keying/isolation, bounds, and caller permissions.

## 10. Redirects, error pages, and HTTP rewriting can misdirect secrets

Some proxy configurations redirect or rewrite requests:

```text
Client --Bearer T1--> Gateway
Gateway --redirect hoặc forward sai--> Destination B
```

Failures to consider:

- Upstream returns `302 Location` to another origin; HTTP clients vary in how they handle Authorization. **Do not rely on library defaults** to guarantee credentials are not forwarded; govern redirect policies and destinations.
- Gateway rewrites path/host yet prints the raw URL in error responses or debug pages.
- Fallback rules route Authorization-bearing requests to a **static service**, test server, or non-allowlisted host.
- Reverse proxy mirrors requests/traffic shadowing to staging **along with raw tokens**.
- Using token-bearing URLs to "simplify" signed downloads or SSE/WebSocket endpoints.

**A safe approach:** forward credentials only to identified upstreams, using service allowlists and secure backend transport; when switching origins/tenants/APIs, **never reuse tokens not meant for that destination**. If delegation is needed, use AS-governed grants/Token Exchange instead of turning proxies into Bearer credential replay hubs across backends.

### Do not pass tokens in queries to work around tool limits

If browser APIs/downloads, EventSource, or WebSockets cannot easily set Authorization headers, **do not move OAuth access tokens to queries** as a workaround. Consider a **BFF with protected sessions**, a purpose-built authenticating reverse proxy, or short-lived/one-time tickets **distinct from OAuth access tokens**; URL leakage must still be assessed for any capability link.

## 11. Proxy headers, mTLS binding, and identity spoofing

Beyond exposing credentials, a poorly designed proxy can cause a **Resource Server to trust forged authentication proof**.

Example mTLS-bound token confirmation metadata:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"
  }
}
```

Per **RFC 8705**, the RS must compare the thumbprint of the client certificate actually **verified during mTLS** against `cnf.x5t#S256` published by the AS. If TLS terminates at the gateway, the backend may receive cert metadata, but only when:

1. The gateway **actually requires and verifies client certificate/private-key possession**.
2. The gateway **strips** client-supplied headers like `X-Client-Cert` or `X-Forwarded-Client-Cert` before adding verified metadata.
3. Gateway → backend uses an **authenticated, integrity-protected** channel, blocking direct client access to backends.
4. The backend trusts metadata **only from designated gateways**, never treating "header containing a cert" as mTLS proof.
5. The thumbprint in certificate metadata matches the **token binding**, and the token is valid with matching audience/scope.

If an attacker sends `X-Client-Cert` containing a legitimate client's **public certificate**, that header alone **does not prove the attacker possesses the private key**. A proxy failing to sanitize headers creates a sender-constraint bypass.

### DPoP through a reverse proxy

With DPoP (RFC 9449), the client sends:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opq_demo_T1
DPoP: <signed-proof-jwt>
```

The RS verifies the proof signature, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce when applicable; it matches the public-key thumbprint to `cnf.jkt` from the AS. The proxy must preserve/properly configure the **public URI** used to verify `htu`. If the proxy rewrites host/path or accepts client-supplied `X-Forwarded-Host` that the RS relies on for `htu`, **false rejects** or **URI check bypasses** can easily follow.

**DPoP proofs do not replace OAuth tokens**, nor should they be placed verbatim into debug logs. Proxies need a clear **trusted external URI contract**; never treat Internet-forwarded headers as authoritative.

## 12. Illustrative NGINX configuration for reducing leakage

This is an **illustrative configuration** for an edge reverse proxy terminating HTTPS and forwarding requests to an internal RS over HTTPS. It demonstrates **logging allowlist discipline and intentional credential forwarding**, not a complete production config.

```nginx
# Đặt trong ngữ cảnh http {}.
# KHÔNG dùng $request, $request_uri, $args, $http_authorization,
# $http_cookie hoặc $request_body trong access_log.
log_format safe_orders
    'ts=$time_iso8601 rid=$request_id '
    'route=orders_api method=$request_method '
    'status=$status upstream_status=$upstream_status '
    'duration=$request_time';

upstream orders_backend {
    server orders.internal.example.test:443;
}

server {
    listen 443 ssl;
    server_name orders.example.test;

    # TLS certificate, trusted roots, protocol/cipher policy,
    # rate limits và các controls khác được cấu hình riêng.
    access_log /var/log/nginx/orders_access.log safe_orders;

    location /v1/orders/ {
        # Bảo vệ API có dữ liệu nhạy cảm khỏi shared proxy cache.
        proxy_cache off;

        # Chỉ forward Authorization tới đúng upstream orders-api.
        proxy_set_header Authorization $http_authorization;
        proxy_set_header Host orders.internal.example.test;

        # Không chấp nhận identity giả từ client.
        proxy_set_header X-Client-Cert "";
        proxy_set_header X-Forwarded-Client-Cert "";

        # Proxy -> RS phải xác minh TLS upstream;
        # ca file / trusted chain được triển khai riêng.
        proxy_ssl_server_name on;
        proxy_ssl_name orders.internal.example.test;
        proxy_ssl_verify on;

        proxy_pass https://orders_backend;
    }
}
```

**Important limitations of the example:**

- **`ssl_certificate`, `ssl_certificate_key`**, trusted CA config for `proxy_ssl_verify on` (`proxy_ssl_trusted_certificate` or suitable chain), HTTP parser limits, timeouts, hostnames, ACLs, and environment testing must be configured separately. Do not copy verbatim into production.
- The config has no logic **blocking `access_token` queries**. Verify at gateway/backend with a normalized parser; **do not assume regexes on raw URLs catch every encoding**. If placing blocking rules in NGINX, ensure the proxy **does not log raw URLs before the rule executes**.
- Logs use the static route name `orders_api` instead of raw paths. `$uri`/`$request_uri` can hold identifiers or secrets if APIs put them in paths/queries.
- `Authorization` is forwarded **only to the designated RS**. When adding locations/upstreams, explicitly define which endpoints receive the header instead of reusing unguarded configs.
- If the API uses **DPoP**, forward the `DPoP` header over trusted channels without logging it; configure external URIs so the RS checks `htu`.
- If using **mTLS-bound tokens**, the example **clears** self-declared certificate headers; a dedicated mechanism from the TLS stack or authenticated gateway is needed to supply certificate identity to the RS. Do not replace it by forwarding client-sent headers directly.
- `proxy_cache off` in NGINX does not mean upstream CDNs or downstream apps disabled caching. Assess **each layer**.
- NGINX debug-level `error_log`, mirror modules, Lua/plugins, and APMs operate independently of `access_log`. Trimming access log formats is insufficient if other tools still dump requests.

### Comparing wrong and right log formats

```nginx
# KHÔNG NÊN: request line có thể chứa query secret;
# Authorization header được log rõ ràng.
log_format unsafe '$request authorization=$http_authorization';

# NÊN: chỉ ghi dữ liệu vận hành tối thiểu,
# không raw URI/query/headers/body.
log_format safer 'rid=$request_id route=orders_api '
                 'method=$request_method status=$status rt=$request_time';
```

The `unsafe` example is strictly for spotting anti-patterns. **Never deploy** that line on systems carrying real credentials.

## 13. Policies at API gateways/CDNs/WAFs and service meshes

With multiple intermediary layers, each layer maintains **its own logging, sampling, retry, and caching configs**.

| Layer | Policy to define | Practical items to check |
| --- | --- | --- |
| **CDN/WAF** | Do not collect full secret-bearing headers/bodies; proper TTL/retention | Sampled requests, WAF events, managed rule debug, dashboard exports |
| **Edge load balancer** | TLS termination/reencryption, upstream identity, logging allowlist | Are raw URLs/queries or request headers recorded? |
| **API gateway** | Accept only allowed credential transports; route tokens to right RSs | Auth plugins, retries, shadow traffic, route defaults |
| **Service mesh sidecar** | mTLS service identity, restrict tap/debug and propagation | Trace tags, header capture, trusted ingress/egress |
| **AS ingress** | Token/refresh/introspection endpoints do not log form bodies/Basic secrets | Body sampling, `auth_request` hooks, audits |
| **RS ingress** | No authorization bypass; preserve sender constraints | Forwarded URIs, DPoP proofs, verified cert identities |

Do not trust a "redact at SIEM" policy while neglecting origin configs. **Credentials may have already reached intermediary platforms before the SIEM receives data.**

### Retries and traffic mirroring

Proxies retrying a POST request to another upstream can cause **repeated business side effects** even without token leaks. For side-effecting operations, enforce **business idempotency** and method/commit-point-aware retry policies. Traffic mirroring containing Bearer tokens to staging can expose secrets and data to unauthorized teams/environments; for testing, use **synthetic requests stripped of all credentials** or controlled replay systems.

**Never log, mirror, or export production OAuth access tokens just to debug infrastructure.**

## 14. Proxies must not make authorization decisions from token format alone

Suppose a gateway sees an opaque token like `opq_...`. It **cannot know** scope, audience, lifetime, or revocation state from the prefix alone. If the gateway performs authentication:

1. Configure **trusted issuers/ASs** server-side, never from a caller's `X-Issuer` header.
2. Use introspection over authenticated channels or approved token verification mechanisms.
3. Consider tokens valid only when `active: true` from a trusted source, matching expected audience, and holding required route scopes.
4. If the token is **sender-constrained**, the RS/gateway must verify the DPoP/mTLS proof **on the current request**, matching `cnf` from the AS.
5. The RS must still enforce **resource/tenant authorization**; gateways cannot infer all business permissions from a scope alone.
6. Never return fake `active: true` or use expired cached results when the AS fails.

**A proxy checking only "Authorization header exists" is insufficient.** A proxy calling introspection and letting every endpoint pass whenever `active: true` is also insufficient: lacking audience/scope/object authorization creates confused-deputy or token-forwarding vulnerabilities.

### Distinguishing gateway authentication from RS authentication

Two valid models exist when carefully designed:

- **RS introspects itself:** gateway forwards the credential cleanly over a trusted path; RS verifies tokens and permissions completely.
- **Gateway performs partial verification:** gateway produces **authenticated internal identity assertions/headers** that the RS is authorized to trust per contract, provided backends block direct access and the gateway protects mapping, TTL, issuer, audience, proofs, and revocation.

If choosing the second model, **clients must not be allowed to supply identity headers** matching gateway headers; the gateway must strip/overwrite them. The RS should not trust metadata relayed over unauthenticated internal HTTP channels.

## 15. Detecting proxy leaks without using production tokens

To verify **end-to-end**, issue a **fake staging canary credential** or recognizable string lacking real data access rights; send requests through the entire proxy chain.

### A log redaction test

Suppose using the canary string `LEAK_CANARY_7D4B_NOT_A_TOKEN`:

1. Send test requests to an authorized test route, carrying the canary in query/header/body per test policy.
2. Query access logs, gateway logs, WAF events, tracing backends, error trackers, and backup/export systems **within test scope**.
3. Verify the canary **does not appear** in stores that should not save raw credentials. If found, log **location, field type, capture config, and access rights**—never copy real tokens.
4. Test variants: leading/trailing queries, encoded parameter names, duplicate params, paths holding fake secrets, custom headers, `400/401/500` errors, debug modes.
5. Confirm query tokens are **rejected** at the request-handling layer; if they still show up in logs **before being blocked**, ingress redaction fails.

**Never use production tokens as canaries**, and never actively distribute real secrets over email, chat, issue trackers, or logging services.

### Useful metrics

- `oauth_query_token_rejections_total` by route/environment, without attaching raw URLs.
- `sensitive_log_field_redactions_total` by field type and collector.
- `proxy_upstream_tls_failures_total`, `proxy_route_mismatch_total`, and misdirected forwarding incidents.
- `introspection_dependency_failures_total`, cache hit/miss, and `active:false` by standardized outcome.
- `token_revocation_propagation_delay_seconds` measured from revoke commit until RS stops accepting.
- `security_incidents_token_leakage_total` by leak source (proxy, client, AS, observability).

Avoid metric labels containing **tokens, hashes/token fingerprints, user IDs, emails, or full URLs**; they are sensitive and cause uncontrolled cardinality. Audits needing internal identifiers must be access-controlled and encrypted/retained per policy.

## 16. When tokens leak into proxy logs: incident response

Once a token appears in access logs or APM, treat it as a **credential leakage incident with replay risk**, even without proof an attacker used it.

### Step 1 — Stop further dissemination

Stop logging raw URLs/headers/bodies at the earliest possible point, disable unnecessary request dumps/traffic mirroring, adjust CDN/WAF capture, and fix clients using query tokens. **Do not create additional raw token logs while hunting the cause.**

### Step 2 — Classify scope and timeline

Identify **where the token was stored**, time window, issuer, client, audience, scope, token family, and log access rights. Use correlation IDs, event IDs, or controlled internal fingerprints; never circulate live tokens over investigation channels.

### Step 3 — Revoke affected credentials

- Revoke exposed **access tokens** at the AS via appropriate AS/RFC 7009 mechanisms.
- If logs contain **refresh tokens**, consider revoking the **token family/grant**; revoking only access tokens does not stop minting new tokens from leaked refresh tokens.
- If logs contain **client secrets**, introspection auth credentials, or mTLS/DPoP private keys, execute corresponding **rotation/invalidation**.
- If leakage occurred while a client remained compromised, remediate the **compromise source** rather than merely issuing new tokens into that environment.

**RFC 7009** defines OAuth clients calling the revocation endpoint; user-initiated grant revocation is a separate admin flow with its own auth/authz. Never assume a frontend logout action invalidates all tokens.

### Step 4 — Verify enforcement on RSs

Once the AS commits revocation, trustworthy introspection usually returns `active: false`. However, RSs may still hold **`active: true` caches**. Check revocation SLOs, cache TTLs, replica lag, and event invalidation; prioritize blocking affected tokens in severe incidents using pre-designed mechanisms.

### Step 5 — Audit already-stored copies

Review access permissions and retention across CDN/WAF, gateways, collectors, SIEMs, APMs, error reports, backups, exports, and tickets. Request deletion/scrubbing of copies where possible and required, yet **never assume deleting logs means the token never leaked**.

### Step 6 — Investigate and recover

Audit access patterns by audience/scope, timelines, and anomaly indicators; inspect read/exported data or committed operations. Update redaction rules, run canary tests, and enforce proxy config reviews before future changes.

## 17. Introspection caching and fault tolerance after proxy leaks

In opaque token architectures, leakage risk and revocation effectiveness are tightly coupled.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant GW as Gateway / Proxy
    participant RS as Resource Server
    participant AS as Authorization Server
    participant SOC as Security operator
    C->>GW: Authorization: Bearer T1
    GW->>RS: Chuyển T1 đúng RS, nhưng logging config sai
    RS->>AS: Introspection T1
    AS-->>RS: active=true
    Note over RS: Cache positive result trong TTL
    SOC->>AS: Phát hiện log leak, revoke T1
    AS->>AS: Commit revoked
    C->>GW: Một request khác với T1
    GW->>RS: Forward đúng đích
    Note over RS: Có thể còn cache active trước revoke
    RS-->>C: Quyết định theo cache policy và quyền
    Note over RS: Cache hết hạn / invalidation có hiệu lực
    RS->>AS: Introspection lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**Security principles:**

1. **Introspection caches** should key by issuer/AS binding, token fingerprint, and RS/caller context when the AS scopes metadata; never use raw tokens as metric labels.
2. TTL must not exceed `exp` if present, and must align with the **revocation SLO**. Cache hits still require per-request audience, scope, and data permission checks.
3. If the AS **times out**, the RS has no active confirmation. Without an approved unexpired cache, the RS **grants no access**, typically returning `503`.
4. If the AS returns `active: false`, the RS must never fall back to a stale active cache after invalidation/expiry.
5. If tokens use **DPoP/mTLS**, cached introspection metadata **never replaces the current request's proof**.
6. **Replication lag** and proxy caches are distinct staleness sources; measure total time from **AS revoke commit → RS rejection**.

**Avoid confusing errors:** `401 invalid_token` means the token is unrecognized, `403 insufficient_scope` means lacking permissions, while `503` indicates the verification dependency is unavailable. Proxies must never turn timeouts into `200` successes for the sake of availability.

## 18. End-to-end scenario: token slips into CDN/WAF events

Suppose a company has `sales-portal` calling `orders-api` with opaque Bearer access token T1; T1 has `aud=orders-api`, `scope=orders.read`, and 15-minute TTL.

| Hypothetical time | Event | Consequence/item to verify |
| --- | --- | --- |
| **10:00** | Client receives T1 from AS | T1 valid per scope/audience and grant |
| **10:01** | Legacy SDK sends `?access_token=T1` via CDN | Violates rule against access tokens in queries |
| **10:01:01** | WAF saves full request URI into security event | Raw T1 may appear in dashboards/exports |
| **10:02** | Reverse proxy returns 400 because query tokens are forbidden | **Rejection does not erase the WAF event created earlier** |
| **10:03** | SIEM ingests a copy of the event | Investigation scope expands to collectors/backups |
| **10:04** | Security detects and stops raw URI logging | Blocks further dissemination, fixes client to use header |
| **10:05** | AS revokes T1 | Token no longer valid at state source |
| **10:05–10:05+TTL** | RS may still cache `active: true` | Requires proper invalidation/SLO; do not assume instant revoke |
| **10:06** | Components scrubbed, RS rejects T1 after update | Old token loses access; copies still investigated |
| **10:10** | Client receives T2 safely via valid flow | Only after fixing SDK/logging and bounding blast radius |

**Lesson from scenario:** merely adding a gateway `400` rule for query tokens **does not guarantee secrecy**, because an upstream CDN or WAF may have already logged the request. Redaction and query blocking must be verified **across every layer**, from the Internet-facing ingress to the final log store.

### What if T1 is a DPoP-bound token?

Leaking T1 alone may **not suffice** for replay if the attacker lacks the DPoP private key. Still, treat it as a security event: check whether logs contain proofs, keys, sessions, or other credentials; revoke tokens per policy and fix the leak path. If the attacker **controls proof signing at the client** or steals the private key, binding may no longer protect adequately.

## 19. Test matrix against leakage through proxies

| Test | Expected |
| --- | --- |
| Client sends `?access_token=T1` | Gateway/RS rejects; does not introspect query token as valid credential |
| Query token appears after `page=1` | Still rejected after normalized parsing |
| Query `access%5Ftoken=T1` or duplicate `access_token` | Does not bypass parser/security policy |
| Both Authorization header and `access_token` query present | `400 invalid_request` per policy, does not pick one token arbitrarily |
| Proxy access log when blocking query token | **Contains no raw T1** or full query |
| Path has canary looking like a credential | Log policy records no secret in path |
| Header `Authorization: Bearer T1` to right RS | RS receives token over trusted channel; logs contain no T1 |
| API gateway HTTP debug enabled in staging | Does not emit Authorization/Cookie/DPoP/body to external sinks |
| WAF/CDN sampled request | Sensitive fields dropped/redacted before storing or exporting |
| Tracing attaches full HTTP URL | Sanitization strips queries/credentials, not just UI hiding |
| RS introspection body `token=T1` | AS processes token; proxy logs neither body nor Basic caller secret |
| Revocation body `token=T1` | Logs no body; preserves client authentication rights |
| Reverse proxy mirrors to staging | Sends no raw credentials or production personal data to staging |
| Gateway forwards Authorization to non-allowlisted upstream | Blocked or credentials stripped from unauthorized requests |
| Redirect from RS to another origin | Client does not leak Authorization/secrets; verify HTTP library policy |
| Edge HTTPS yet backend plaintext HTTP | Threat model/tests catch unprotected transport |
| Gateway mTLS: client spoofs `X-Client-Cert` | Header stripped/overwritten; backend trusts no unverified data |
| DPoP `htu` after path/host rewrite | RS uses trusted public URI, does not trust spoofed forwarded headers |
| DPoP proof logged | Redaction covers `DPoP` header and sensitive metadata |
| Shared cache handles Authorization-bearing response | Never serves A's personalized response to user B |
| Gateway caches introspection `active: true` | TTL/issuer/audience/caller scope right and revokes within SLO |
| AS introspection timeout with no valid cache | Grants no access; dependency error classified |
| Active token with wrong RS `aud` | Rejected even when proxy authenticated the request |
| Active token missing `scope` | `403 insufficient_scope` at appropriate authorization layer |
| Active token, right scope, different tenant | Rejected by object permissions |
| Log collector/backend failure | Does not fall back to debug dumps of raw credentials |
| Old log backup restored | Investigated and scrubbed per policy; old credentials not treated safe |
| Client secret/introspection caller credential appears in logs | Incident response evaluates and rotates related credentials |
| Canary re-test after gateway fix | Zero raw canaries at any inspected log/trace sink |
| Proxy route to backend bypassed | RS still verifies tokens/permissions or blocks direct access |

**Never use real tokens to test leakage.** Use canaries or approved test environment credentials, measuring at **every proxy and data sink** since a single test at the RS is insufficient.

## 20. Implementation checklist and self-check questions

### Proxy security checklist

- Mapped **forward proxies, CDN/WAF, reverse proxies, gateways, service meshes**, where TLS terminates and where tokens are decrypted.
- Every hop carrying credentials uses appropriate **TLS/mTLS and endpoint identity**; never assume client-side HTTPS protects plaintext backends.
- Clients **do not send OAuth access tokens in URI queries**; gateways/RSs reject them and pre-gateway logs **do not record raw URLs**.
- Forward `Authorization` only to **trusted upstream RS/ASs**; never mirror/redirect raw credentials to other services.
- Never log full request lines, queries, token paths, `Authorization`, `Cookie`, `Set-Cookie`, DPoP proofs, client secrets, or form bodies of token/introspection/revocation endpoints.
- Observability uses **allowlisted fields** and sanitization at the **earliest collection point**, not just UI hiding.
- CDN/WAF sampling, trace exporters, error reporters, backups, and tickets all enforce **retention and access** policies for sensitive data.
- Shared caches never store/misdeliver authenticated responses; introspection metadata caches have TTLs and context, never failing open.
- If using DPoP/mTLS, gateways preserve accurate **trusted public URIs** or TLS-verified client certificates; strip/overwrite spoofed headers.
- RS checks `active`, audience, scope, expiry, revocation/grant state, and object-level authorization even when the gateway checks partially.
- AS introspection callers are authenticated; `token` request bodies and caller credentials never appear in logs.
- **Revocation SLO** accounts for RS caches, AS caches, replica lag, and invalidation.
- **Leaked-token runbook** exists: stop source, classify, revoke appropriate token/family/key, audit log copies, and verify RS.
- **Cross-layer negative tests** cover canaries, query encodings, header forwarding, WAF events, APM, caching, mTLS/DPoP, and AS outages.

### Self-check questions

1. Can a forward proxy performing only HTTPS CONNECT read the `Authorization` header inside TLS? When does the answer change?
2. Why is HTTPS from client to gateway **insufficient** when the gateway terminates TLS and calls the backend over HTTP?
3. Is an opaque token written to logs safer than a JWT bearer token? Why?
4. How did RFC 9700 update RFC 6750 Section 2.3's historical advice on tokens in URI queries?
5. Why can log formats using `$request` or `$request_uri` be dangerous even without logging `Authorization`?
6. Where does RFC 7662 introspection carry the token, and why must reverse proxies before the AS still protect bodies?
7. Why is a rule rejecting query tokens at the API gateway insufficient if an upstream WAF already stored the full URL?
8. What is the difference between **leaking a raw token** and **a shared cache misdelivering an authenticated response**?
9. When a backend receives a client-supplied `X-Client-Cert`, what is missing for it to constitute mTLS proof?
10. Why must the gateway have a **trusted public URI** source if the RS verifies DPoP `htu`?
11. When the AS revoked T1 while the RS still holds an `active: true` cache, which timestamps measure the SLO?
12. If AS introspection times out, can a proxy return `active: true` itself to maintain availability?
13. When both an access token and a refresh token are found in proxy logs, how does choosing revocation scope differ from an access-token-only leak?
14. Why is deleting the final log at the SIEM not guaranteed to have deleted all credential copies?

**Takeaway:** proxy leakage mainly happens at **layers permitted to inspect HTTP requests**, where credentials enter **URLs/headers/bodies, logs, traces, WAF events, caches, or misdirected forwarding**. Do not protect only the client and AS: protect **every TLS termination point, proxy → backend paths, observability pipelines, and backup copies**. With opaque tokens, **introspection, audience, scope, expiry, revocation, and RS caching** must still operate properly during incidents. When a token leaks, **redact at the source, revoke the right credential scope, and verify RS blocking lag**—never assume "opaque tokens are unreadable" or "HTTPS is enabled" is enough.

**Standards References:**

- **RFC 6749** — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- **RFC 6750** — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 7009** — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- **RFC 7662** — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 8705** — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- **RFC 9111** — *HTTP Caching*: https://www.rfc-editor.org/rfc/rfc9111.html
- **RFC 9449** — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- **RFC 9700** — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
