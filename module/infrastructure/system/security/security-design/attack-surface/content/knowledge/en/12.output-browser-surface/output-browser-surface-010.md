# CORS response

A CORS response is the HTTP response sent by a server to tell the browser whether a web page from another origin is permitted to read the response. CORS (Cross-Origin Resource Sharing) is a mechanism for sharing resources across origins, built on top of the browser's same-origin policy. This mechanism uses request headers such as Origin and response headers such as Access-Control-Allow-Origin, Access-Control-Allow-Methods, Access-Control-Allow-Headers, and Access-Control-Allow-Credentials.

Within the output and browser attack surface, CORS configuration determines which origins can read data via JavaScript using Fetch or XMLHttpRequest. If the server permits untrusted origins, reflects Origin arbitrarily, or enables credentials improperly, an attacker-controlled website can read responses containing a logged-in user's data.

CORS is not an API authentication or authorization mechanism. It primarily controls whether the browser permits JavaScript to read cross-origin responses. The server must still authenticate callers, check resource permissions, and protect state-changing operations with appropriate controls. Proper design combines an origin allowlist, preflight handling, cookies and tokens, caching, CSRF defenses, logging, and browser testing.

## 1. Origins and the Same-Origin Policy

An origin is defined by the tuple of scheme, host, and port. For example, https://app.example.test and https://api.example.test are two different origins because the hostnames differ. http://app.example.test and https://app.example.test are also different origins because the schemes differ; two URLs using different ports are also distinct origins.

The same-origin policy (SOP) restricts how a document or script from one origin interacts with resources from another origin. CORS provides a controlled way for a server to allow specific origins to read cross-origin responses.

Distinguish between:

- **Same-origin:** scheme, host, and port match.
- **Cross-origin:** at least one component of the tuple differs.
- **Site:** a concept distinct from origin, commonly used in SameSite cookies and certain browser policies.
- **Opaque origin:** certain contexts such as sandboxed documents or special URLs can produce an origin serialized as null.

CORS compares origins, not just root domains or organization names. The allowlist must store exact permitted origins, including scheme and port when necessary. Do not treat every subdomain of a domain as trusted if they have differing control levels, owners, or content.

## 2. What Does CORS Solve and What Does It Not Solve?

CORS allows a server to declare which origins are permitted to read responses in browser contexts supporting CORS. It typically applies to Fetch, XMLHttpRequest, and certain other resource types per their respective rules.

CORS does not:

- Authenticate users or applications calling the API.
- Grant resource access permissions on the server side.
- Prevent all cross-origin requests from being sent.
- Replace CSRF tokens or SameSite cookie controls.
- Protect APIs from non-browser clients such as curl or backend programs.
- Prevent another website from embedding every resource type; each resource-loading type has its own rules.
- Ensure responses are not leaked through endpoints, logs, caches, or other channels.

A simple request can be sent by the browser to the server even when JavaScript on the calling origin is not allowed to read the response. This is why CORS cannot replace CSRF defenses. The server must assume requests can arrive from many sources and independently verify identity, permissions, and action validity.

## 3. How Browsers Handle CORS

At a high level, the browser sends a cross-origin request with Origin indicating the initiating page's origin. The server returns a response with CORS headers. The browser checks those headers before letting JavaScript access the response.

There are two common request categories:

- **Simple request:** satisfies simple constraints on method, headers, and content type. The browser may send the request directly and then check the response.
- **Preflighted request:** prior to the actual request, the browser sends an OPTIONS request asking the server whether the intended method and request headers are allowed.

If the response fails CORS checks, the browser blocks JavaScript from reading the response. The server may still have processed the request. Hence, server logs can show an operation occurred even though the browser reports a CORS error.

CORS is a browser-enforced control. A custom-written client can bypass browser restrictions, so the server must never rely on CORS as its sole authorization boundary.

## 4. Key CORS Response Headers

