# Web server header handling: handling HTTP headers safely against injection

## 1. What is web server header handling?

**Web server header handling** encompasses the entire process by which servers, reverse proxies, load balancers, frameworks, and middleware **receive, parse, normalize, validate, consume, and emit HTTP headers**. Headers are not merely “accompanying” request metadata: they can govern how host, protocol, client address, authentication, caching, redirects, CORS, parsed body format, body length, and security policy scope are determined.

Example of a typical HTTP/1.1 request:

~~~http
GET /reports/rpt_84ae HTTP/1.1
Host: reports.example.test
Accept: application/json
Authorization: Bearer TEST_ONLY_TOKEN
X-Request-ID: demo-123

~~~

Values such as `Host`, `Authorization`, and `X-Request-ID` **do not become trustworthy simply by appearing in a header**. Clients can supply most request headers themselves; proxies can add, overwrite, or merge them; frameworks can normalize how they are read; and applications can inadvertently pass header values into another language such as HTML, SQL, shell, logs, or response headers.

In the context of injection prevention, the core question is:

> **Who supplies the header data, which layer interprets it, and is it permitted to control syntax or security decisions at the next layer?**

The lesson **“Web server header handling”** belongs to the **“Framework operations”** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module focuses on injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—along with parameterization, output encoding, testing, and context-aware defense. Here the focus is the **header boundary** between clients, web servers, proxies, frameworks, and downstream sinks.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish request headers, response headers, hop-by-hop headers, and proxy-supplied metadata.
2. Understand header name normalization, value parsing, duplicate fields, and HTTP/1.1–HTTP/2–HTTP/3 differences.
3. Identify CRLF/header injection and response splitting where responses are generated.
4. Establish clear trust boundaries for `Host`, `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Forwarded-For`.
5. Handle hop-by-hop semantics and request framing ambiguity such as `Content-Length`/`Transfer-Encoding` by eliminating parser disagreements.
6. Avoid using raw headers as authority for tenants, redirects, cache keys, authentication, or logs.
7. Design CORS, cache, cookie, CSP, and security headers as **server-owned policies**.
8. Write handlers and unit/integration tests for Node.js/Express, Python/FastAPI, Go, and Java/Spring.
9. Run tests through a real reverse proxy or gateway rather than controller unit tests alone.
10. Build a review checklist focused on data flow, downstream sink protection, and regressions after framework/proxy changes.

## 2. Which layers do headers pass through?

~~~mermaid
flowchart TD
    A["Client sends bytes / HTTP fields"] --> B["CDN / Load balancer / WAF"]
    B --> C["Reverse proxy / API gateway"]
    C --> D["Web server HTTP parser"]
    D --> E["Framework request object"]
    E --> F["Middleware: auth, tracing, tenant, CORS"]
    F --> G["Application handler"]
    G --> H["DB / service / HTML / redirect / log"]
    G --> I["Response headers"]
    I --> J["Proxy / CDN / browser"]
    K["Trust policy"] -. "Rewrite forwarded metadata" .-> C
    K -. "Reject ambiguous framing" .-> D
    K -. "No raw header in code/SQL/HTML" .-> H
    K -. "Validate response values" .-> I
~~~

A value can change representation across multiple layers:

- A client sends multiple headers with the same name; a proxy merges them into one value or keeps multiple entries.
- Header names are compared **case-insensitively** under HTTP semantics.
- Frameworks may pick the first occurrence, the last occurrence, join with commas, or expose a list.
- Gateways may generate `X-Forwarded-For`, yet can also retain client-sent values if misconfigured.
- HTTP/2 uses pseudo-headers and does not use HTTP/1.1 text-line parsing.
- Responses may be cached by a CDN/browser using fields different from the application's.

**Code that “reads a header properly” in a framework does not prove the entire chain is safe.** You must determine **which layer is the authority** for every value used in a security decision.

### 2.1. Dangerous assumptions

- “Only the proxy can send `X-Forwarded-For`.”
- “`Host` is the server's domain, so it can be trusted.”
- “`X-Request-ID` already exists, so it can be copied verbatim to logs/responses.”
- “The framework already parsed the header, so its value can go straight into HTML/SQL.”
- “Changing header name casing makes two distinct headers.”
- “Requests reach the controller over HTTP/2, so there is no HTTP/1 parser differential risk at ingress.”

Every assumption must be verified against **actual configuration** and proxy chains, not merely header names.

## 3. Distinguishing HTTP syntax from application values

HTTP fields consist of a **field name** and **field value**. In HTTP/1.1, a header is represented as a protocol line; in HTTP/2/3, fields are transmitted using frame/compression formats with different constraints.

Example:

~~~http
Accept-Language: vi-VN,vi;q=0.9
X-Request-ID: req_ab12
If-None-Match: "v5"
~~~

These elements must be processed at the right layers:

| Layer | Question | Example |
| --- | --- | --- |
| HTTP parser | Does the line/frame obey protocol syntax? | CR/LF, field name, size |
| Field semantics | Does the value have its own grammar? | `Accept-Language`, `If-Match` |
| Application contract | Does the application allow this value? | Supported locale enum |
| Trust origin | Who truly issued the value? | Gateway-generated correlation |
| Authorization | Is the actor authorized to select this behavior? | Tenant/report access |
| Output context | Is the value passed into HTML/SQL/logs? | Contextual encoding |

**A header value is input data governed by field semantics.** A syntactically valid HTTP string can still be invalid as a tenant name, redirect URI, or SQL identifier.

### 3.1. Do not equate “HTTP-valid” with “business-valid”

An `X-Tenant-ID` containing HTTP-legal characters does not prove the actor has access to that tenant. A `Host` with valid hostname syntax does not prove the hostname belongs to the published allowlist. A valid `Origin` does not prove the browser should be allowed to read the response.

### 3.2. Do not “sanitize everything” with one generic function

For `Accept-Language`, parse according to grammar and map to allowed locales; for `Location`, use trusted URL construction and an allowlist; for `Set-Cookie`, use a cookie builder API; for `Authorization`, use authentication middleware with token validation. **HTML escaping is not a header parser**, and “stripping newlines” does not resolve discrepancies across proxies.

## 4. Request headers and response headers have different trust models

**Request headers** are input from clients and upstream intermediaries; client-supplied data is normally **untrusted**. **Response headers** created by servers/proxies are output, yet values may contain client data if the application copies raw values.

Dangerous example:

~~~javascript
// ANTI-PATTERN: raw query placed into Location header.
res.setHeader("Location", req.query.next);
res.statusCode = 302;
res.end();
~~~

The risk is not only CRLF. `next` could be an unapproved external URL (open redirect), exceed length/encoding bounds, or carry invalid data. Better: map user actions to **server-defined paths** or parse/validate scheme, origin, and URL contract.

### 4.1. Request-side injection

- Client corrupts request framing.
- Client spoofs proxy headers.
- Header is used to build SQL/NoSQL filters.
- Header becomes shell/argument/template/log data.
- Host/Origin/Forwarded influence CORS, redirect, cookie, or tenant decisions.

### 4.2. Response-side injection

- Raw values concatenated into response header lines.
- `Location`, `Content-Disposition`, `Set-Cookie`, or `Link` receive unchecked input.
- Cache policy turns private responses into publicly cached ones.
- CORS reflects `Origin` without checking an allowlist.
- CSP constructed from input strings breaks syntax or relaxes policy.
- Headers overwritten improperly by proxies or missing on error responses.

### 4.3. Errors occurring before the controller

If the HTTP parser/gateway rejects a request upfront, the application never gets to emit its own error envelope. Tests must confirm **server/proxy error responses** likewise leak no stacks, internal hostnames, sensitive version metadata, or raw header values.

## 5. Header names are case-insensitive

In HTTP, field names have **case-insensitive semantics**. These spellings refer to the same logical protocol field name:

~~~http
Host: reports.example.test
host: reports.example.test
HOST: reports.example.test
~~~

That **does not mean** multiple `Host` fields should be allowed in the same request. Duplicate handling and validity follow dedicated rules; for single-valued fields affecting routing/security, requests with conflicting values must be rejected by policy.

### 5.1. Do not let casing bypass rules

Anti-pattern:

~~~javascript
// Never use raw header keys with case-sensitive comparison
// to grant permissions or enforce security policies.
if (rawHeaders["X-Admin"] === "true") {
  enableAdminMode();
}
~~~

Better: **never grant privileges from client-selectable headers**. If a service uses internal metadata, it must be issued by the gateway over a trusted channel, authenticated, and stripped of any client-supplied headers with matching names.

### 5.2. Header names are not arbitrary strings

Field names follow the HTTP “token” grammar. Never let client input choose arbitrary response header names unless required by business logic; use a **fixed set of header names** and server APIs to validate syntax. Never build raw header text via string concatenation.

### 5.3. Test with casing variations

A test suite should check casing variants for `Authorization`, `Host`, `Origin`, `X-Forwarded-For`, and defined custom headers. Expectations must not change permissions or handling merely because of letter casing.

## 6. Duplicate header fields and merging

Some fields are designed for comma-combinable value lists, yet **not every field can be folded with commas**. Certain fields carry special semantics, notably `Set-Cookie` in responses.

Example with two values:

~~~http
X-Example: alpha
X-Example: beta
~~~

Do not assume the framework reads this as `alpha,beta`, the first value, or the last value. Behavior depends on the HTTP parser, runtime version, reverse proxy, and header access API.

### 6.1. Group requiring explicit policy

| Field | Issue when duplicate/ambiguous | Control |
| --- | --- | --- |
| `Host` | Routing/virtual host confusion | Reject ambiguity per protocol |
| `Content-Length` | Framing mismatch | Reject inconsistent/invalid framing |
| `Transfer-Encoding` | Message body boundaries | Normalize/reject malformed in parser |
| `Authorization` | Auth interpretation mismatch | Do not accept conflicting credential sources |
| `Cookie` | Duplicate names/order interpretation | Consistent cookie parser/auth policy |
| `Forwarded`/`X-Forwarded-*` | Proxy identity chain | Trusted ingress rewrites |
| `Origin` | CORS/security decisions | Parse expected single origin per contract |
| `Set-Cookie` | Multiple response fields, never fold arbitrarily | Framework cookie API |
| `Vary` | Cache key selection | Server-owned cache contract |

### 6.2. Do not call `split(",")` on every header

Header values have grammars with quoted strings, parameters, or lists that do not apply to every field. Manual comma splitting can break semantics, especially when commas appear inside quoted values. Use **field-specific parser libraries** or a tightly constrained contract (e.g., a single fixed enum).

### 6.3. Test at the right layer

A unit test passing `{"authorization":"x"}` cannot simulate duplicate raw headers merged by a parser. To test ambiguity, use **HTTP-level tests through the permitted proxy/web server**, not object mocks alone.

### 6.4. The problem is not merely broken responses

If proxy and backend pick different values, a request might be **permitted by the gateway** yet interpreted by the backend as targeting another resource/identity. The goal is one consistent interpretation or **rejecting ambiguity**.

## 7. HTTP/1.1, HTTP/2, HTTP/3: same semantics, different wire formats

HTTP/1.1 uses textual lines and a header-section terminator. HTTP/2 and HTTP/3 encode header fields in frames/compression formats, including **pseudo-headers** such as `:method`, `:scheme`, `:authority`, and `:path` for requests.

