# Header injection surface

HTTP headers are protocol fields used to convey metadata about requests and responses: destination host, content type, authentication, caching, cookies, forwarding, browser policies, and other operational details. When untrusted data enters headers without proper validation, it can alter message structure, inject extra headers, distort routing, or affect how proxies, caches, and browsers process responses.

The **header injection surface** is the set of points where external or low-trust data can influence HTTP request headers, response headers, or metadata headers used across protocols and intermediary layers. Common risks include CRLF injection, HTTP response splitting, Host header poisoning, cache poisoning, and proxy metadata spoofing. Issues such as HTTP request smuggling relate to header parsing but form a distinct flaw class that must be distinguished during assessment.

In module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, inventorying the header injection surface identifies what data enters headers, which components create or forward headers, which sources are trusted, and which controls keep message structure intact. The goal is to constrain untrusted data, align behavior across clients, gateways, proxies, and backends, and reduce the risk of spoofing routing, responses, or cached content.

## 1. HTTP headers and message structure

HTTP headers are metadata fields transmitted at the beginning of a request or response. Each field typically has a name and value, for example:

~~~~http
GET /api/v1/profile HTTP/1.1
Host: app.example.test
Accept: application/json
Authorization: Bearer <access-token>
~~~~

A response might contain:

~~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req-7f2a
~~~~

In HTTP/1.x, header lines are delimited by CRLF (carriage return and line feed); a blank line terminates the header block and begins the body. If an application concatenates user-controlled data directly into header values, invalid control characters can alter line boundaries or the header/body boundary.

HTTP/2 and HTTP/3 use frame-encoded header structures rather than line-based text as in HTTP/1. Even so, applications and proxies can translate between protocol versions. Header data must still obey name/value rules and never contain forbidden control characters. An HTTP/2 frontend does not automatically eliminate risk if requests are forwarded or downgraded to HTTP/1 at the backend.

## 2. What is header injection?

Header injection occurs when untrusted data enters a header name or value without adequate controls, allowing the data to alter the structure or semantics of an HTTP message.

Examples of data sources that can influence headers:

- Query or path parameters used to build redirects.
- User-supplied filenames inserted into `Content-Disposition`.
- Client-sent values reflected into custom headers.
- `Host` or `Forwarded` headers used to generate absolute URLs.
- Profile data used as cookie names or cookie attributes.
- Values from webhooks or partner systems placed into response headers.
- Metadata from files, reports, or imports used in download headers.
- Request IDs or correlation IDs received from clients and written into headers or logs.

Header injection does not occur only when an application manually writes responses. Proxies, API gateways, middleware, frameworks, serverless adapters, and logging pipelines can also generate or modify headers from input data.

### Header name and header value

Header names must conform to HTTP token character rules and should not come directly from user data. Header names should be fixed in code or trusted configuration.

Header values can hold various types of data, yet must never allow arbitrary line delimiters or control characters. Each header carries distinct semantic rules: `Location` expects a URI, `Content-Length` expects an integer, `Content-Type` expects a media type, and `Set-Cookie` has its own syntax and attributes. A string valid for one header may be invalid or dangerous in another.

## 3. CRLF injection and HTTP response splitting

CRLF injection occurs when untrusted data introduces carriage return and line feed characters where an application constructs an HTTP line. If the library or server fails to reject them, those delimiters can terminate the current header or inject another header.

HTTP response splitting is a potential consequence when CRLF injection lets data alter the response header/body boundary. In certain architectures, a split response can affect proxies or caches, causing unintended content to be treated as a separate response.

Conditions that typically increase risk:

- Applications manually concatenating strings to build raw HTTP responses.
- User data placed into headers without checking for CR, LF, or control characters.
- Middleware permitting arbitrary header values.
- Proxies and backends interpreting responses inconsistently.
- Responses being cached or reused across multiple users.

Modern frameworks generally reject CR/LF in header values, yet default behavior should not be trusted blindly without verifying versions, adapters, and actual request paths. One layer may reject data while another normalizes or forwards it differently.

### Signs to inspect

- Response headers containing reflected values from query strings or paths.
- Custom headers controllable by callers.
- Endpoints constructing responses manually or writing directly to sockets.
- Filenames or URLs inserted into `Location` or `Content-Disposition`.
- Gateways and backends recording different headers for the same request.
- Logs showing split header lines or fields not generated by the application.

