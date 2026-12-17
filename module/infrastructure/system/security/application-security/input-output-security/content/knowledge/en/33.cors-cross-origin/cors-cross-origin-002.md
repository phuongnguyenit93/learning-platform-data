# Credentials and Wildcard Origin Must Not Be Used Together

## Objectives

Cross-Origin Resource Sharing (CORS) is a browser mechanism that allows a web page to read a response from a different origin according to the policy declared by the target server. When a request needs to send credentials, the server must explicitly specify the allowed origin. A response cannot use `Access-Control-Allow-Origin` with a wildcard (`*`) value to grant response-reading permission for a request whose credentials mode is `include`.

If a server returns `Access-Control-Allow-Origin: *` alongside `Access-Control-Allow-Credentials: true`, the browser will not share the response with JavaScript on the calling page. This configuration does not become valid merely because the server authenticated the user, because CORS is a contract between the browser and the server governing which origin is permitted to read the response. When credentials are needed, the server must validate `Origin` against a trusted allowlist and return the exact approved origin while sending `Access-Control-Allow-Credentials: true`.

Common mistakes include reflecting the raw `Origin` from the request into the response, using wildcards for all subdomains, allowing `Origin: null`, or enabling credentials globally. Such configurations can grant untrusted websites permission to read authenticated session data. Moreover, CORS does not replace authentication, authorization, or CSRF protection: simple requests can be sent to the server even when the browser blocks JavaScript from reading the response.

After this lesson, learners will be able to:

1. Explain why a wildcard origin cannot be used with credentialed CORS requests.
2. Distinguish Fetch/XHR credentials mode from a client manually attaching a header.
3. Configure an exact origin allowlist by scheme, host, and port.
4. Return `Access-Control-Allow-Credentials` and CORS headers with proper semantics.
5. Handle preflight, methods, request headers, and exposed response headers.
6. Use `Vary: Origin` when responses vary by `Origin` to prevent cache poisoning/mixing.
7. Distinguish CORS from authentication, authorization, and CSRF.
8. Test browser behavior, cookie policies, caching, and malicious origin cases.

## 1. Origins and Credentials in CORS

### 1.1. What Components Make Up an Origin?

An origin is the tuple of scheme, host, and port. For example:

| URL | Origin |
|---|---|
| https://app.example.com/page | https://app.example.com |
| https://app.example.com:8443/page | https://app.example.com:8443 |
| http://app.example.com/page | http://app.example.com |
| https://admin.example.com/page | https://admin.example.com |

The URLs above are not the same origin if their scheme, host, or port differs. Path, query, and fragment are not part of the origin.

Do not validate origins via partial string matching. For example, checking whether the string contains `example.com` can accept spoofed hosts such as `example.com.attacker.test` or `attacker-example.com`. Parse the origin using a standard library and compare it strictly against configured origins.

### 1.2. What Are Credentials?

In Fetch, the credentials mode controls whether a request uses browser-managed credentials. Common values:

- `omit`: do not send credentials.
- `same-origin`: send credentials for same-origin requests per Fetch rules.
- `include`: allow sending credentials even on cross-origin requests, subject to cookie and other browser policies.

In XMLHttpRequest, the `withCredentials` property controls credential transmission in certain cross-origin requests and related cookie handling.

Credentials can include cookies, HTTP authentication state, and TLS client certificates under the Fetch/browser model. An `Authorization` header manually set by JavaScript is a request header that must be governed by CORS header policy; it should not be confused with automatically sent cookies. `Authorization` typically triggers preflight and must be explicitly listed in `Access-Control-Allow-Headers`.

Fetch example:

~~~javascript
const response = await fetch("https://api.example.com/account", {
  method: "GET",
  credentials: "include"
});
~~~

XMLHttpRequest example:

~~~javascript
const xhr = new XMLHttpRequest();
xhr.open("GET", "https://api.example.com/account");
xhr.withCredentials = true;
xhr.send();
~~~

Enable credentials only when a feature genuinely needs browser-managed identity or session state. Do not enable them by default for every endpoint or every origin.

### 1.3. CORS Determines Whether the Browser Shares the Response

CORS is a browser-enforced mechanism deciding whether JavaScript in the calling origin may read a cross-origin response. It is not a firewall that blocks all cross-origin requests.

