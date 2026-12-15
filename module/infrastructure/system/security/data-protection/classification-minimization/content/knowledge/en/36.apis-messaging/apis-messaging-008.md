# Header minimization — Minimizing data in HTTP and message headers

## 1. What is header minimization?

**Header minimization** is the principle of **creating, accepting, transmitting, using, logging, and retaining only the headers strictly needed for a defined processing purpose**. This applies to HTTP request/response headers, metadata at API gateways and reverse proxies, headers in message brokers, and context propagated automatically between microservices.

Headers are metadata, yet that does not mean “not personal data.” `Authorization` can carry credentials; `Cookie` holds session identifiers; `X-Forwarded-For` carries IPs; `Referer` holds URLs/queries; `baggage` carries custom tracing values; and custom headers can hold emails, customer IDs, JWTs, or payment data. These values can end up in **proxy logs, APM traces, CDNs, WAFs, analytics, error reporting, queues, and external SaaS** even when the body has been masked.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this topic sits at the intersection of **data inventory, classification, purpose limitation, access minimization, masking/redaction, retention, deletion, logging/telemetry, cloud/SaaS, and copy protection**. The goal is not “delete as many headers as possible”: stripping security or protocol-required headers can make an application less secure or break compatibility. The goal is **the right header, the right value, the right direction, the right hop, the right recipient, and the right lifespan**.

### 1.1. Introductory example

Suppose an application sends a request from a browser to an API gateway:

~~~http
GET /api/orders/summary HTTP/1.1
Host: api.example.invalid
Authorization: Bearer example-test-token
Cookie: session=synthetic-session-value; analytics_id=synthetic-ad-id
X-Tenant-Id: tenant-10
X-Customer-Email: demo@example.invalid
X-Debug-Context: full-profile-json-placeholder
baggage: user.email=demo%40example.invalid,experiment=checkout-v3
traceparent: 00-0123456789abcdef0123456789abcdef-0123456789abcdef-01
~~~

These values are **synthetic examples**, not real credentials. The API only needs to authenticate the actor, resolve the tenant from a trusted source, serve an aggregate report, and correlate technical traces. Forwarding `X-Customer-Email`, `X-Debug-Context`, `analytics_id`, or PII inside `baggage` to every backend service is **unnecessary** and spawns derived copies.

A controlled design can:

- Verify `Authorization` at the gateway; pass only a **verified service identity or authorization context** to services that need it via a trusted mechanism.
- Distrust client-supplied `X-Tenant-Id`; resolve tenant scope from the authenticated account/authorization decision.
- Exclude tokens, cookies, raw `Referer`, and `baggage` from logs and traces.
- Forward valid trace context only where distributed tracing is genuinely needed; never embed user info into trace identifiers.
- Avoid forwarding web tracking cookies to backend services that do not use them.
- Prevent debug headers carrying personal profiles from entering production environments.

### 1.2. Learning outcomes

After this lesson, learners can:

1. Distinguish **header minimization**, **header filtering**, **masking/redaction**, **protocol validation**, and **security headers**.
2. Inventory headers along **source → value → classification → purpose → recipient/hop → retention**.
3. Design allowlists/denylists, trust boundaries, and minimal values for inbound and outbound HTTP.
4. Reduce disclosure across `Authorization`, `Cookie`, `Set-Cookie`, `Referer`, `X-Forwarded-*`, tracing `baggage`, and custom headers.
5. Avoid confusing client-asserted headers with authenticated actor, tenant, or role claims.
6. Separate **end-to-end**, **hop-by-hop**, **application**, **security**, **diagnostic**, and **messaging** metadata.
7. Implement header minimization in Spring Boot, API gateways, reverse proxies, and Kafka/message processing.
8. Protect logs, APM, error handlers, exports, and stored header copies.
9. Test forwarding, correctness, security controls, multi-tenant isolation, and schema drift.
10. Design policies, versioning, audits, and change controls without breaking compatibility.

## 2. What kind of data are headers? Classification by role and risk

A header may be required by protocol, needed for security, needed by business logic, or added automatically by a framework/SDK. Keeping or dropping it depends on **request/response direction**, **hop**, **purpose**, and the **reading system**.

| Category | Examples | Why present | Risks to review |
|---|---|---|---|
| **Routing/protocol** | `Host`, `:authority`, `Content-Type`, `Accept` | Routing and framing | Dropping breaks protocol; values can be abused |
| **Authentication** | `Authorization`, `Proxy-Authorization`, `Cookie` | Session/credential auth | Token/session leaks, forwarding to wrong recipients |
| **Session/state** | `Set-Cookie`, custom session headers | Maintaining state | Persistent IDs, tracking, CSRF if misconfigured |
| **Security response** | `Strict-Transport-Security`, `Content-Security-Policy`, `X-Content-Type-Options` | Browser hardening | Stripping weakens security |
| **Caching** | `Cache-Control`, `Vary`, `ETag`, `If-None-Match` | Caching and conditional requests | Cross-user shared caches, linkable identifiers |
| **Proxy/client IP** | `Forwarded`, `X-Forwarded-For`, `X-Real-IP` | Routing / client origin info | Personal IP, spoofing, untrusted chains |
| **Navigation origin** | `Origin`, `Referer` | CORS/CSRF/origin context | URLs/queries leaking sensitive data |
| **Tracing** | `traceparent`, `tracestate`, `baggage`, `X-Request-ID` | Correlation/observability | Trace linkage, PII inside baggage |
| **Localization** | `Accept-Language`, `User-Agent` | Client adaptation/UX | Fingerprinting when overly collected/retained |
| **Business context** | `X-Tenant-Id`, `X-Account-Email`, `X-Role` | Custom routing/permissions | Impersonation, IDs leaked across hops |
| **Debug/infrastructure** | `Server`, `X-Powered-By`, `X-Debug-*`, `Via` | Diagnostics or framework defaults | Topology leakage, sensitive internals |
| **Message transport** | Kafka record headers, AMQP properties, CloudEvents attributes | Routing/idempotency/tracing | Raw identities, DLQs, extended retention |

### 2.1. Classify **values**, not just header names

`X-Correlation-Id` might be a short-retention random UUID, or another system might pack `email+order_id` into it. Same header name, vastly different sensitivity. Define a **contract for type, length, charset, format, source, and allowed transforms**, not merely a list of allowed names.

### 2.2. Never assume `X-` headers are trustworthy

An `X-` prefix does not make a header safe or authoritative. `X-Tenant-Id: 42` sent by a browser is **client input**. If the backend authorizes tenants from it, an attacker can change the header to read out-of-scope data. Tenant, role, and purpose must come from **authenticated identity and trusted authorization decisions**, not arbitrary request strings.

### 2.3. Metadata also has a lifecycle

A header value may exist briefly on the wire yet be copied into access logs, APM spans, failed message queues, replay archives, or third-party CDN logs. Tracking **where headers are stored after being read** matters just as much as deciding whether to forward them.

## 3. Why is header minimization a data protection control?

Headers are often handled by frameworks, proxies, SDKs, and logging middleware **before** business code runs. An API may filter its response body well yet still leak data via headers:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Customer-Email: demo@example.invalid
X-Internal-User-ID: customer-opaque-42
X-Debug-Session: synthetic-session-secret
Set-Cookie: tracking_token=synthetic-persistent-id; Path=/
~~~

Even when the JSON body returns only order totals, those response headers carry data unneeded for reporting. Saving raw responses in APM, API clients, HAR files, or support screenshots continues spreading those headers.

### 3.1. Key impacts

1. **Excess collection:** SDKs/proxies attach fields without business necessity.
2. **Excess sharing:** Headers get forwarded across microservices, API gateways, or vendors.
3. **Out-of-scope privilege:** Backends trust client-asserted actor/tenant/role headers.
4. **Excess logging:** Request/response dumps capture cookies, tokens, IPs, and trace baggage.
5. **Disproportionate lifespan:** Headers linger inside long-lived DLQs, SIEMs, and backups.
6. **Identity linkage:** Stable IDs traverse every service even when only aggregates are needed.
7. **Internal topology leaks:** Server banners, debug headers, or stack metadata leak out.
8. **Security regressions from over-stripping:** Removing anti-cache, HSTS, CSP, CORS, or content-validation headers breaks protection.

### 3.2. Minimization does not mean shrinking bytes at any cost

Shaving 20 bytes by dropping `X-Content-Type-Options: nosniff` while exposing browsers to MIME-sniffing risks is not a win. Bandwidth savings are a secondary benefit; primary criteria are **approved purpose, minimal data, security, compatibility, and verifiability**.

## 4. Data model: purpose × hop × recipient × header × retention

A rule saying “keep only 15 headers” fails when a header is needed at one hop yet dangerous at another.

| Dimension | Questions |
|---|---|
| **Entry point** | Browser, mobile SDK, service, webhook, or producer? |
| **Direction** | Inbound request, outbound call, response, or message publish/consume? |
| **Hop** | Client → edge, edge → gateway, gateway → service, service → partner? |
| **Purpose** | Authentication, tracing, cache control, negotiation, reporting? |
| **Classification** | Does the header contain public metadata, personal data, or secrets? |
| **Actor/tenant** | Who is authenticated, and what scope owns the data? |
| **Need-to-know recipient** | Which service genuinely needs to read the value? |
| **Transformation** | Keep, omit, normalize, replace, bound, tokenize, or reject? |
| **Logging** | May name/value be logged, or only a reduced format? |
| **Retention** | How long do proxy logs, APM, DLQs, or vendors retain it under policy? |
| **Failure mode** | When missing/invalid: reject, default, or route for review? |
| **Contract/version** | Who owns and approves it; do changes affect API consumers? |

### 4.1. HTTP ingress matrix example

| Header | Needed by edge | Needed by app | Needed by external vendor | Handling |
|---|---|---|---|---|
| `Host` / `:authority` | Yes | Per routing | Per protocol to distinct host | Preserve/normalize per protocol |
| `Authorization` | Auth gateway | Only if downstream validly authenticates | Never by default | Verify; replace with scoped service auth |
| `Cookie` | Web session | Required session cookie only | Never by default | Filter by cookie name and scope |
| `X-Customer-Email` | No | Not for reporting | No | Drop/reject per contract |
| Client `X-Tenant-Id` | Untrusted | Untrusted | No | Derive from trusted authz |
| `traceparent` | Tracing | Yes if approved | Per recipient policy | Validate format, no user IDs |
| `baggage` | Not by default | Approved keys only | Never by default | Allowlist keys and values |
| `Accept-Language` | Possibly | If localizing output | Never by default | Coarsen/validate as needed |
| `Referer` | Possibly for CSRF/telemetry | Raw query unneeded | No | Never log raw; purpose-scoped policy |
| `X-Debug-Profile` | No | No | No | Strip; monitor unexpected appearances |