Do not conclude response splitting exists solely because a response holds an unusual value. Verify message structure at the observation point, proxy handling, and real impact in an approved environment.

## 4. Header groups to include in the inventory

Not all headers carry equal risk. Classify them by function and value origin.

| Header group | Examples | Risks to assess |
|---|---|---|
| Routing and host | `Host`, `:authority` | Host poisoning, bad URL generation, routing to wrong tenant or virtual host |
| Proxy and forwarding | `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`, `X-Forwarded-For` | Spoofing client IP, scheme, host, or origin |
| Authentication | `Authorization`, `Proxy-Authorization` | Credential exposure, mis-scoped forwarding, logging secrets |
| Cookies and sessions | `Cookie`, `Set-Cookie` | Session fixation, cookie injection, wrong attributes or domain |
| Content | `Content-Type`, `Content-Disposition`, `Content-Encoding` | MIME confusion, filename injection, improper content handling |
| Caching | `Cache-Control`, `Vary`, `ETag`, `Age` | Cache poisoning, cache leaks, responses served to wrong recipients |
| CORS | `Origin`, `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials` | Reflecting untrusted origins, overly broad cross-origin read access |
| Redirects and links | `Location`, `Link`, `Refresh` | Open redirect, unsafe URIs, header splitting |
| Browser security | `Content-Security-Policy`, `HSTS`, `X-Content-Type-Options` | Policy overrides, omissions, or inconsistent settings |
| Tracing and operations | `X-Request-Id`, `traceparent`, correlation IDs | Log injection, trace spoofing, broken event correlation |

The inventory should note where each header is generated, where its value originates, whether it is normalized, and which components may overwrite it.

## 5. Host headers and routing risks

The `Host` header in HTTP/1.1 specifies the target host the client wishes to reach. In HTTP/2 and HTTP/3, equivalent information typically sits in the `:authority` pseudo-header. Reverse proxies and applications may use this value to select virtual hosts, build absolute URLs, construct password reset links, or generate redirects.

If an application trusts `Host` from a request without checking against allowed hosts, callers can cause the system to generate URLs or content bound to unexpected hosts.

### Scenarios to check

- Password reset emails generated using the `Host` header instead of a configured canonical domain.
- Post-login redirects using a client-supplied host.
- Cache keys omitting host or normalizing host incorrectly.
- Default virtual host serving unintended applications or data.
- Backends trusting proxy-forwarded `Host` when the proxy allows clients to override it.

### Controls

- Maintain an allowlist of permitted hostnames per application and environment.
- Build absolute URLs from a trusted canonical base URL configuration.
- Validate `Host`/`:authority` at both edge and backend according to architecture.
- Configure default virtual hosts to return safe responses.
- Ensure cache keys and routing policies share identical host normalization.
- Never use the `Host` header as proof of identity or tenant authorization.

## 6. Forwarded headers and proxy trust boundaries

Proxies and load balancers often add headers conveying original request details such as client address, scheme, or host. Common headers include `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto`.

These values are trustworthy only when created or sanitized by designated proxies. If an application accepts direct Internet requests and trusts client-supplied headers, callers can spoof IP addresses or schemes to manipulate logging, rate limiting, redirects, generated URLs, or security decisions.

### Designing the trust boundary

1. Identify which proxies/load balancers are permitted to set forwarded headers.
2. At the trusted edge, strip or overwrite client-supplied values per policy.
3. Configure backends to trust headers only from authenticated proxies or restricted source networks.
4. Block direct access paths to backends if design requires all traffic through proxies.
5. Define how multi-proxy chains and trusted hop counts are handled.
6. Never use unverified forwarded headers as the sole factor for authentication, authorization, or access restrictions.

Across multiple proxies, standardize how address lists are appended and parsed. Choosing the first or last entry in `X-Forwarded-For` must reflect the actual proxy topology rather than generic assumptions.

## 7. Location, redirects, and input-derived URLs

`Location` is commonly used in redirect responses. If an application builds `Location` from a user-supplied URL, open redirect can occur; if the value also contains line delimiters or lacks validation, header injection can arise.

Common cases:

- Post-login or post-logout redirects.
- Redirects after email verification or password reset.
- Return-to-previous-page links.
- OAuth/OIDC callback URLs.
- Download URLs or sharing links.