For certain simple requests, the browser may transmit the request to the server first and then inspect response headers to decide whether JavaScript may read the response. If the CORS check fails, the script cannot read the response, yet server-side side effects may already have occurred.

For requests requiring preflight, the browser sends `OPTIONS` beforehand to ask whether the server allows the intended method and request headers. If preflight fails, the browser does not send the actual request in that flow. However, preflight does not replace CSRF protection because not every request triggers preflight.

## 2. Why Credentials and Wildcard Origin Are Incompatible

### 2.1. A Wildcard Does Not Identify a Trusted Origin

`Access-Control-Allow-Origin: *` means the response may be shared with any origin under non-credentialed CORS rules. It does not identify a specific website that the server trusts.

When a request has credentials mode `include`, the browser requires a specific origin allowed by the server. A wildcard does not satisfy that requirement. Therefore, the following response is invalid for credentialed CORS:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"account":"current-user"}
~~~

The browser will not let JavaScript at the calling origin read this response under CORS. Adding `Access-Control-Allow-Credentials: true` does not make a wildcard valid.

### 2.2. Valid Responses Must Specify an Explicit Origin

If an application allows `https://app.example.com` to access an API using session cookies, the response may be:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"account":"current-user"}
~~~

The origin must be a value verified against an allowlist. Do not copy any `Origin` from the request merely because that header is present.

`Access-Control-Allow-Credentials` must have the exact value `true` per CORS syntax. Do not use `TRUE`, `True`, `1`, or a multi-value list. This header only tells the browser that the response may participate in credentialed CORS; it does not authenticate the user and does not grant business authorization.

### 2.3. Wildcard Is Only Suitable When Credentials Are Not Used

If an API is public and does not require credentials, a wildcard may be appropriate:

~~~http
Access-Control-Allow-Origin: *
Content-Type: application/json
~~~

The corresponding client must not use credentials mode `include` for this request. If JavaScript sets `credentials: include`, the browser will refuse to share the response when `Access-Control-Allow-Origin` is a wildcard.

Categorize endpoints by need:

| API Type | Origin Response | Credentials |
|---|---|---|
| Public data, no session | May use `*` | Do not use `include` |
| Personal API using session cookies | Specific allowlisted origin | May enable `true` |
| Internal API for a defined portal | Specific allowlisted origin | Enable only if needed |
| API not supporting cross-origin browsers | Do not send CORS grant | Do not open CORS access |

Do not use a wildcard simply to avoid maintaining an allowlist for APIs serving user or tenant data.

## 3. Building an Exact Origin Allowlist

### 3.1. Comparing Parsed Origins

An allowlist should contain full, exact origins, for example:

~~~text
https://app.example.com
https://admin.example.com
https://portal.partner.example
~~~

Checks:

- Scheme must be exact, typically HTTPS in production.
- Host must match exactly.
- Port must match exactly if not using the default port.
- Do not allow userinfo in the origin.
- Do not accept path, query, or fragment as part of the origin.
- Do not perform custom case folding or normalization outside parser rules.
- Do not accept suffix or substring matches.

Hostnames are case-insensitive in DNS, but origins must be parsed canonically before comparing canonical hosts. Do not write ad-hoc string comparisons.

### 3.2. Do Not Reflect Origin Arbitrarily

Dangerous pattern:

~~~javascript
response.setHeader("Access-Control-Allow-Origin", request.headers.origin);
response.setHeader("Access-Control-Allow-Credentials", "true");
~~~

This is a critical flaw because any website can cause its valid browser context to send an `Origin` header; a server reflecting the value unchecked grants access to untrusted origins.

The correct pattern checks an allowlist first:

~~~javascript
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

const origin = parseAndValidateOrigin(request.headers.origin);

if (origin && allowedOrigins.has(origin.serialized)) {
  response.setHeader("Access-Control-Allow-Origin", origin.serialized);
  response.setHeader("Access-Control-Allow-Credentials", "true");
  response.setHeader("Vary", "Origin");
}
~~~

This is pseudocode. `parseAndValidateOrigin` must use a standard URL/origin parser, reject malformed values, and return only valid serializations. Do not merely trim or validate with a simplistic regex.

If `Origin` is absent or not in the allowlist, do not send a CORS grant for that origin. The endpoint must still enforce authentication, authorization, and CSRF policy as usual.

