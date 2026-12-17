# Preflight Methods, Headers, and Caching

Cross-Origin Resource Sharing (CORS) is the mechanism browsers use to decide whether JavaScript from one origin is allowed to read the response of a cross-origin request. For certain requests, the browser sends a preliminary check request called a **preflight** using the `OPTIONS` method. The preflight describes the method and request headers that the actual request intends to use; the server replies with `Access-Control-Allow-*` headers to indicate whether policy permits that request.

Preflight is not a user authentication step and does not replace authorization or CSRF protection. It is part of the browser's same-origin policy enforcement. If the server misconfigures methods, headers, credentials, or caching, the browser may block legitimate requests, or the CORS policy may grant broader response-reading permissions than intended.

**Preflight methods, headers, and caching** must be designed as an explicit contract: allow only necessary methods and request headers, handle credentials by specific origin, return `OPTIONS` responses without redirects, and set an appropriate cache duration. Actual responses must also carry corresponding CORS headers; a successful preflight only tells the browser it may send the actual request.

## 1. When Does the Browser Send a Preflight?

Not every cross-origin request triggers a preflight. Browsers generally send a preflight when a request does not qualify as a CORS-safelisted request. Factors that typically trigger preflight include:

- Non-safelisted methods: `PUT`, `PATCH`, `DELETE`, or custom methods.
- Non-safelisted request headers, such as `Authorization`, `X-Request-ID`, `X-CSRF-Token`, or custom application headers.
- `Content-Type` with a non-safelisted media type, such as `application/json`.
- Header values or combinations that do not meet Fetch/CORS safelist conditions.

The basic safelisted methods are `GET`, `HEAD`, and `POST`. A `POST` request with `Content-Type: application/json` still normally requires preflight because that media type is not in the safelisted content types. Similarly, a `POST` with `Authorization` or `X-CSRF-Token` triggers preflight because those request headers are not safelisted.

### 1.1. Request Header Safelist Is Not an Application Allowlist

The safelisted request headers typically include `Accept`, `Accept-Language`, `Content-Language`, `Content-Type` with a restricted set of media types, and `Range` in a specified single-range format. For `Content-Type`, the core media types are:

- `application/x-www-form-urlencoded`
- `multipart/form-data`
- `text/plain`

Values must still satisfy additional Fetch constraints, such as byte limits and permitted character sets. The safelist is a browser rule; it does not mean an application should accept every such header or content type without validation.

### 1.2. Example of a Request Requiring Preflight

A web application at `https://app.example.test` sends JSON to `https://api.example.test` using `PATCH` with an `Authorization` header:

```http
PATCH /v1/profile HTTP/1.1
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
X-Request-ID: 7f6c2d0a

{"displayName":"Mai"}
```

Before the actual request, the browser may send a corresponding preflight:

```http
OPTIONS /v1/profile HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type, x-request-id
```

The preflight informs the server that the origin is requesting permission to use the `PATCH` method and the listed headers. It does not send the actual request body, and the browser does not send the actual request's credentials in the preflight.

## 2. Reading Fields in a Preflight Request

A preflight request typically contains the following fields:

| Header | Meaning | Handling |
|---|---|---|
| `Origin` | Origin of the page initiating the request | Compare against an exact origin allowlist |
| `Access-Control-Request-Method` | Method the actual request intends to use | Check method against resource/API policy |
| `Access-Control-Request-Headers` | List of non-safelisted request headers the actual request intends to send | Parse token list and validate each header name |
| `Access-Control-Request-Private-Network` | May appear in certain private-network access flows under browser policy | Handle only if supported by the system and evaluated independently |

`Access-Control-Request-Method` contains a single method token, such as `PATCH`. `Access-Control-Request-Headers` may contain multiple comma-separated header names. Header names are case-insensitive in HTTP, so comparison must be case-insensitive after parsing tokens and trimming valid whitespace.

Do not perform string checks via substring matching such as `headers.includes("auth")`. Parse the list, normalize header names per HTTP rules, and compare each name against a configured allowlist. Reject invalid tokens, overly long lists, or header counts exceeding limits.

## 3. Responding to Preflight with `Access-Control-Allow` Headers