### 7.1. Why request smuggling still matters

Many systems have a chain:

~~~text
Client HTTP/2
  -> CDN terminates HTTP/2
  -> Reverse proxy converts to HTTP/1.1
  -> Backend HTTP/1.1 parser
~~~

If two layers **disagree on body length or field boundaries**, request framing ambiguity can arise. Saying “browsers use HTTP/2” does not eliminate risks at the **downgrade/translation layer**.

### 7.2. Pseudo-headers are not client-defined app headers

HTTP/2/3 enforce rules on pseudo-header ordering, singleton semantics, lowercase field names, and forbidden fields. Applications/frameworks generally expose equivalents like scheme/host/path, yet reviewers need to know **which layer validated pseudo-header legality**.

### 7.3. Never translate HTTP/2 fields into HTTP/1 text by manual concatenation

A gateway constructing HTTP/1.1 request lines/headers manually from untrusted fields can corrupt parsing or let control characters cross boundaries. Use maintained HTTP protocol stacks adhering to translation rules, and test end-to-end across the deployment stack.

## 8. Header injection and CRLF

In HTTP/1.1, `CR` (carriage return, `\r`) and `LF` (line feed, `\n`) serve as framing delimiters. If an application lets a raw string containing control characters enter **header-line text**, it can cause “header injection” or “response splitting”.

Illustrative **unsafe** concept:

~~~python
# ANTI-PATTERN: building HTTP header lines manually from raw input.
raw_http = "HTTP/1.1 302 Found\r\n"
raw_http += "Location: " + user_value + "\r\n"
raw_http += "\r\n"
~~~

An attacker can alter response structure if `user_value` may contain HTTP line delimiters where raw bytes are generated. In modern frameworks, setter APIs typically reject invalid characters; **do not rely on that check alone** if proxies/legacy code or manual text responses exist.

### 8.1. Proper order of defenses

1. **Never manually build raw HTTP header lines.**
2. Use framework response APIs to set header names/values.
3. Use only code-selected fixed header names.
4. Check field-specific semantics: URL/path, filename, request ID, locale.
5. Reject CR/LF/other control chars if the field contract forbids them.
6. Never copy raw exceptions/headers into responses.
7. Test against the real reverse proxy and runtime version in use.

### 8.2. “Stripping CR/LF” is only a secondary defense

Stripping CR/LF can corrupt data, mask invalid inputs, or miss open redirects/cache poisoning. If a field requires an opaque ID or trusted URL, **parse/reject per contract** rather than “sanitizing input to make it run”.

### 8.3. Request parsing and response creation are two boundaries

An HTTP server parser may reject CR/LF in incoming fields, yet the application may still take newlines from a **query, body, database record, or upstream error** and emit them into response headers. Test **response creation paths**, not only malformed incoming headers.

## 9. Response headers prone to receiving untrusted data

| Header | Data often inserted | Risk to review |
| --- | --- | --- |
| `Location` | Redirect path, next URL, Host | Header injection, open redirect, host poisoning |
| `Content-Disposition` | Download filename | CRLF, filename parameter/encoding, path confusion |
| `Set-Cookie` | Session/user-provided value | Cookie syntax, injection, missing attributes |
| `Link` | Upstream URL, pagination | URL origin/scheme, parsing |
| `Refresh` | Redirect delay/URL | Bypass redirect policy, browser behavior |
| `Access-Control-Allow-Origin` | Request Origin | CORS reflection/cache contamination |
| `Content-Security-Policy` | Dynamic script sources/nonces | Policy relaxation, broken syntax |
| `Cache-Control` | User-chosen policy | Private data cached in public cache |
| `ETag` | Raw metadata | Syntax, cache key identity |
| `X-Request-ID` | Incoming trace ID | Log/header injection, correlation spoofing |
| `X-RateLimit-*` | Quota data | Internal quota/tenant info leakage |
| Custom diagnostics | Error text/stack | Internal details disclosure |

### 9.1. Do not use file paths as download filenames

A filename in `Content-Disposition` is **presentation metadata**, not path access permission. Resolve files from authorized asset IDs and use framework APIs to serialize filename parameters with proper encoding/escaping; avoid reflecting raw storage paths.

### 9.2. URL headers have risks beyond CRLF

A URL can be syntactically valid with zero newlines yet still point to a disallowed origin or unsafe scheme. Test redirect allowlists, canonical URL handling, relative path semantics, and token leakage independently.

### 9.3. Cookies belong in a cookie API

Never concatenate raw `Set-Cookie` strings from user input. Use the framework cookie builder and configure `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, and expiration properly for the context. **Never treat cookie attributes as a substitute for session/authentication validation.**

## 10. Host header: input that can steer routing and URLs

`Host` in HTTP/1.1 and equivalent authority metadata in HTTP/2/3 tell the server the target authority. Clients choose this value when sending requests; a request arriving at the right IP/load balancer **does not prove `Host` is valid for the application**.

### 10.1. Risk paths

- Generating password-reset emails with absolute links based on raw `Host`.
- Selecting tenants by hostname without allowlist/domain-ownership verification.
- Building redirects `https://<raw-host>/...`.
- Generating canonical URLs/sitemaps from requests without validating host.
- CDN cache keys keyed by a host different from the backend's.
- Proxy routing by one authority while the backend uses another.
- Generating wrong OAuth/SAML callback URLs because host is client-controlled.

### 10.2. Trusted public origin

Many applications define `PUBLIC_ORIGIN` (e.g., `https://reports.example.test`) from **protected deployment config**. For multi-domain/tenant custom domains, hostname lookup is acceptable only when the domain has **verified ownership and maps to the right tenant**, never using raw Host as an arbitrary tenant ID or public URL.

### 10.3. Host test matrix

- Known first-party hostname → routes properly.
- Unknown hostname → rejected before generating links.
- Syntactically valid host not belonging to tenant → denied.
- Host casing variations → canonicalized per URL/host semantics.
- Host with out-of-policy port → rejected/canonicalized properly.
- Conflicting Host and forwarded host → apply trusted ingress policy, never pick arbitrarily.
- Host with invalid grammar → rejected at HTTP parser/application gateway.
- Password-reset emails always use an allowlisted canonical origin.

### 10.4. Never use raw Host as authorization

An actor authorized for tenant A does not gain access to tenant B by changing `Host`; domain routing and resource authorization must **enforce a consistent tenant context**. Cross-tenant testing differs from host-format validation.

## 11. Forwarded headers: client IP, scheme, host, and proxy chains

Reverse proxies often provide original request metadata via `Forwarded` or `X-Forwarded-*` conventions. These fields **are trustworthy only when coming from a verified proxy and normalized per policy**.

Topology example:

~~~text
Internet client
    -> Trusted CDN
    -> Trusted API gateway
    -> Internal app server
~~~

### 11.1. Common fields

- `Forwarded`: standardized field with parameters like `for`/`proto`/`host` and its own grammar.
- `X-Forwarded-For`: address list, multi-hop convention.
- `X-Forwarded-Proto`: client/edge scheme, e.g., HTTPS.
- `X-Forwarded-Host`: client/edge host.
- `X-Real-IP`: convention used by certain proxies.

They **do not share the same grammar**; never write one generic comma-splitting parser taking the first element for every field.

### 11.2. A trusted proxy list is not an arbitrary global boolean

Policy should specify exact **permitted network ranges or proxy identities**, trusted hop ordering, multiple-value handling, and direct-to-backend access rules. Never enable “trust all proxies” on a service reachable directly from the Internet.

### 11.3. Gateways must handle client-supplied forwarding metadata

At the trust boundary, the edge/gateway should **strip or replace untrusted forwarded headers** before inserting trusted topology metadata. Simply appending to a client-supplied value when the backend picks the wrong element breaks rate limiting or identity logging.

### 11.4. Security consequences

- Bypassing IP-based allowlists/rate limits.
- Wrong HTTPS redirects or missing secure cookie decisions.
- Generating absolute URLs from forged forwarded hosts.
- Leaking or mixing tenant routing.
- Corrupted attribution in logs/audits.
- Poisoned cache keys based on wrong host/scheme.
- Wrong authentication callback URLs.

### 11.5. Test “direct access” independently

If the app server is designed to receive traffic only from the gateway, enforce network ACLs/mTLS/service identity to block direct requests. **A framework trust-proxy setting is not a firewall**; test both through the proxy and via direct attempts in an isolated test network.


## 12. Designing a policy for forwarding metadata

A common mistake is building business logic directly on `X-Forwarded-For` or `X-Forwarded-Proto` as if they were verified facts.

~~~javascript
// ANTI-PATTERN: metadata origin is not verified.
const clientIp = req.headers["x-forwarded-for"]?.split(",")[0];
const scheme = req.headers["x-forwarded-proto"] || "http";
~~~

Taking the first element has no general safety meaning; proper behavior depends on the trusted proxy list, hop ordering, and how ingress strips client-injected values.

### 12.1. Policy must be designed from network topology

Example governed model:

~~~text
[Internet]
   |
   v
[Authenticated CDN]
   |
   v
[Gateway - accepts only from CDN]
   |  Strips external forwarding metadata
   |  Records client source per governed protocol
   v
[App - accepts only gateway over internal network]
   |
   +-- App uses actor identity from auth middleware
   +-- IP metadata serves telemetry/rate policy only when sufficiently trusted
~~~

In practice, resolving trusted client IP may require walking **right-to-left over trusted proxies or using a framework-supported mechanism**, rather than picking a fixed element regardless of topology.

### 12.2. Do not use IP as the sole authorization factor

Even when an IP is verified accurately, it does not replace user authentication and authorization. NAT, shared networks, VPNs, IPv6, and proxies decouple IP from user identity; use IP for abuse controls per threat model, not as a default grant to read data.

### 12.3. When can `Forwarded` be trusted?

Only after ingress is configured properly: the caller is a trusted proxy, prior values were handled per policy, hop counts/formats match, and direct app access is blocked. `Forwarded` is a **syntactically standardized field**, not a cryptographic proxy signature.

### 12.4. Unit tests and deployment tests

| Scenario | Expected |
| --- | --- |
| Client-sent forwarding headers at public edge | Edge overwrites/strips per policy |
| Request via trusted proxy | App receives metadata from trusted hop |
| Direct request to app from external source | Blocked or forwarded values untrusted |
| Malformed header chain | Rejected or marked unknown, never used for privileges |
| Hop count differs from topology | Never arbitrarily pick first IP |
| Client sends `proto=https` over HTTP | Does not falsely elevate security level |
| `host` conflicts with allowlist | Never emits redirect to unknown host |
| IPv6/ports/quoted `Forwarded` | Parsed by grammar, not arbitrary split |

**Critical evidence** is testing through the exact proxy/web server versions deployed; unit tests mocking `req.headers` do not prove ingress stripped headers.

## 13. Correlation IDs, tracing, and header spoofing

`X-Request-ID`, `traceparent`, and custom trace fields aid observability. Yet **correlation metadata is not an authorization token**, and callers can supply arbitrary values.

### 13.1. Principles