### 3.3. Do Not Use Naive Suffix-Based Subdomain Wildcards

Some systems attempt to allow all subdomains of a domain. Checking `endsWith("example.com")` can accept forged hostnames sharing the trailing string. If a subdomain policy is genuinely needed, parse the hostname and enforce label boundaries: the host must equal the root domain or end with a dot plus the root domain, while also verifying scheme and port.

Even so, a subdomain wildcard may encompass subdomains controlled by users, tenants, or less trusted services. Prefer a list of specific origins. If allowing a pattern, assess DNS control, hosting, subdomain takeover risk, and whether untrusted content runs on those subdomains.

Do not configure credentialed CORS for all of `*.example.com` merely because websites share a domain.

### 3.4. Handling `Origin: null`

`Origin` can be `null` in certain contexts such as sandboxed documents, file URLs, or opaque origins. Do not automatically allow `null` to accommodate a rare case.

If a use case requires a `null` origin, isolate it into a separate endpoint and flow, assess the source generating the opaque origin, what data is accessible, and alternative authentication controls. Never allow `null` on APIs with sessions or sensitive data just to make an iframe work.

## 4. Configuring Response Headers

### 4.1. Baseline Header Set for Credentialed CORS

A credentialed CORS response typically needs:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

If the request uses preflight, the `OPTIONS` response may also need:

~~~http
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Content-Type, X-Request-ID, Authorization
Access-Control-Max-Age: 600
~~~

List only the methods and request headers genuinely needed. `Authorization` must be explicitly stated in the allow-headers policy when clients send that header. Do not use wildcards for all methods or headers as a shortcut to open broad permissions; for credentialed requests, wildcards in certain CORS response headers have special semantics and may be interpreted as a literal header name rather than a full grant.

### 4.2. `Access-Control-Allow-Origin` Has Only One Origin

Responses must not send a comma-separated list of origins:

~~~http
Access-Control-Allow-Origin: https://app.example.com, https://admin.example.com
~~~

This is not a valid way to declare multiple origins. For each request, the server checks `Origin` and returns exactly one approved origin. If `Origin` is not allowed, do not return a grant.

Do not return two `Access-Control-Allow-Origin` headers. Multiple values can cause browsers to reject the response and indicate inconsistent gateway/backend configuration.

### 4.3. `Access-Control-Allow-Credentials`

This header must have the exact value `true` if the server permits the browser to share responses for requests with credentials mode `include`. Do not send this header or use any other value if the endpoint does not need credentialed CORS.

Do not confuse this header with the server having verified cookies. Authentication must still validate the session or token; authorization must still verify the user has permission to access the resource.

### 4.4. `Access-Control-Allow-Methods`

List the methods that the resource supports and that CORS policy permits from that origin. Do not advertise `DELETE` or `PATCH` if the endpoint does not support them or users from that origin are not permitted to use them.

CORS method policy does not replace route method allowlists and authorization. A request using a CORS-allowed method can still receive `405` or `403` from the endpoint.

### 4.5. `Access-Control-Allow-Headers`

List the request headers that the browser is allowed to send in the actual request after preflight. For credentialed requests, explicitly list required headers such as `Content-Type`, `X-Request-ID`, or `Authorization`.

Do not reflect `Access-Control-Request-Headers` verbatim from the request without validation. Parse the header name list, normalize per HTTP rules, and check each name against an allowlist. Never use client-supplied header values as CORS policy.

### 4.6. `Access-Control-Expose-Headers`

This header tells JavaScript which non-safelisted response headers it may read. If the client needs to read `X-Request-ID` or `Content-Disposition`, expose only the required headers.

For credentialed requests, a wildcard in `Access-Control-Expose-Headers` does not mean exposing all headers; it is treated as a literal header name under Fetch semantics. List specific headers explicitly.

Do not expose `Set-Cookie` for JavaScript to read; browsers do not allow scripts to access `Set-Cookie` as an ordinary response header. Setting or updating cookies is governed by browser cookie rules.

## 5. Preflight and Credentialed Requests

### 5.1. What Is Preflight?

Browsers send an `OPTIONS` preflight when a cross-origin request is not a simple request—for instance, using methods like `PUT`/`PATCH`/`DELETE` or non-safelisted request headers.

Example preflight request:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, x-request-id
~~~