When the origin, method, and headers are allowed, the server typically returns `204 No Content` or an appropriate `2xx` status along with CORS response headers. For example:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Each header serves a distinct role:

| Response Header | Function |
|---|---|
| `Access-Control-Allow-Origin` | Indicates the origin permitted to access the response |
| `Access-Control-Allow-Methods` | Lists methods permitted for cross-origin requests |
| `Access-Control-Allow-Headers` | Lists request headers the actual request is permitted to send |
| `Access-Control-Allow-Credentials` | Permits the browser to execute requests with credentials mode `include` when set to `true` |
| `Access-Control-Max-Age` | Suggests how long the browser may cache the preflight result |
| `Vary` | Informs HTTP caches that the response depends on the specified request headers |

Do not confuse `Access-Control-Allow-Methods` with HTTP `Allow`. `Allow` describes methods supported by the resource under HTTP; `Access-Control-Allow-Methods` is the browser CORS policy. An endpoint may need both headers for different purposes.

### 3.1. Validate the Entire Request Before Granting

The server should return the corresponding allow headers only when the origin, method, and all requested headers are permitted. If any header in the list is disallowed, reject the preflight; do not reply with a broader allowlist just to let the browser proceed.

For instance, if the request asks for `authorization, content-type, x-admin-mode` while policy permits only `authorization` and `content-type`, the preflight must fail. Do not ignore the unknown header and return a broad or wildcard `Access-Control-Allow-Headers`.

### 3.2. Methods and Headers Must Match the Actual Request

`Access-Control-Allow-Methods` must include the method the actual request intends to use. `Access-Control-Allow-Headers` must allow every non-safelisted header the browser requests. Header names are compared case-insensitively; do not require clients to send a fixed casing string.

There is no need to put every internal server method into the CORS policy. List only the methods cross-origin browser clients genuinely need, such as `GET`, `POST`, and `PATCH` for a specific API.

## 4. Origin Allowlists and Credential Rules

An origin consists of scheme, host, and port if non-default. For example, `https://app.example.test` and `http://app.example.test` are two different origins; `https://app.example.test:8443` also differs from the default origin.

### 4.1. Exact Origin Comparison

Do not use simple substring or suffix checks:

```ts
// Unsafe: attacker.example.test contains the string example.test.
if (origin.endsWith('example.test')) {
  allowOrigin(origin);
}
```

Instead, parse the origin and compare against configured origins:

```ts
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);

function isAllowedOrigin(rawOrigin: string): boolean {
  try {
    const parsed = new URL(rawOrigin);
    if (parsed.origin !== rawOrigin) return false;
    return allowedOrigins.has(parsed.origin);
  } catch {
    return false;
  }
}
```

This example assumes origins are already canonically serialized by the browser. Production systems must properly handle default ports, IPv6, `null` origins, duplicate `Origin` headers, and proxy normalization per policy. Never reflect an arbitrary `Origin` value into `Access-Control-Allow-Origin`.

### 4.2. `Access-Control-Allow-Origin: *` and Credentials

If a request uses credentials mode `include`, the response must not use `Access-Control-Allow-Origin: *`. The server must return a specific allowed origin and `Access-Control-Allow-Credentials: true` with exact lowercase `true`.

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
```

Do not return `Access-Control-Allow-Credentials: True`, `yes`, or `1`; the valid value is the literal `true`. If cookies, HTTP authentication, or client certificates are not needed in cross-origin requests, do not enable credentials by default.

### 4.3. Wildcards in Methods and Headers Have Limitations

The wildcard `*` in `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and some expose-header policies has special semantics when requests do not use credentials. With credentials mode `include`, a wildcard does not act as allow-all; it can be interpreted as the literal name `*`. The `Authorization` header must be listed explicitly and is not covered by a wildcard.

Therefore, an explicit policy should list genuinely needed methods and headers, especially for credentialed APIs. Do not use `*` to avoid designing an allowlist.

### 4.4. `Origin: null`

Some contexts such as sandboxed documents, file URLs, or opaque origins can send `Origin: null`. Do not allow `null` generally. Accept it only if the product has a specific use case, understands the contexts that can produce opaque origins, and has evaluated the risks. Otherwise, reject this origin.

## 5. Preflight Carries No Credentials; Actual Requests Still Need Authentication