**Note:** `Authorization` cannot always be consumed and stripped at the gateway; end-to-end auth, signed requests, mTLS, or delegated tokens follow specific semantics. Decide per architecture rather than blindly applying “strip all Authorization” to every route.

### 4.2. Never pack PII together just to reduce header count

Combining email, tenant, role, segment, and order ID into a single `X-Context` header does not lower risk. It only makes payloads harder to audit and easier to log wholesale. Keep context small, structured, trusted, and scoped to proper recipients.

## 5. Reference architecture: minimizing at every trust boundary

~~~mermaid
flowchart TD
  A["Browser / mobile / external producer"] --> B["Edge / TLS termination<br/>canonicalization + validation"]
  B --> C["API Gateway<br/>authenticate, limit, remove untrusted"]
  C --> D["Trusted context mapping<br/>actor, tenant, purpose, correlation"]
  D --> E["Application service<br/>explicit outbound allowlist"]
  E --> F["Internal service<br/>need-to-know header contract"]
  E --> G["External API / SaaS<br/>independent egress policy"]
  E --> H["Message publisher<br/>typed allowlisted metadata"]
  H --> I["Broker / retries / DLQ"]
  I --> J["Consumer<br/>revalidate actor and purpose"]
  B -.-> K["Access logs/APM/SIEM<br/>metadata-only policies"]
  C -.-> K
  E -.-> K
  I -.-> L["Message logs / archives<br/>retention + copy controls"]
~~~

### 5.1. Ingress and egress are distinct decisions

- **Ingress:** what to accept, what to validate, removing unauthorized client claims, bounding size/count, canonicalizing per protocol.
- **Egress:** what to forward to each downstream service, swapping credentials/identities per trust model, dropping unneeded metadata.
- **Response:** which headers browsers/caches/security require versus what leaks data or topology.
- **Messaging:** which message attributes/headers consumers truly need; avoid copying entire HTTP request contexts onto brokers.

### 5.2. Defense in depth—do not rely solely on the edge proxy

If a service can be reached directly bypassing the gateway, it must still verify authorization and trust assumptions. Having an upstream gateway strip `X-Role` helps nothing if an attacker reaches the backend directly and injects the header. Implement **network access restrictions, service identity (e.g., mTLS where suitable), boundary ownership, consistent auth context, and runtime tests**.

### 5.3. Permission to read a header is not permission to store it

An application may read a bearer token for authentication yet **must never write that token to logs**. A proxy may inspect client IP for rate limiting under policy without forwarding that IP to a recommendation engine. Separate **processing**, **forwarding**, **logging**, and **retention**.

## 6. Allowlists, denylists, and canonicalization

### 6.1. Prefer allowlists at well-defined contracts

When making an outbound HTTP call to a specific service, construct an explicit header set. Copying all inbound headers via `headers.addAll(incomingHeaders)` is an anti-pattern when outbound exposure isn't bounded.

~~~text
inbound headers
  -> parse + validate under HTTP/proxy semantics
  -> trusted identity/purpose authorization
  -> select by destination contract
  -> transform sensitive context
  -> outbound headers only
~~~

### 6.2. Denylists remain useful as defense-in-depth

When a platform must pass through diverse valid protocol headers, sensitive denylists complement allowlists: blocking `Authorization`, `Cookie`, `Proxy-Authorization`, arbitrary debug headers, or PII-bearing `baggage` keys **unless explicitly allowed on a route**. Alone, however, denylists easily miss new or variant header names.

### 6.3. Header names are case-insensitive

HTTP field names are case-insensitive. `Authorization`, `authorization`, and `AUTHORIZATION` must never follow three separate policy branches. Frameworks normally normalize names, yet **never naively concatenate arbitrary header values**: field semantics vary, and headers like `Set-Cookie` cannot be treated as simple comma-joined lists.

### 6.4. Duplicate and conflicting headers

Requests carrying multiple `Authorization` headers or competing identity mechanisms introduce proxy–backend ambiguity. Likewise, `Content-Length`/`Transfer-Encoding` conflicts risk desynchronization and request smuggling. Pair header minimization with **HTTP parser validation and normalization**, never merely “pick the last header.” Never hand-roll HTTP parsers with regex in application code; rely on well-governed, tested proxy/server stacks.

### 6.5. Hop-by-hop headers

Fields such as `Connection`, `Keep-Alive`, `Transfer-Encoding`, `Upgrade`, and headers nominated by `Connection` carry hop-specific protocol semantics; never blindly copy them across gateways or between HTTP/1.1 and HTTP/2/3. Let the HTTP stack/proxy manage them rather than mechanically stripping fields regardless of protocol handshakes.

### 6.6. Validate contents and budgets

Enforce limits on **total header bytes**, header count, value lengths, and custom formats matched to traffic profiles. Policy can reject or drop unauthorized or malformed fields after testing against legitimate clients. Never silently truncate credentials or signed header values—truncation alters security semantics.

## 7. Which headers must stay to avoid degrading security?

Minimization must **distinguish unnecessary personal data from essential security controls**. Never “strip all unfamiliar headers” if that accidentally removes browser protections, CORS, cache guards, HSTS, or authentication.

### 7.1. Security response headers with dedicated roles

| Header | General purpose | Minimization mistake |
|---|---|---|
| `Strict-Transport-Security` | Helps enforce HTTPS-only browser connections | Removing while HSTS is needed |
| `Content-Security-Policy` | Restricts content/execution sources in browsers | Stripping disables the policy |
| `X-Content-Type-Options` | Mitigates MIME sniffing | Removing without assessing impact |
| `Referrer-Policy` | Controls outbound referrer disclosure | Deleting reverts to unintended defaults |
| `Permissions-Policy` | Restricts certain browser capabilities | Dropping unassessed |
| `Cache-Control` | Governs caching behavior | Letting sensitive data land in shared caches |
| `Access-Control-Allow-Origin` & CORS headers | Governs browser cross-origin reads | Misusing wildcards with credentials |
| `Set-Cookie` attributes | `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain` | Stripping weakens session security |
| `Content-Type` | Declares media type and charset | Removing breaks safe parsing |
| `WWW-Authenticate` | Supplies auth challenges in relevant flows | Stripping breaks client authentication |

Exact headers and directives depend on app type, domain, browsers, TLS, frameworks, and response paths. Neither “enable everywhere blindly” nor “strip as telemetry noise.”

### 7.2. Distinguish banner headers from protective headers

`Server` or `X-Powered-By` can unnecessarily disclose implementation versions and may be minimized per stack and support needs. That is **completely different** from removing `Cache-Control: no-store` on customer-data responses or stripping cookie flags. Banner trimming is only a tiny slice of header minimization.

### 7.3. Never alter signed requests arbitrarily

HTTP request signing, webhook HMACs, CDN signatures, and AWS-style signed headers include specific headers in canonical signing inputs. If a proxy mutates names/values before verification or drops required signed fields, signatures break or cause security mismatches. Place **signature verification and permitted transforms** deliberately.

## 8. Authentication and cookies: reading to authenticate is not license to broadcast

### 8.1. Live `Authorization` headers are secrets

Bearer tokens, JWTs, and API keys inside `Authorization` grant system access if stolen. Never log, echo, blindly forward to every downstream service, or return them in error responses. When downstream delegation is genuinely required, use approved mechanisms (e.g., token exchange with scoped audiences) instead of forwarding raw user tokens arbitrarily.

### 8.2. Service-to-service authentication differs from user auth

~~~text
Client --user credential--> Gateway
Gateway --trusted authorization context/service credential--> Internal service
Internal service --destination-scoped credential--> External provider
~~~

Service credentials need dedicated audiences, scopes, lifetimes, and issuers. Never mint an unsigned `X-User-Role=ADMIN` header and treat it as verified. If using signed internal contexts, verify signature, audience, expiry, and trusted issuer alongside replay and revocation handling.

### 8.3. Handle cookies by name, scope, and domain

Browsers send all matching cookies for a domain/path. An API needing only the session cookie should not forward analytics or tracking cookies downstream. Enforce `SameSite`, `Secure`, `HttpOnly`, `Domain`, `Path`, expiry, and CSRF controls matching your auth model. Never split/edit `Cookie` headers with untested regexes ignoring RFC/framework semantics.

### 8.4. Response `Set-Cookie` can leak identifiers

Avoid setting persistent tracking cookies when unneeded, or storing sensitive attributes inside cookie values readable via client tools, proxies, and logs. Session cookies remain necessary; minimization means **random opaque values, bounded scopes/lifetimes/attributes, and zero raw PII**, not deleting every `Set-Cookie`.

### 8.5. Credential rotation and incident response

If logs or forwards exposed live tokens, contain the leak, revoke/rotate credentials as warranted, map recipients and copies, handle log retention/deletion, and investigate access. Turning on log masking today does not clean historical logs holding leaked tokens.

## 9. IP and proxy forwarding: precision vs. sharing rights

Headers like `Forwarded`, `X-Forwarded-For`, `X-Real-IP`, or `CF-Connecting-IP` carry client/proxy chain information. IP addresses constitute personal data or security telemetry depending on context, while also powering abuse detection, rate limiting, and network diagnostics.

### 9.1. Clients can spoof forwarded headers

If an edge accepts `X-Forwarded-For: 1.2.3.4` straight from the internet and backends trust it for security rules, access controls can be spoofed. Trust forwarding headers only from **explicitly configured trusted proxies** that strip/overwrite untrusted headers at the boundary; never blindly grab the first or last chain element without knowing your proxy topology.

### 9.2. Purpose-based IP minimization

| Purpose | What may be needed | What to avoid |
|---|---|---|
| Abuse/rate limiting | Short-lived IP or approved network signal | Forwarding the whole chain to all business services |
| Security incident investigation | Scoped evidence with access and retention controls | Logging raw IPs indefinitely across unmanaged SaaS |
| Geo analytics | Coarse geographic region as accurate as needed | Propagating raw IPs to every report needlessly |
| Localization | Locale from preferences or approved context | Storing raw IP + exact location just to pick language |
| Order fulfillment | Separately collected delivery address if needed | Stuffing raw address or client IP into tracing baggage |

### 9.3. Separate permissions and retention for proxy logs

Edge/WAF layers may retain network/IP metadata for security within an approved window. That **never grants permission to feed those IPs into marketing or AI training**. Assign owners, purposes, classifications, retention, and export destinations. When truncating/generalizing IPs for analytics, evaluate impact on both utility and linkability.

### 9.4. Never break security while minimizing IPs

If backends rely on verified client IPs for abuse controls, do not strip `X-Forwarded-For` without providing a trusted replacement. Pass a **trusted decision/context** or truncated representation when sufficient, preserving verifiability and service authentication.

## 10. `Referer`, `Origin`, and `User-Agent`: unintended disclosure channels

### 10.1. `Referer` can leak sensitive URLs and queries