The server may return:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Content-Type, X-Request-ID
Access-Control-Max-Age: 600
Vary: Origin
~~~

Preflight requests normally do not carry the actual request's credentials. However, if the actual request uses credentials mode `include`, the preflight response must still satisfy the corresponding CORS requirements, including a specific origin and `Access-Control-Allow-Credentials: true`.

### 5.2. Do Not Require Session Cookies on Preflight in a Way That Breaks the Flow

Because preflight usually omits the actual request's session cookie, authentication middleware may inadvertently return `401` for `OPTIONS` and prevent the browser from sending the actual request.

Appropriate design:

- Handle `OPTIONS` according to CORS policy before session-requiring middleware when needed.
- Only return preflight grants for allowlisted origins, methods, and headers.
- Do not treat preflight as proof that the user is logged in.
- The actual request must still undergo full authentication and authorization.
- Never perform business side effects in `OPTIONS`.

Preflight only asks whether the browser may send the intended request; it does not authenticate the user and does not authorize resource access.

### 5.3. The Actual Request Still Requires Authentication

After a successful preflight, the browser sends the actual request according to credentials mode. The server must verify the session cookie or credentials using the API's authentication mechanism.

Example actual request response:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"updated":true}
~~~

Do not rely on a request having passed preflight to skip authentication or authorization. Non-browser clients can also send `OPTIONS` or craft headers directly; CORS is not a server-side trust boundary.

## 6. Cookie Policies Still Apply

### 6.1. CORS Does Not Override `SameSite`

Even when CORS is configured correctly and Fetch uses `credentials: include`, cookies remain subject to browser cookie rules such as `SameSite`, `Secure`, `Domain`, `Path`, and third-party cookie restrictions.

For example, `SameSite=Lax` or `Strict` cookies are usually not sent in certain cross-site subresource requests. `SameSite=None` cookies typically require `Secure`. CORS configuration cannot force the browser to send cookies disallowed by cookie policy.

### 6.2. Cross-Origin Is Not Always Cross-Site

Origin and site are two distinct concepts. Two subdomains may be cross-origin yet still same-site under schemeful site rules. Conversely, a different-domain origin is typically cross-site.

Therefore, verify both CORS policy and cookie `SameSite` behavior. Do not deduce that cookies will be sent solely because two URLs have different origins or because `Access-Control-Allow-Credentials: true` is present.

### 6.3. Third-Party Cookie Restrictions

Browsers and privacy settings may block or partition third-party cookies. Credentialed CORS does not guarantee third-party cookies will always be transmitted. Product design should minimize reliance on cross-site cookies where possible, or use login/authorization flows compatible with current browser policies.

Never instruct users to disable browser protections as a CORS fix. Inspect cookie attributes, browser policies, and login architecture.

## 7. CORS Does Not Replace CSRF Protection

### 7.1. Requests Can Be Sent Even When Responses Cannot Be Read

A malicious website can cause the browser to send certain requests to another API. For simple requests, the server may receive the request and perform side effects before the browser blocks JavaScript from reading the response due to CORS failure.

If a state-changing endpoint relies on automatically sent cookies, CSRF protection is required. For example:

- Session-bound CSRF tokens.
- Appropriate `SameSite` cookies, though not as the sole layer across every architecture.
- `Origin` or `Referer` validation for relevant operations.
- Requiring custom headers and preflight in certain APIs, combined with server validation.
- Not using `GET` for side effects.
- Authorization by user, resource, and action.

### 7.2. CORS Allowlist and CSRF Policy Must Be Consistent

A CORS-allowed origin does not automatically gain permission to perform every operation. Conversely, a CORS-disallowed origin does not mean a request cannot reach the server.

Design should separate:

- CORS: which origins the browser allows to read responses.
- Authentication: which user or service owns the request.
- Authorization: which resources/actions the principal is allowed.
- CSRF: whether the request was legitimately initiated within an authenticated browser context.

Never use `Access-Control-Allow-Origin` as an authorization mechanism.

## 8. Caching and `Vary: Origin`

### 8.1. Responses That Vary by `Origin` Must Include `Vary`

If the server returns different `Access-Control-Allow-Origin` values depending on the request `Origin`, the response representation depends on the `Origin` header. Add:

~~~http
Vary: Origin
~~~