- Distinguish **client-supplied hints** from **server-generated trace IDs**.
- Use tracing libraries obeying protocol formats and bounds.
- Never trust client-provided `traceparent` as proof of actor or permissions.
- Bound length, character set, and count of tracing/baggage fields.
- Never use raw IDs as high-cardinality metric labels or keys for privileged operations.
- Never reflect arbitrary header values into responses/logs without policy.
- Never log secrets, PII, or raw Authorization/Cookie headers in diagnostics.

### 13.2. Example generating an opaque server ID

~~~python
from uuid import uuid4

def issue_request_id() -> str:
    return "req_" + uuid4().hex
~~~

At ingress, systems may mint a new ID or accept a trusted upstream ID when **source and format are verified**. Distinguish IDs used to correlate traces from IDs used to look up private support data; neither grants authority.

### 13.3. Log injection from headers

~~~python
# ANTI-PATTERN: putting user input straight into a concatenated log line.
logger.info("client_request_id=" + incoming_request_id)
~~~

If input contains newlines/control characters in another path or format, it can forge audit records. Use structured logging, field-size limits, redaction, safe serializers, and server IDs; also avoid logging raw `Authorization`, `Cookie`, or `Set-Cookie`.

### 13.4. Tracing baggage can contain PII

Some tracing systems propagate baggage across services. Never copy arbitrary client baggage into internal traces or responses; enforce key allowlists, size bounds, privacy controls, and tenant isolation.

## 14. HTTP message framing and request smuggling: parser boundaries

**HTTP request smuggling** can arise when two consecutive components **disagree on boundaries between requests**, especially in protocol-translation chains or differing body-framing parsers.

Concepts to understand:

- `Content-Length` specifies message content length in permitted protocol contexts.
- `Transfer-Encoding` in HTTP/1.1 specifies transfer coding/framing under dedicated rules.
- **Conflicting or malformed** combinations must be handled consistently per standard, rather than one layer trusting `Content-Length` while another interprets `Transfer-Encoding`.
- In HTTP/2/3, framing uses binary frames with strict rules; translating to HTTP/1.1 can introduce risk if the implementation deviates from spec.
- A request smuggling flaw requires neither stack traces nor SQL injection; it stems from **HTTP parser discrepancies**.

### 14.1. Never write your own message parser

Modern web services must rely on maintained, patched HTTP stacks that reject malformed requests and normalize at controlled gateways. Never hand-roll request forwarding via `split("\r\n")`/string concatenation, especially in multi-tenant ingress.

### 14.2. Test objective is **zero parser disagreement**

A proxy/backend chain must agree on one of two outcomes:

1. Requests are parsed with the **exact same interpretation** at every layer; or
2. Ambiguous/malformed requests are **rejected before forwarding**.

Never send request smuggling payloads to production to verify policy. Use authorized test suites in isolated staging environments, synthetic requests, and controlled protocol tooling.

### 14.3. Recommended test categories

| Category | Goal |
| --- | --- |
| Invalid `Content-Length` type/value | Rejected per HTTP parser contract |
| Duplicate/mismatched length indicators | Conflicting framing rejected |
| Malformed `Transfer-Encoding` | Rejected/handled per protocol |
| Conflicting framing combinations | No edge/backend divergence |
| HTTP/2 → HTTP/1.1 translation | Emits no invalid framing |
| Request trailers/upgrades | Boundaries not misparsed |
| Oversized headers/bodies | Resource limits enforced at ingress |
| Keep-alive/pipelining | Responses never mixed across requests |

### 14.4. Header limits and timeouts are supplemental controls

Header count/size limits, request-line limits, header-read timeouts, body-size quotas, concurrent connection caps, and upstream timeouts reduce DoS yet **do not fix parser disagreements**. Too many syntactically valid header fields can still exhaust CPU/memory.

### 14.5. Do not measure “smuggling prevented” by a single HTTP 400

If the edge returns 400 after the backend already received partial bytes or processed the next request, the system remains broken. Integration tests should observe downstream requests, connection state, and server logs using **harmless fixtures**, not just the outermost status code.

## 15. Hop-by-hop headers and proxy forwarding

HTTP specifies fields applying to **a single connection hop**, distinct from end-to-end metadata. `Connection` can list field names that must not be forwarded as end-to-end headers; fields tied to upgrade/transfer semantics also need special handling.

### 15.1. Why is this a trust boundary?

If a proxy **fails to strip** connection-specific fields properly when forwarding, a client can influence whether the backend receives or drops a header the backend relies on for authentication. Risk depends on how gateway and backend handle fields.

### 15.2. Never forward a raw header object indiscriminately

~~~javascript
// ANTI-PATTERN in a custom proxy:
upstreamRequest.headers = req.headers;
~~~

Even if that snippet depends on HTTP client APIs, the **intent to copy everything** is a dangerous design. Proxies need an **allowlist of end-to-end fields or standard policy**, strip connection-specific fields, synthesize trusted forwarding metadata, and prevent duplicate/ambiguous fields.

### 15.3. Hop-by-hop and `Connection`

Rely on standard protocol libraries/proxies rather than maintaining an error-prone list of header names across HTTP versions. In HTTP/2, connection-specific fields have stricter bans; translation must obey protocol rules.

### 15.4. `Upgrade`/WebSocket cases

WebSocket handshakes/HTTP upgrades have dedicated rules. Proxies must allow upgrades only on permitted routes/protocols while preserving authentication/Origin policies and resource limits. Never assume a client-sent `Upgrade` header grants permission to switch connection modes.

### 15.5. Test through the real proxy

- Client-supplied `Connection` data cannot strip auth headers needed by the backend.
- No conflicting duplicate `Authorization`/`Host` reaches the backend.
- Upgrades work only on supported endpoints.
- Hop-specific fields do not leak into application metadata.
- HTTP/2 translation generates no forbidden headers.

## 16. `Content-Type`, `Accept`, and parser selection

`Content-Type` and `Accept` are inputs influencing how applications **choose input/output formats**. A route must accept only media types it actually supports; never let a header switch the system into a broader-capability parser.

### 16.1. Content-Type does not prove content is valid

~~~http
Content-Type: application/json
~~~

The body can still be malformed or contain a JSON object violating the schema. Middleware/parsers must enforce syntax and resource limits; the domain layer must validate shape/authorization. Never use `Content-Type` instead of real validation.

### 16.2. Parse media types properly; do not substring-match

~~~javascript
// ANTI-PATTERN:
if (req.headers["content-type"]?.includes("json")) {
  // Invoke JSON parser.
}
~~~

Media types have type/subtype/parameters and variants. Use a supported framework/content-type parser; if the app accepts only `application/json` and a specific charset, test that exact contract.

### 16.3. XML, YAML, and templates have distinct behaviors

- XML parsers may process DTDs/external entities unless hardened.
- Unsafe YAML loaders can instantiate unsafe objects.
- Multipart/form-data has separate file parts and size limits.
- JSON parsing does not prevent objects from becoming NoSQL queries later.
- HTML/text output requires contextual encoding.

The `Content-Type` header only selects the parser; **injection prevention resides in the parser and downstream sinks**.

### 16.4. Accept/content negotiation must fall back safely

A client sending `Accept: text/html` must not cause an API error handler to suddenly render a template embedding raw user content. Test success, validation error, and unexpected error responses against the media negotiation contract.

### 16.5. `Content-Encoding` and decompression

Bodies can be compressed. Ingress must limit **compressed bytes, decompressed size/ratio, time/memory**, and avoid uncontrolled multi-stage decompression between proxy/backend. A tiny wire payload can consume massive resources after decompression.

## 17. Origin, CORS, and preflight

CORS is a browser policy deciding whether another origin may **read** a response; it **is not API authentication or authorization**.

### 17.1. `Origin` is untrusted request input

Never reflect `Origin` unconditionally:

~~~javascript
// ANTI-PATTERN: reflecting origin without policy.
res.setHeader(
  "Access-Control-Allow-Origin",
  req.headers.origin || "*"
);
res.setHeader("Access-Control-Allow-Credentials", "true");
~~~

A secure configuration maps permitted origins onto response headers per policy. When credentials are allowed, `Access-Control-Allow-Origin` must be a **specific valid origin**, never a wildcard. CORS rules also depend on browser behavior and preflights.

### 17.2. Define allowlists by origin, not substring

An origin consists of scheme, host, and port; compare against **parsed origins** normalized per URL semantics. Never use `endsWith("example.com")`, which can match uncontrolled domains; never trust `Origin: null` unless policy has a specifically reviewed use case.

### 17.3. `Vary: Origin` when responses vary by request Origin

If the server emits different `Access-Control-Allow-Origin` values per `Origin`, caches typically need an appropriate `Vary: Origin` policy to prevent serving wrong response headers across origins. Yet `Vary` **does not replace** authentication/authorization or cache-control for private data.

### 17.4. Preflight does not prove user permission

An OPTIONS preflight may satisfy CORS, yet the actual mutation still needs token/session/CSRF defenses per authentication model, resource authorization, and rate limits.

### 17.5. CORS test matrix

| Input | Expected |
| --- | --- |
| Known origin | Specific allowed-origin per config |
| Unknown origin | No CORS read access granted |
| Lookalike domain origin | Does not match allowlist |
| Different scheme/port origin | Enforces exact origin policy |
| `null` origin | Rejected unless explicitly allowed |
| Credentials mode | No wildcard allow-origin |
| 4xx/5xx error responses | CORS/error contract not bypassed |
| Cached across differing origins | No cross-origin header contamination |

## 18. Cache-related headers and multi-tenant data

HTTP caching allows responses to be stored/reused in browsers, CDNs, or shared proxies. A flaw in cache keys/`Vary`/`Cache-Control` can turn **header manipulation** into cross-actor/cross-tenant data leakage.

### 18.1. Never let clients dictate cache policy

~~~javascript
// ANTI-PATTERN:
res.setHeader("Cache-Control", req.query.cache_policy);
~~~

The server must choose policy by **data classification and authentication context**:

- Private user/account responses: consider `Cache-Control: private` or `no-store` per sensitivity and product needs.
- Public immutable assets: may use shared caching with versioned URLs.
- Responses varying by `Origin`, locale, or content negotiation: set `Vary`/cache keys accurately.
- Authenticated API responses: configure CDN explicitly so private routes never accidentally cache PII publicly.

### 18.2. Cache keys must reflect semantics

If the backend selects a tenant from `Host` or another header that the CDN omits from its cache key, tenant A's response can be served to tenant B. Fixing this requires more than “normalizing Host”; define **a trusted tenant source, cache partitioning, and authorization**.

### 18.3. `Vary` is not a dumping ground for arbitrary inputs

Build `Vary` from a server-supported list of field names; never concatenate raw request header values into `Vary`. Choosing too many fields causes cache fragmentation or abuse.

### 18.4. Test caching across actors/tenants

- Two different tenants requesting the same path.
- Requests with differing `Authorization`.
- Differing hosts/canonical origins.
- Differing CORS Origins.
- Differing `Accept-Encoding`/`Accept-Language` when responses actually vary.
- Error/redirect/cookie responses with clear cache policies.
- Shared CDN never serves private responses to another actor.

### 18.5. Header spoofing can become cache poisoning