### Measures

- Prefer internal routes or server-mapped destination codes.
- If external URLs are needed, allowlist origins/hosts and schemes.
- Parse URIs using dedicated libraries rather than simple regex checks.
- Reject control characters and invalid values.
- Validate redirect URIs against registered clients in OAuth/OIDC flows.
- Never concatenate `Host` or unverified forwarded headers into URLs.
- Avoid placing tokens, codes, or secrets in URLs unless required by the protocol.

A syntactically valid URL may still be unauthorized as a redirect target. Syntactic validation and policy allowlisting are separate steps.

## 8. Set-Cookie and session-related headers

`Set-Cookie` configures cookies in the browser. Cookies may carry session identifiers or authentication state, requiring strict control over both values and attributes.

Attributes requiring review:

- `Secure`: transmit cookies only over HTTPS.
- `HttpOnly`: prevent standard JavaScript from reading cookies.
- `SameSite`: control cookie transmission in certain cross-site contexts.
- `Path` and `Domain`: define cookie scope.
- `Max-Age` and `Expires`: define lifetime.
- `__Host-` or `__Secure-` prefixes: enforce stricter browser conditions where supported.

Never concatenate user data into cookie names, cookie values, or `Domain`/`Path` attributes. Use framework cookie APIs, derive values from server-controlled data, and verify all attributes before sending.

Never allow callers to set overly broad cookie domains or overwrite application authentication cookies. Cookies sharing a name with different `Path`/`Domain` attributes can create unpredictable behavior across browsers, proxies, and backends.

## 9. Content-Disposition and filenames

`Content-Disposition` typically controls whether content renders inline or downloads as an attachment. The `filename` or `filename*` parameter may contain a user-supplied filename.

If values are not encoded or built with a dedicated API, special or control characters can corrupt the header, inject another header, or distort the displayed filename.

Controls:

- Use framework APIs to build `Content-Disposition` rather than string concatenation.
- Normalize filenames and strip control characters.
- Separate display names from storage keys and filesystem paths.
- Encode `filename` according to HTTP standards, including Unicode handling.
- Never expose server paths or internal directory names in headers.
- Use verified `Content-Type` and `X-Content-Type-Options: nosniff` where appropriate.
- Consider serving untrusted files as `attachment` rather than rendering inline.

A display-safe filename is not automatically safe as a storage path. Headers and filesystems require separate protections.

## 10. CORS and the Origin header

The `Origin` header is sent by browsers in many cross-origin requests. Applications may inspect `Origin` to set CORS response headers, but should never reflect arbitrary `Origin` values unchecked.

Common mistakes:

- Echoing any arbitrary `Origin` into `Access-Control-Allow-Origin`.
- Enabling credentials with an overly broad origin scope.
- Using flawed regex or suffix checks that match untrusted domains.
- Treating `Origin` as an API authentication mechanism.
- Handling preflight differently at the gateway versus the backend.

Measures:

- Enforce exact origin allowlists distinguishing scheme, host, and port.
- Enable `Access-Control-Allow-Credentials` only when strictly required.
- Restrict permitted HTTP methods and request headers.
- Set `Vary: Origin` appropriately when responses vary by `Origin`.
- Never substitute CORS for authentication, authorization, or CSRF protection.
- Verify consistency between edge and backend configurations.

`Origin` is client-sent request data; browsers enforce CORS rules, whereas non-browser clients can forge headers freely. Thus, CORS primarily governs cross-origin response reads by browser JavaScript, not a standalone API trust boundary.

## 11. Cache headers and cache poisoning

Caches may sit at CDNs, reverse proxies, gateways, or browsers. If the cache key omits factors influencing the response, a response tailored to caller-controlled headers can be served to subsequent requests.

Headers to watch include:

- `Cache-Control`
- `Vary`
- `ETag`
- `Last-Modified`
- `Age`
- `Expires`

Risk increases when an application tailors content based on `Host`, `Forwarded`, `Origin`, or custom headers while the cache omits those values from the cache key or lacks matching `Vary` headers.

Controls:

