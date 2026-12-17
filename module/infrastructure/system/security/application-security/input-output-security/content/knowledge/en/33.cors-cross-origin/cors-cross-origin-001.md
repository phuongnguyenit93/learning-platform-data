# Origin Allowlists Instead of Arbitrary Reflection

Cross-Origin Resource Sharing (CORS) is the mechanism browsers use to decide whether JavaScript from one origin is allowed to read the response of a request to another origin. The server declares its policy using response headers such as `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`. Because these headers determine which origins can read data, the application must select an origin from an explicitly managed allowlist.

A common mistake is taking the raw `Origin` value from the request and reflecting it directly into `Access-Control-Allow-Origin`. If the server accepts any value this way, an attacker-controlled website can be permitted to read API responses—which is especially dangerous when combined with user cookies or credentials. Do not use wildcards, loose suffix regexes, or substring checks as a substitute for an exact origin allowlist.

An origin consists of a scheme, host, and port. Comparisons must be based on parsed and canonicalized origins following consistent rules; do not compare using prefix or substring matching. If an origin is not on the allowlist, do not send `Access-Control-Allow-Origin` for that origin. For requests with credentials, only respond with a specific verified origin and enable `Access-Control-Allow-Credentials` only when genuinely needed.

CORS is a browser response-reading policy. It does not replace authentication, authorization, or CSRF protection. The API must still authenticate the actor, check permissions on the resource, and protect state-changing operations.

## Learning Outcomes

After this lesson, you will be able to:

- Explain what an origin is and distinguish an origin from a site.
- Analyze the risks of arbitrarily reflecting the request `Origin`.
- Build an exact allowlist by scheme, host, and port.
- Parse and canonicalize origins before comparison, while rejecting `null` or malformed values according to policy.
- Configure credentialed CORS without using wildcards.
- Handle `OPTIONS` preflight requests, methods, and request header allowlists.
- Use `Vary: Origin` properly so caches do not mix responses across origins.
- Distinguish CORS from authentication, authorization, and CSRF.
- Test CORS using a real browser and through proxies/caches.

## 1. What Is an Origin?

An origin is a tuple consisting of scheme, host, and port. For example:

| URL | Origin |
|---|---|
| https://app.example.com/profile | https://app.example.com |
| https://app.example.com:443/api | https://app.example.com |
| http://app.example.com | http://app.example.com |
| https://api.example.com | https://api.example.com |
| https://app.example.com:8443 | https://app.example.com:8443 |

Path, query, and fragment are not part of the origin. Scheme and port are significant: `http://app.example.com` is different from `https://app.example.com`; port `8443` is different from the default port `443`. A subdomain host is also a different host: `app.example.com` and `api.example.com` are two separate origins.

Two URLs share the same origin when their effective scheme, host, and port match after normalization by the parser. Browsers send the `Origin` request header in applicable cross-origin contexts; this value is typically a serialized origin, not a full URL with a path.

### Origin vs. Site

Origin and site are two different concepts:

- Origin uses scheme, host, and port to enforce the same-origin policy and CORS.
- Site is generally determined from the scheme and registrable domain according to browser rules, excluding the port.
- Two subdomains can be same-site yet still cross-origin.
- `SameSite` cookies and CORS therefore do not share the same decision scope.

For example, `portal.example.com` and `api.example.com` may be same-site, yet they are two distinct origins. A `SameSite` cookie may be sent in a same-site context, while JavaScript still requires CORS to read cross-origin responses.

## 2. Why Arbitrary Origin Reflection Is Dangerous

A request may contain:

~~~http
Origin: https://untrusted.example
~~~

An insecure implementation reflects the value verbatim:

~~~javascript
// Unsafe: any Origin is allowed
response.setHeader(
  "Access-Control-Allow-Origin",
  request.headers.origin
);
response.setHeader("Access-Control-Allow-Credentials", "true");
~~~