If the app uses raw `X-Forwarded-Host` to build absolute links in the body while the CDN cache key ignores that field, a crafted request can alter cached content served to others. Prevent this with **trusted forwarding policies and cache-key/response consistency**, not character filtering alone.

## 19. Cookies, sessions, and authentication headers

### 19.1. Request `Cookie` is untrusted data

Clients can edit/create cookies; servers must verify sessions/tokens via auth mechanisms rather than letting plaintext cookies like `is_admin=true` grant privileges. Cookie parsing, duplicate names, and path/domain scoping must be verified against the framework.

### 19.2. Response `Set-Cookie` must go through a dedicated API

Use the framework cookie builder to set name/value/attributes. Never concatenate raw user input into `Set-Cookie`, especially when session values are stored or forwarded through proxies.

### 19.3. Cookie attributes to review regularly

| Attribute | Primary meaning |
| --- | --- |
| `Secure` | Sent only over secure transport per browser semantics |
| `HttpOnly` | Restricts access from JavaScript |
| `SameSite` | Cross-site cookie delivery policy |
| `Path` | Cookie path scope |
| `Domain` | Domain/subdomain scope |
| `Max-Age`/`Expires` | Lifetime |
| Cookie name prefixes | Enforce additional constraints in supporting browsers |

No single attribute replaces **authN/authZ, token rotation, or CSRF protection**.

### 19.4. Authorization headers are not SQL/filter values

`Authorization` must be parsed according to supported authentication schemes, credentials validated, and mapped to a **trusted actor context**. Never place raw tokens into query strings, logs, response headers, or metric tags.

### 19.5. Ambiguous credential paths

- Request contains multiple `Authorization` fields.
- Tokens appear in both cookie and header with conflicting identities.
- Proxy strips/overwrites `Authorization` improperly.
- Client-sent `X-User-ID` trusted by backend.
- Cached responses carry `Set-Cookie` or out-of-policy PII.

Define a clear **credential precedence policy** and test conflicts; unless multiple authentication schemes are intentionally supported, reject ambiguity rather than picking arbitrarily.

## 20. CSP and security response headers

A set of security headers is commonly configured **at the framework/gateway**:

| Header | Meaning |
| --- | --- |
| `Content-Security-Policy` | Restricts content/script sources and execution in browsers |
| `X-Content-Type-Options: nosniff` | Curbs browser MIME sniffing |
| `Strict-Transport-Security` | Enforces HTTPS per HSTS scope |
| `Referrer-Policy` | Controls referrer information leakage |
| `Permissions-Policy` | Restricts specific browser capabilities |
| `Cross-Origin-Opener-Policy` | Controls browsing context isolation |
| `Cross-Origin-Resource-Policy` | Controls cross-origin resource embedding |
| `Cross-Origin-Embedder-Policy` | Configures cross-origin isolation/resource behavior |

### 20.1. CSP is defense in depth for XSS

CSP restricts certain behaviors even when HTML/JS injection occurs, yet **never replaces contextual output encoding**. Never construct `script-src` or `connect-src` from raw request host/origin, as users could widen policy unexpectedly.

### 20.2. Nonces must be server-generated

If using CSP nonces, each nonce needs sufficient entropy, must be generated per response per policy, and must align with trusted template/script tags. Never accept a nonce directly from a request header and bless it in CSP.

### 20.3. HSTS must reflect deployment topology

Apps behind TLS-terminating proxies see HTTP on the backend connection. Never decide whether to enable HSTS or secure cookies solely from client-sent `X-Forwarded-Proto`; rely on trusted edge metadata and proper HTTPS deployment config.

### 20.4. Are security headers present on error responses?

Framework handlers may set headers on success paths while missing parser/gateway error pages, redirects, or static file paths. Test key routes and status codes, especially errors generated **before the application**.

### 20.5. Never view security headers as a “cure” for query/command injection

CSP/HSTS/cookie attributes do not make SQL concatenation or shell command strings safe. Each injection sink needs grammar-appropriate protection and execution restrictions.

## 21. Authorization, identity, and custom internal headers

A microservice may receive metadata such as `X-Authenticated-User` or `X-Tenant-ID` from a gateway. If the backend is directly reachable or the gateway fails to strip client-supplied values, these fields become a **spoofing channel**.

### 21.1. Defining identity authority

~~~mermaid
flowchart TD
    A["Untrusted external request"] --> B["Gateway authN"]
    B --> C["Trusted actor/tenant claims"]
    C --> D["Authenticated service-to-service channel"]
    D --> E["Backend reconstructs trusted context"]
    E --> F["Resource authorization"]
    G["Client X-User-ID / X-Tenant-ID"] -. "Not authority" .-> B
~~~

A sound model uses signed tokens or mTLS combined with internal metadata, verifying issuer/audience/expiry/trust policy. **A header name alone is not authentication.**

### 21.2. Protecting direct backend access

- Network ACLs/firewalls allow only valid ingress.
- mTLS/service identity where appropriate.
- Gateway strips/rewrites client-supplied identity headers.
- Backend verifies trusted identity context.
- Never trust arbitrary client-provided headers solely because normal deployments sit behind a proxy.

### 21.3. Tenant routing does not equal tenant authorization

Even when a gateway picks a tenant from a custom domain, the backend must still verify actor membership/role, resource owner, and row/query scope. Test that changing Host/`X-Tenant-ID` never grants cross-tenant access.

### 21.4. APIs accepting user-defined header names

If a product is a webhook proxy or API gateway letting tenants configure outbound headers, require name allowlists, ban sensitive headers (hop-by-hop, auth/internal routing), enforce field-value controls, and apply ownership/egress policies. Never let tenants overwrite internal auth/trace headers.

## 22. Error handling and headers

An invalid request can fail at the HTTP parser, gateway, auth middleware, body parser, controller, or downstream service. Where the error occurs determines response shape and headers.

### 22.1. Sample public response

~~~json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Yêu cầu không hợp lệ.",
    "request_id": "req_a1b2"
  }
}
~~~

`request_id` must be generated/validated by the server or trusted proxy; never copy an arbitrary client value. Public bodies must not expose raw header objects, tokens, cookies, stacks, or internal hostnames.

### 22.2. Data never to echo in errors

- `Authorization` or cookies.
- Full `Host`/`Forwarded` chains containing sensitive details.
- Unchecked user-supplied `X-Request-ID`.
- Raw bodies or URLs containing secret query parameters.
- Parser error stacks/internal service names.
- Full `Set-Cookie`, session IDs, HTTP client configuration.
- Header control characters or excessively long values.

### 22.3. 4xx/5xx does not prove zero side effects

An app might enqueue a DB job or call upstream before detecting an invalid header (especially when read late). Invalid-input tests must assert **no unauthorized privileged side effects**; for post-commit errors, define an idempotency/unknown-outcome policy.

### 22.4. Proxy-generated errors may differ from app errors

Reverse proxies may return 400/413/431/502/503/504 before requests reach the app. Do not promise every error shares one JSON envelope unless you control that layer; instead test **public-safe content, response headers, and client behavior** per layer's contract.

### 22.5. Cache policy on errors

Never cache errors containing account/token/scope information without explicit policy; error redirects and 3xx/4xx caching also require review. `Cache-Control: no-store` suits many sensitive responses yet should not be applied blindly to every static public response.


## 23. Node.js/Express: boundary handling in the application

Express offers `trust proxy` to interpret client IP/hostname/protocol from forwarding metadata. This setting is only appropriate with a **trusted network topology**.

### 23.1. Anti-pattern

~~~javascript
// Dangerous if the app can receive direct requests.
app.set("trust proxy", true);

// Never generate security-sensitive URLs from request hostname/protocol
// when the source of forwarding headers is unauthenticated.
const base = req.protocol + "://" + req.hostname;
~~~

A `Host`/`X-Forwarded-Host` sent to the right server IP does not prove it belongs to an authorized domain.

### 23.2. Canonical origin, fixed redirects, and server request IDs

~~~javascript
import express from "express";
import { randomUUID } from "node:crypto";

const app = express();
const PUBLIC_ORIGIN = "https://reports.example.test";
const DESTINATIONS = Object.freeze({
  home: "/",
  reports: "/reports",
});

app.disable("x-powered-by");
// False used only in an example app needing no trusted proxy metadata.
app.set("trust proxy", false);
app.use(express.json({ limit: "64kb" }));

app.use((_req, res, next) => {
  res.locals.requestId = "req_" + randomUUID();
  res.setHeader("X-Request-ID", res.locals.requestId);
  res.setHeader("X-Content-Type-Options", "nosniff");
  next();
});

app.get("/go", (req, res) => {
  const code = req.query.destination;
  if (typeof code !== "string" ||
      !Object.hasOwn(DESTINATIONS, code)) {
    return res.status(400).json({
      error: {
        code: "INVALID_DESTINATION",
        request_id: res.locals.requestId,
      },
    });
  }
  return res.redirect(303, DESTINATIONS[code]);
});

app.get("/public-origin", (_req, res) => {
  res.json({ origin: PUBLIC_ORIGIN });
});
~~~

This is a demo, not a production application: it lacks authentication, CORS, CSP, rate limiting, trusted ingress/host allowlist, and end-to-end error handling. `PUBLIC_ORIGIN` must come from verified deployment config; multi-domain SaaS needs a domain registry and tenant ownership checks.

### 23.3. Never use raw headers to steer sinks

`req.get("X-Report-Format")` must pass an enum, never becoming a CLI option. `req.get("X-Tenant-ID")` does not grant tenant privileges. `req.get("X-Request-ID")` is just client data unless verified by ingress.

## 24. Node HTTP response API and CRLF

Node provides `res.setHeader` and `res.writeHead` to emit response fields; modern runtimes reject invalid header characters. However, **a syntactically valid `Location` can still be an open redirect**, and a raw user-provided `Cache-Control` can still expose private data.

~~~javascript
import http from "node:http";

const ROUTES = new Map([
  ["home", "/"],
  ["reports", "/reports"],
]);

function chooseRedirect(key) {
  if (typeof key !== "string" || !ROUTES.has(key)) {
    throw new Error("INVALID_DESTINATION");
  }
  return ROUTES.get(key);
}

const server = http.createServer((_req, res) => {
  res.setHeader("Content-Type", "text/plain; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");
  res.statusCode = 200;
  res.end("OK");
});
~~~

### 24.1. Never fall back to socket writes

If `setHeader` throws on CR/LF, never “fix” it via `res.socket.write` to craft raw HTTP header lines; that reintroduces response splitting.

### 24.2. Raw header APIs are diagnostic tools

Some Node HTTP APIs expose raw headers alongside normalized headers. They help debug duplicate field semantics, yet should never be used to build custom authentication/Host logic separate from the core parser.

### 24.3. Domain semantics remain mandatory

Validate origins, filenames, cookie values, enums, and redirect targets independently; HTTP-valid is not business-valid.

## 25. Python FastAPI/ASGI: Host validation

The ASGI server parses HTTP before FastAPI sees the request. Application middleware cannot inspect malformed framing rejected earlier at ingress.

~~~python
from uuid import uuid4
from fastapi import FastAPI, Request
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI(debug=False)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["reports.example.test"],
)

@app.middleware("http")
async def request_id(request: Request, call_next):
    request.state.request_id = "req_" + uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response