- Identify which headers actually influence response content.
- Configure cache keys and `Vary` per CDN/proxy contracts.
- Do not cache responses containing personal or authentication data without explicit design.
- Use `Cache-Control: no-store` for sensitive responses where appropriate.
- Normalize `Host` and forwarded headers prior to caching.
- Verify cached responses are served only to matching tenants, origins, languages, and identities.
- Monitor cache policy changes and purge configurations.

Not every header difference constitutes cache poisoning. Verify whether the cache stores the response, how keys are built, and whether responses are reused outside their intended scope.

## 12. Header injection and logging

Headers such as `User-Agent`, `Referer`, `X-Request-Id`, or `X-Forwarded-For` are frequently logged. If values contain newlines or control characters and the logger fails to handle them properly, log entries can be forged, distorting events or hindering investigations.

This is commonly called log injection or log forging; it stems from header data, though the sink is the logging system rather than an HTTP response parser.

Measures:

- Normalize or escape control characters prior to logging.
- Use structured logging with dedicated fields rather than manual log string concatenation.
- Limit the length of logged headers.
- Never log raw `Authorization`, `Cookie`, `Set-Cookie`, or tokens.
- Distinguish client-supplied values from trusted proxy-generated values.
- Attach server-generated internal request IDs or validate accepted ID formats.
- Protect logs from tampering and maintain time synchronization.

Never use a client-asserted header as sole proof for correlating investigative events or asserting identity.

## 13. Distinguishing header injection from HTTP request smuggling

Both classes involve HTTP parsing but are not identical:

| Issue | Root cause | Typical impact |
|---|---|---|
| Header injection | Untrusted data alters header names/values or boundaries | Spoofed headers, response splitting, bad redirects or cookies |
| HTTP response splitting | CRLF injection alters response framing | Split responses potentially affecting caches/proxies |
| HTTP request smuggling | Frontend and backend disagree on request/body boundaries | Request desynchronization, accessing wrong requests or caches |
| Host header poisoning | Application trusts unverified host/authority | Bad URLs, redirects, caches, or routing |
| Log injection | Untrusted data alters log structure | Forging events or obscuring audit trails |

Request smuggling typically involves how components parse framing via `Content-Length` and `Transfer-Encoding`, or parser differences between HTTP/1 and HTTP/2. Header injection reviews should map involved components and boundaries, while request smuggling requires dedicated assessment and approved specialized testing.

Do not assume request smuggling exists merely because multiple length headers appear or gateway and backend configurations differ. Verify actual parser behavior in an appropriate environment.

## 14. Header normalization and validation

Input controls must be placed where data is consumed and enforced consistently across layers capable of modifying or forwarding headers.

### Principles

- Do not allow users to choose header names unless functionally required.
- Use an allowlist of headers accepted by the endpoint.
- For header values derived from external data, reject CR, LF, and forbidden control characters.
- Apply semantic validation per header: URI, integer, media type, token, hostname, or cookie.
- Normalize once using explicit rules; avoid conflicting normalization layers.
- Never silently strip characters in ways that collapse distinct security-relevant values into one.
- Never reflect raw client-sent headers directly into responses.
- Use framework/server APIs to set headers; never build raw HTTP manually.
- Limit header lengths and counts to prevent resource exhaustion.

### Example header value check

~~~~text
function validateHeaderValue(value):
    if value is null:
        reject
    if value contains CR, LF, or forbidden control characters:
        reject
    if length(value) exceeds the field-specific limit:
        reject
    return value
~~~~

This illustrates logical validation, not a universal validator for every header. Each field requires parsers and rules matching its semantics. For instance, `Host` needs an allowlisted hostname; `Location` needs a permitted URI; `Content-Length` needs a valid integer; `Content-Disposition` needs header APIs handling filenames properly.

### Example safe response API usage

~~~~javascript
const requestId = validateRequestId(serverGeneratedRequestId);
res.setHeader("X-Request-Id", requestId);
~~~~

Here, the header name is fixed and the value is generated by the server and format-checked before use. Never replace `serverGeneratedRequestId` with an arbitrary client query or header string without verification.

## 15. Reviewing the header injection surface across the system

A review must trace data from source to sink, including intermediary layers.

### Data sources

- Query, path, form, JSON bodies, and multipart metadata.
- Client-sent headers such as `Host`, `Origin`, `User-Agent`, and `X-Forwarded-*`.
- Cookies and token claims.
- Filenames, document metadata, and imported data.
- Webhooks, message queues, and partner data.
- Runtime configs, feature flags, and environment variables.
- Metadata retrieved from databases or other services.