| Response header | Role | Points to control |
|---|---|---|
| Access-Control-Allow-Origin | Specifies the origin permitted to read the response | Use a specific origin or wildcard where appropriate; do not reflect arbitrarily |
| Access-Control-Allow-Credentials | Allows cross-origin requests to use credentials per the browser's credentials mode | Valid value is true; never combine with wildcard origin |
| Access-Control-Allow-Methods | Lists methods permitted in preflight | Declare only genuinely needed methods |
| Access-Control-Allow-Headers | Lists non-safelisted request headers permitted | Use a specific header allowlist |
| Access-Control-Expose-Headers | Allows JavaScript to read additional response headers | Expose only needed headers |
| Access-Control-Max-Age | Duration the browser can cache preflight results | Choose a lifetime aligned with policy change cadence |
| Vary: Origin | Tells caches that responses may differ by Origin | Required when Access-Control-Allow-Origin is generated dynamically per request |

Access-Control-Allow-Origin is not a comma-separated list of multiple origins. For a single response, the server normally returns one specific origin or a wildcard per rules. To support multiple origins, the server checks Origin against an allowlist and returns the exact approved origin.

Do not emit conflicting or duplicate CORS headers. Proxies, CDNs, and application servers need a single authoritative configuration source to avoid generating multiple Access-Control-Allow-Origin values or overriding policy unexpectedly.

## 5. Access-Control-Allow-Origin and Origin Allowlists

Access-Control-Allow-Origin is the central CORS decision. The server can allow one specific origin, or use a wildcard for public resources requiring no credentials.

Example response permitting only an identified frontend application:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
~~~

If an API needs to support multiple origins, the server can:

1. Read Origin from the request.
2. Parse and normalize per origin rules.
3. Compare against a server-side configured allowlist.
4. If matched, return the exact permitted origin.
5. If unmatched, do not emit Access-Control-Allow-Origin for that origin.
6. Log the decision at the metadata level for monitoring.

Do not reflect every received Origin value. An implementation like "if Origin is present, echo Origin verbatim" is equivalent to letting any website read responses under matching conditions.

Avoid substring checks or overly broad expressions, such as only checking if the URL contains example.test. A lookalike hostname can include that string outside the host position. Parse the origin into scheme, hostname, and port, then match against configured entries. If subdomains are allowed, define hostname boundary rules clearly and specify which subdomains are managed.

## 6. Credentialed Requests and Access-Control-Allow-Credentials

A credentialed request is a cross-origin request sent with an appropriate credentials mode, which can include cookies, HTTP authentication, or client certificates depending on the platform. With Fetch, the client must configure credentials appropriately, such as include, for the browser to send cross-origin credentials per cookie and browser policies.

When the server wants to allow JavaScript to read responses of credentialed requests, it must return a specific origin alongside Access-Control-Allow-Credentials: true.

Example:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Do not use Access-Control-Allow-Origin: * together with Access-Control-Allow-Credentials: true. Browsers reject this combination for credentialed responses. Furthermore, when credentials are enabled, do not use wildcards for method or request header lists; enumerate permitted values explicitly.

Enable credentials only when genuinely required. If an API uses bearer tokens actively sent by the client, explicitly define the credential model and permitted headers; do not broadly enable cookie credentials just because the frontend requested CORS. Access-Control-Allow-Credentials does not validate cookies or tokens on its own, nor does it establish authorization.

## 7. Preflight Requests and OPTIONS Responses

Browsers send preflight requests when a request is not a simple request—for instance, using methods like PUT or DELETE, using a non-safelisted Content-Type, or sending custom request headers like Authorization. Preflight is an OPTIONS request describing the method and headers the actual request intends to use.

Example preflight request:

~~~http
OPTIONS /api/orders/123 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

A successful response can be:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
~~~

The server must validate the requested origin, method, and headers against policy. OPTIONS should not be treated as a shortcut that bypasses routing checks or grants data access. Preflight only tells the browser the actual request may be sent under CORS; the actual request must still undergo normal authentication and authorization.

Preflight requests usually do not carry the actual request's credentials. Accordingly, the server should not require user session cookies to answer preflight. If the actual request uses credentials, the preflight response still needs to reflect the appropriate policy, and the actual response must carry the necessary CORS headers for the browser to permit reading.