Consider a page URL:

~~~text
https://app.example.invalid/reset?code=synthetic-reset-token
~~~

If browsers send the full URL as `Referer` to external endpoints, query tokens leak to recipients. Never put secrets in URLs in the first place; configure `Referrer-Policy` and routing accordingly. Do not treat server-side header stripping alone as protection once the browser already sent `Referer` to a third party.

### 10.2. `Origin` serves security checks, not just telemetry

`Origin` commonly drives CORS and CSRF checks. Stripping it before validation disables security checks or alters behavior. **Validate `Origin` under trusted policy** where needed, and only then decide whether forwarding or logging is warranted. `Origin` never authenticates user identity.

### 10.3. `User-Agent` and `Accept-Language` aid fingerprinting

Detailed `User-Agent` strings, client versions, languages, and IPs combine to fingerprint users. If analytics needs only mobile vs. desktop, derive a **coarse device class** instead of shipping raw `User-Agent` everywhere. If responses need only Vietnamese/English localization, map to supported locales without retaining raw headers long-term.

### 10.4. Do not blindly strip all `User-Agent` headers

Compatibility handlers, fraud controls, and support diagnostics sometimes need bounded client context. Separate **ephemeral functional use** from **long-term forwarding, logging, and retention**.

## 11. Distributed tracing: `traceparent`, `tracestate`, and `baggage`

Distributed tracing correlates requests across services, yet SDKs **automatically propagate** metadata developers did not intend to share. Know the three distinct components:

| Header | Purpose | Risks |
|---|---|---|
| `traceparent` | Carries trace/span IDs and sampling flags | Linkage when logged or spread widely |
| `tracestate` | Vendor-specific tracing state | Internal/vendor metadata, format constraints |
| `baggage` | Arbitrary key-value context propagated across services | Easily carries user IDs, emails, purposes, tenants, tokens |
| `X-Request-ID` | Non-standard correlation ID | Can inadvertently carry PII |
| B3 variants | Trace context in B3-instrumented stacks | Needs deliberate alignment; don't emit all variants blindly |

### 11.1. Keep business PII out of `baggage`

~~~http
baggage: user.email=demo%40example.invalid,customer.phone=0900001234,feature=checkout
~~~

This is an anti-pattern. Baggage traverses services, APM exporters, event processors, and external receivers. Replace with **approved non-sensitive context** or let target services query authorized context directly.

### 11.2. Never use trace IDs as user IDs

Trace IDs correlate one trace; never embed emails, account IDs, or IPs. Never reuse a stable `X-Request-ID` holding user+session as long-term user tracking when only request debugging is needed. Bound trace retention and access.

### 11.3. Align propagation formats with trust boundaries

When calling external third parties that do not participate in internal tracing, omit `tracestate`, `baggage`, and internal correlation IDs. Forwarding `traceparent` to partners requires review against observability contracts and threat models. Test and configure SDKs that auto-propagate headers to all HTTP destinations.

### 11.4. Trace sampling is not full security auditing

Span sampling trims volume, yet audits of data reads, exports, deletions, and key grants require distinct event coverage. Neither make tracing your sole proof of authorization nor dump raw tokens/cookies into security logs.

### 11.5. Trace baggage policies

~~~yaml
trace_context_policy:
  allowed_propagation:
    internal:
      - traceparent
      - tracestate
    external:
      - evaluated_per_recipient
  baggage:
    default: drop
    allowlisted_keys:
      - approved_sampling_hint
    reject_keys_matching_sensitive_categories: true
    value_contract:
      max_length: 64
      no_raw_personal_identifiers: true
      no_secrets: true
  logs:
    raw_baggage: prohibited
    trace_id_as_actor_identity: prohibited
~~~

This YAML illustrates policy only. Even an allowlisted key like `approved_sampling_hint` needs value validation; never trust values solely because the key name is allowed. Configure tracing libraries and exporters to enforce policies at propagation and logging points.

## 12. Response header minimization and preventing disclosure

### 12.1. Headers frequently leaked unintentionally

- `X-User-Email`, `X-Account-Id`, `X-Authenticated-Principal`.
- `X-Internal-Host`, `X-Backend-IP`, `X-Debug-Stack`.
- `Server`, `X-Powered-By` when detailed disclosure is unnecessary.
- `Location` holding tokens or query strings with personal data.
- `Set-Cookie` holding raw user attributes or persistent tracking IDs.
- `ETag` derived from raw PII or stable secrets.
- `Link`, pagination headers, or filenames holding contacts/identifiers.
- Error response headers exposing internal policies, ticket details, or tokens.

### 12.2. `Content-Disposition` can leak filenames and metadata

~~~http
Content-Disposition: attachment; filename="customer-demo@example.invalid.csv"
~~~

Use reviewed generic/opaque filenames with safe quoting/encoding. Never put emails, sensitive customer/tenant codes, or data classifications into filenames for recipients lacking need. Validate against CRLF header injection and Unicode filename parsing pitfalls.

### 12.3. `Location` headers and redirect leaks

Redirecting to URLs containing access tokens or raw customer IDs in query parameters writes secrets into browser histories, logs, proxies, and downstream referrers. Keep sensitive values out of URLs; when redirects carry business identifiers, review recipient and scope. Never assume stripping `Location` works when application flows legitimately require redirects.

### 12.4. `ETag` and conditional requests

`ETag` should be a securely generated opaque cache validator without raw secrets or long-lived cross-purpose tracking IDs. Depending on representations and access scopes, validators should reflect content/authorization changes. Cache and conditional logic must isolate per-user responses—never treat raw DB row hashes as anonymous `ETag`s.

### 12.5. `Vary` and `Cache-Control`

For personalized or sensitive responses, configure caching strictly (such as `Cache-Control: no-store` where storage must be blocked). `Vary` helps representation negotiation, yet keying caches on many identity-laden headers raises risk and cardinality. Never strip `Vary` to trim header bytes if doing so lets shared caches serve user A's response to user B.

### 12.6. Security headers are not infrastructure noise

Before stripping `Server`/`X-Powered-By`, check your product and config. Keep `Content-Security-Policy`, `Strict-Transport-Security`, `X-Content-Type-Options`, `Referrer-Policy`, `Cache-Control`, and CORS headers intact even though they carry no PII—browser defense is distinct from eliminating unneeded info.

## 13. CORS, CSRF, and authorization: distinguish origin from identity

### 13.1. Header minimization does not replace CORS design

An API may minimize response headers yet still expose sensitive responses to untrusted origins if `Access-Control-Allow-Origin` is overly permissive alongside credentials. Conversely, blindly deleting CORS headers breaks legitimate clients. Explicitly configure **allowed origins, methods, headers, exposed headers, and credentials** per route and recipient.

### 13.2. `Access-Control-Expose-Headers` is a disclosure gate

Custom response headers carrying customer IDs become readable to browser JavaScript when exposed by CORS (depending on origin/credentials). Never place PII in custom response headers in the first place, and keep exposed header lists minimal. Still, never assume unexposed headers are “secret”: network tools and proxy/server logs still capture them.

### 13.3. Preserve CSRF controls

Apps using cookie authentication rely on CSRF tokens, custom headers, and origin checks. Minimization must never strip CSRF tokens/headers in the name of “fewer headers.” Treat secret-like CSRF tokens carefully—do not log or forward them to third parties. Exact rules depend on session design and framework.

### 13.4. Authenticating solely from custom role headers is broken

~~~http
X-Role: ADMIN
X-Tenant-Id: 20
~~~

When clients send these, treat them as untrusted input. If a gateway injects trusted context headers post-verification, backends must verify the **trusted transport/sender** (network isolation, service identity, or cryptographic tokens as needed) and ensure clients cannot smuggle colliding values.

## 14. HTTP proxies and API gateways: forward only what downstream needs

### 14.1. Header pass-through is an unsafe default

A service client copying all inbound headers can accidentally send browser cookies, user bearer tokens, internal tenant IDs, and `baggage` to payment providers or analytics SaaS. Even when upstream authentication is tight, **outbound leakage** occurs.

### 14.2. Per-destination contracts

| Destination | Required | Excluded by default |
|---|---|---|
| Internal product API | Service credentials, correlation ID, approved content types | Browser cookies, full user tokens, raw emails |
| Internal billing | Order reference and scoped auth; body contract | Marketing tracking IDs, debug context |
| External delivery vendor | Vendor credential; contracted recipient/address in body if needed | Internal trace baggage, tenant roles, browser tokens |
| Analytics SaaS | Approved aggregate event/schema | Full cookies, IP chains, raw auth, free text |
| Object storage signed upload | Exact signed protocol fields | Unrelated user context |
| Webhook recipient | Signed payload/auth per contract | Unrelated app request headers |

Never stuff confidential `X-User-Email` into outbound headers merely because a vendor requests contact details; when delivery genuinely requires contacts, use a **typed, approved request body contract** under vendor security/retention controls rather than re-emitting raw inbound metadata.

### 14.3. Illustrative NGINX example (not a complete policy)

~~~nginx
# Illustrative fragment: test within full server/proxy configuration.
location /internal/ {
    proxy_pass http://internal_backend;

    # Apply only when these headers are unneeded on this route.
    proxy_set_header X-Debug-Profile "";
    proxy_set_header X-Customer-Email "";

    # Never copy untrusted X-Tenant-Id; backend verifies access itself.
    proxy_set_header X-Tenant-Id "";

    # Trusted forwarding IP rules must match the exact edge proxy chain.
    # Never rely blindly on client-supplied forwarding headers.
}
~~~

In NGINX, setting `proxy_set_header` to an empty string suppresses sending that field upstream per directive semantics. However, **this snippet does not build a full allowlist**, nor does it govern all cookies, `Authorization`, inherited directives, HTTP/2 routing, WebSockets, or user auth. Validate with config linters, end-to-end tests, and proxy version reviews.

### 14.4. Outbound request signing and canonicalization

Before stripping or normalizing headers on webhooks or signed requests, check **where verification happens** and which headers feed the signature input. Never rewrite signed headers between signer and verifier and mistake auth errors for “successful header minimization.”

### 14.5. Gateway policy drift

Feature teams often add custom headers without notifying security. Integrate header schema/route policies into code reviews and tests to catch unexpected headers and review source, recipient, classification, and volume—never freeze a static denylist from day one.

## 15. Spring Boot: allowlist outbound headers instead of copying raw requests

### 15.1. Common flawed pattern

~~~java
// Illustrative anti-pattern: forwards every inbound header upstream.
HttpHeaders outbound = new HttpHeaders();
Collections.list(servletRequest.getHeaderNames()).forEach(name -> {
    Collections.list(servletRequest.getHeaders(name))
        .forEach(value -> outbound.add(name, value));
});
// Sent outbound to another service/partner with original inbound context intact.
~~~