Browsers do not send the actual request's credentials in preflight. The server should not require a user's session cookie or bearer token to answer an `OPTIONS` preflight. Preflight only checks CORS policy: whether the origin, method, and request headers are within allowed bounds.

That does not mean the business endpoint is accessible anonymously. Once preflight succeeds, the browser sends the actual request; the actual request must still go through authentication, authorization, CSRF protection where applicable, and business validation.

### 5.1. Do Not Protect `OPTIONS` with Auth Middleware in a Way That Blocks Preflight

If middleware requires a session before handling any request, preflight may receive `401` because it carries no cookies. Configure routes/middleware to handle `OPTIONS` preflight per CORS policy before business request authentication. This handler only returns required policy information; it must not return resource data or execute actions.

Do not turn `OPTIONS` into a bypass around authorization for the actual request. Subsequent `PATCH`, `POST`, or `DELETE` requests must still be authenticated and authorized normally.

### 5.2. CORS Is Not CSRF Protection

CORS primarily decides whether the browser lets JavaScript read cross-origin responses. Certain simple requests can be sent without preflight; if the CORS response does not allow it, the browser may block script from reading the response, yet the request has already reached the server.

Consequently, CORS does not replace CSRF tokens, `Origin`/`Referer` checks per threat model, `SameSite` cookies, or other anti-forgery measures. State-changing endpoints using cookie-based authentication must have appropriate CSRF controls.

## 6. Caching Preflight

`Access-Control-Max-Age` tells the browser how long it may cache the preflight result. For example, `600` requests caching the result for 600 seconds. If omitted, Fetch specifies a short default; browsers may also enforce their own maximum cap, so the effective duration may be shorter than the server suggests.

The preflight cache is a browser-specific cache for CORS check results; it should not be confused with standard HTTP caching of API responses. Longer cache durations reduce `OPTIONS` round-trips and latency, but make policy changes take longer to take effect for browsers with cached entries.

### 6.1. Choosing `Access-Control-Max-Age`

Choose the duration based on policy stability:

- Frequently changing policies or active rollouts: use a short duration.
- Stable policies for internal APIs: a longer duration within browser caps may be used.
- Policies that might need emergency revocation: do not set an overly long TTL without a plan for existing cached entries.

Example:

```http
Access-Control-Max-Age: 600
```

`600` is merely an example. Balance preflight frequency against how long browsers may continue using an old decision. When revoking an origin or header, browsers may keep using cached entries until expiration or user-agent eviction.

### 6.2. HTTP Caching and `Vary`

If the server dynamically selects `Access-Control-Allow-Origin` based on the request `Origin`, the response can differ by origin. In that case, add `Vary: Origin` so shared caches do not serve one origin's response to another origin.

If the preflight response body/headers vary by method or requested header list, include the corresponding fields in `Vary`:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

`Vary` must be merged with existing values—never overwrite `Accept-Encoding` or other cache dimensions set by the framework/proxy. Even if a policy returns the same fixed allowlist for all accepted origins, check whether the response still depends on `Origin` in the ACAO header.

### 6.3. Do Not Cache CORS Responses Under an Overly Broad Key

CDNs or reverse proxies may cache `OPTIONS` responses if configured to allow it. Ensure the cache key includes all headers the response depends on. If the cache cannot vary on origin, method, or requested headers, disable shared caching for preflight responses or configure exact cache keys.

Browser preflight caching and CDN HTTP caching are two distinct layers; test both. Do not assume `Access-Control-Max-Age` automatically configures CDN cache keys.

## 7. CORS Headers on Actual Responses

A successful preflight only authorizes the browser to send the actual request. The actual request's response must still contain the appropriate `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials: true` if credentials are used. If the actual response lacks CORS headers, the browser may send the request but prevent JavaScript from reading the response.

Apply CORS headers to both success responses and error responses that the browser client needs to read—such as `400`, `401`, `403`, `404`, `422`, or `500`. If middleware adds CORS headers only on the success path, the client may see a generic CORS error instead of reading structured error bodies.

Do not reflect an unvalidated origin on the actual response just because preflight was previously accepted. Each response must derive from server-side policy and the current request context.

## 8. Example Allowlist-Based Preflight Handler