## 8. Allow Methods, Allow Headers, and Expose Headers

Access-Control-Allow-Methods specifies the HTTP methods accepted during preflight. The list should reflect methods required by the API and exclude administrative or state-changing methods if the client does not need them.

Access-Control-Allow-Headers specifies the request headers the browser is allowed to send in the actual request after preflight. Examples can include Authorization, Content-Type, X-Request-ID, or approved application headers. Sensitive or internal headers should not be allowed merely to silence frontend errors.

Access-Control-Expose-Headers controls which additional response headers JavaScript can read. By default, JavaScript can only read a safelisted group of response headers. If the frontend needs to read a request ID, pagination metadata, or rate-limit metadata, expose those exact headers.

Example:

~~~http
Access-Control-Expose-Headers: X-Request-ID, Link, RateLimit-Remaining
~~~

Do not expose Set-Cookie to JavaScript; browsers block scripts from reading this header normally. Do not expose all headers unnecessarily. Allowing a header to be read also does not imply its contents are safe to disclose.

## 9. CORS and SameSite Cookies

CORS and SameSite are two distinct mechanisms. CORS decides whether cross-origin JavaScript can read a response; SameSite cookies influence whether the browser sends cookies in cross-site contexts.

A request can be allowed by CORS while cookies are still withheld due to SameSite policies or browser third-party cookie policies. Conversely, cookies may be sent on a request whose response JavaScript is barred from reading.

When an application uses cross-site session cookies, evaluate:

- Whether cookies require SameSite=None; Secure.
- Whether browsers and third-party cookie policies permit cookies in that context.
- Whether cookie Domain and Path are broader than needed.
- Whether Secure and HttpOnly are set appropriately.
- How CSRF tokens or request-origin verification mechanisms are applied.
- Whether the CORS allowlist matches trusted frontends accurately.

Do not change SameSite to None simply to fix a CORS error without evaluating authentication flows and CSRF. Likewise, never assume that because CORS permits a request, cookies will definitely be sent.

## 10. CORS Does Not Replace CSRF Defenses

Cross-Site Request Forgery (CSRF) occurs when a browser sends a request carrying user credentials to a website where the user is logged in, without the user intending to perform that action. CORS primarily controls whether scripts can read responses; certain cross-origin requests can still be sent without preflight.

Therefore, APIs using cookie sessions require appropriate CSRF controls, such as:

- Session-bound CSRF tokens verified on the server.
- Origin or Referer checks per policy for sensitive operations.
- SameSite cookies as an additional defense layer.
- Requiring custom headers for browser-only APIs paired with proper preflight enforcement.
- Never using GET for state-changing operations.
- Verifying permissions and business state for each operation.

The Origin header can assist CSRF defenses, though it should not be the sole factor across all architectures. Non-browser clients may omit Origin; certain browser contexts can send Origin: null. Define expected behavior and clear fallback policies.

## 11. Null Origin and Special Contexts

Certain documents have an opaque origin serialized as Origin: null. This can occur inside sandboxed iframes, documents using special schemes, or certain file and data URL contexts.

Do not permit null broadly simply to support one integration case. If a use case requires an opaque origin, identify the exact caller type, authentication method, and permitted data. For most APIs holding sensitive data, rejecting null origins is the safer choice.

Do not treat null as an alias for "no Origin." A request missing Origin and a request sending Origin: null are two distinct situations. The server must distinguish them and handle per the API contract.

## 12. CORS, Redirects, and Multi-Layer Proxies

Redirects can complicate CORS checks. The browser may issue additional requests to the destination URL, and CORS rules must be satisfied across the final response as well as the associated navigation chain. Do not rely on redirects to route a sensitive request to another origin without re-evaluating permissions and data.

In architectures with CDNs, WAFs, load balancers, API gateways, and backends, CORS headers can be emitted at multiple layers. If each layer adds a different policy, responses may contain duplicate headers, unintended wildcards, or inconsistent policies.

Designate a single authoritative component responsible for CORS on each API. Remaining layers must preserve or strip headers per explicit configuration. Test both direct paths and proxied paths if both exist; ideally, the backend cannot be reached outside the designed path.