@app.get("/health")
async def health(request: Request):
    return {
        "status": "ok",
        "request_id": request.state.request_id,
    }
~~~

### 25.1. Significance and limits

- `TrustedHostMiddleware` enforces Host per application policy, without granting tenant/resource permissions.
- If the server/proxy chose the wrong host due to forwarded settings, fix the ingress trust boundary.
- A middleware may reject a request before the request-ID middleware runs.
- Parser/gateway errors can occur before FastAPI and need their own security policy.
- ASGI `scope` contains raw byte-pair headers; convenience interfaces are not always enough to prove duplicate handling.

### 25.2. Trusted proxy settings belong in the ASGI server/deployment

When running Uvicorn or another ASGI server behind a gateway, accept forwarding metadata only from verified trusted sources/hops. Test direct origin reachability, proxy rewrites, and host/canonical URL behavior on the real runtime; never enable “proxy headers” and assume safety.

## 26. Go net/http: Host and ingress limits

In Go's HTTP server, `Request.Host` holds request authority with specific semantics; `Header.Get("Host")` is not the primary source for server routing by default.

~~~go
package main

import (
    "encoding/json"
    "net/http"
    "time"
)

const expectedHost = "reports.example.test"

func handler(w http.ResponseWriter, r *http.Request) {
    if r.Host != expectedHost {
        http.Error(w, "Invalid host", http.StatusBadRequest)
        return
    }

    w.Header().Set("X-Content-Type-Options", "nosniff")
    w.Header().Set("Cache-Control", "no-store")

    if r.URL.Path == "/go" {
        routes := map[string]string{
            "home": "/", "reports": "/reports",
        }
        target, ok := routes[
            r.URL.Query().Get("destination")
        ]
        if !ok {
            http.Error(w, "Invalid destination",
                http.StatusBadRequest)
            return
        }
        http.Redirect(w, r, target, http.StatusSeeOther)
        return
    }

    w.Header().Set("Content-Type", "application/json")
    _ = json.NewEncoder(w).Encode(map[string]string{
        "status": "ok",
    })
}

func main() {
    srv := &http.Server{
        Addr: ":8080",
        Handler: http.HandlerFunc(handler),
        ReadHeaderTimeout: 5 * time.Second,
        MaxHeaderBytes: 1 << 20,
    }
    _ = srv.ListenAndServe()
}
~~~

### 26.1. Exact Host is a single-domain policy

Exact comparison here assumes a single portless hostname. Production may require case canonicalization, IDNA, ports, SNI/Host consistency, and domain ownership; never use substring suffix matching.

### 26.2. Parser limits do not replace auth

`ReadHeaderTimeout`/`MaxHeaderBytes` curb DoS, yet omit body caps, TLS, lifecycle, connection/write timeouts, tenant policies, or proxy trust. Use `http.SetCookie` rather than concatenating raw `Set-Cookie`. Set response headers before writing body/status.

## 27. Java Spring: fixed redirects and forwarding controls

Spring/Servlet containers have distinct settings for forwarded fields, CORS, auth, routing, and HTTP parsers. Never construct redirects from raw `request.getHeader("Host")`.

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
public class RedirectController {
    @GetMapping("/go")
    public ResponseEntity<Void> go(
        @RequestParam String destination
    ) {
        URI target;
        if ("home".equals(destination)) {
            target = URI.create("/");
        } else if ("reports".equals(destination)) {
            target = URI.create("/reports");
        } else {
            return ResponseEntity.badRequest().build();
        }
        return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .location(target)
            .build();
    }
}
~~~

### 27.1. ForwardedHeaderFilter and trust policy

Spring provides mechanisms to process or strip forwarded headers; pick a strategy matching gateway topology and runtime version. Avoid having the container and filter interpret metadata with conflicting rules. If forwarding headers are untrusted, strip them; if trusted, block direct backend access and verify proxy identity.

### 27.2. Servlet containers must be checked independently

Tomcat, Jetty, or Undertow each have their own header size/count limits, duplicate handling, and strictness. Spring controller unit tests do not prove HTTP/1 framing was safely normalized.

## 28. Nginx reverse proxy: single-host illustration

An ingress can **reset metadata** instead of forwarding client-supplied values. Incomplete illustrative configuration:

~~~nginx
server {
    listen 443 ssl;
    server_name reports.example.test;

    location / {
        proxy_pass http://internal_reports;

        proxy_set_header Host reports.example.test;
        proxy_set_header X-Forwarded-Host reports.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Request-ID $request_id;
    }
}
~~~

### 28.1. Client IP behind a CDN

`$remote_addr` may be the proxy/CDN hop rather than the client. If client IP is needed, configure real-IP trusted sources and strip/normalize `X-Forwarded-For` properly; never trust raw `$http_x_forwarded_for` as authority.

### 28.2. Fixed Host does not fit every architecture

Multi-domain SaaS requires a trusted domain registry, ownership checks, and tenant authorization. Never switch to raw `$http_x_forwarded_host` to support multiple hosts.

### 28.3. Omitted elements

Production requires TLS cert/key, a default server for unknown Hosts, body/header limits, connection timeouts, auth/ACL/mTLS, proxy error pages, rate limits, upstream health checks, WebSocket upgrades when needed, and logging/redaction. Never copy-paste as a full production config.

## 29. Ingress identity: proxies, mTLS, and custom internal headers

~~~mermaid
flowchart TD
    A["External client request"] --> B["Edge checks Host/framing"]
    B --> C["Strip/replace internal metadata"]
    C --> D["Authenticated service channel"]
    D --> E["Backend actor identity context"]
    E --> F["Resource/tenant authorization"]
    G["Client X-User-ID"] -. "Not authority" .-> C
~~~

### 29.1. Principles

1. Public edge validates host and HTTP parsing/framing.
2. Edge strips/rewrites internal identity/forwarding metadata.
3. Backend accepts traffic only from trusted ingress via ACL, mTLS, or auth.
4. Backend verifies service/actor context and authorization.
5. Applications never grant authority from self-declared header names.
6. Logs distinguish client metadata from trusted context.
7. CORS/cache/tenant decisions align with ingress config.

### 29.2. SNI and Host differ

TLS SNI primarily assists TLS routing; HTTP authority is request metadata. They can differ in proxy topologies, requiring a routing consistency policy; never use either as user authentication.

### 29.3. CDNs shift boundaries

A CDN can change protocol versions, Host/Forwarded headers, and cache keys. After adding a CDN, re-verify host/proxy trust, cache partitioning, secure schemes, origins, and direct origin restrictions.

## 30. Unit tests do not replace server/proxy integration tests

A test constructing a mock object:

~~~javascript
const fake = { headers: { host: "reports.example.test" } };
~~~

does not simulate raw duplicate headers, malformed HTTP/1 lines, or HTTP/2 pseudo-header handling.

| Layer | Proves |
| --- | --- |
| Pure helper unit | Enum, URL, filename, origin policy |
| Framework integration | Middleware, routes, errors/headers |
| HTTP server integration | Server parser, limits |
| Reverse-proxy integration | Forwarding, framing, Host authority |
| Browser integration | CORS, cookies, CSP, redirects |
| Resource tests | Bounded large headers/slow connections |

### 30.1. Beware “false-green tests”

Mocking `req.ip` does not prove the proxy selects the real IP. Unit-testing `chooseRedirect` does not prove the real route calls that helper. An object map cannot test duplicate HTTP fields.

### 30.2. Test malformed protocols only in authorized environments

Request smuggling/framing tests can disrupt connection state. Run them only in isolated staging/CI against synthetic endpoints, with bounded requests and downstream observers; never probe production or third-party systems.


## 31. Header handling security test matrix

A regression matrix must link **input class**, **expected policy**, and **observable side effects**, not just HTTP status.

| Scenario | Expected | Negative assertions |
| --- | --- | --- |
| Request with valid Host | Routes to right tenant/domain | No cross-tenant data leakage |
| Unknown Host | Rejects/routes to safe default | Never sends reset/redirect link using unknown host |
| Host with out-of-policy port | Rejects/canonicalizes per contract | Does not bypass domain allowlist |
| Spoofed client Forwarded Host | Stripped or ignored | Does not alter public origin |
| Client-forged Forwarded Proto HTTPS | Untrusted outside ingress | Does not elevate trust/corrupt cookies |
| Spoofed Forwarded For IP | Never used as actor identity | Does not bypass ACL/rate policy |
| Duplicate Authorization | Rejects ambiguity per protocol | Does not arbitrarily pick one credential |
| Duplicate Cookie names | Clear parser/auth policy | Does not confuse session actor |
| Out-of-allowlist Origin | No CORS read access granted | No arbitrary credentials allowed |
| Wrong Origin scheme/port | Does not match exact origin | Does not cache wrong CORS response |
| Invalid locale header | Default/reject per contract | No dynamic template/SQL |
| Invalid Content-Type | Controlled unsupported-media | Does not select unsafe parser |
| Malformed/oversized headers | Ingress rejects/limits | No process/job triggered |
| CRLF in response field source | Rejected/safe header API | Adds no unintended response fields |
| External redirect URL | Rejected if local-only policy | Leaks no tokens to another origin |
| Unusual Content-Disposition filename | Safe filename serializer | Leaks no storage path |
| Client-sourced dynamic CSP | Fixed security policy | Does not widen script origins |
| Private data caching | Private/no-store per policy | No cross-user cache |
| Conflicting framing indicators | Rejected before backend | No request boundary mismatch |
| HTTP/2 downgrade | Canonical protocol translation | Backend does not interpret differently |
| Proxy `Connection` manipulation | Hop-by-hop policy | Internal auth header not dropped |
| Error before controller | Public-safe error | No stack/token/proxy details |
| Very long client Request ID | Replaced/rejected bounded | No log/metric overload |
| Client-supplied tenant header | Not authority | No cross-tenant write |
| Stored header value into HTML | Output encoded | No DOM execution |
| WebSocket Upgrade on wrong route | Rejected | No auth/rate bypass |
| Direct backend access | ACL/mTLS policy | Does not trust forwarded metadata |
| CDN cache key variation | Tenant-safe key | No cache poisoning |

### 31.1. Do not expect identical status codes everywhere

A malformed request at the HTTP parser may close the connection or return an edge status, differing from a controller validation error. Test against **each layer's contract**, rather than forcing everything to JSON 422.

### 31.2. Assert post-response state

For privileged mutations, invalid headers must cause zero DB writes, queue events, webhooks, emails, or file publishes. For post-commit errors, test idempotency and reconciliation separately.

### 31.3. Header tests must use synthetic data

Never put real tokens/session IDs into CI. Use synthetic values such as `TEST_TOKEN_DO_NOT_USE`, `tenant_test_a`, `tenant_test_b`, and fake hostnames under `.test`.

## 32. Supertest: verifying Express response/redirect contracts

Assuming `app` from section 23 is exported, tests verify ordinary route behavior:

~~~javascript
import request from "supertest";
import { strict as assert } from "node:assert";
import { app } from "./app.js";