### Sinks creating or modifying headers

- Framework response APIs and middleware.
- Redirect helpers and URL builders.
- Cookie helpers.
- File download handlers.
- API gateways, reverse proxies, and CDNs.
- Authentication/SSO callback handlers.
- CORS middleware.
- Logging and tracing pipelines.
- HTTP clients building outbound service requests.

### Review workflow

1. List endpoints creating redirects, cookies, downloads, CORS, and custom headers.
2. Locate where strings are concatenated or headers are populated from dynamic data.
3. Identify provenance and trust level of each value.
4. Check validation, canonicalization, and length limits.
5. Compare headers across client, gateway, proxy, and backend.
6. Verify `Host` and forwarded headers are generated/overwritten at the right trust boundary.
7. Check cache keys, `Vary`, and response caching policies.
8. Verify logs escape data and redact credentials.
9. Tie findings to owners, evidence, impact levels, and remediation criteria.

## 16. Controlled testing

Test only approved endpoints, environments, hostnames, and request sources. Prefer unit tests, integration tests, and staging. Never attempt to inject control data into third-party systems or out-of-scope production environments.

### Safe verification cases

- Valid header values are accepted with preserved semantics.
- Values containing CR, LF, or control characters are rejected at the appropriate layer.
- Header names always come from fixed lists.
- Non-allowlisted `Host` values are never used to build redirects or absolute URLs.
- Client-supplied forwarded headers are stripped/overwritten at the edge per policy.
- Cookies carry proper `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` attributes.
- Filenames are handled via safe APIs and cannot alter header structure.
- CORS reflects only permitted origins.
- Sensitive responses are never cached or shared out of scope.
- Logs do not split lines or record credentials.
- Gateways and backends observe the same normalized header set.

### Unit tests for control characters

Write tests using harmless test strings containing control characters in test environments to verify validators reject them before calling header-setting APIs. There is no need to send payloads to production systems to prove validation rules.

### Evidence to preserve

- Endpoint, method, hostname, and environment.
- Involved headers and observation point.
- Input data source and header-setting sink.
- Framework, proxy, or gateway versions.
- Test outcomes, status codes, and log correlation IDs.
- Verified policies or configurations.
- Testing limitations and untested components.

Avoid storing raw tokens, cookies, or personal data in evidence unless necessary. Use mock values and mask sensitive information.

## 17. Mitigations by layer

| Layer | Measure |
|---|---|
| Application | Use safe response APIs, fixed header names, semantic validation, and reject control characters |
| Framework | Run supported versions; understand header validation behavior and avoid raw response bypasses |
| API gateway | Normalize host/forwarded headers, allowlist methods/headers, limit sizes, and strip untrusted headers |
| Reverse proxy | Define trusted proxy chains, virtual hosts, and HTTP version translation behavior |
| CDN/cache | Design cache keys, `Vary`, and policies for sensitive responses |
| Identity/SSO | Allowlist redirect URIs, verify `state`, and keep tokens out of unnecessary headers/logs |
| File downloads | Build safe `Content-Disposition`, verify filenames and `Content-Type` |
| Logging | Structured logging, control-character escaping, and credential redaction |
| Operations | Monitor header policy drift, anomalous alerts, and post-release testing |

Do not rely on a WAF to fix application header construction bugs. While a WAF may block some requests, backends still require validation and safe header APIs because alternate paths or protective rules can change.

## 18. Risk prioritization

Assess header injection based on controllability, sink location, reachability, and impact.

| Scenario | Risk assessment | Prioritization direction |
|---|---|---|
| Query parameter concatenated into response header | Can alter headers if control characters are unblocked | Inspect sink, reject CR/LF, and use framework APIs |
| `Host` header used to generate password reset links | Can generate links to untrusted hosts | Use canonical base URL and host allowlists |
| Client-controlled `X-Forwarded-For` used for rate limiting | Can spoof source to bypass or trigger false blocks | Trust only designated proxies and normalize at edge |
| Filename placed directly into `Content-Disposition` | Can malform headers or spoof filenames | Use header APIs and encode filenames |
| `Origin` reflected into CORS responses | Can grant unintended cross-origin read access | Exact origin allowlist and check credentials |
| Header influences response yet missing from cache key | Can serve responses to wrong recipients | Fix cache keys/`Vary` or disable caching |
| Client header logged directly | Can forge log records | Structured logging and control-character escaping |
| Gateway and backend normalize differently | Can create inconsistent behavior | Align parsers, policies, and test actual paths |