## 13. Caching, CDNs, and Vary: Origin

If the server returns different Access-Control-Allow-Origin values depending on the request Origin, caches need to know the response depends on Origin. The Vary: Origin header tells caches that representations can vary by Origin value.

Without Vary: Origin, a CDN or proxy could store a response for origin A and return that same response to origin B. This can cause CORS failures or leak content if cache policies and personalized content are misdesigned.

Audit:

- Does the cache key include Origin when the response depends on Origin?
- Does the CDN preserve the Vary header or override it with custom cache rules?
- Does the response depend on Cookie, Authorization, or tenant?
- Does private content use appropriate Cache-Control such as private or no-store?
- Does preflight response cache lifetime match policy change cadence?
- Do caches distinguish hostnames, paths, and queries affecting content?

Do not rely on Vary: Origin to isolate personalized responses. If a response contains per-user or per-tenant data, use identity-aware cache policies and cache keys or avoid shared caching altogether.

## 14. Common CORS Misconfigurations

| Misconfiguration | Impact | Remediation |
|---|---|---|
| Reflecting every Origin | Any website can be permitted to read responses | Use a managed origin allowlist |
| Wildcard with credentials | Browsers reject credentialed CORS configurations; operations may resort to unsafe policy workarounds | Use explicit origins when credentials are needed |
| Overly broad domain regex | Can accept lookalike hostnames or untrusted subdomains | Parse origin and perform exact matching |
| Unrestricted null allowance | Permits unexpected opaque contexts | Reject or constrain to special approved use cases |
| Overly broad allow methods/headers | Unnecessarily expands request surface | Enumerate minimal methods and headers |
| Exposing all response headers | Exposes metadata or sensitive details | Expose only headers needed by the frontend |
| Missing Vary: Origin | Caches can serve responses with the wrong policy | Add Vary and configure cache keys |
| Treating CORS as authorization | Non-browser clients still call the API; server permissions unprotected | Enforce authentication and authorization on the backend |
| Treating preflight as CSRF defense | Simple requests can still be sent | Implement dedicated CSRF defenses |
| Divergent CORS policies between gateway and backend | Duplicate headers or inconsistent policies | Designate a single policy management point |
| Allowing all subdomains | Compromised subdomains or untrusted content can read the API | Allow only subdomains with clear owners and specific needs |

## 15. Designing CORS Policies by API Type

Not every API needs the same policy. They can be grouped as:

- **Public APIs, non-sensitive data:** can use wildcard if resources are genuinely public, require no credentials, and contain no per-user data.
- **APIs for a specific frontend:** exact origin allowlist, enabling credentials only if required and allowing only needed headers/methods.
- **Multi-tenant APIs:** determine permitted origins per tenant from trusted configuration while still validating tenant and permissions on the backend.
- **Administrative APIs:** strictly restrict origins, enforce strong authentication, role-based authorization, and additional access controls.
- **Partner APIs:** manage origins, owners, contracts, expiration, and integration revocation procedures.
- **Internal APIs:** never assume safe simply because non-public; restrict networks, workload identities, and CORS per actual architecture.

The origin allowlist should be a managed configuration reviewed as part of the inventory. Each entry requires purpose, owner, environment, review date, and a revocation procedure when the frontend or partner decommissions.

## 16. Safe CORS Configuration Example

Suppose frontend https://app.example.test needs to read an API and sends Authorization along with Content-Type. The API does not use cross-site cookies. The server can return a preflight response like:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
~~~

The actual response requires the corresponding Access-Control-Allow-Origin. If the frontend uses cookie credentials, the server must enable Access-Control-Allow-Credentials: true and keep an explicit origin, while also implementing CSRF defenses.

Conceptual server logic example:

~~~text
allowedOrigins = {
  "https://app.example.test",
  "https://admin.example.test"
}

origin = parseOrigin(request.header["Origin"])

if origin is in allowedOrigins:
    response.header["Access-Control-Allow-Origin"] = serialize(origin)
    response.header["Vary"] = mergeVary(response.header["Vary"], "Origin")