This informs caches that responses may differ by `Origin`. Without `Vary`, shared caches could serve a response containing one origin's CORS headers to requests from another origin, causing errors or data leaks depending on cache keys and configuration.

`Vary` does not replace authorization or `Cache-Control`. For personal data, always set an appropriate cache policy, typically `private` or `no-store` depending on the case.

### 8.2. Do Not Overwrite Existing `Vary`

A response may already have `Vary: Accept-Encoding` or other fields. CORS middleware must append `Origin` to the `Vary` list without losing existing values, creating conflicting duplicates, or inadvertently writing `Vary: *`.

Test through CDNs, reverse proxies, and application frameworks because one layer may merge or overwrite headers.

### 8.3. Preflight Cache Differs from Response Cache

`Access-Control-Max-Age` controls how long the browser may cache preflight results. It is not the API response's `Cache-Control` and does not determine how long response data is stored.

Choose `max-age` based on how frequently policy changes. When revoking an origin or method, consider that browsers may retain cached preflight results for the allowed duration. Actual requests still require server authorization and route policies.

## 9. Common Misconfigurations

### 9.1. Wildcard with Credentials

Do not send:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Replace with a specific verified origin, or disable credentials and use a wildcard for genuinely public APIs that need no credentials.

### 9.2. Reflecting Every `Origin`

Do not take the request `Origin` and return it unchecked. That is allow-all disguised as reflection. Use a complete allowlist, not boundaryless suffix regexes.

### 9.3. Allowing Origins by Substring or Loose Regex

Do not accept an origin merely because its hostname contains a trusted domain. Parse the origin and compare scheme, hostname, and port per contract. For subdomain wildcards, verify DNS label boundaries and control over every subdomain.

### 9.4. Allowing `Origin: null`

Do not add `null` to a broad allowlist. Opaque origins can arise from many contexts not equivalent to a trusted website. If needed, build a dedicated flow with its own threat model and controls.

### 9.5. Multiple `Access-Control-Allow-Origin` Values

Do not return multiple origins in one header or multiple headers of the same name. Select exactly one origin per response based on verified requests.

### 9.6. Using Wildcards for Methods/Headers/Exposed Headers with Credentials

In credentialed CORS, certain wildcards are not interpreted as open grants as many assume. List specific methods, request headers, and response headers. In particular, `Authorization` must be explicitly permitted in `Access-Control-Allow-Headers` when used.

### 9.7. Enabling Credentials Globally

Do not enable `Access-Control-Allow-Credentials` across the entire API just because one frontend uses cookies. Enable it only for endpoints and origins that require it. Public APIs or endpoints not needing sessions should keep a non-credentialed policy.

### 9.8. Fixing Only on the Frontend

The frontend cannot override CORS response headers decided by the target server. Do not use development proxies or browser extensions as production workarounds. Configure CORS properly at the API gateway, reverse proxy, or application response owner.

## 10. Example Allowlist Policy Implementation

### 10.1. Per-Endpoint Configuration

Suppose an API has several groups:

| Group | Allowed Origins | Credentials |
|---|---|---|
| Public catalog | Any origin reading public data | No |
| User profile | https://app.example.com | Yes |
| Admin API | https://admin.example.com | Yes, with admin privileges |
| Partner integration | Individually registered partner origins | Only when contract requires |

Do not use a single global policy when endpoints have different sensitivity levels.

### 10.2. Middleware Pseudocode

~~~javascript
const credentialedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

function applyCors(request, response, routePolicy) {
  const origin = parseAndValidateOrigin(request.headers.origin);

  if (!origin) {
    return;
  }

  if (routePolicy.publicWithoutCredentials) {
    response.setHeader("Access-Control-Allow-Origin", "*");
    return;
  }

  if (!routePolicy.credentialed || !credentialedOrigins.has(origin.serialized)) {
    return;
  }

  response.setHeader("Access-Control-Allow-Origin", origin.serialized);
  response.setHeader("Access-Control-Allow-Credentials", "true");
  appendVary(response, "Origin");
}
~~~

This pseudocode only illustrates the principle. In real systems, policies should be configured per route, method, and audience; preflight must be handled separately; `parseAndValidateOrigin` must use a standard parser; `appendVary` must preserve existing `Vary` fields. Do not rely on a single global set if a partner origin is only allowed on one specific API.