The TypeScript/Express example below illustrates the core logic. This is pseudocode close to production usage; place middleware at the right position in the stack and verify how the framework/proxy handles repeated headers.

```ts
const corsPolicy = {
  origins: new Set([
    'https://app.example.test',
    'https://admin.example.test'
  ]),
  methods: new Set(['GET', 'POST', 'PATCH']),
  headers: new Set(['authorization', 'content-type', 'x-request-id']),
  allowCredentials: true,
  maxAgeSeconds: 600
};

function parseRequestedHeaders(value: string | undefined): string[] {
  if (!value) return [];
  return value.split(',').map(item => item.trim().toLowerCase());
}

function handlePreflight(req: Request, res: Response): void {
  const origin = req.get('Origin');
  const requestedMethod = req.get('Access-Control-Request-Method');
  const requestedHeaders = parseRequestedHeaders(
    req.get('Access-Control-Request-Headers')
  );

  if (!origin || !corsPolicy.origins.has(origin)) {
    res.sendStatus(403);
    return;
  }
  if (!requestedMethod || !corsPolicy.methods.has(requestedMethod.toUpperCase())) {
    res.sendStatus(403);
    return;
  }
  if (requestedHeaders.some(name => !corsPolicy.headers.has(name))) {
    res.sendStatus(403);
    return;
  }

  res.setHeader('Access-Control-Allow-Origin', origin);
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, PATCH');
  res.setHeader('Access-Control-Allow-Headers',
    'Authorization, Content-Type, X-Request-ID');
  res.setHeader('Access-Control-Allow-Credentials', 'true');
  res.setHeader('Access-Control-Max-Age', String(corsPolicy.maxAgeSeconds));
  res.vary('Origin');
  res.vary('Access-Control-Request-Method');
  res.vary('Access-Control-Request-Headers');
  res.status(204).end();
}
```

This example assumes the framework parses a single value per header and origins are compared using canonical serialization. In production, reject ambiguous duplicate `Origin`/preflight headers at the HTTP edge, parse origins with a URL API before exact comparison, validate token grammar, and enforce header count/length limits. `res.vary()` represents a framework API; ensure it merges `Vary` values rather than overwriting them.

### 8.1. Middleware for Actual Requests

Actual requests need appropriate CORS headers before the response is sent, even when a handler returns an error. Middleware should:

1. Read the current origin and check the allowlist.
2. If allowed, return the specific `Access-Control-Allow-Origin`.
3. Add `Access-Control-Allow-Credentials: true` only when policy permits credentials.
4. Merge `Vary: Origin` if ACAO is selected dynamically.
5. Proceed with authentication, authorization, CSRF, and business handlers as normal.

Never use the preflight handler to execute business logic or mutate data. It only returns CORS policy to the browser.

## 9. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Not handling `OPTIONS` | Browser blocks requests requiring preflight | Route preflight separately and return `2xx` when policy permits |
| Requiring session on preflight | Preflight lacks credentials and gets `401` | Handle CORS `OPTIONS` before auth middleware; still require auth on actual request |
| Allowing all methods/headers | Unnecessarily expands cross-origin surface | Allowlist per API/resource |
| Using `*` with credentials | Browser rejects CORS response or policy is invalid | Return specific origin and literal ACAC `true` |
| Using substring to check `Origin` | Allows spoofed domains containing the trusted string | Parse and compare exact origin |
| Wildcard headers for `Authorization` | Browser does not accept it as expected | List `Authorization` explicitly |
| Adding CORS headers only on success | Client cannot read error responses | Apply policy to error responses needing access |
| `Access-Control-Max-Age` too long | Slow policy revocation in browsers with cached entries | Choose TTL based on risk and rollout needs |
| Missing `Vary: Origin` | Shared cache may serve ACAO for wrong origin | Merge `Vary` matching cache dimensions |
| Caching `OPTIONS` with overly broad key | Serves wrong allow-methods/headers to other requests | Configure cache keys or disable shared caching |
| Treating CORS as CSRF protection | Simple requests can still be transmitted | Use separate CSRF controls and authorization |
| Redirecting preflight | Browsers/clients may handle redirects inconsistently | Return preflight response directly on the `OPTIONS` URL |