else:
    do not add Access-Control-Allow-Origin

if request is preflight:
    validate requested method and headers against explicit allowlists
    return an appropriate OPTIONS response
~~~

This is pseudo-code illustrating the decision flow. Real implementations must use standard framework header and origin parsers, handle malformed headers, ensure arbitrary values are never reflected, and avoid overwriting existing Vary values.

## 17. Logging and Monitoring CORS

CORS events can help detect misconfigurations, unexpected origins, or anomalous client changes. Logs should capture metadata without needing to retain full request payloads or credentials.

Useful fields:

- Endpoint and HTTP method.
- Parsed origin or missing/null/invalid origin status.
- Allow or deny decision along with rule ID.
- Preflight vs. actual request.
- Requested method and normalized list of requested headers.
- Metadata-level authentication and authorization outcomes.
- Component emitting the CORS response headers.
- Cache status and request ID if needed for investigation.

Do not log Authorization, Cookie, access tokens, session IDs, or sensitive payloads. Protect logs because lists of origins, endpoints, and access decisions can disclose application architecture.

Signals to monitor:

- Off-allowlist origins sending requests to sensitive endpoints.
- Spikes in preflight or denied requests.
- A new origin appearing following DNS or frontend deployment changes.
- Duplicate CORS headers or headers added by multiple layers.
- Null origins hitting endpoints holding private data.
- Out-of-process changes to wildcard or credential configurations.
- Cached responses carrying CORS headers mismatching the current Origin.

## 18. Testing CORS Responses

Testing must occur in authorized environments and scopes using real browsers or controlled automation. Running curl alone to inspect headers is insufficient because curl does not enforce same-origin policy or CORS like a browser.

Test categories:

1. **Allowed origin:** valid origin reads the response per policy.
2. **Disallowed origin:** JavaScript from off-allowlist origins cannot read the response.
3. **Credentialed requests:** cookies or credentials are sent/read only when policy and cookie attributes permit.
4. **Wildcards:** verify wildcards do not appear on responses requiring credentials.
5. **Preflight:** valid methods and request headers are accepted; off-allowlist values are rejected.
6. **Duplicate Origin:** requests with repeated or malformed Origin headers are handled safely.
7. **Null origin:** rejected or restricted to approved use cases.
8. **Caching:** check Vary: Origin and confirm CDNs do not mix responses across origins.
9. **Error responses:** error responses carry appropriate CORS headers so frontends handle errors without exposing internal details.
10. **CSRF:** state-changing operations are protected independently of CORS.
11. **Redirects:** redirect chains do not leak data or transition to unexpected origins.
12. **Proxy parity:** gateways, CDNs, and backends do not produce conflicting policies.
13. **Non-browser clients:** the API still authenticates and authorizes properly even when clients ignore CORS.

Each test must record origin, endpoint, method, credential mode, request headers, response headers, and observed browser behavior. Test both success and error responses; never conclude an API is protected solely because the browser console logs a CORS error.

## 19. Example: Reviewing a User Profile API

A frontend at https://portal.example.test calls a profile API. The API uses cookie sessions and returns personal data. The initial configuration reflected every Origin and enabled Access-Control-Allow-Credentials.

A malicious page could issue requests from a logged-in user's browser. If cookies are sent per browser policy and reading the response is permitted, scripts on the malicious page could read profile data.

Remediation steps taken by the team:

1. Identify the API and sensitive data inside responses.
2. Replace Origin reflection with an exact allowlist containing the approved portal origin.
3. Retain Access-Control-Allow-Credentials only where cookie flows genuinely require it.
4. Add Vary: Origin if response policy is selected dynamically.
5. Check cookie SameSite, Secure, and HttpOnly attributes.
6. Implement CSRF tokens or request-origin verification for state-changing operations.
7. Restrict methods, request headers, and exposed headers to actual needs.
8. Test from valid origins, invalid origins, and non-credentialed contexts.
9. Audit CDNs and proxies to ensure no shared cache misconfiguration exists.
10. Record owner, policy, evidence, and an origin revocation procedure when the frontend retires.