describe("header policy", () => {
  it("uses fixed redirect mapping", async () => {
    const response = await request(app)
      .get("/go")
      .query({ destination: "reports" });

    assert.equal(response.status, 303);
    assert.equal(response.headers.location, "/reports");
  });

  it("rejects unknown redirect destination", async () => {
    const response = await request(app)
      .get("/go")
      .query({ destination: "external" });

    assert.equal(response.status, 400);
    assert.equal(
      response.body.error.code,
      "INVALID_DESTINATION"
    );
    assert.equal(response.headers.location, undefined);
  });

  it("ignores spoofed request id on response", async () => {
    const response = await request(app)
      .get("/public-origin")
      .set("X-Request-ID", "ATTACKER_CONTROLLED");

    assert.notEqual(
      response.headers["x-request-id"],
      "ATTACKER_CONTROLLED"
    );
    assert.match(
      response.headers["x-request-id"],
      /^req_/
    );
  });

  it("does not use X-Forwarded-Host as origin", async () => {
    const response = await request(app)
      .get("/public-origin")
      .set("X-Forwarded-Host", "fake.example.test")
      .set("X-Forwarded-Proto", "http");

    assert.equal(response.status, 200);
    assert.equal(
      response.body.origin,
      "https://reports.example.test"
    );
  });
});
~~~

### 32.1. Not yet a protocol-level test

`Supertest` exercises Express/HTTP server under test harnesses; it verifies route/middleware behavior, yet **does not replace** raw HTTP duplicate/framing tests through a proxy. `app` from section 23 must be exported accordingly, and test runner/module syntax configured for the project version.

### 32.2. Avoid sending raw CRLF via unsupported HTTP clients

Client runtimes may reject raw CRLF before a request ever leaves for the server. To test response setters on invalid values, use **pure helper/service unit tests** and a separate sandbox protocol harness; an exception thrown by the test client is not proof the backend rejected it.

### 32.3. Real tests must verify Host policy independently

The Express sample only sets a fixed origin and `trust proxy=false`; it **does not include Host allowlist middleware**. If the deployment must reject unknown Hosts, configure it at ingress/application and add integration tests; never claim the four tests above proved it.

## 33. FastAPI TestClient: Host and correlation ID

Using the app from section 25, set `base_url` to match the allowed hostname:

~~~python
from fastapi.testclient import TestClient
from app import app

client = TestClient(
    app,
    base_url="https://reports.example.test",
)

def test_allowed_host_gets_normal_response():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_unknown_host_is_rejected():
    response = client.get(
        "/health",
        headers={"Host": "unknown.example.test"},
    )

    assert response.status_code == 400


def test_client_request_id_not_reflected():
    response = client.get(
        "/health",
        headers={"X-Request-ID": "FAKE_CLIENT_TRACE"},
    )

    assert response.status_code == 200
    assert response.headers["x-request-id"] != (
        "FAKE_CLIENT_TRACE"
    )
    assert response.headers["x-request-id"].startswith(
        "req_"
    )


def test_forwarded_host_does_not_change_public_host_policy():
    response = client.get(
        "/health",
        headers={
            "X-Forwarded-Host": "unknown.example.test",
            "X-Forwarded-Proto": "http",
        },
    )

    # Example app does not use forwarded host to override Host.
    assert response.status_code == 200
~~~

### 33.1. Middleware can return errors before the request-ID middleware

`TrustedHostMiddleware` can emit a 400 response before reaching the request-ID middleware depending on middleware ordering. Never assert `X-Request-ID` on every 400 unless ingress/error policy guarantees it.

### 33.2. TestClient does not simulate a proxy network

These tests verify only ASGI/Starlette app behavior. Separate network ingress tests are needed for trusted client IP, H2-to-H1 conversion, direct-to-backend ACLs, and header normalization.

### 33.3. Verify media type/bounds

If routes accept JSON/XML/multipart bodies, add malformed parser input, oversized body, and MIME mismatch tests to prove parser selection/budgets; `/health` is not responsible for that.

## 34. Go httptest: unknown Host cannot bypass via forwarded metadata

Assume `handler` from section 26 lives in the same package:

~~~go
package main

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestKnownHost(t *testing.T) {
    req := httptest.NewRequest(
        http.MethodGet,
        "http://reports.example.test/",
        nil,
    )
    rec := httptest.NewRecorder()

    handler(rec, req)

    if rec.Code != http.StatusOK {
        t.Fatalf("status=%d", rec.Code)
    }
}

func TestUnknownHostRejected(t *testing.T) {
    req := httptest.NewRequest(
        http.MethodGet,
        "http://reports.example.test/",
        nil,
    )
    req.Host = "unknown.example.test"
    req.Header.Set(
        "X-Forwarded-Host",
        "reports.example.test",
    )

    rec := httptest.NewRecorder()
    handler(rec, req)

    if rec.Code != http.StatusBadRequest {
        t.Fatalf("status=%d", rec.Code)
    }
}

func TestOnlyKnownRedirect(t *testing.T) {
    req := httptest.NewRequest(
        http.MethodGet,
        "http://reports.example.test/go?destination=reports",
        nil,
    )
    rec := httptest.NewRecorder()

    handler(rec, req)

    if rec.Code != http.StatusSeeOther {
        t.Fatalf("status=%d", rec.Code)
    }
    if got := rec.Header().Get("Location"); got != "/reports" {
        t.Fatalf("location=%q", got)
    }
}
~~~

### 34.1. This is a handler test, not a raw parser test

`httptest.NewRequest` creates a pre-constructed `Request` struct and does not test malformed header framing. To test the server parser, use `httptest.NewServer` or a dedicated network harness; to test proxies, send requests through an actual test proxy.

### 34.2. Exact Host policies may not fit multi-domain setups

If a deployment supports custom domains/ports, do not copy exact-hostname tests into a wrong allowlist. Generate test fixtures for valid/invalid/ownership cases from the domain registry.

## 35. Regressions for CRLF and header-to-sink flows

Separate two layers:

**Response serialization:** does the framework reject raw newlines/control chars in header values?

**Business header policy:** does the app reject or properly handle `Location`, `Content-Disposition`, `Set-Cookie`, `X-Request-ID`, cache/CORS/redirect URLs?

### 35.1. Unit tests for field-specific validation

Example helper allowing only enum redirect codes:

~~~python
DESTINATIONS = {
    "home": "/",
    "reports": "/reports",
}

class InvalidDestination(ValueError):
    pass

def safe_redirect_destination(value):
    if type(value) is not str:
        raise InvalidDestination("INVALID_TYPE")
    if value not in DESTINATIONS:
        raise InvalidDestination("INVALID_DESTINATION")
    return DESTINATIONS[value]
~~~

Unit tests:

~~~python
import pytest

@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("home", "/"),
        ("reports", "/reports"),
    ],
)
def test_known_redirects(value, expected):
    assert safe_redirect_destination(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "http://unknown.example.test/",
        "//unknown.example.test/",
        "",
        "reports extra",
        "reports\nOTHER",
        ["reports"],
        None,
    ],
)
def test_bad_redirect_input_rejected(value):
    with pytest.raises(InvalidDestination):
        safe_redirect_destination(value)
~~~

### 35.2. What does this test prove?

It proves a **fixed mapping helper** forbids arbitrary Location values. It does not prove the real framework handler calls the helper; integration tests must assert response `Location` never uses raw user input.

### 35.3. Never use a CRLF test to claim full open-redirect protection

An absolute URL without newlines can still redirect out of policy. A filename with safe ASCII can still disclose a filesystem path. Every field needs its own **semantic tests**.

### 35.4. Header-derived data flowing to HTML/SQL/logs needs separate tests

`User-Agent` or `Referer` is text data; if stored in SQL, bind values; if displayed in an admin dashboard, use text binding/contextual encoding; if logged, use structured serialization/redaction. Succeeding at HTTP header parsing does not turn data into trusted HTML/SQL syntax.

## 36. Proxy/gateway integration: observable assertions

Execute inside an **authorized test environment**, with gateway and backend logging/mock observers recording normalized requests.

### 36.1. Steps

1. Stand up an ingress chain matching production with test domains/tenants.
2. Send baseline requests to verify normal routing.
3. Send client-declared forwarded headers with **spoofed values**.
4. Record backend-observed Host, scheme, client IP metadata, and actor context.
5. Compare against policy: trust only the right hop, never raw client fields.
6. Exercise duplicate/malformed framing classes via a controlled protocol test tool.
7. Confirm ambiguous requests are rejected at ingress with **zero backend side effects**.
8. Verify error responses, CDN cache, CORS, and trace IDs match the contract.
9. Verify direct origin access is blocked or ignores forwarded metadata.

### 36.2. Best observations

- Backend observed exactly one intended request, or zero when ingress rejected.
- No unauthorized identity/tenant shift.
- No unexpected route/host/scheme change.
- No duplicated jobs, writes, or stream events.
- No raw secret/header leaks in public bodies/logs.
- No cross-tenant cache contamination.

### 36.3. Avoid concluding from a single status code

A 400 from the edge does not guarantee the backend received zero anomalous bytes. Conversely, a 200 from a test endpoint does not prove all hops align unless tests inspect actual forwarding metadata.

### 36.4. Never generate request-smuggling proofs on production

Such requests can trigger parser disagreements, leave connections in bad states, or affect other users' traffic. Use isolated staging, synthetic traffic, bounded tests, owner approval, and cleanup.

## 37. Property-based and fuzz testing for header policies

Header values span many formats/lengths/characters; property-based tests help catch edge cases.

### 37.1. Header validator properties

- Every value valid under field-specific grammar is accepted with stable normalized output.
- Every out-of-allowlist value is rejected cleanly.
- CR/LF/control characters are never accepted in token/enum-only fields.
- Normalized output never contains newlines when emitted as a header value.
- Normalization is idempotent where required by contract.
- Invalid requests never reach privileged handlers.
- Header names/values are bounded in length/cost.
- Case variations never alter authentication semantics.

### 37.2. Randomly generated inputs

- ASCII letters/digits/separators within token grammar.
- Unicode, combining marks, bidirectional controls.
- Empty, very long, repeated delimiters.
- Differing header name casings.
- Quoted values and semicolons/commas depending on field.
- Objects/arrays/null when validators accept runtime values, not only bytes.
- Malformed URLs, ports, numeric fields.
- Duplicate raw fields — only in a **protocol-level harness**, not object maps.

### 37.3. Resource caps during fuzzing

Never blast gigabytes of headers or unbounded requests at CI/production. Apply input-size caps, timeouts, memory/connection quotas, process isolation, and synthetic data. Whenever a generator finds a counterexample, save it as a deterministic regression fixture.

### 37.4. Snapshot testing is not enough

A snapshot of raw response headers can change during framework updates; blindly updating snapshots can silently approve losing CSP/cache/cookie attributes or widening CORS. Combine **schema/policy assertions** with snapshots and review every diff intentionally.


## 38. Case study: Host poisoning and cache confusion in multi-tenant SaaS

Suppose a multi-tenant asset management platform deploys:

~~~text
Browser/mobile
  -> CDN
  -> API gateway
  -> Web app
  -> Authentication/email workers
  -> Database + object storage
~~~

Tenants can configure custom domains after **ownership verification**. The app generates password-reset emails, views invoices, and downloads reports. Headers like `Host`, `X-Forwarded-Host`, `Origin`, `X-Tenant-ID`, and `X-Request-ID` travel across the system, yet **none of these fields proves actor or tenant identity by itself**.

### 38.1. Risky initial code