### 10.3. Handling Preflight

~~~javascript
function handlePreflight(request, response, policy) {
  const origin = parseAndValidateOrigin(request.headers.origin);
  const requestedMethod = parseMethod(
    request.headers["access-control-request-method"]
  );
  const requestedHeaders = parseHeaderNameList(
    request.headers["access-control-request-headers"] || ""
  );

  if (!origin || !policy.origins.has(origin.serialized)) {
    return response.sendStatus(403);
  }

  if (!policy.methods.has(requestedMethod)) {
    return response.sendStatus(403);
  }

  if (!requestedHeaders.every((name) => policy.headers.has(name))) {
    return response.sendStatus(403);
  }

  response.setHeader("Access-Control-Allow-Origin", origin.serialized);
  response.setHeader("Access-Control-Allow-Credentials", "true");
  response.setHeader("Access-Control-Allow-Methods", [...policy.methods].join(", "));
  response.setHeader("Access-Control-Allow-Headers", [...policy.headers].join(", "));
  response.setHeader("Access-Control-Max-Age", "600");
  appendVary(response, "Origin");
  return response.sendStatus(204);
}
~~~

Production code must handle method/header parsing per HTTP grammar, avoid granting mismatched policies, and never depend on client-requested data as policy. Do not treat a successful `OPTIONS` response as authentication. Actual requests must pass through full protection middleware.

## 11. Testing and Acceptance Criteria

### 11.1. Origin and Credentials Matrix

| Request | CORS Response | Expected Browser Result |
|---|---|---|
| credentials omit, ACAO `*` | ACAO `*` | Response may be shared if other conditions pass |
| credentials include, ACAO `*` and ACAC `true` | Wildcard | Browser refuses to share response |
| credentials include, specific allowlisted origin, ACAC `true` | Exact origin + `true` | Response may be shared if cookie/other policies allow |
| credentials include, origin outside allowlist | No matching grant | JavaScript cannot read response |
| credentials include, specific ACAO but missing ACAC `true` | Insufficient headers | Browser refuses to share response |
| credentials omit, specific origin | Specific origin | May be shared if policy permits |
| `Origin: null` | No grant unless dedicated flow | Rejected by default |

### 11.2. Origin Parser Tests

- Valid origin with HTTPS and default port.
- Origin with a different scheme.
- Origin with a non-default port.
- Spoofed host with suffix or substring matching trusted domain.
- Origin with userinfo or invalid path.
- Malformed or multi-value origin.
- `null` origin.
- Origin not in allowlist.
- Subdomain controlled by untrusted tenant or user.
- IDN/punycode and hostname canonicalization via standard parser.

### 11.3. Preflight and Actual Request Tests

- `OPTIONS` preflight does not require a session cookie but only grants per policy.
- Actual request with credentials still requires authentication.
- Disallowed methods are rejected.
- Headers outside the allowlist are rejected.
- `Authorization` header is explicitly listed.
- Wildcards in methods/headers/expose are not misinterpreted as allow-all in credentialed flows.
- CORS middleware performs no business side effects.
- Error responses also have policy-defined CORS behavior.

### 11.4. Cookie and CSRF Tests

- Cookie `SameSite`, `Secure`, `Domain`, and `Path` under browser behavior.
- Third-party cookie restrictions or partitioning.
- Cross-site simple requests can reach the server; CSRF protection still functions.
- `Origin`/`Referer` validation for sensitive operations per policy.
- CSRF tokens are not logged or exposed via unnecessary response headers.
- Expired or unauthorized sessions return proper errors without data leakage.

### 11.5. Cache and Infrastructure Tests

- Responses varying by `Origin` carry `Vary: Origin`.
- Existing `Vary` values are not overwritten.
- CDNs/shared caches do not serve CORS headers for the wrong origin.
- Credentialed responses have appropriate `Cache-Control`.
- Gateway and application do not emit duplicate ACAO headers.
- Reverse proxies do not reflect or rewrite `Origin` outside policy.
- Preflight `max-age` and policy revocation are tested.
- Tested in a real browser, not solely with `curl` or unit tests.

`curl` can inspect headers returned by the server, but it does not perform full browser CORS enforcement. Integration tests using a real browser or browser automation are required to confirm whether JavaScript can actually read the response or is blocked.