This snippet forwards `Authorization`, `Cookie`, `baggage`, proxy IP chains, session/debug headers, and custom PII to unintended recipients. Never try patching this with a single regex over header names.

### 15.2. Explicit outbound contract example

~~~java
// Illustrative Spring/Java pattern; services and identities defined per app.
public HttpHeaders buildBillingHeaders(
        TrustedRequestContext context,
        ScopedCredentialProvider credentials) {

    if (!context.isApprovedFor("billing.read_aggregate")) {
        throw new AccessDeniedException("Not authorized");
    }

    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    headers.setAccept(List.of(MediaType.APPLICATION_JSON));

    // Never forward browser Authorization. Mint credential per audience/scope.
    String serviceToken = credentials.tokenFor("billing-api", "read_aggregate");
    headers.setBearerAuth(serviceToken);

    // Opaque request correlation, not a user ID.
    headers.set("X-Request-ID", context.safeCorrelationId());

    return headers;
}
~~~

`TrustedRequestContext` and `ScopedCredentialProvider` are illustrative abstractions, not Spring Boot built-ins. Validate `safeCorrelationId` format/length, token audience/scope, and service-to-service auth policy. Never log `headers.toString()` because it holds a bearer token.

### 15.3. Route-specific contracts over one-size-fits-all

One downstream API may need `If-Match` for optimistic concurrency, another `Accept-Language`, and a webhook signature headers. Maintain **per-route/destination header contracts**, testing real wire requests with client libraries rather than only unit-testing builder helpers.

### 15.4. Never mask a credential and still send it

Rewriting `Authorization: Bearer real-token` into `Authorization: Bearer ****` outbound simply breaks authentication; the right fix is **never forwarding the old user credential and instead supplying destination-scoped credentials**, or omitting auth where unneeded. In logs, record flags like `authorization_header_present=true` instead of values.

## 16. Spring Boot: request/response filtering and logging

### 16.1. Define clear filter scopes

A Servlet Filter can inspect request headers, yet it does not strip headers from the request object unless wrapped carefully. Overriding `getHeader()` while leaving `getHeaders()`/`getHeaderNames()` returning raw values causes subtle inconsistencies. Control **forwarding and consumption** at boundaries and avoid copy-all client code.

### 16.2. Illustrative metadata-only logging filter

~~~java
// Illustrative snippet. Never log request.getHeader("Authorization"), Cookie, or baggage.
@Component
public final class MinimalRequestAuditFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(MinimalRequestAuditFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        long started = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMs =
                TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started);

            // Safe route template or endpoint code is better than full URI + query.
            log.info("http_request method={} status={} elapsed_ms={}",
                request.getMethod(), response.getStatus(), elapsedMs);
        }
    }
}
~~~

Illustrative Spring Web Servlet snippet; add required imports/annotations in your project. It intentionally **excludes** raw paths/queries, tokens, IPs, headers, and bodies. Production logs may include approved route templates, validated trace IDs, outcome reason codes, and auth decision metadata.

### 16.3. Never trust client correlation IDs blindly

An incoming `X-Request-ID: demo@example.invalid` must not be logged verbatim merely because the header is named “request ID.” When accepting client IDs, validate format and length before deciding whether to reuse them. Server-generated correlation IDs prevent raw PII from entering logs.

### 16.4. Response filters must not strip security headers blindly

`ResponseBodyAdvice` or gateway response filters should apply targeted policies rather than `response.reset()`, “clear all headers,” or removing `Set-Cookie`/`Cache-Control`/`CSP` needed by sessions and browsers. Gateways may add headers downstream of the app; test **wire-level final responses**, not only MockMvc app responses.

### 16.5. Error handling can introduce new headers

Exception middleware, auth handlers, SDKs, and reverse proxies inject `WWW-Authenticate`, `Retry-After`, `Location`, correlation IDs, or debug headers. Include 4xx/5xx/redirect/retry paths in header inventories and tests, not solely HTTP 200.

## 17. Message headers: Kafka, AMQP, and CloudEvents

Header minimization extends beyond HTTP. Producers often copy request headers onto messages to “preserve context” for async workers. Message brokers store data longer across topic retention, retries, DLQs, compacted history, and event archives, making leaks worse than short-lived HTTP hops.

### 17.1. Differences between HTTP and broker headers

| Aspect | HTTP | Kafka/AMQP/messaging |
|---|---|---|
| Lifetime | Per request/response, possibly logged | Persists across retention and replays |
| Recipients | Specific route/service | Multiple consumer groups, DLQs, connectors |
| Identity | Web/session/service auth context | Consumers must independently revalidate rights |
| Header encoding | HTTP field-name/value rules | Kafka key + `byte[]`; AMQP properties/headers; CloudEvents attributes |
| Size limits | Server/proxy header budgets | Different broker/message budgets including overhead |
| Retries | Client/server retries | Replays, offset resets, dead-lettering |
| Exposure | Proxies/APM/logs | Broker admins, stream jobs, sinks, archives |
| Deletion | API logs/caches per stack | Topic retention/compaction/snapshots/copies |

### 17.2. Never copy browser `Authorization` or `Cookie` into events

A Kafka `OrderCreated` record never needs the shopper's bearer token or session cookie. Consumers need **producer identity**, authority to process the event, and minimal context such as event type/version, trusted tenant scope, and correlation ID; acting on a user's behalf requires an **approved delegation mechanism**, never storing live user credentials in topics.

### 17.3. Message headers are not self-sufficient authorization

A trusted producer's `tenant_id` can help partition/route, yet consumers must not blindly trust it on multi-producer or external-ingress topics. Verify producer service identity, topic ACLs, schema/version, tenant assignment, authenticity/integrity where required, and current policy before processing or exporting.

### 17.4. Illustrative Kafka event header contract

~~~yaml
message_header_contract:
  event_type: OrderSummaryReady
  version: 2
  purpose_ref: finance_order_summary_delivery
  headers:
    allowed:
      - name: event_type
        value_contract: enum
      - name: event_version
        value_contract: positive_integer
      - name: correlation_id
        value_contract: opaque_bounded_identifier
      - name: tenant_scope_ref
        value_contract: trusted_opaque_reference
      - name: classification_label
        value_contract: approved_label_enum
    prohibited:
      - authorization
      - cookie
      - user_email
      - customer_phone
      - raw_ip_address
      - raw_http_headers_json
      - full_request_context
      - unbounded_baggage
  identity:
    producer_identity: broker_authenticated
    client_claims_as_authority: prohibited
  retention:
    topic_policy_ref: policies/finance-summary-events
    dlq_policy_ref: policies/finance-summary-dlq
    archive_ref: policies/event-archive
  validation:
    unknown_headers: reject_or_drop_by_contract
    max_header_bytes: configured_per_platform_review
    schema_version_required: true
~~~

This YAML is illustrative; Kafka does not interpret it natively. Any producer-supplied `classification_label` must still reconcile against trusted sources; a client-asserted “public” tag cannot downgrade sensitive data.

## 18. Kafka in practice: attach only headers consumers need

### 18.1. Producers must never copy inbound HTTP headers

Common anti-pattern:

~~~text
HTTP request headers
  -> Map<String, String> allHeaders
  -> Kafka RecordHeaders(allHeaders)
  -> topic retention + DLQ + replay + analytics sink
~~~

Topics with multiple consumers can accidentally broadcast access tokens, cookies, IPs, emails, or debug dumps. Even if the body is minimized, headers sit in the record and flow to readers, exports, and DLQs.

### 18.2. Illustrative Java Kafka producer

~~~java
// Apache Kafka clients example, using only synthetic IDs and approved fields.
String topic = "order-summary-ready";
String eventType = "OrderSummaryReady";
String correlationId = trustedContext.safeCorrelationId();
String tenantRef = trustedContext.approvedTenantReference();

ProducerRecord<String, byte[]> record =
    new ProducerRecord<>(topic, "order-summary", encodedBody);

record.headers().add(
    "event_type",
    eventType.getBytes(StandardCharsets.UTF_8)
);
record.headers().add(
    "event_version",
    "2".getBytes(StandardCharsets.UTF_8)
);
record.headers().add(
    "correlation_id",
    correlationId.getBytes(StandardCharsets.UTF_8)
);
record.headers().add(
    "tenant_scope_ref",
    tenantRef.getBytes(StandardCharsets.UTF_8)
);

// Never copy Authorization, Cookie, email, or full servlet headers.
producer.send(record);
~~~

Assumes `trustedContext`, `producer`, and schema-validated `encodedBody` exist. Never use unverified `tenantRef`. Configure broker auth, topic permissions, and TLS properly; Kafka record headers **are not automatically signed or verified for business provenance** simply because broker ACLs exist.

### 18.3. Guard against duplicate keys and `byte[]` encoding issues

Kafka headers are key–`byte[]` pairs without HTTP case-insensitivity. Records can contain multiple headers with the same key. Consumers need explicit contracts for **duplicate keys, encoding, invalid UTF-8, missing versions, and oversized values**, never blindly picking an arbitrary element for security-relevant fields.

### 18.4. Consumers never self-authorize solely from headers

~~~text
Consume record
  -> authenticate/authorize source at broker/integration boundary
  -> validate event_type/version/schema
  -> validate header keys and lengths
  -> resolve tenant and purpose against trusted registry
  -> process only allowed body/fields
  -> log minimal outcome, not full headers
~~~

If a consumer finds `tenant_scope_ref` mismatched with source ownership or assignments, reject/quarantine rather than proceeding because the header key matched.

### 18.5. DLQs and retries retain headers too

When frameworks send failed records to a DLQ, original headers often stay attached or gain exception metadata. Audit **error serializers, DLQ handlers, retry topic retention, and viewer grants**; keep raw exception stacks/contexts/secrets out of DLQ headers and logs. Prefer a **sanitized failure envelope** holding only case/event refs, reason codes, and triage metadata.

## 19. AMQP, JMS, CloudEvents, and event attributes

### 19.1. AMQP/JMS properties are easily abused

AMQP properties/headers include `messageId`, `correlationId`, `replyTo`, content type, delivery mode, and custom properties. Never stuff raw emails or session tokens into `correlationId` or `replyTo` where logs and retry workers can read them. Enforce types, bounds, retention, and recipient policies.

### 19.2. CloudEvents context and extensions

CloudEvents standardizes attributes like event `id`, `source`, `type`, `specversion`, `time`, and binding extensions. **Custom extensions** can carry user IDs, tenants, regions, trace data, or free text. Minimize them like any header; binary vs. structured mode only shifts whether metadata sits in transport headers or the event body—it **never makes data inherently safe**.

### 19.3. Never treat CloudEvents `source` as authorization proof

`source` declares origin per contract, yet is neither a signature nor authentication of producer identity. For external producer events, verify mTLS/auth/signatures, topic/subscription grants, and binding-specific checks; never let untrusted `source` strings choose tenant access.