~~~javascript
// ANTI-PATTERN: illustrates multiple mistakes at once.
async function sendResetEmail(req, res) {
  const host =
    req.headers["x-forwarded-host"] ||
    req.headers.host;

  const resetUrl =
    "https://" + host + "/reset?token=" + token;

  await email.send({
    to: req.body.email,
    link: resetUrl,
  });

  res.setHeader(
    "X-Request-ID",
    req.headers["x-request-id"]
  );
  res.json({ ok: true });
}
~~~

Risks:

1. `X-Forwarded-Host` can be client-supplied if the gateway does not strip/rewrite it.
2. Password-reset link uses an unverified hostname.
3. Reset token can leak when an absolute URL points to an unintended origin.
4. Raw request ID is copied to response headers and may cause log/tracing spoofing.
5. Email address, tenant, and account ownership are neither validated nor authorized.
6. Rate limiting may rely on spoofed client IP metadata.
7. The app may enqueue an email job before noticing an invalid host.
8. Caches may share private responses across actors/tenants.
9. Errors may echo raw host, token, cookie, or internal stacks.
10. Custom domain routing may conflict with authentication scope.

### 38.2. Redesigning trust boundaries

~~~mermaid
flowchart TD
    A["Untrusted request"] --> B["CDN: TLS/authority/framing"]
    B --> C["Gateway: normalize forwarding metadata"]
    C --> D["Verified domain registry"]
    D --> E["Tenant + actor authorization"]
    E --> F["Account/rate/abuse policy"]
    F --> G["Canonical reset origin"]
    G --> H["Idempotent email outbox"]
    H --> I["Email worker"]
    J["Client Host/X-Forwarded-Host"] -. "No authority" .-> C
    K["Raw X-Request-ID"] -. "Server-generated correlation" .-> F
    D -->|Unknown host| L["Safe rejection + no job"]
~~~

Instead of concatenating `Host` into reset URLs, the server selects a **fixed first-party origin** or the origin of a verified domain bound to the right tenant. Reset tokens must follow auth policy (one-time, expiry, rate limit, never logged raw). Workers send only to verified recipients/accounts.

### 38.3. Separated policies

- **Host:** only hosts/domains in a governed registry.
- **Forwarded metadata:** gateway strips/rewrites; backend trusts only trusted hops.
- **Actor/tenant:** auth context, never raw `X-Tenant-ID`.
- **CORS:** exact origin allowlist, never unconditional Origin reflection.
- **Cache:** partitioned by tenant/actor and response class; never mis-cache private data.
- **Error:** fixed code/message, never echoing raw headers/tokens.
- **Tracing:** server/trusted-proxy issued IDs with length/charset bounds.
- **Email:** enqueue no job on invalid host/actor; enforce idempotency.
- **Routing:** public domain registry must align across CDN/gateway/backend.

### 38.4. Regression matrix

| Scenario | Expected |
| --- | --- |
| Valid first-party host | Canonical first-party URL |
| Unknown Host | Rejected, zero email jobs |
| Custom domain verified for tenant A | Uses tenant A origin per policy |
| Tenant B Host with actor A | Grants no tenant B permissions |
| Client spoofs forwarded host/proto | Gateway strips/overwrites, link unchanged |
| Client spoofs forwarded client IP | Does not bypass abuse policy |
| Host case/port variations | Canonicalized/rejected consistently |
| Origin outside allowlist | Grants no CORS read access |
| Conflicting auth header and cookie | Rejected/selected per precedence contract |
| Raw tenant header | Never becomes actor authority |
| Long/invalid request ID | Mints/uses bounded trusted ID |
| Malformed framing | Edge rejects, zero backend jobs |
| 502 gateway error | Public-safe error page/headers |
| Email worker retry | No duplicate sends beyond idempotency policy |
| CDN cache across tenants | No cross-tenant response reuse |
| Direct backend access | Blocked or ignores forwarded headers |
| Framework/proxy upgrade | Regression suite re-run |

### 38.5. Do not inspect only the email body

A link with the right hostname while the rate limiter still reads spoofed IPs or the CDN mis-caches responses is **not done**. Tests must cover actor/tenant, forwarded metadata, output URLs, cache policy, DB/outbox state, logs, and response headers.

## 39. Field-specific policy instead of “sanitize every header”

A single helper stripping a few characters is rarely enough. Define a **typed policy** for each header usage:

| Purpose | Source | Protection |
| --- | --- | --- |
| UI language | `Accept-Language` | Parser + supported locale mapping |
| Post-login redirect | Route/query/referer | Fixed destinations or verified URL policy |
| Download filename | Record metadata | Content-Disposition builder, safe name |
| Correlation | `X-Request-ID` | Trusted provenance, bounds |
| Client IP | `Forwarded`/`X-Forwarded-For` | Trusted chain |
| Public links | Host/forwarded host | Canonical origin/domain registry |
| Tenant scope | Custom header | Trusted actor context + authorization |
| CORS | `Origin` | Parsed exact origin allowlist |
| Cache | Actor/data classification | Server-owned Cache-Control/Vary |
| Authentication | `Authorization`/`Cookie` | Auth middleware, conflict policy |
| Browser security | CSP/HSTS/cookie attributes | Deployment-owned settings |
| Body parsing | `Content-Type`/encoding | Allowlisted parsers + limits |
| Export format | Custom format header | Enum → fixed renderer/argv |
| Query/filter | Custom query header | Typed DSL, parameterization |
| Error metadata | Exceptions/upstream headers | Fixed public code + redacted logs |

### 39.1. Example: locale enum never becomes a template path

~~~python
SUPPORTED_LOCALES = {
    "vi": "vi",
    "vi-VN": "vi",
    "en": "en",
    "en-US": "en",
}

def canonical_locale(value):
    # Helper for a single locale code,
    # NOT a parser for an entire Accept-Language field.
    if type(value) is not str:
        raise ValueError("INVALID_LOCALE")
    return SUPPORTED_LOCALES.get(value, "vi")
~~~

Real `Accept-Language` carries lists/quality factors; parse with a field-specific parser and map to supported locales. Never use raw locale strings to construct `templates/{lang}/...` paths or dynamic class loaders.

### 39.2. Example: filename differs from file path

A `Content-Disposition` filename should be **display metadata**; the file path read from disk must come from an authorized server-managed asset ID. Use framework APIs to serialize `filename`/`filename*` with proper grammar and encoding rather than concatenating raw filenames, blindly URL-encoding, or reading files by client-supplied names.

### 39.3. CORS, caching, and middleware ordering interact

When the server emits `Access-Control-Allow-Origin` per allowed Origin, align `Vary: Origin`/cache keys accordingly; if data is private, enforce cache partitioning/no-store. If CORS middleware runs only after the controller, error responses may lack headers and break clients. Test the **real chain**, including 4xx/5xx and preflights.

### 39.4. When adding new middleware

Adding tracing, i18n, compression, proxy forwarding, or auth middleware can alter header interpretation and parse/auth ordering. Add tests for the **final decision at each layer** and update trust policies whenever topology changes.

## 40. Common misconceptions

**“Headers are just metadata, so they are trustworthy.”** False. Clients can send most request headers.

**“Different letter casing in a header name makes a different field.”** False. HTTP field names have case-insensitive semantics.

**“All duplicate headers are joined with commas.”** False. It depends on field/protocol/parser; response `Set-Cookie` has special semantics.

**“Host points to the backend IP, so it's a valid domain.”** False. Clients choose which hostname to send to that IP.

**“X-Forwarded-For is definitely created by the proxy.”** Not if ingress fails to strip/rewrite.

**“Taking the first IP in X-Forwarded-For is always right.”** No. It depends on the trusted proxy chain.

**“Setting trust-proxy=true is always safer.”** No. If sources are untrusted, spoofing becomes trivial.

**“Client X-Request-ID is an actor identity.”** No. It is merely an unverified tracing hint unless validated.

**“HTTPS prevents Host header poisoning.”** False. TLS and HTTP authority are separate layers.

**“HTTP/2 has no request smuggling.”** Cannot be assumed if a gateway translates to HTTP/1.1 and parsers disagree.

**“Just raise MaxHeaderBytes to fix smuggling.”** False. Limits do not cure parser disagreements.

**“A 400 from the edge proves the backend received nothing.”** No. Downstream observation is required.

**“Stripping CRLF prevents all header injection.”** No. Open redirects, CORS, caching, and identity confusion remain.

**“setHeader didn't error, so Location is safe.”** No. Syntactically valid URLs can still violate allowlists.

**“Valid Origin should be echoed in ACAO.”** No. An exact origin policy is needed.

**“CORS replaces authentication.”** No. CORS is a browser read policy.

**“Vary: Origin suffices against cross-tenant data leaks.”** No. Cache keys, actor auth, and data classification are still needed.

**“With CSP, output encoding is unnecessary.”** No. CSP is defense in depth and does not fix underlying SQL/HTML injection.

**“HSTS can rely on unchecked X-Forwarded-Proto.”** No. Scheme must come from trusted deployment/ingress.

**“Set-Cookie only needs a random value.”** No. Attributes, scope, TTL, and security semantics matter.

**“Client X-Tenant-ID grants tenant permissions.”** No. Identity comes from trusted auth context.

**“Proxies copying every header is simplest.”** Dangerous for hop-by-hop and internal identity headers.

**“Parsed headers are safe to concatenate into SQL/HTML/logs.”** False. Binding/encoding/structured serialization remain required.

**“Content-Type JSON means the body matches schema.”** No. Parse + validate are needed.

**“A body limit stops decompression bombs automatically.”** Not if applied at the wrong stage or without bounding decompressed size/ratio.

**“A single TestClient test verifies Nginx/CDN.”** No. Proxy integration tests are needed.

**“A 422 response guarantees zero DB side effects.”** No. Writes may have occurred before validation.

**“Adding a CDN does not change the threat model.”** False. Caching, Host, protocol translation, and forwarding can all shift.

**“Every error uses one JSON envelope even when the edge returns 400.”** Not by default; the error response contract depends on the layer producing the error.


## 41. Code review checklist — Web server header handling

This checklist helps reviewers verify **traffic, permissions, and data flow** instead of checking only for CRLF in a few requests.

### 41.1. HTTP parser, protocol, and reverse proxy

1. Is there a clear inventory of **client → CDN → gateway → web server → app**?
2. Are versions/runtimes of every HTTP parser in the chain known?
3. Where does HTTP/2/3 → HTTP/1.1 translation occur?
4. Are header count/bytes/request-line length bounded?
5. Are header-read timeouts and connection/request quotas enforced?
6. Is there a policy rejecting malformed request headers at ingress?
7. Are duplicate `Host`, `Authorization`, and conflicting length indicators tested?
8. Is `Content-Length`/`Transfer-Encoding` framing standardized across layers?
9. Are framing ambiguities rejected or normalized **before the backend**?
10. Are hop-by-hop fields and `Connection` handling checked during proxy forwarding?
11. Do WebSocket/Upgrade routes have dedicated policies and authN/authZ?
12. Are HTTP/2 pseudo-header rules verified across proxies?
13. Are connection reuse/pipelining tested on permitted servers?
14. Is direct-to-origin access blocked when the app is meant only for a trusted gateway?
15. Do you observe what the backend actually receives after proxy normalization?
16. Is there a process to patch/update the HTTP stack on security advisories?
17. Are CDN/gateway error pages tested, not only controller errors?
18. Are gateway controls distinguished from application controls?