## 10. Testing Preflight and Caching

Testing should run in a real browser or browser automation because CORS is browser-enforced. A `curl` request can inspect server headers but does not enforce the same-origin policy itself.

| Test Group | Scenario | Expected Result |
|---|---|---|
| Origin | Origin is in allowlist | ACAO matches exact origin |
| Origin | Origin is disallowed or `null` | No ACAO for that origin; browser blocks reading response |
| Method | `PATCH` is allowed | Preflight succeeds and method appears in ACAM |
| Method | Method outside allowlist | Preflight fails; actual request is not sent by browser |
| Header | `Authorization` and `Content-Type` are allowed | Header names appear in ACAH |
| Header | Arbitrary header outside allowlist | Preflight fails |
| Credentials | Request uses cookies/credentials | ACAO is specific origin and ACAC is `true` |
| Credentials | Wildcard ACAO with credentials | Browser rejects response |
| Actual response | Preflight passes but actual response lacks ACAO | Browser blocks JavaScript from reading response |
| Error response | API returns `401`, `403`, or `422` | Correct CORS headers so client reads error if origin allowed |
| Cache | Repeated requests within `max-age` | Browser may use preflight cache, reducing `OPTIONS` |
| Cache variation | Two different origins or two different requested header sets | Cache does not serve mismatched policies across requests |
| Revocation | Removing an origin from allowlist while cache is active | Verify how long browsers continue using the old cached policy |
| Middleware order | `OPTIONS` without cookies | Preflight still succeeds; actual request still requires auth |
| Redirect | `OPTIONS` endpoint encounters a redirect | No redirect; preflight response returned directly |

### 10.1. Using DevTools and Network Traces

In browser DevTools, inspect:

- Whether `OPTIONS` carries the expected `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
- Whether response status is `2xx` when policy permits.
- Whether `Access-Control-Allow-*` headers match the actual request.
- Whether the actual request is sent after preflight.
- Whether the actual response has appropriate ACAO/ACAC so scripts can read it.
- Whether caching reduces preflight requests according to `Access-Control-Max-Age`.

If preflight succeeds but the actual request fails, inspect authentication, authorization, CSRF, network, and application responses separately; do not assume it is still a preflight error.

### 10.2. Testing Through Proxies/CDNs

Run tests through a production-like path. Proxies may answer `OPTIONS` themselves, strip headers, inject `Vary`, cache responses, or redirect to canonical URLs. Inspect both edge responses and origin responses to ensure policy is not altered across hops.

## 11. Implementation Checklist

- [ ] Enable preflight policy only for genuinely needed origins, methods, and request headers.
- [ ] Parse `Origin`, method, and requested headers per grammar; compare origins strictly.
- [ ] Handle header names case-insensitively and reject ambiguous duplicate/malformed inputs.
- [ ] Return `OPTIONS` responses directly without redirects and without requiring the actual request's cookie/session.
- [ ] `Access-Control-Allow-Methods` lists needed methods; not confused with HTTP `Allow`.
- [ ] `Access-Control-Allow-Headers` lists needed headers; `Authorization` is listed explicitly.
- [ ] When credentials are permitted, ACAO is a specific origin and ACAC is literal `true`.
- [ ] No arbitrary origin reflection; do not allow `null` without an evaluated use case.
- [ ] Actual requests still pass through authentication, authorization, CSRF, and validation.
- [ ] CORS headers are added to actual responses and error responses that browsers must read.
- [ ] `Access-Control-Max-Age` balances performance with policy revocation time.
- [ ] `Vary` includes request headers the response depends on and is merged properly.
- [ ] CDNs/shared caches use proper keys for origin, method, and requested headers, or do not cache preflight.
- [ ] Browser tests cover origins, methods, headers, credentials, caching, error responses, and proxy chains.

Preflight is the mechanism browsers use to check permission for methods and request headers before certain cross-origin requests. Parse requests cleanly, match origins strictly, allowlist methods/headers, follow credential rules, and cache with appropriate `Access-Control-Max-Age` and `Vary`. A passing preflight only allows the browser to send the request; the actual request still requires authentication, authorization, CSRF protection, and business validation. Keeping these layers distinct ensures CORS behaves consistently without turning it into a false security boundary.