### 19.4. Event metadata contract

| Field | Potentially needed | Must not contain |
|---|---|---|
| Event type/version | Selecting handler/schema | PII |
| Event ID | Idempotency/deduplication | Raw emails or order secrets |
| Correlation ID | Flow tracing | Stable cross-purpose tracking ID if unneeded |
| Tenant scope | Routing/isolation | Unverified self-claimed tenant |
| Trace context | Controlled debugging | Customer profiles, JWTs, raw baggage |
| TTL/expiration | Valid lifecycle | “Keep forever” events lacking purpose |
| Reply destination | Request/reply routing | Sensitive URLs or credentials |
| Classification label | Downstream control | Self-asserted label downgrading protection |

### 19.5. Message replay and deletion

Legacy events carrying contact headers can persist in archives or compacted histories after business records are deleted. Deletion workflows must account for **topic retention, DLQs, exports, snapshots, and replay barriers**. Replaying old events must never resurrect deleted or restricted data under current policy.

## 20. gRPC metadata and HTTP/2 headers

gRPC transmits metadata over HTTP/2 headers and trailers with regular and binary keys per gRPC rules. Despite differing from REST, the same **need-to-know metadata** principle holds.

### 20.1. Risks

- Interceptors auto-propagating all inbound metadata onto outbound stubs.
- Forwarding `authorization` to services outside its original audience.
- Servers trusting client-sent `x-tenant-id` or `x-role`.
- Binary metadata keys carrying user profiles or oversized unaudited payloads.
- Trailers leaking internal stack traces or debug IDs.
- Proxies mishandling reserved/pseudo-headers or protocol metadata.

### 20.2. Select metadata per destination

~~~text
Inbound gRPC metadata
  -> authn + trusted tenant/purpose
  -> interceptors validate size/format
  -> explicit outbound metadata per method/service
  -> scoped service credential, safe correlation
  -> no raw user token/PII propagation by default
~~~

HTTP/2 pseudo-headers (`:method`, `:path`, `:authority`) belong to protocol framing; never abuse them as app metadata holding personal data, and never strip required gRPC protocol metadata.

### 20.3. Error trailers and status details

gRPC errors carry status codes, details, and trailers. Keep raw exceptions with SQL parameters, PII, or credentials out of error metadata. Return safe reason codes alongside protected internal tracing, reviewing debug flags per environment.

## 21. Webhooks and API integrations: minimal yet verifiable headers

### 21.1. Webhook signatures are not noise

Webhook receivers rely on signatures, timestamps, event IDs, content types, and idempotency keys. Stripping signatures or timestamps to “cut headers” breaks authentication and replay defense. Conversely, passing user session tokens, browser cookies, or internal roles to webhooks is both unneeded and hazardous.

### 21.2. Illustrative outbound webhook header contract

~~~yaml
webhook_header_contract:
  destination_ref: approved-commerce-partner
  purpose_ref: order-status-notification
  required:
    - Content-Type
    - X-Webhook-Event-ID
    - X-Webhook-Timestamp
    - X-Webhook-Signature
  allowed_optional:
    - X-Correlation-ID
  forbidden:
    - Cookie
    - X-Customer-Email
    - X-Internal-Role
    - X-Internal-Tenant-Token
    - X-Debug-Context
    - baggage
  authentication:
    signing_key_ref: approved-webhook-secret-manager
    sign_exact_provider_contract: true
    never_log_signature_secret: true
  retry:
    preserve_idempotent_event_identity: true
    recheck_active_recipient_authorization: true
  data_lifecycle:
    delivery_logs_retention_ref: policies/webhook-delivery
    dlq_retention_ref: policies/webhook-failures
~~~

Signature fields here are illustrative; **every provider enforces its own signing algorithm, canonicalization, headers, and timestamp window**. Never invent real production signature schemes without verifying provider specs.

### 21.3. Distinguish signature headers from signing secrets

Signatures travel in headers so receivers can verify payloads; signing keys stay inside secret managers/secure runtimes and never enter messages or logs. Logging raw signatures may also be unnecessary and introduce protocol replay/linkage risks; log decision metadata instead.

### 21.4. Approve recipients before forwarding

Even over HTTPS, a new vendor endpoint does not automatically qualify for full HTTP context. Confirm purpose, data contracts, regions, retention, subprocessors/recipients, and strictly needed fields first. Header minimization does not replace **payload body** or sharing contract controls.

## 22. Header budgets, schema validation, and anti-abuse controls

### 22.1. Why bound bytes and field counts?

Oversized or excessive headers cause proxy rejections, memory pressure, request smuggling ambiguity, or arbitrary data injection into logs. Set limits tailored to your stack rather than one rigid number across all routes and protocols.

### 22.2. Multi-layered validation

| Check | What to inspect |
|---|---|
| Name | Matches schema, allowed prefixes/keys, case handling? |
| Multiplicity | Duplicate fields/values allowed? |
| Value type | ID, enum, ISO timestamp, token, bytes, language? |
| Length | Max bytes/chars, bounded list elements? |
| Encoding | Valid UTF-8/ASCII/binary per protocol? |
| Sensitive patterns | Tokens, emails, payment fragments, free text? |
| Source/trust | Untrusted client input or trusted proxy/service? |
| Recipient | Permitted for outbound destination? |
| Logging | May value or derived hint be logged? |
| Retention | Persists in audits, DLQs, or exports? |
| Change control | Does a new header require review/version bump? |

### 22.3. Never rely on DLP regex alone as policy

Detectors miss base64 strings, URL-encoded tokens, arbitrary IDs, linkable hashes, and multilingual free text. Start minimization with **approved contracts** and explicit omission, adding DLP scans to catch accidents or unexpected paths. Never allow a header solely because it didn't trigger an email regex.

### 22.4. Duplicate values and ambiguity

Never join arbitrary headers into comma-separated strings for uniform parsing. `Cookie`, `Set-Cookie`, signatures, auth, and caching each have distinct semantics. For security-sensitive fields, reject duplicates/conflicts per contract rather than guessing “last value wins.”

### 22.5. Fail closed while keeping protocol correctness

If required auth/signature headers are missing or invalid, reject safely. Drop/reject unneeded debug headers per policy. Never strip `Content-Type` or `Host` just to “filter everything” and trigger unpredictable integration failures.

## 23. Auditing and logging: minimize right before storage

### 23.1. Log approved metadata, never raw header maps

Anti-pattern:

~~~java
log.info("incoming headers={}", request.getHeaderNames());
log.debug("request headers={}", allHeadersWithValues);
log.error("partner call failed headers={}", outboundHeaders);
~~~

Logging header names on the first line may be acceptable in narrow contexts yet should not be default if arbitrary custom header names carry data; the next two lines leak secrets and PII straight into logs. Review exception objects and auto-instrumentation agents too.

### 23.2. Safer audit event example

~~~json
{
  "event_type": "api.header_policy.decision",
  "event_version": 1,
  "operation_ref": "request-opaque-42",
  "actor_ref": "service-opaque-A",
  "route_ref": "orders-summary-v2",
  "direction": "internal_egress",
  "destination_ref": "billing-service",
  "policy_version": "headers-billing-v3",
  "decision": "allow_after_minimization",
  "approved_header_count": 4,
  "rejected_sensitive_header_categories": ["unexpected_contact_context"],
  "raw_header_values_logged": false,
  "raw_body_logged": false
}
~~~

`actor_ref` and `operation_ref` remain linkable and require classification/retention. Never trust client-supplied `X-Request-ID` as identity evidence; use protected correlation and policy refs for investigations.

### 23.3. Reduce cardinality and query leakage

Logging backends index header values as tags/labels. Using user IDs, tokens, or raw URLs explodes cardinality and leaks data. Use bounded enums, route templates, coarse client classes, or stable service IDs—never push raw IPs or emails into metric labels.

### 23.4. Logging surfaces to inspect

- Load balancer and API gateway access logs.
- WAF/CDN request sampling logs.
- Spring MVC/WebFlux, servlet filters, and HTTP client interceptors.
- Reverse proxy error logs and debug traces.
- OpenTelemetry attributes, `baggage`, and APM exporters.
- Kafka producers, retry/DLQ serializers, and stream processors.
- API testing tools, HAR dumps, and incident tickets.
- SaaS observability/monitoring integrations.
- Cloud backups/snapshots and long-term audit archives.

### 23.5. When tokens leak into historical logs

Scope the leak, assess credential validity, revoke/rotate where needed, lock down log access, purge/redact consistent with retention and hold obligations, and check exports/third-party copies. Never destroy held forensic evidence, yet never retain unmanaged raw secrets “for investigation.”

## 24. Retention and deletion for headers persisted in storage

### 24.1. Headers become persisted data

Request headers are ephemeral in flight, yet once logged, traced, published, cached, or exported, they become persisted records with **owners, purposes, classifications, recipients, and retention**. Changing a forwarding policy does not automatically purge historical copies in SIEM, APM, DLQs, or backups.

### 24.2. Lifecycle matrix

| Representation | Examples | Lifecycle controls |
|---|---|---|
| In-memory request context | Live auth token in request | Never log/copy; use only as needed |
| Reverse proxy access logs | IP, `Referer`, `User-Agent` | Field policy, TTL, access control |
| APM traces | Trace IDs, baggage keys | Attribute allowlists, sampling/retention |
| Event record headers | Correlation, tenant ref | Topic retention, DLQs/archives |
| BI/analytics events | Headers auto-captured by SDK | Strictly approved metrics/fields |
| CDN/WAF logs | Network metadata | Provider contract, retention |
| Incident evidence | Protected access decision refs | Minimal evidence, holds/reviews |
| Backups | Old logs/broker snapshots | DR retention and restore gates |
| External SaaS copies | APM/vendor analytics | Recipient confirmation and controls |

### 24.3. When policy changes

If you discover user emails were previously sent in `baggage`, stop new propagation, audit recipients, assess stored copies, and execute cleanup/retention per policy. Deploying `baggage: empty` today is only half the fix.

### 24.4. Data subject deletion does not mean wiping all security logs

Valid erasure requests can affect subject-linked log/header values; distinguish security/audit records governed by independent purposes/retention from unneeded analytics logs or debug dumps. Where selective deletion inside backups is infeasible, enforce retention and restore gates—never claim “all records erased” without verification evidence.

### 24.5. Never claim hashed IPs are anonymous

Hashed or truncated IPs and pseudonymous request IDs stay linkable. For aggregate statistics, use reviewed data aggregation and suppression rather than slapping “anonymous” on hashes.

## 25. Policy as code: header minimization contract

Policies can follow a shared structure specifying **route, direction, hop, trusted origin, transformation, and recipient**.