The CORS allowlist stops unlisted websites from reading responses via browsers; the backend must still check sessions, user permissions, and accessible profile scope.

## 20. Metrics for Tracking CORS Policies

Useful metrics include:

- **Percentage of APIs with owner and CORS policy:** APIs with documented policies and accountable owners.
- **Percentage of allowlisted origins verified:** entries with purpose, owner, and recent review.
- **Number of APIs reflecting Origin:** endpoints echoing origins without allowlist checks.
- **Number of APIs enabling credentials:** classified by sensitivity and actual need.
- **Preflight test coverage rate:** endpoints tested for methods/headers and origins.
- **Responses missing Vary: Origin:** among endpoints dynamically generating ACAO.
- **Orphaned origins without owners:** entries requiring verification or revocation.
- **Overdue CORS findings:** unresolved misconfiguration findings.
- **Percentage of APIs with adequate CSRF defenses:** for APIs using cookies or automatically sent credentials.
- **Browser test pass rate:** covering allowed, denied, credentialed, and cached cases.

Do not judge solely by the number of permitted origins. A short allowlist can still be unsafe if it includes a hijacked origin; a long allowlist can be valid if many managed frontends exist. Quality depends on owners, purpose, trust level, and revocation capability.

## 21. Common Pitfalls

- **Arbitrarily reflecting Origin:** allows untrusted websites to read responses.
- **Using wildcard with credentials:** creates invalid configurations or leads to permissive workarounds.
- **Checking domain names by substring:** accepts lookalike hostnames.
- **Allowing all subdomains:** ignores takeover risks or untrusted content on subdomains.
- **Treating CORS as authentication:** APIs can still be called by non-browser clients.
- **Treating preflight as CSRF defense:** simple requests can still be sent.
- **Enabling credentials unnecessarily:** increases session exposure risk.
- **Omitting Vary: Origin:** caches can return incorrect policy responses.
- **Exposing all response headers:** leaks unnecessary metadata.
- **Broadly allowing Origin null:** extends trust to opaque contexts.
- **Configuring CORS at multiple layers:** produces duplicate or conflicting headers.
- **Testing only with curl:** misses browser policy enforcement behavior.
- **Skipping error responses:** frontends may fail to handle errors or policies may be applied inconsistently.

## 22. Practical Checklist

When designing or reviewing CORS responses, verify:

- [ ] Permitted origins are specified accurately by scheme, host, and port?
- [ ] Every allowlisted origin has an explicit owner, purpose, and environment?
- [ ] Does the server parse and match origins against an allowlist rather than reflecting arbitrarily?
- [ ] Are null origins and requests lacking Origin distinguished and handled per policy?
- [ ] Does Access-Control-Allow-Origin have a single valid, non-conflicting value?
- [ ] Are credentials enabled only when needed and always paired with explicit origins?
- [ ] Are allowed methods and allowed headers restricted to endpoint needs?
- [ ] Do exposed headers include only headers the frontend needs to read?
- [ ] Are preflight OPTIONS handled without bypassing authentication/authorization on actual requests?
- [ ] Is Vary: Origin added whenever responses vary by Origin?
- [ ] Do CDNs and proxies maintain accurate cache keys and avoid mixing user/tenant responses?
- [ ] Are cookie SameSite, Secure, and HttpOnly suited to the login model?
- [ ] Do cookie-based APIs enforce independent CSRF defenses?
- [ ] Does the backend still authenticate and authorize non-browser clients?
- [ ] Are redirects, error responses, and proxy layers tested consistently?
- [ ] Do logs record CORS decisions while avoiding credentials and sensitive data?
- [ ] Do browser tests cover valid origins, denied origins, credentials, preflight, caching, and CSRF?
- [ ] Is there a review and revocation process for stale or unowned origins?

CORS responses are part of the output and browser attack surface because they govern which websites can read API data through the browser. When origins are managed via an accurate allowlist, credentials are enabled only when needed, preflight and response headers are constrained, caching is properly configured, and CSRF is defended independently, organizations can share data cross-origin with legitimate applications without expanding response read access beyond intent.