Prioritize higher when headers affect authentication, routing, sensitive data, redirects, or shared caches. Document exploitability and evidence rather than relying solely on header names.

## 19. Change management and inventory

Header policies can shift during framework upgrades, proxy additions, CDN changes, SSO rollouts, new download endpoints, or new API launches. Include these changes in review workflows.

Each header injection surface record should contain:

| Field | Content |
|---|---|
| Surface ID | Identifier |
| Endpoint/service | Application, host, path, and environment |
| Header | Header name and request/response direction |
| Producer | Client, app, gateway, proxy, or identity provider |
| Source data | Data capable of influencing value |
| Trust level | Trusted source, source requiring verification, or untrusted |
| Sink/consumer | Framework, cache, proxy, browser, log, or backend |
| Validation | Parser, allowlist, canonicalization, and control-character policy |
| Policy owner | Accountable team |
| Evidence | Configuration, tests, logs, and timestamp |
| Status | Active, reviewed, exception, or remediated |

Changes that should trigger a review:

- Adding custom headers or reflecting client values.
- Changing `Host`, forwarded headers, or proxy chains.
- Adding redirects, callbacks, or download flows.
- Modifying CORS, cookie, cache, or security headers.
- Upgrading frameworks, HTTP servers, gateways, or CDNs.
- Translating HTTP/2/HTTP/3 to upstream HTTP/1.
- Changing logging/tracing or request ID generation.

## 20. Applied example: headers in a report download flow

An application lets users download PDF reports. The endpoint reads the report name from metadata and builds `Content-Disposition` so the browser displays the filename. The system sits behind a CDN and reverse proxy; the API also reads `X-Forwarded-Proto` to generate absolute links in notification emails.

The review team identifies three issues:

| Component | Observation | Action |
|---|---|---|
| Download API | Filename from metadata concatenated directly into header | Use framework `Content-Disposition` API, normalize filename, and reject control characters |
| Proxy chain | Backend trusts `X-Forwarded-Proto` from any source | Trust only designated proxies, overwrite header at edge, and block direct access |
| Email links | `Host` taken from request to build absolute URLs | Use environment-configured canonical base URL |

The team adds unit tests for filenames containing control characters, enforces approved-host checks on redirects/URLs, and verifies the proxy overwrites forwarded headers. Tests run in staging with mock data. Afterward, they compare responses across CDN, proxy, and backend; confirming valid header structures, canonical domains in email URLs, and credential-free logs.

The inventory records producer, data source, header sink, trust boundary, owner, and evidence. This example shows that a header can be affected across multiple layers; fixing only the download endpoint while overlooking the proxy and URL builder leaves remaining risk points.

## 21. Self-check list

Before considering the header injection surface managed, verify:

1. Have endpoints and middleware that create or modify request/response headers been identified?
2. Are header names fixed or allowlisted?
3. Where can untrusted data enter header values?
4. Are CR, LF, and control characters rejected prior to header construction?
5. Are `Host`/`:authority` values validated against permitted hostnames?
6. Are forwarded headers trusted only from designated proxies and normalized at the edge?
7. Do `Location` and redirect URIs use allowlists and URI validation?
8. Are cookies and `Content-Disposition` constructed via appropriate APIs?
9. Does CORS use exact origin allowlists and avoid replacing authorization?
10. Do cache keys/`Vary` reflect headers that influence responses?
11. Does logging escape data, limit lengths, and redact credentials?
12. Do gateways, proxies, and backends interpret headers consistently?
13. Have header injection, response splitting, request smuggling, and log injection been distinguished?
14. Do tests have approved scope, environments, and evidence?
15. Are framework, proxy, CDN, and header policy changes tracked in the inventory?

If any item remains unanswered, document the header, data source, sink, trust boundary, and responsible verifier. A useful header injection inventory must show what data can affect HTTP structure or semantics, which components consume it, and which controls prevent untrusted values from altering system behavior.