### 41.2. Trust, routing, and identity

19. Is `Host`/authority allowlisted or mapped through a verified domain registry?
20. Are host casing, ports, IDNA, and unknown domains checked per deployment?
21. Is Host/SNI/forwarded-host consistency checked where required by routes?
22. Do security-sensitive links use a canonical trusted origin?
23. Are password resets/OAuth callbacks prevented from using raw Host/`X-Forwarded-Host`?
24. Are trusted proxy sources and hop ordering explicitly defined?
25. Does the gateway strip/rewrite client-supplied internal/forwarding headers?
26. Is `trust proxy=true` avoided unless topology-aware controls exist?
27. Is `Forwarded` parsed according to grammar rather than arbitrary splitting?
28. Is client IP selected using a proxy-chain-aware policy?
29. Is IP never used alone as user authorization?
30. Are `X-User-ID`/`X-Tenant-ID` treated as untrusted when coming from clients?
31. Does the backend enforce service authentication/mTLS/network ACLs?
32. Is actor/tenant/resource authorization independent of hostname?
33. Are Host/forwarded-header bypasses tested across multi-tenant boundaries?
34. Are duplicate or conflicting auth headers/cookies governed by an explicit policy?
35. Is trusting “username”/roles from arbitrary headers prevented?
36. Do logs/audits distinguish client metadata from trusted context?

### 41.3. Header values, output sinks, and security policies

37. Does code use framework response header APIs rather than concatenating raw lines?
38. Are header names fixed or allowlisted per field contract?
39. Are CRLF/control chars/lengths checked in custom response values?
40. Do redirect targets use fixed mappings or allowlisted parsed origins/paths?
41. Does `Content-Disposition` use a safe filename builder rather than raw storage paths?
42. Does `Set-Cookie` use the cookie API with appropriate Secure/HttpOnly/SameSite?
43. Are sessions/tokens kept out of responses/logs/caches?
44. Is `Content-Type` parsed per media grammar instead of substring checks?
45. Do body parsers enforce appropriate MIME, encoding, and resource budgets?
46. Are decompressed size/ratio/time limited when compression is enabled?
47. Does `Accept-Language` map strictly to supported locales rather than dynamic template paths?
48. Is `Origin` compared against an origin allowlist including scheme/host/port?
49. Does credentialed CORS avoid wildcard allow-origin?
50. Are `Vary`/cache keys accurate when responses vary by Origin/locale?
51. Is Cache-Control chosen by the server based on data sensitivity/auth context?
52. Does the CDN partition caches properly by actor/tenant/domain?
53. Is CSP server-controlled with proper nonce provenance/entropy?
54. Are HSTS/HTTPS/cookie security independent of client-spoofed proto?
55. Are security headers present on required error/redirect/static paths?
56. Does header text entering SQL/NoSQL use parameter/typed binding?
57. Does header text entering shell/template/HTML/JS/CSV/logs have contextual protection?
58. Are custom upstream metadata headers restricted and internal header overrides forbidden?
59. Is error metadata standardized instead of dumping raw exceptions/headers?
60. Do correlation IDs/tracing baggage enforce provenance, size, and redaction policies?

### 41.4. Testing, deployment, and operations

61. Are there unit tests for enum, redirect, locale, filename, and origin helpers?
62. Are there tests for uppercase/lowercase field names per HTTP semantics?
63. Are there raw duplicate-header tests at the HTTP/server layer?
64. Are there tests for Host spoofing and spoofed forwarded host/proto/client IP?
65. Are there proxy integration tests on real topology/versions?
66. Does a backend observer confirm **ambiguous requests are never processed**?
67. Are there CORS/cookie/CSP/cache browser/integration tests?
68. Are invalid headers tested to confirm zero DB/queue/email/file side effects?
69. Are public errors tested to ensure no tokens, raw headers, stacks, or paths leak?
70. Are rate/abuse policies tested against spoofed client IP bypasses?
71. Do synthetic tenants verify cross-tenant data/cache partitioning?
72. Are resource/timeout tests bounded and never run against production?
73. Are snapshot diffs reviewed rather than auto-updated?
74. Are synthetic fixtures used in CI without real tokens/PII?
75. Are middleware ordering and response headers verified on 4xx/5xx?
76. Are security regressions run after CDN/proxy/HTTP server/framework changes?
77. Does each trusted header have an owner and documented policy?
78. Is domain ownership/custom domain onboarding re-verified if routing changes?
79. Does monitoring alert on rejected malformed/proxy-mismatch events without logging raw secrets?
80. Are root causes fixed at the parser/proxy rather than merely masking responses?

**Completion criterion:** saying “we have a WAF”, “the framework blocks CRLF”, or “we use HTTPS” **is insufficient evidence**. For every critical boundary, identify the source, parser, trusted metadata policy, sink, tests, and verified runtime.

## 42. Practice exercises

### Exercise 1 — Draw the trust boundary

A system has browser → CDN → Nginx → Express → worker.

**Task:** list which headers appear at each hop, which layer is authoritative for trusted client IP/scheme/host, and how to prevent clients from spoofing `X-User-ID`.

### Exercise 2 — Host header poisoning

An API builds password-reset emails using `req.headers.host`.

**Task:** replace with a canonical first-party origin/verified custom domain registry and test that an unknown Host triggers zero email sends.

### Exercise 3 — Trust proxy

Express enables `app.set("trust proxy", true)` while the backend can still receive direct requests.

**Task:** state the risks, how to choose trusted hops, ACL/mTLS controls, and integration tests proving forwarding metadata cannot be spoofed.

### Exercise 4 — `X-Forwarded-For` chain

A client sends a pre-populated `X-Forwarded-For` chain before reaching the CDN and gateway.

**Task:** explain why taking the first element is not always right, design a topology-based policy, and avoid using a static IP as access authority.

### Exercise 5 — CRLF response splitting

An application concatenates `Location` into raw HTTP text.

**Task:** migrate to framework response APIs and allowlisted destinations, and test control characters and open redirects separately.

### Exercise 6 — Duplicate Authorization

Gateway and backend handle duplicate `Authorization` fields differently.

**Task:** identify the ambiguity, pick a rejection policy, write raw HTTP/ingress tests, and contrast with controller unit tests.

### Exercise 7 — `Content-Length`/`Transfer-Encoding` conflict

An HTTP/1.1 proxy/backend pair can interpret message framing differently.

**Task:** state the invariant “reject ambiguity or parse identically”, design a lab test with an observer, and avoid sending malformed probes to production.

### Exercise 8 — HTTP/2 → HTTP/1.1

An application runs behind a CDN translating HTTP/2 to HTTP/1.1.

**Task:** identify semantics that must align during translation: pseudo-headers, authority, connection-specific fields, and framing.

### Exercise 9 — Header size budgets

A service may receive many custom headers and an `X-Request-ID` thousands of characters long.

**Task:** design count/byte/time limits at ingress and field-specific bounds in the app, testing that logs/metrics are not overloaded.

### Exercise 10 — Correlation ID

A client sends a fake `X-Request-ID` containing control characters.

**Task:** generate an opaque server ID or trust only verified upstreams, and test that body/headers/logs never reflect the raw value.

### Exercise 11 — CORS reflection

An app reflects raw `Origin` in `Access-Control-Allow-Origin` while enabling credentials.

**Task:** design an exact origin allowlist, `Vary` policy, and tests for unknown origins/ports/schemes/`null`.

### Exercise 12 — Multi-tenant caching

A CDN caches `GET /reports` while the backend picks tenants from `Host` and actor.

**Task:** design cache keys/Cache-Control/tenant partitioning and test that two tenants never receive each other's data.

### Exercise 13 — Cookie attributes

An endpoint builds `Set-Cookie` via concatenation from request data and omits `HttpOnly`.

**Task:** switch to the framework builder, select attributes, and write integration tests for both success and error responses.

### Exercise 14 — Content-Disposition

Users name reports using quotes, Unicode, and path strings.

**Task:** separate file storage path from display filename, use a properly encoded header serializer, and test for zero CRLF/path leaks.

### Exercise 15 — Content-Type parser selection

Code checks `contentType.includes("json")` and passes the body to an unbounded parser.

**Task:** use a media-type parser, strict DTO, and body/decompression bounds, and test malformed Content-Type/bodies.

### Exercise 16 — Security headers on errors

The framework emits JSON errors with CSP and no-store; Nginx emits an HTML 502 missing those headers.

**Task:** design a proxy error policy checking content-type, cache, no stack/internal hostnames, and request tracing.

### Exercise 17 — Go Host validation

Using `net/http`, write an `httptest` proving an unknown Host is rejected even when `X-Forwarded-Host` carries an allowed value.

**Task:** note the limits of handler-level tests when trying to verify raw parser behavior.

### Exercise 18 — Spring ForwardedHeaderFilter

An app enables container forwarded settings alongside the filter and may receive direct traffic.

**Task:** build a trusted-proxy strategy, select appropriate remove-only/processing mode, and test host/proto/client IP.

### Exercise 19 — Stored header values into logs/HTML

`User-Agent` or `Referer` is stored in the DB and displayed on an admin dashboard.

**Task:** test SQL value binding, structured logging, length/redaction, and DOM text encoding rather than relying solely on the HTTP parser.

### Exercise 20 — Full multi-tenant regression

A SaaS uses custom domains, CDN, cookie sessions, a reset-email worker, and report downloads.

**Task:** build a test table covering Host/X-Forwarded-*/Origin/Cookie/Authorization/cache/CSP/error/framing, distinguishing unit vs framework/proxy/browser tests and asserting zero cross-tenant side effects.

## 43. Summary

**Web server header handling** is fundamentally about **HTTP parsing, trust boundaries, and how header data is interpreted at every layer**, not merely stripping `\r`/`\n`. Request headers are generally client-controlled; forwarding metadata is trustworthy only after passing through a **verified proxy**; `Host` is not automatically a canonical public origin; and duplicate/framing behaviors must agree across CDN, gateway, web server, and framework.

Controls must align with each layer's role: the HTTP stack/proxy handles **protocol validity, framing, hop-by-hop fields, limits, and translation**; the framework handles **media types, body parsing, Host policies, CORS, and header APIs**; the application enforces **typed values, server-owned URL/cache/security policies, actor/tenant authorization, and contextual escaping**; and transport/deployment enforces **TLS, network ACLs/mTLS, trusted proxy chains, and egress controls**.

A credible test suite spans **unit validation**, **framework integration**, **raw HTTP server tests**, **reverse-proxy staging tests**, and **browser/cache behavior tests**. You cannot prove request smuggling resistance with a mock header object; you cannot prove Host poisoning immunity with a single 400; and you cannot rule out data leaks without testing downstream side effects and cache partitioning. Malformed protocol cases must run only in authorized, isolated, resource-bounded environments.

Within the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, the guiding principle holds throughout: **headers from untrusted sources remain data. Never let them elevate into authority, HTTP syntax, URLs/redirects, cache policies, SQL/OS/template/HTML syntax, or execution privileges at downstream boundaries.**