### 11.6. Acceptance Criteria

Ready for release when:

- Endpoints are clearly classified as requiring credentials or not.
- Credentialed responses always return one specific verified origin, never a wildcard.
- `Access-Control-Allow-Credentials` has the exact value `true` only when needed.
- Origin allowlists compare scheme, host, and port via a standard parser.
- No arbitrary `Origin` reflection or substring matching.
- `Origin: null` is rejected unless part of an approved dedicated flow.
- Preflight methods and request headers are checked against allowlists.
- Authentication, authorization, and CSRF are independent of CORS.
- Cookie policies are tested on supported browsers.
- `Vary: Origin` and cache policies are configured properly.
- Real browser tests exist for both allowed and denied origins.

## 12. Common Pitfalls

- **Using `Access-Control-Allow-Origin: *` with credentials:** the browser refuses to share responses for credentialed requests.
- **Reflecting `Origin` without validation:** any website can be granted permission to read responses.
- **Allowing all subdomains:** may inadvertently trust subdomains controlled by less trusted parties.
- **Comparing hostnames via substring:** easily accepts spoofed domains.
- **Allowing `Origin: null`:** can grant access to unexpected opaque origins.
- **Returning multiple origins in one header:** not valid syntax for granting multiple origins.
- **Enabling credentials globally:** expands session-data reading permissions to endpoints that do not need them.
- **Assuming `ACAC: true` authenticates users:** CORS headers do not replace authentication.
- **Assuming preflight authenticates users:** preflight typically carries no credentials from the actual request.
- **Assuming CORS blocks all requests:** simple requests can reach the server even when responses cannot be read.
- **Using CORS instead of CSRF protection:** side effects can still occur.
- **Forgetting `Vary: Origin`:** caches can serve inappropriate CORS headers.
- **Using wildcards for headers/methods/expose with credentials:** semantics are not always allow-all.
- **Confusing origin with site:** `SameSite` cookies follow distinct rules.
- **Assuming `credentials: include` forces cookies to be sent:** browser cookie policies and third-party restrictions still apply.
- **Testing only with `curl`:** does not verify browser enforcement.
- **Fixing CORS on the frontend:** response headers must be configured on the server or gateway.

## 13. Review Checklist

Before enabling credentialed CORS, confirm:

- [ ] Endpoints requiring cross-origin cookies or credentials are clearly identified.
- [ ] `Origin` is parsed with a standard parser and matched strictly on scheme, host, and port.
- [ ] Allowlists are specific per route/audience; no arbitrary `Origin` reflection.
- [ ] Credentialed responses never use `Access-Control-Allow-Origin: *`.
- [ ] `Access-Control-Allow-Credentials` has the exact value `true` when needed.
- [ ] Each response contains at most one `Access-Control-Allow-Origin`.
- [ ] `Origin: null` is rejected by default.
- [ ] Subdomain wildcards are assessed for DNS/hosting control; explicit origins are preferred.
- [ ] Methods and request headers are allowlisted; `Authorization` is explicitly listed when needed.
- [ ] Exposed response headers are listed explicitly; never rely on wildcards with credentials.
- [ ] `OPTIONS` preflight is handled without requiring session cookies, while only granting per policy.
- [ ] Actual requests still perform authentication, authorization, and CSRF validation.
- [ ] Cookie `SameSite`, `Secure`, `Domain`, `Path`, and third-party restrictions are tested.
- [ ] Responses varying by `Origin` carry `Vary: Origin`.
- [ ] `Cache-Control` is appropriate for personal data and credentialed responses.
- [ ] Gateways, proxies, and applications do not produce conflicting CORS headers.
- [ ] Browser integration tests cover allowed origins, denied origins, `credentials: include`, and preflight.
- [ ] Logs do not record cookies, tokens, or credentials during CORS debugging.

Credentialed CORS requires the server to explicitly identify trusted origins. When a request uses credentials mode `include`, never return a wildcard origin; parse `Origin`, check it against an allowlist, and return one specific origin alongside `Access-Control-Allow-Credentials: true`. Combine preflight policies, `Vary: Origin`, cookie rules, and cache controls. Keep authentication, authorization, and CSRF as separate controls, because CORS only decides whether the browser shares a response with JavaScript—it does not guarantee requests are never sent or side effects never occur.