When a response contains personal data and the browser sends cookies/sessions, an untrusted website can run JavaScript to read the response if the server allows that origin and the credential conditions align. This is a CORS misconfiguration—an attacker does not need to break the browser's same-origin policy.

Do not assume `Origin` is trustworthy just because browsers usually send this header automatically. Non-browser clients can set the header arbitrarily; requests can pass through proxies or other services; and some environments produce a `null` `Origin`. `Origin` is an input for policy evaluation, not proof of identity.

### Exact Allowlist

An allowlist should contain full, approved origins:

~~~text
https://portal.example.com
https://admin.example.com
https://partner.example.net:8443
~~~

Each entry specifies the scheme, host, and port. Do not allow all subdomains via simple suffix comparison. If multiple subdomains are required, list each origin explicitly or use a carefully designed and tested domain rule with proper domain boundaries.

## 3. Do Not Use Wildcards or Substrings to Allow Origins

The following check patterns are unsafe:

~~~javascript
// Unsafe: substring check
if (origin.includes("example.com")) {
  allowOrigin(origin);
}

// Unsafe: suffix match lacking hostname boundary
if (origin.endsWith("example.com")) {
  allowOrigin(origin);
}

// Unsafe: prefix match
if (origin.startsWith("https://portal.example.com")) {
  allowOrigin(origin);
}
~~~

An origin such as `https://example.com.attacker.invalid` contains the substring `example.com`, yet the actual host is not `example.com`. Userinfo, ports, schemes, or delimiter characters can also trick string-based checks.

Do not use a regex simply to search for a domain name anywhere inside a URL. If you must use a pattern for a group of hosts, parse the URL first, extract the hostname, and apply a domain rule with clear label boundaries; however, an explicit list of origins is generally easier to review and safer.

The wildcard `Access-Control-Allow-Origin: *` is only appropriate for public resources that do not require credentials and are designed to be readable by any origin. Never combine a wildcard with `Access-Control-Allow-Credentials: true`. For APIs containing user data, prefer an explicit origin allowlist.

## 4. Parse and Canonicalize Origin Before Comparison

Do not compare origins as raw strings before validating syntax. Parse them into a URL/origin, reject invalid forms, and compare the canonical value against an allowlist normalized at startup.

Node.js example:

~~~javascript
function parseSerializedOrigin(value) {
  if (typeof value !== "string" || value === "null") {
    return null;
  }

  let parsed;
  try {
    parsed = new URL(value);
  } catch {
    return null;
  }

  if (
    parsed.origin !== value ||
    parsed.username !== "" ||
    parsed.password !== "" ||
    parsed.pathname !== "/" ||
    parsed.search !== "" ||
    parsed.hash !== ""
  ) {
    return null;
  }

  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    return null;
  }

  return parsed.origin;
}
~~~

This example requires `Origin` to match an exact serialized origin form, with no userinfo, non-root path, query, or fragment. The URL parser normalizes the host and default port; strict comparison rejects values that do not have the expected origin format. Depending on the framework, handle missing, duplicate, or multi-value headers according to the request header API; do not arbitrarily pick one value from an ambiguous header.

### Canonicalize the Allowlist at Configuration Time

Do not re-parse configuration haphazardly on every request. At startup, validate each entry:

- Only allow schemes permitted by policy, typically HTTPS in production.
- Host must be an exact hostname, without wildcards if policy does not support them.
- No username/password.
- No path, query, or fragment.
- Explicit port; canonicalize default ports via the URL parser.
- Reject malformed entries rather than silently ignoring them.
- Never source the allowlist from requests, query parameters, or headers.

If configuration contains an invalid origin, fail startup or raise a clear configuration error to prevent the server from running with an unexpectedly weak policy.

### Handling `Origin: null`

`Origin` can serialize to `null` in certain opaque-origin contexts, such as sandboxed documents or special schemes. Do not treat `null` as a generally valid origin and do not reflect it. Allow it only if there is a specific, threat-modeled, isolated, and independently tested use case. Typically, authenticated APIs should reject or withhold CORS access for `Origin: null`.