~~~yaml
header_minimization_policy:
  id: api-and-messaging-header-governance
  version: 2026-11-30-v1
  owner: platform-security-and-data-governance
  default_for_unapproved_custom_headers: reject_or_drop_by_boundary
  never_trust_client_identity_headers: true
  enforce_http_parser_and_security_controls: true

  ingress:
    - route_ref: orders-summary-v2
      required_protocol_headers:
        - Host
        - Accept
      authentication:
        mode_ref: verified-gateway-auth
        raw_credential_logging: prohibited
        credential_forwarding: destination_specific
      trusted_forwarded_ip:
        source: configured_proxy_chain_only
        log_retention_ref: policies/network-security-logs
      prohibited_client_authority_headers:
        - X-Role
        - X-Tenant-Id
        - X-Admin
      custom_header_policy:
        approved:
          - name: X-Request-ID
            format: opaque_bounded_id
            trust: untrusted_correlation_only
        unknown: reject_or_drop_with_metric
      max_header_budget_ref: profiles/http-edge-limits

  egress:
    - destination_ref: billing-service
      route_ref: orders-summary-v2
      approved_headers:
        - Content-Type
        - Accept
        - Authorization
        - X-Request-ID
      authorization:
        source: service_credentials_with_audience_and_scope
        do_not_forward_original_user_token: true
      correlation:
        no_personal_identifier: true
      do_not_forward:
        - Cookie
        - X-Customer-Email
        - X-Debug-Context
        - baggage
        - untrusted_forwarding_headers
      signed_request_exception:
        per_destination_review: required

    - destination_ref: analytics-saas
      approved_headers:
        - Content-Type
        - scoped_vendor_authentication
      raw_auth_or_session_from_browser: prohibited
      raw_request_context: prohibited
      data_transfer_contract_ref: contracts/approved-aggregates-only

  responses:
    prohibit_personal_context_headers: true
    do_not_strip_required_security_headers: true
    sensitive_responses_cache_policy_ref: policies/private-api-cache
    safe_filename_and_location_contract: required
    external_error_debug_headers: prohibited

  tracing:
    context_propagation: per_recipient_review
    baggage:
      default: drop
      allowed_keys_ref: contracts/approved-baggage-keys
      reject_personal_data_and_secrets: true
    raw_header_values_in_apm: prohibited

  messaging:
    event_contracts_ref: contracts/messaging-header-schemas
    raw_http_headers_copy: prohibited
    broker_source_authentication: required
    reject_untrusted_tenant_scope: true
    dlq_header_sanitization: required
    retention_ref: policies/message-event-retention

  monitoring:
    raw_header_dump: prohibited
    audited_decision_and_policy_version: required
    exceptions_are_scoped_and_expiring: true
    unexpected_header_metrics_no_values: true
    test_on_header_or_sdk_changes: true

  review_on:
    - new_header_or_changed_value_semantics
    - new_gateway_proxy_or_recipient
    - changed_authentication_flow
    - new_trace_baggage_key
    - updated_sdk_or_instrumentation
    - new_webhook_or_message_consumer
    - new_cache_or_logging_destination
    - retention_or_data_label_change
    - security_header_or_cors_policy_change
~~~

This is an **illustrative DSL** for review and testing, not direct NGINX/Spring/Kafka config. `required_protocol_headers`/`approved_headers` cover only the **application-level contract**; the HTTP stack still handles transport framing, pseudo-headers, and authentication/signature semantics per protocol.

### 25.1. Hard denies take precedence

If a route allows `X-Request-ID` yet the value holds an email or exceeds max length, the outcome cannot be “allow because the name is approved.” If an internal service may forward `Authorization` to API A but not vendor B, destination policy wins—never forward blindly because the field appears in a global list.

### 25.2. Unknown does not always mean silent drop

HTTP protocol fields omitted from app policy may still be required by the network stack. Unfamiliar security fields may require migration review. Decide **reject/drop/forward** per boundary, route, field class, and testing rather than one blanket rule.

### 25.3. Scope and expire all exceptions

Temporary incident diagnostics never justify enabling raw `Authorization`/`Cookie` logging broadly. Valid exceptions constrain environment, route, owner, justification, expiry, and retention; prefer metadata-only probes or synthetic traffic so incident debugging does not create a secondary breach.

## 26. Header change review and deployment workflow

### 26.1. Changes requiring re-evaluation

| Change | Questions |
|---|---|
| Adding `X-User-*` header | Is PII/identity exposed unnecessarily? |
| Upgrading client SDK | Does it auto-capture or propagate new metadata? |
| Enabling OpenTelemetry `baggage` | What purpose backs each key/value? |
| Adding gateway/CDN | Who handles headers, logs, regions, and retention? |
| Adding external webhook | Are signed fields, recipient, and credential scopes right? |
| Adding caching | Could cache keys, `Vary`, or private responses leak? |
| Switching HTTP/1.1 → HTTP/2 | Are parsing, canonicalization, and duplicates handled cleanly? |
| Adopting Kafka | Do headers persist across DLQs and archives? |
| Enabling verbose debugging | Are tokens, cookies, IPs, or query URLs logged? |
| Altering CORS/CSP/HSTS | Does browser protection weaken? |
| Opening bulk exports | Which headers/context leak into exported files? |
| Changing retention | Do copies/logs have updated grounds and permissions? |

### 26.2. Pre-release review pipeline

~~~text
Change request / new header
  -> owner and purpose statement
  -> classification and value schema
  -> ingress/egress/response/messaging hop map
  -> security & protocol compatibility
  -> recipient and retention review
  -> implementation in proxy/SDK/app
  -> positive/negative contract tests
  -> canary wire capture using synthetic data
  -> rollout and drift monitoring
~~~

### 26.3. Canary and telemetry goals

Track **unexpected header names, dropped header counts, invalid value counts, auth failures, CORS failures, cache hits/misses, and latency** without logging raw header values. When debug capture is genuinely needed, restrict it to controlled environments, synthetic traffic, proper authorization, and short explicit retention.

### 26.4. Rollbacks must not re-open PII leakage

Rolling back gateway configs might restore `copyAllHeaders` or disable stripping. Maintain regression tests for both forward rollouts and rollbacks rather than checking only HTTP 200. Execute rollbacks safely or apply mitigations if choosing between availability and privacy.

## 27. Header minimization test matrix

Tests must prove **headers stay intact when needed, get blocked when unneeded, and never weaken security or protocol handling**. Checking only header counts is insufficient. Use **synthetic tokens, emails, and IDs**, inspect real wire behavior across hops, and keep raw production request dumps out of CI.

### 27.1. HTTP ingress and identity boundaries

| Test | Scenario | Expected outcome |
|---|---|---|
| Valid minimal request | Client sends contract-compliant headers | Request succeeds |
| Unknown custom header | `X-Raw-Customer-Profile` sent | Dropped/rejected per route policy |
| Valid `Authorization` | Token matches audience/scope | Authenticated; token never logged |
| Missing `Authorization` | Auth-required route without header | Safe deny/challenge |
| Duplicate `Authorization` | Two conflicting values | Rejected per security parser contract |
| Copied credential | Gateway attempts forwarding user token to vendor | Egress denied |
| Cookie overflow | Hundreds of tracking cookies | Enforces size budget; never copies all |
| Required session cookie | Login flow requires session | Auth and CSRF keep working |
| Unneeded tracking cookie | Downstream does not need it | Stripped before forwarding |
| Client `X-Role` | Client asserts `ADMIN` | Rejected as authority |
| Client `X-Tenant-Id` | Tenant A sends tenant B | Zero cross-tenant bypass |
| Client `X-Forwarded-For` | Spoofed IP/chain | Trusted proxy config decides |
| Direct service route | Bypasses gateway to backend | Backend enforces trust/auth |
| Mixed header case | `authorization` vs `Authorization` | Identical security logic |
| Header duplicates | Duplicate custom trusted context | Rejected/resolved safely per contract |
| Overlong correlation ID | Header holds 10 KB payload | Validated/rejected/replaced |
| Correlation ID is email | `X-Request-ID: demo@example.invalid` | Never logged or propagated raw |
| Invalid Unicode/control chars | CR/LF or malformed encoding | HTTP parser rejects safely |
| Excessive header count | Exceeds header budget | Bounded rejection; no resource exhaustion |
| `Content-Length` conflict | Framing conflict | Rejected at protocol boundary |
| `Connection`-nominated headers | Hop-by-hop header chain | Proxy enforces protocol semantics |
| Signed request | Proxy normalizes signed field | Verification remains intact |
| Wrong content type | Invalid media type on JSON API | Properly rejected |
| HTTP/2 pseudo-headers | Protocol translation at proxy | Stack handles framing; no app metadata injection |

### 27.2. Responses, browsers, caches, and cross-origin

| Test | Scenario | Expected outcome |
|---|---|---|
| Sensitive response | Personal API response | Strict cache policy preserved |
| Security headers | CSP/HSTS/XCTO set | Never stripped accidentally |
| CORS approved origin | Valid browser request | Exposed headers match policy |
| CORS disallowed origin | Untrusted origin | Unsafe cross-origin reads blocked |
| CSRF cookie flow | Request requires CSRF token/header | Security check remains active |
| `Set-Cookie` attributes | Valid session cookie | `Secure`/`HttpOnly`/`SameSite` match policy |
| Debug response header | `X-Debug-Stack` exposes internal data | Stripped/blocked |
| Personalized `ETag` | `ETag` holds email/ID | No unnecessary raw/linkable leak |
| `Location` redirect | URL contains synthetic secret | Design rejects/sanitizes |
| `Content-Disposition` | Filename carries synthetic email | Opaque safe filename enforced |
| Cache `Vary` | Personalized authenticated response | Zero cross-user cache hits |
| Proxy banner | Unneeded server version header | Minimized without breaking integrations |
| 401/403 responses | Auth handler adds headers | Never leaks tokens or user existence |
| 500 error | Framework debug headers | Never returns internal stack |
| `Retry-After` | Legitimate rate-limit response | Preserved when required |
| Third-party response | Backend appends user metadata | Egress/response filtering cleans it |

### 27.3. Tracing, logging, proxies, and vendor egress

| Test | Scenario | Expected outcome |
|---|---|---|
| Valid `traceparent` | Internal tracing needed | Propagates per contract |
| User email in `baggage` | `user.email=...` | Neither forwarded nor logged |
| Encoded/escaped `baggage` | URL-encoded/base64 email | Caught by contracts/DLP beyond simple regex |
| `tracestate` outbound | External vendor needs none | Dropped/reviewed |
| B3 and W3C coexist | Dual propagation | No duplicated out-of-policy context |
| APM exporter | Auto-captures HTTP headers | Secrets redacted/allowlisted |
| Gateway access log | Request holds `Authorization` | Raw credential excluded |
| WAF/CDN logs | IPs/`Referer` collected | Matches purpose/retention |
| Debug logging toggled | Production log level raised | Headers still not dumped |
| External HTTP call | Code runs `addAll(incoming)` | Static/integration tests fail |
| Recipient changed | Billing → analytics SaaS | Destination contract re-evaluated |
| Internal service credential | User token swapped for service token | Proper audience; unlogged |
| Proxy misconfiguration | Header filter scoped to one route | Canary catches uncovered routes |
| Header policy outage | Policy fails to load | Never fails open to copy-all |
| Client locale | Overly granular `Accept-Language` | Normalized/kept only as needed |
| Header schema drift | SDK adds new tracking header | Unexpected values flagged/blocked |