A request without an `Origin` header is also not equivalent to an allowlisted origin. It may be same-origin, a non-browser client, or another request context. CORS middleware typically omits CORS response headers when `Origin` is absent; authentication and authorization still apply as normal.

## 5. Allowlist-Based CORS Middleware

Example middleware with an explicit policy:

~~~javascript
const allowedOrigins = new Set([
  "https://portal.example.com",
  "https://admin.example.com"
]);

function corsMiddleware(request, response, next) {
  // This resource varies by Origin, including denied and absent origins.
  applyVary(response, ["Origin"]);

  const origin = parseSerializedOrigin(request.headers.origin);

  if (!origin || !allowedOrigins.has(origin)) {
    return next();
  }

  response.setHeader("Access-Control-Allow-Origin", origin);

  if (routeRequiresCookieCredentials(request)) {
    response.setHeader("Access-Control-Allow-Credentials", "true");
  }

  return next();
}
~~~

This is a simplified example. In production, `Vary` must be merged with existing `Vary` values instead of overwriting other tokens; middleware must also apply appropriate headers for preflight responses, error responses, and cacheable responses. `routeRequiresCookieCredentials` must be based on server-defined route policy, never on a client-supplied flag.

### Only Respond with Approved Origins

If `Origin` is invalid or not in the allowlist:

- Do not send `Access-Control-Allow-Origin` for that origin.
- Do not send `Access-Control-Allow-Credentials`.
- Do not reflect `Origin` in the response.
- Do not fall back to a wildcard.
- Still enforce the endpoint's authentication, authorization, and CSRF controls.

The browser will prevent JavaScript from an unapproved origin from reading the response under CORS. However, the request may still have been sent and processed by the server. Therefore, never rely on the absence of CORS headers to block state-changing requests.

## 6. Credentialed CORS

Credentials can include cookies, HTTP authentication, or TLS client certificates depending on browser and request mechanisms. With the Fetch API, cross-origin requests need appropriate credentials configuration if cookies must be sent.

Example:

~~~javascript
const response = await fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});
~~~

For the browser to allow JavaScript to read a credentialed response, the server must return the specific allowed origin and:

~~~http
Access-Control-Allow-Origin: https://portal.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Do not use:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Wildcards are invalid for credentialed responses under CORS. Do not arbitrarily echo `Origin` just because a request includes `credentials: include`.

### Cookies Still Have Their Own Policy

A CORS allowlist does not guarantee the browser will send cookies. Cookies also depend on:

- `Secure` and HTTPS.
- `SameSite`.
- `Domain`/host-only and `Path`.
- Expiry.
- Browser privacy settings and third-party cookie restrictions.
- Fetch credentials mode.
- Site context of the navigation/request.

For cross-site cookies, browsers typically require `SameSite=None; Secure`, though third-party cookie policies may still block them. Do not build security assumptions on cookies always being sent. Test across supported browsers and privacy configurations.

### Enable Credentials Only on Routes That Need Them

Do not enable `Access-Control-Allow-Credentials` module-wide if some routes only serve public resources. Separate policies:

- Public, non-sensitive resource: may allow wildcard if genuinely needed.
- Authenticated user API: specific origin allowlist, credentials only when needed.
- Admin API: narrower allowlist, strong authorization, and possibly step-up authentication.
- Webhook/server-to-server: use dedicated authentication; CORS does not protect webhooks.

## 7. Preflight Requests and OPTIONS

Browsers send an `OPTIONS` preflight when a cross-origin request is not a simple request—for example, when using `PUT`/`DELETE` methods, custom request headers, or non-simple content types. Preflight asks the server whether the requested origin, method, and headers are permitted.

Example request:

~~~http
OPTIONS /profile HTTP/1.1
Origin: https://portal.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, x-request-id
~~~