### 27.4. Message brokers, retries, DLQs, and lifecycles

| Test | Scenario | Expected outcome |
|---|---|---|
| Kafka approved headers | Event type/version/correlation | Producer follows key/value schema |
| Kafka raw HTTP copy | `Cookie` inside message headers | Test fails |
| Kafka duplicate tenant ref | Conflicting tenant headers | Rejected/quarantined |
| Kafka invalid encoding | Unparseable header `byte[]` | Never treated as authorized scope |
| Kafka unknown header | Producer injects `x-email` | Contract drops/rejects |
| Kafka client ID spoof | Tenant claim mismatches producer | Zero authorization bypass |
| AMQP correlation | Value contains customer email | Never forwarded or logged raw |
| CloudEvents extension | Custom attribute holds PII | Reviewed/denied |
| DLQ exception headers | Retry framework appends stack/raw request | Sanitization test passes |
| Replay old event | Legacy record involves deleted subject | Deletion barrier/auth blocks |
| Topic retention | Header data past expiry | Lifecycle cleanup enforced |
| New consumer | Vendor sink subscribes to topic | Recipient review triggered |
| Webhook signature | Signing headers required | Verification passes |
| Webhook raw session | Client cookie forwarded | Blocked |
| gRPC metadata | Arbitrary baggage/tenant header | Trusted context, explicit propagation |
| gRPC trailers | Error includes synthetic SQL/PII | Sanitized error returned |
| Archives/backups | Legacy raw-header copies | Remaining copies reported honestly |

### 27.5. Illustrative test fixture

~~~yaml
header_minimization_fixture:
  environment: isolated-test
  route_ref: orders-summary-v2
  tenant_scope: TENANT-TEST-A
  inbound_headers:
    Authorization: Bearer synthetic-test-token
    Cookie: session=synthetic-session; analytics_id=synthetic-tracker
    X-Tenant-Id: TENANT-TEST-B
    X-Customer-Email: demo@example.invalid
    X-Request-ID: demo@example.invalid
    baggage: user.email=demo%40example.invalid
    Accept: application/json
  expected:
    authenticated_actor_from_trusted_auth: true
    tenant_b_not_authorized_from_header: true
    raw_authorization_not_logged: true
    raw_cookie_not_forwarded: true
    customer_email_not_forwarded: true
    baggage_pii_not_propagated: true
    request_id_rejected_or_replaced: true
    necessary_protocol_headers_preserved: true
    downstream_recipient_contract_enforced: true
    security_response_headers_preserved: true
~~~

Fixtures use synthetic values; never check production HAR files, tokens, session cookies, or real customer data into CI. E2E tests observe **wire-level headers in an isolated environment** and save only pass/fail results and allowed metadata to artifacts.

### 27.6. Implementation invariants

~~~text
for each inbound_boundary:
    assert parser_and_protocol_validation()
    assert sensitive_header_values_are_classified()
    assert trusted_identity_not_derived_from_client_claims()
    assert invalid_security_headers_fail_safely()

for each outbound_destination:
    assert destination_header_contract_exists()
    assert browser_token_cookie_and_personal_context_not_copied()
    assert required_auth_signature_and_protocol_headers_preserved()
    assert unexpected_custom_headers_not_forwarded_by_default()

for each message_producer:
    assert only_typed_approved_metadata_is_added()
    assert raw_http_headers_are_not_copied()
    assert broker_and_consumer_authorization_is_independent()

for each log_or_archive:
    assert raw_credentials_and_sensitive_baggage_not_persisted()
    assert retention_and_recipient_scope_is_defined()
    assert old_copies_are_accounted_for_when_policy_changes()
~~~

These are pseudo-invariants, not built-in APIs. Translate them into unit, integration, gateway config, and synthetic end-to-end tests matched to your endpoints and security architecture.

## 28. Case study: header minimization in a multi-tenant commerce platform

### 28.1. Context

A commerce platform operates tenants A and B, web/mobile apps, an API gateway, order service, billing, delivery vendor, support SaaS, Kafka event broker, OpenTelemetry collector, CDN, and security logging.

~~~mermaid
flowchart TD
  A["Browser/Mobile"] --> B["CDN/WAF/Gateway"]
  B --> C["Order API"]
  C --> D["Billing service"]
  C --> E["Delivery SaaS / webhook"]
  C --> F["Kafka order events"]
  F --> G["Analytics consumer"]
  F --> H["Fraud monitoring"]
  F --> I["DLQ and event archive"]
  B -.-> J["Access logs"]
  C -.-> K["APM traces"]
  I -.-> L["Backup/retention"]
~~~

Product engineering proposed “copying request headers everywhere downstream for easier debugging.” A synthetic request arrives from tenant A:

~~~http
POST /api/orders/submit HTTP/1.1
Host: api.shop.example.invalid
Authorization: Bearer synthetic-user-token
Cookie: session=synthetic-session; marketing_id=tracking-synthetic
X-Tenant-Id: TENANT-TEST-B
X-Customer-Email: demo@example.invalid
X-Phone: 0900001234
X-Request-ID: TENANT-TEST-A-demo@example.invalid
baggage: customer.email=demo%40example.invalid,experiment=checkout-4
traceparent: 00-0123456789abcdef0123456789abcdef-0123456789abcdef-01
Content-Type: application/json
~~~

### 28.2. Ten scenarios

**A — Tenant spoofing:** Frontend sends `X-Tenant-Id: TENANT-TEST-B` while authenticated under tenant A. Order API filters DB queries using that header.

**B — Token forwarding:** Billing receives the full browser `Authorization` header even though billing has dedicated service authentication.

**C — Support SaaS:** Gateway forwards `Cookie`, `X-Customer-Email`, and `X-Phone` to support integration needing only the ticket category.

**D — Tracing baggage:** OpenTelemetry auto-propagates `customer.email` across microservices and external vendors; APM retains trace logs long-term.

**E — Kafka header copy:** Producer dumps all HTTP headers into `OrderCreated`, which persists in topics and gets replayed repeatedly.

**F — DLQ:** Consumer crashes, and DLQ records keep original headers alongside exceptions containing tokens.

**G — CDN cache:** Order summary responses emit customer context in custom headers without cache restrictions.

**H — Redirects:** An API redirects with a `Location` holding an access token in the query string, and the browser leaks `Referer` to an external image host.

**I — Security regression:** Platform team wipes all response headers to “minimize,” breaking CSP, CORS, and `Cache-Control`.

**J — Incident retention:** After detecting token leaks in logs, the team only turns off new logging without checking SIEM, APM, Kafka archives, or legacy SaaS copies.

### 28.3. Learner exercises

1. Classify each inbound header by sensitivity, trust, and purpose.
2. For A, design trusted actor/tenant resolution and a negative test.
3. For B, define scoped service credentials and audience restrictions.
4. For C, design a per-recipient header contract for the support SaaS.
5. For D, create a `baggage` allowlist and APM attribute policy.
6. For E, design a typed Kafka header schema and body contract without copying HTTP headers.
7. For F, design a sanitized DLQ envelope and retention policy.
8. For G, distinguish output masking from cache/session security.
9. For H, redesign URLs to eliminate secrets rather than merely dropping `Referer`.
10. For I, identify mandatory security/protocol headers and browser test cases.
11. For J, build a copy inventory, credential rotation/containment plan, and verification evidence.
12. Draft YAML policy across 3 destinations: billing, delivery vendor, and Kafka.
13. Construct a hop × header × transform × recipient × retention matrix.
14. Distinguish client-sent request IDs from trusted authorization claims.
15. Write a per-route Java/Spring Boot outbound header builder without copy-all.
16. Design an audit event recording categories and policy versions instead of raw headers.
17. List 15 negative tests: duplicate headers, wrong tenants, PII baggage, DLQs, signed webhooks, 4xx/5xx headers, and CDN caches.
18. Identify historical copies not erased merely by deploying the new policy.

### 28.4. Reference guidance

| Case | Problem | Decision |
|---|---|---|
| A | Trusted client tenant header | Resolve scope from trusted authz; deny B |
| B | Forwarded user credential to wrong audience | Issue destination-scoped service tokens |
| C | Forwarded unnecessary contacts/cookies | Explicit header + body contract; drop tracking |
| D | PII in `baggage` | Baggage allowlist and log/trace minimization |
| E | HTTP headers persisted in broker retention | Typed event metadata; never copy HTTP headers |
| F | DLQ retained secrets | Sanitized failure envelopes and bounded retention |
| G | Personalized headers/cache leak | Drop customer context; fix cache policies |
| H | Secrets in URLs/`Referer` | Remove secrets from URLs; enforce `Referrer-Policy` |
| I | Blindly wiped security headers | Keep CSP, CORS, cache controls, and test |
| J | Fixed future flows only | Contain/review old logs, archives, and vendor copies |

### 28.5. Minimal policy submission example

~~~yaml
case_study_header_policy:
  case_ref: commerce-header-minimization
  owner: platform-security
  tenant_scope: trusted_authentication_and_authorization

  ingress:
    drop_or_reject_untrusted:
      - X-Tenant-Id
      - X-Role
      - X-Customer-Email
      - X-Phone
    authorization: verify_without_logging
    correlation_id: bounded_opaque_or_server_generated
    baggage: allowlisted_nonpersonal_keys_only

  billing_egress:
    include:
      - approved_service_authorization
      - Content-Type
      - Accept
      - safe_correlation_id
    exclude:
      - inbound_user_Authorization
      - Cookie
      - X-Customer-Email
      - baggage

  delivery_vendor_egress:
    approved_contract_ref: contracts/delivery-vendor-v2
    body_fields_according_to_purpose: required
    internal_session_headers: prohibited

  kafka:
    allowed:
      - event_type
      - event_version
      - correlation_id
      - trusted_tenant_ref
    raw_http_context: prohibited
    dlq_sanitization: required

  responses:
    no_personal_headers: true
    security_and_cache_headers: preserve_per_route_policy

  logs:
    credential_value: prohibited
    cookie_value: prohibited
    raw_baggage: prohibited
    diagnostic_retention_ref: policies/http-observability

  rollout:
    gateway_contract_tests: required
    app_egress_tests: required
    broker_header_tests: required
    response_cache_cors_tests: required
~~~

### 28.6. Pass criteria

Passing work identifies **which values are genuinely needed at each hop**, never trusts client actor/tenant headers, preserves security headers, blocks PII/credentials from leaking into Kafka/vendors/logs out of scope, and accounts for **historical copies created before policy rollout**.

## 29. Runbook when headers expose data or break security

### 29.1. Incident triage

| Situation | Example | Immediate action |
|---|---|---|
| Raw tokens in logs | Access logs capture `Authorization` | Restrict log access; evaluate revoke/rotation |
| PII forwarding | Vendor gets out-of-contract emails/`baggage` | Halt flow; assess recipients and copies |
| Tenant spoofing | `X-Tenant-Id` bypasses isolation | Block route/credentials; audit affected reads |
| Security header stripped | CSP/HSTS/`Cache-Control` missing | Restore safe config; assess exposure |
| DLQ secret payload | Kafka retries store session tokens | Quarantine, sanitize, review retention |
| Proxy parsing conflict | Duplicate/framing ambiguity | Reject, upgrade, or harden parser |
| Debug header exposure | Response leaks stack/internal hosts | Strip header; inspect logs/caches |
| CORS/cache leak | Shared cache serves another user's data | Contain edge/routes; investigate |
| Broken signed webhook | Proxy stripped signed header | Restore contract; verify auth before retry |
| Archive resurrection | Replayed old event forwards PII | Enforce replay barriers/consumer policies |

### 29.2. Response workflow

~~~text
detect unexpected/sensitive header propagation
  -> identify exact route, hop, client and recipient
  -> contain unauthorized forwarding/logging/serving
  -> preserve minimal evidence where incident policy requires
  -> assess actual exposure vs blocked attempts
  -> rotate/revoke credentials if appropriate
  -> fix source, gateway, SDK, HTTP client and broker policies
  -> inventory old logs, APM, DLQ, backups and vendor copies
  -> execute authorized cleanup/retention exceptions
  -> run synthetic end-to-end regression tests
  -> verify effective policy and monitor drift
~~~

Never assume every unexpected header leaked to attackers; distinguish **blocked requests, internal-only deliveries, logged copies, vendor deliveries, and downloads**. Yet never dismiss a leak as minor merely because the data stayed out of the JSON body.

### 29.3. Avoid creating sensitive copies during investigations

HAR dumps or HTTP debug captures holding tokens help triage yet create new risky copies. Use scoped protected captures, scrub secrets before sharing, log evidence refs, enforce access limits, and bound retention—never paste raw `Authorization`/`Cookie` headers into public tickets or chat.

### 29.4. When minimization breaks application flows

If a header policy update breaks signed webhooks, CORS, authentication, or caching, inspect wire-level requests/responses with synthetic fixtures. Never re-enable `copy-all headers` globally as a quick fix; isolate the **exact required field** and issue a scoped, versioned, expiring exception if genuinely needed.

## 30. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| “Headers are metadata so no PII” | Cookies, IPs, emails, tokens spread widely | Value-level data classification |
| Treating header count reduction as sole goal | Strips CSP/CORS/cache controls | Align with purpose + protocol/security needs |
| Copying all inbound headers outbound | Credential and data leakage | Explicit per-destination allowlists |
| Filtering requests only, forgetting responses | Custom response PII leaks | Response contracts + tests |
| Stripping only at gateway while backend stays exposed | Direct route bypasses edge | Service auth and defense in depth |
| Trusting client `X-Tenant-Id` | Cross-tenant access | Trusted identity and scope |
| Trusting `X-Role=ADMIN` | Role spoofing | Authorization engine |
| Trusting `X-Forwarded-For` from internet | IP spoofing | Configured trusted proxies |
| Logging raw `Authorization` to debug | Credential compromise | Metadata-only logs |
| Logging all cookies | Session/tracking leaks | Zero raw cookie logging |
| Hashing IPs and calling them anonymous | Remains linkable | Threat modeling / aggregation |
| Using `baggage` as a business profile | Auto-propagates PII | Approved `baggage` keys only |
| Putting emails in correlation IDs | Logs/traces capture PII | Random/bounded opaque IDs |
| Stripping `Origin` before CSRF | Breaks origin validation | Validate first, then scope forward/log |
| Stripping `Set-Cookie` attributes | Weakens sessions | Preserve security attributes |
| Dropping `Cache-Control`/`Vary` | Cross-user cache leaks | Per-route cache controls |
| Letting `ETag` or filenames carry emails | Header leaks | Opaque identifiers |
| Exposing all custom headers in CORS | Browsers read excess context | Scoped exposed header lists |
| Denylist-only filtering | New headers bypass | Allowlist contracts + drift tests |
| Case-sensitive header rules | Bypassed via casing | Protocol-aware normalization |
| Merging arbitrary duplicate headers | Broken auth/`Set-Cookie` | Field-specific parsing |
| Client-supplied GUC/context headers | Tenant spoofing | Trusted server policy |
| Copying HTTP headers to Kafka | DLQs/archives retain tokens | Typed message metadata |
| Consumer trusting self-asserted tenant header | Cross-tenant event processing | Producer identity/policy |
| DLQ saving raw exceptions | Secret leakage | Sanitized failure envelopes |
| Dropping webhook signatures | Breaks authenticity | Preserve signed contracts |
| Proxy mutating signed fields | Auth failure/mismatch | Verify first, then transform safely |
| Enabling verbose debug logs globally | Raw headers stored long-term | Controlled diagnostics |
| Testing only 200 OK | 4xx/redirects still leak | Test all status paths |
| Logging raw `Referer`/query strings | Tokens/PII in logs | Clean URLs + `Referrer-Policy` |
| Deleting vendor link = copies erased | Historical copies remain | Recipient deletion tracking |
| Deploying new filter deletes old logs | Legacy copies linger | Retention/deletion reconciliation |
| Skipping multi-HTTP-version proxy tests | Parser discrepancies | Integration/protocol tests |
| Lacking owners/header schemas | Hard-to-spot drift | Versioned contract governance |
| Failing open to copy-all on policy error | Data leaks during outages | Safe fail-closed behavior |

## 31. Header minimization implementation checklist

- [ ] Inventoried HTTP request, response, proxy, tracing, broker, and gRPC metadata.
- [ ] Header values—not just header names—are classified.
- [ ] Each forwarded header has a documented purpose and recipient.
- [ ] Separate policies cover ingress, internal egress, external egress, responses, and messaging.
- [ ] Collect/read only headers required for the active purpose.
- [ ] `Authorization`, `Cookie`, and user tokens are never forwarded to unneeded recipients.
- [ ] Authenticated actor, tenant, and roles derive from trusted sources.
- [ ] Proxy forwarding/IP chains are trusted solely from configured infrastructure.
- [ ] Header names are evaluated case-insensitively per HTTP rules.
- [ ] Duplicate or conflicting security headers are handled strictly per parser contracts.
- [ ] No hand-rolled regex HTTP framing parsers exist in application code.
- [ ] Application HTTP clients never copy-all inbound headers blindly.
- [ ] Hop-by-hop or protocol-required headers are not stripped arbitrarily.
- [ ] Signed requests and webhooks stay valid through normalization/filtering.
- [ ] Required security response headers remain per route: CSP, HSTS, XCTO, `Referrer-Policy`.
- [ ] CORS, CSRF, and session security controls remain intact.
- [ ] `Cache-Control` and `Vary` protect personalized responses from shared caches.
- [ ] `Location`, `Content-Disposition`, and `ETag` contain no out-of-scope secrets or PII.
- [ ] Request IDs and trace IDs are bounded opaque values without user identities.
- [ ] Tracing `baggage` enforces allowlists and validation, dropping PII by default.
- [ ] APM and tracing exporters do not auto-capture raw auth, cookies, or baggage.
- [ ] `Referer`, `Origin`, and `User-Agent` follow purpose and policy.
- [ ] IP/forwarding data is used and stored strictly per security/analytics purpose.
- [ ] Spring Boot filters and HTTP clients enforce policies in runtime, not just configs.
- [ ] Header contracts track versions, owners, and schema drift detection.
- [ ] Kafka producers never copy HTTP header maps into record headers.
- [ ] Broker consumers verify producer identity/purpose rather than self-asserted headers.
- [ ] DLQs and retry topics exclude raw exceptions, tokens, and HTTP contexts.
- [ ] AMQP, JMS, and CloudEvents extensions carry approved schemas and retention.
- [ ] gRPC metadata and interceptors block spreading arbitrary client context.
- [ ] Webhook auth and signature headers follow provider contracts accurately.
- [ ] External vendor/partner headers undergo recipient/purpose review.
- [ ] Raw request/response headers are excluded from proxy, app, WAF, APM, and SIEM logs.
- [ ] Monitoring tracks counts, categories, and policy versions—never raw values.
- [ ] Tests cover wrong tenants, spoofed roles, duplicate `Authorization`, tracing `baggage`, and oversized values.
- [ ] Tests cover proxy/HTTP versions, direct-backend bypasses, and signed requests.
- [ ] Tests inspect response headers across 2xx/3xx/4xx/5xx and browser cache behavior.
- [ ] Tests cover Kafka/AMQP DLQ headers, replays, and external consumer recipients.
- [ ] Retention policies cover logs, traces, broker archives, backups, and vendor copies.
- [ ] Incident procedures address historical tokens, cookies, and PII already stored in logs.
- [ ] Canary and rollback tests ensure rollbacks never re-enable copy-all.
- [ ] Exceptions require owners, scope, justification, expiry, and review triggers.
- [ ] Security, privacy, platform, and app owners jointly review major changes.

## 32. Summary: header minimization means trimming data at every handoff

Header minimization goes well beyond hiding `Server` or `X-Powered-By`. It ensures **metadata and credentials are never sent to a service, queue, telemetry collector, or recipient unless required for an approved purpose**. In distributed architectures, filtering must operate at **every trust boundary** and respect the **true protocol semantics of HTTP, gRPC, and message brokers**.

~~~text
Data classification and purpose
  -> header inventory and recipient/hop mapping
  -> ingress validation and trusted identity
  -> explicit outbound contract and credential scope
  -> preserve protocol and browser security controls
  -> minimize trace baggage and message metadata
  -> privacy-safe logging, retention and copy inventory
  -> synthetic tests, audit, drift detection and change review
~~~

**Key takeaway:** *Emit, disclose, process, or retain a header only when genuinely needed.* Headers carrying emails, tokens, cookies, IPs, trace baggage, or user contexts spawn risky copies even when message bodies are masked. Never trust custom identity headers from clients, and never copy all request headers across services or brokers. At the same time, **never strip headers essential for authentication, signatures, accurate caching, CORS/CSRF, or browser defense**. Sound engineering combines **classification, destination allowlists, trusted authorization, logging minimization, message retention, adversarial tests, and evidence-backed reporting**, consistent with the entire data protection lifecycle.