A valid response might be:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.com
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Content-Type, X-Request-Id
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Illustrative example. `Vary` must reflect the request headers on which the preflight response actually depends; merge with any existing `Vary` values. Some frameworks or gateways manage preflight and `Vary` independently, so verify the final response.

### Do Not Reflect Requested Methods and Headers Arbitrarily

Do not copy `Access-Control-Request-Method` verbatim into `Access-Control-Allow-Methods` or `Access-Control-Request-Headers` into `Access-Control-Allow-Headers`. Check methods against the route allowlist:

~~~javascript
const allowedMethods = new Set(["GET", "PATCH"]);
const allowedRequestHeaders = new Map([
  ["content-type", "Content-Type"],
  ["x-request-id", "X-Request-Id"]
]);

function selectAllowedHeaders(requestedHeaderNames) {
  if (!requestedHeaderNames.trim()) {
    return [];
  }

  const rawNames = requestedHeaderNames.split(",");
  if (rawNames.some((name) => !name.trim())) {
    return null;
  }

  const requested = rawNames.map((name) => name.trim().toLowerCase());
  if (requested.some((name) => !/^[!#$%&'*+.^_`|~0-9a-z-]+$/.test(name))) {
    return null;
  }

  const selected = [];
  for (const name of new Set(requested)) {
    const canonicalName = allowedRequestHeaders.get(name);
    if (!canonicalName) {
      return null;
    }
    selected.push(canonicalName);
  }

  return [...new Set(selected)];
}
~~~

In production implementations, parse the header list according to HTTP token grammar, reject empty or malformed tokens, normalize casing, and deduplicate before checking the allowlist. Return only the exact allowed subset. Allowlists may vary by route. Do not let a client add `Authorization` or custom headers merely because it requested them in preflight.

### Preflight and Credentials

Preflight requests are typically sent without credentials, even when the actual request will carry credentials. The preflight response needs an appropriate CORS policy so the browser allows the subsequent request. When the actual request uses credentials, the actual response must also satisfy credentialed CORS requirements. Never assume a passing preflight means the user is authenticated.

## 8. `Vary: Origin` and Caching

When a server responds with `Access-Control-Allow-Origin` based on the request `Origin`, response headers vary with the `Origin` request header. Shared caches must know that the response has multiple variants so they do not serve headers meant for one origin to another origin.

Use:

~~~http
Vary: Origin
~~~

For preflight responses that depend on method and requested headers, `Vary` may also need:

~~~http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Do not overwrite existing `Vary` values from compression, language negotiation, or other middleware. Merge tokens case-insensitively, deduplicate, and preserve all required tokens.

### Risks of Missing `Vary`

Suppose a request from `portal.example.com` is cached together with a response bearing its `Access-Control-Allow-Origin`. If the cache serves that response to a request from `admin.example.com`, the browser may block reading the response; in more severe cache and content misconfigurations, the cache could even serve a response meant for a different user. `Vary` separates variants by `Origin`, though it does not replace cache policies for personal data.

For responses that depend on session state or contain private data, set an appropriate `Cache-Control` header—typically `private` or `no-store` depending on the use case. Do not rely on `Vary: Origin` to protect private responses from shared caches.

### CDNs and Reverse Proxies

Test cache keys and header forwarding across the entire stack:

- Does the proxy forward `Origin` to the backend?
- Does the CDN respect `Vary: Origin`?
- Do cache rules ignore `Vary` or ignore cookies/authorization?
- Do error responses carry consistent CORS headers?
- Could a response cached from origin A be served to origin B?
- Do purge and invalidation work after policy changes?

CDN configuration can override cache behavior. Verify the final response at the edge, not only the backend response.

## 9. CORS Is Not Authentication, Authorization, or CSRF Protection

CORS controls whether the browser allows JavaScript to read cross-origin responses. It is not a mechanism for verifying request identity or permissions.

| Mechanism | Question Answered |
|---|---|
| Authentication | Who is sending the request? |
| Authorization | Does the actor have permission to perform this action on this resource? |
| CORS | Is JavaScript from this origin allowed to read the response? |
| CSRF protection | Was the request initiated through a legitimate user/application flow? |
| SameSite cookie | Will the browser send cookies in this site context? |

A cross-origin request can still be sent even if the browser blocks JavaScript from reading the response. Form submissions and certain simple requests can be sent without preflight. If an endpoint performs state changes based on cookies, it must have proper CSRF protection: tokens, policy-based `Origin`/`Referer` checks, `SameSite` as an additional layer, and other controls matching the threat model.

Do not use a CORS allowlist as proof that a request comes from a trusted user. Non-browser clients can set `Origin` arbitrarily, and attackers can send requests directly to the API.

### Authorization Always Happens on the Server

Even when a request comes from an allowlisted origin, the user may lack permission to view the resource. The API must authenticate the session/token and check actor, tenant, ownership, role, and resource state on the server. Do not grant access solely because the origin is on the allowlist.

## 10. Handling Multiple Environments and Dynamic Origins

Applications typically have local, development, staging, production, and tenant-specific domains. Clients must not be allowed to self-register or send an origin and be trusted immediately.

### Per-Environment Configuration

- Use reviewed deployment configurations for each environment.
- Do not include `localhost`, wildcards, or staging origins in production without justification.
- Separate admin and user portal allowlists.
- Do not use request data to dynamically add origins.
- Validate config at startup and audit changes.
- Keep the list small, assign owners, and maintain a process to revoke stale origins.

### Tenant Custom Domains

If the product supports custom domains, valid origins may come from a verified tenant registry. Before allowing one:

1. Verify domain ownership following the product's verification workflow.
2. Canonicalize the domain/host properly.
3. Bind the domain to the tenant and its verified status.
4. Check that the domain is active and not revoked.
5. Allow only supported schemes and ports.
6. Cache the registry with a TTL and invalidation mechanism.
7. Enforce tenant scope in authorization; CORS is only a browser policy.

Do not accept arbitrary subdomains merely because they end with the company domain. Subdomain takeovers or DNS changes can turn a previously trusted host into an attacker-controlled one.

## 11. Error Responses and Special Endpoints

CORS middleware must be applied consistently to success responses, validation errors, authentication errors, and server errors according to policy. If a browser calls a valid API and an error response lacks CORS headers, JavaScript may only see a generic CORS error instead of the API error code. This makes diagnostics difficult.

However, do not add CORS headers for disallowed origins just to make errors readable. Keep the same policy across all status codes.

Cases requiring dedicated review:

- 3xx redirects: `Location` must not be built from untrusted `Host`/`Origin`.
- File downloads: responses with `Content-Disposition` and CORS exposed headers only when necessary.
- Streaming/SSE: CORS headers must be set before the stream begins.
- WebSockets: WebSocket handshakes include `Origin` but do not use Fetch-style CORS response flows; the server must validate `Origin` under its own policy and authenticate the session.
- Webhooks: CORS does not protect server-to-server endpoints.
- Error tracker/debug endpoints: do not open broad CORS access to internal data.

If JavaScript needs to read response headers outside the safelisted set, configure `Access-Control-Expose-Headers` with a specific header allowlist. Do not arbitrarily expose all headers.

## 12. Complete Per-Route Configuration Example

Node-style pseudocode for a user profile route:

~~~javascript
const allowedOrigins = new Set([
  "https://portal.example.com",
  "https://admin.example.com"
]);

const allowedMethods = new Set(["GET", "PATCH"]);
const allowedRequestHeaders = new Map([
  ["content-type", "Content-Type"],
  ["x-request-id", "X-Request-Id"]
]);

function applyVary(response, additions) {
  const current = response.getHeader("Vary");
  const tokens = new Set(
    String(current || "")
      .split(",")
      .map((value) => value.trim())
      .filter(Boolean)
      .map((value) => value.toLowerCase())
  );

  for (const value of additions) {
    tokens.add(value.toLowerCase());
  }

  if (tokens.has("*")) {
    response.setHeader("Vary", "*");
    return;
  }

  response.setHeader("Vary", [...tokens].join(", "));
}

function handleCors(request, response) {
  applyVary(response, ["Origin"]);
  if (request.method === "OPTIONS") {
    applyVary(response, [
      "Access-Control-Request-Method",
      "Access-Control-Request-Headers"
    ]);
  }

  const origin = parseSerializedOrigin(request.headers.origin);

  if (!origin || !allowedOrigins.has(origin)) {
    return { allowed: false };
  }

  response.setHeader("Access-Control-Allow-Origin", origin);
  response.setHeader("Access-Control-Allow-Credentials", "true");
  response.setHeader("Access-Control-Expose-Headers", "X-Request-Id");

  if (request.method !== "OPTIONS") {
    return { allowed: true };
  }

  const requestedMethod =
    String(request.headers["access-control-request-method"] || "").toUpperCase();

  if (!allowedMethods.has(requestedMethod)) {
    return { allowed: false };
  }

  const requestedHeaders = String(
    request.headers["access-control-request-headers"] || ""
  );

  const selectedHeaders = selectAllowedHeaders(requestedHeaders);

  if (selectedHeaders === null) {
    return { allowed: false };
  }

  response.setHeader(
    "Access-Control-Allow-Methods",
    [...allowedMethods].join(", ")
  );
  if (selectedHeaders.length > 0) {
    response.setHeader(
      "Access-Control-Allow-Headers",
      selectedHeaders.join(", ")
    );
  }
  response.setHeader("Access-Control-Max-Age", "600");

  return { allowed: true, preflight: true };
}
~~~

This is pseudocode to illustrate policy; how the framework terminates `OPTIONS`, handles duplicate headers, merges `Vary`, and attaches CORS to error responses must be implemented according to the actual framework. Public routes that do not use cookies may not need `Access-Control-Allow-Credentials`. For sensitive routes, authentication, authorization, and CSRF protection continue to run independently.

## 13. Testing CORS

Testing must cover both the server-generated response and the final browser decision.

### Origin Matrix

| Request Origin | Expected Result |
|---|---|
| Exact HTTPS origin in allowlist | Returns that exact origin |
| Different host origin | No `Access-Control-Allow-Origin` |
| Different scheme origin | Not allowed |
| Different port origin | Not allowed unless port is in allowlist |
| Origin containing trusted domain in path/query | Not allowed |
| Origin containing userinfo or spoofed host | Not allowed |
| `null` origin | Rejected by default policy |
| Malformed or duplicate origin | Rejected / error handled per explicit policy |
| Missing `Origin` | No CORS headers added; request handled per normal auth/authz |

### Request Matrix

- Simple `GET`/`POST`.
- `PUT`/`PATCH`/`DELETE` requiring preflight.
- Allowed and disallowed custom request headers.
- Simple and non-simple `Content-Type`.
- Credentials `include` and `omit`.
- Preflight cache before/after allowlist changes.
- `2xx`, `4xx`, `5xx`, and redirect responses.
- Request from an allowlisted origin where the user lacks permissions.
- Cross-site request attempting CSRF.
- Requests through CDN/reverse proxy and cache hit/miss behavior.

### Browser Verification

Use browser automation or DevTools to verify:

- JavaScript can read the response only when CORS policy permits.
- Credentials are sent according to Fetch mode, cookie flags, and browser privacy policy.
- Preflight is sent and cached properly by the browser.
- Console/Network shows the actual response headers.
- Denied origins cannot read responses.
- CORS headers are not injected or overwritten by proxies.
- Cached responses do not mix origins or users.

`curl` or HTTP clients can inspect headers returned by the server, but they do not enforce same-origin policy/CORS like a browser. Therefore, `curl` tests do not replace browser testing.

## 14. Common Mistakes and Fixes

| Mistake | Why It Is Unsafe or Incorrect | Fix |
|---|---|---|
| Reflecting every `Origin` | Any website can be permitted to read responses | Parse and compare against an allowlist |
| Using `includes`/`endsWith` | Can match spoofed hosts or domains without boundaries | Compare full origins |
| Using wildcard with credentials | Invalid for credentialed CORS and overly permissive | Specific origin; enable credentials selectively |
| Allowing `Origin: null` by default | Opaque origins can come from untrusted contexts | Reject unless reviewed use case exists |
| Allowlist containing only hostnames | Ignores scheme and port | Store full serialized origins |
| Loose domain regex | Can allow attacker subdomains or spoofed suffixes | Exact allowlist; if patterns are needed, parse host and check labels |
| Reflecting requested methods/headers | Clients can request methods/headers outside policy | Per-route allowlist |
| Forgetting `Vary: Origin` | Caches can serve the wrong CORS response variant | Merge `Vary` and test via CDN |
| Overwriting existing `Vary` | Drops other cache variations | Merge tokens case-insensitively |
| Enabling credentials on all routes | Expands cookie-authenticated response reading surface | Specific per-route policy |
| Thinking CORS blocks requests from being sent | Simple requests can still be transmitted | CSRF protection and authorization |
| Using CORS instead of authorization | Allowlisted origin does not prove the actor has permission | Enforce actor/resource checks on the server |
| Testing only with `curl` | Does not simulate browser enforcement | Browser automation and DevTools |
| Forgetting error responses | Frontend cannot read legitimate API errors | Apply policy consistently across status codes |
| Relying on CORS to protect WebSockets/webhooks | These protocols/flows have separate mechanisms | Validate `Origin` and authenticate separately |

## 15. Design and Code Review Checklist

- [ ] Allowlist contains exact serialized origins including scheme, host, and port.
- [ ] Allowlist config is validated/canonicalized at startup.
- [ ] Request `Origin` is parsed; no substring, prefix, or loose suffix matching.
- [ ] `null`, malformed, duplicate, or missing `Origin` values are handled per explicit policy.
- [ ] Disallowed origins do not receive `Access-Control-Allow-Origin`.
- [ ] No arbitrary `Origin` reflection and no fallback to wildcard.
- [ ] Wildcard is used only intentionally for public non-credentialed resources.
- [ ] Credentialed CORS uses specific origins and `Access-Control-Allow-Credentials` is enabled only on routes requiring it.
- [ ] Cookie `Secure`, `SameSite`, `Domain`/`Path`, and browser privacy behavior are tested separately.
- [ ] Preflight methods and request headers are selected from per-route allowlists.
- [ ] `Access-Control-Request-Method` or `Access-Control-Request-Headers` are not reflected arbitrarily.
- [ ] `Vary: Origin` is merged; preflight `Vary` includes request headers that change the response.
- [ ] `Cache-Control` and CDN cache keys do not leak private responses.
- [ ] CORS headers are consistent across success, error, and redirect responses per policy.
- [ ] Authorization, authentication, and CSRF protection remain independently enforced.
- [ ] WebSockets, webhooks, streaming, and custom domains have dedicated policies.
- [ ] Browser tests exist for allowed/denied origins, credentials, preflight, cache, and proxies.

## Conclusion

An exact origin allowlist is the foundation of secure CORS. Parse `Origin` into scheme, host, and port; compare against a canonicalized list; reject invalid or disallowed origins; never reflect arbitrarily and never use wildcards for credentialed responses. Control preflight methods/headers independently, merge `Vary: Origin`, and verify caching through proxies/CDNs. CORS only determines whether the browser may read cross-origin responses; authentication, authorization, and CSRF protection must still protect the API.
