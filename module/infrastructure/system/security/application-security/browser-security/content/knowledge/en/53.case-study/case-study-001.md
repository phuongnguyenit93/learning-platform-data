# Overly Permissive CORS

## Case study context

An account management application exposes an API at https://api.example.test. The primary frontend runs at https://app.example.test; users sign in with a session cookie. An integration team wanted to allow multiple frontends to call the API, so the CORS middleware was written to reflect the Origin value from the request into Access-Control-Allow-Origin. The middleware also enabled Access-Control-Allow-Credentials: true.

After deployment, an externally controlled page could send requests to the API with the victim's credentials and read the response in the browser, provided the cookie was sent under the SameSite policy and other CORS conditions were met. The API required authentication, yet the response was shared with an untrusted origin.

This case study analyzes an overly permissive CORS configuration, how to verify its impact, root causes, remediation options, and incident closure criteria. The `.example.test` domains are illustrative names for test environments.

## 1. Learning objectives

After this case study, you will be able to:

- Explain how CORS controls JavaScript's ability to read responses from another origin.
- Distinguish CORS from authentication, authorization, and CSRF prevention.
- Identify Origin reflection, wildcard, suffix-based allowlist, and null origin vulnerabilities.
- Assess the impact of Access-Control-Allow-Credentials, cookie SameSite attributes, and caching.
- Safely reproduce the issue in staging, gather evidence, and propose fixes.
- Build regression tests to prevent overly permissive CORS configurations from returning.

## 2. What does CORS control?

An origin is defined by the tuple of **scheme, host, and port**. For example, the following three addresses are three different origins:

| URL | Origin |
|---|---|
| https://app.example.test | https://app.example.test |
| http://app.example.test | http://app.example.test with the HTTP scheme |
| https://app.example.test:8443 | https://app.example.test:8443 |

CORS (Cross-Origin Resource Sharing) is a mechanism by which a server uses response headers to allow JavaScript on another origin to read a response. The browser enforces this mechanism. CORS is not a user authentication mechanism and does not itself determine whether the caller is authorized to perform a business action.

When a page on another origin calls an API:

1. The browser determines whether the request falls under cases requiring CORS.
2. For simple requests, the browser may send the request first and then inspect the response headers to decide whether JavaScript is allowed to read the response.
3. For requests requiring a preflight, the browser sends an OPTIONS request to ask the server about allowed methods and headers. If the preflight fails, the browser does not send the actual request.
4. If the response satisfies the CORS policy, JavaScript can read the response within the declared limits. Otherwise, JavaScript cannot read the response; a simple request may still have been processed by the server.

The last point is critical: CORS typically prevents an unauthorized origin from **reading** the response. It does not guarantee that the request is never sent. Therefore, a state-changing endpoint still requires CSRF protection and server-side authorization checks.

### 2.1. Key headers

| Header | Role | Security notes |
|---|---|---|
| Origin (request) | Indicates the origin that initiated the request in cases where the browser sends this header | The server must not treat a client-sent header as proof of authentication; non-browser clients can set this header arbitrarily |
| Access-Control-Allow-Origin | Declares which origin is permitted to read the response | Use `*` for public resources without credentials; with credentials, a specific origin must be returned |
| Access-Control-Allow-Credentials | Allows the response to be shared in requests with credentials | The valid value is `true`; must not be combined with `Access-Control-Allow-Origin: *` for requests with credentials mode `include` |
| Access-Control-Allow-Methods | Declares allowed methods for cross-origin requests, especially during preflight | Only list necessary methods |
| Access-Control-Allow-Headers | Declares allowed non-safelisted request headers | Only allow headers the API actually needs; `*` does not act as a wildcard for credentialed requests |
| Access-Control-Expose-Headers | Allows JavaScript to read additional response headers | Do not expose headers containing secrets |
| Access-Control-Max-Age | Allows the browser to cache preflight results for a period of time | Long durations can delay when new configurations take effect on clients |
| Vary: Origin | Informs caches that the response varies by the `Origin` request header | Required when responses dynamically reflect a valid origin; does not replace a private caching policy |

### 2.2. Simple requests and preflight

A request typically does not require a preflight when it meets the conditions of a CORS-safelisted request, such as using GET, HEAD, or POST with request headers and content types on the safelist. A request using PUT, DELETE, or a custom header such as `X-CSRF-Token` usually requires a preflight.

Example of a request with preflight:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

An appropriate preflight response for this example might be:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PATCH
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

The browser does not send cookies or credentials of the actual request during the preflight. Once the preflight succeeds, the actual request is sent according to its credentials mode. The server still must verify authentication, CSRF, and authorization on the actual request.

For requests with credentials, the value `*` in `Access-Control-Allow-Headers` is treated as a literal header name rather than allowing all headers. Explicitly list the required headers, such as `Content-Type` and `X-CSRF-Token`.

### 2.3. Credentials and wildcard

If JavaScript calls `fetch()` with `credentials: "include"`, the browser may send applicable cookies or credentials depending on cookie and browser policies. For JavaScript to read a credentialed response, the server must return a specific origin and:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
~~~

The following configuration does not allow JavaScript to read a credentialed response in a CORS-compliant browser:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

When credentials mode is `include`, the wildcard `*` is invalid for sharing credentialed responses. However, do not conclude that this configuration eliminates all risk: a simple request can still be sent and cause side effects if the endpoint lacks CSRF protection. Always evaluate both response readability and action execution.

Cookies are also governed by `SameSite`, `Secure`, `HttpOnly`, `Domain`, and `Path` attributes. Origin and site are distinct concepts: two HTTPS subdomains can be cross-origin yet still same-site. Thus, `SameSite=Lax` or `Strict` cookies do not always prevent requests between subdomains on the same site. Properly assess the schemeful site and actual navigation/request context.

## 3. Incident timeline and mechanics

### 3.1. System context

The illustrative application consists of the following components:

- Primary frontend: https://app.example.test.
- Account API: https://api.example.test.
- Several partner frontends running on separate origins.
- Users authenticate using a session cookie with `Secure` and `HttpOnly`; `SameSite` is configured according to product needs.
- The API returns profile data and account information after session authentication.

To support rapid integration, the initial CORS middleware reflected any submitted `Origin`. Whenever a request included an `Origin` header, the response set `Access-Control-Allow-Origin` to that exact value and enabled `Access-Control-Allow-Credentials: true`. There was no trusted allowlist.

### 3.2. Faulty configuration

Pseudocode example of the vulnerable middleware:

~~~javascript
function permissiveCors(req, res, next) {
  const origin = req.headers.origin;

  if (origin) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Access-Control-Allow-Credentials", "true");
    res.setHeader("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE");
    res.setHeader("Access-Control-Allow-Headers", "*");
  }

  next();
}
~~~

This snippet is for illustrating the flaw only. It trusts any `Origin` value, grants response read access to that origin, and allows credentials. The broad method list increases the integration surface; the `*` value in `Access-Control-Allow-Headers` does not act as a useful wildcard for credentialed requests and can mislead maintainers about the effective policy.

The core issue is not that the API serves multiple legitimate frontends. The flaw is that the server fails to distinguish trusted origins before granting permission to share responses.

### 3.3. Conditional exploitation flow

Suppose a victim is logged in and visits an external page controlled by an attacker. That page sends a request to the API using the browser's credentials. If the cookie is included in that request context, the API returns account data and the response reflects the external page's origin. Because the response also sets `Access-Control-Allow-Credentials: true`, the browser may allow that page's JavaScript to read the response.

Illustrative example in an authorized test lab:

~~~javascript
fetch("https://api.example.test/api/profile", {
  method: "GET",
  credentials: "include",
})
  .then((response) => {
    if (!response.ok) throw new Error("Request was rejected");
    return response.json();
  })
  .then((profile) => {
    // In the lab, confirm that the response is readable.
    console.log("Profile response was readable", Object.keys(profile));
  })
  .catch(() => {
    console.log("Response could not be read");
  });
~~~

This snippet only demonstrates verifying response readability in a test environment; do not exfiltrate data or collect real account details.

Conditions required to read the response include:

1. The victim has a valid session and the actual request is sent with credentials.
2. The cookie is sent according to its `SameSite`, `Secure`, `Domain`/`Path` attributes, and browser policy.
3. The API accepts the request and returns data scoped to the victim's session.
4. The CORS response allows the exact calling page's origin to read the response and enables credentials.
5. No other control blocks the request or strips the data.

If cross-site cookies are blocked by `SameSite` or third-party cookie policies, this scenario might fail to read data this way. However, do not rely on that cookie behavior as the sole defense: same-site subdomains, different browsers, alternate cookie settings, or other credentials may create different conditions.

### 3.4. What happens if only a wildcard is used?

An `Access-Control-Allow-Origin: *` configuration does not allow JavaScript to read responses when the request uses credentials mode `include`. The browser refuses to share the credentialed response. Even so:

- A simple request may already have reached the API before the browser blocks response access.
- If the endpoint changes state and lacks CSRF protection, the action can still be executed.
- If the API requires no credentials or the data is truly public, a wildcard may be valid.
- If a response uses credentials alongside a wildcard, the misconfiguration still needs fixing to prevent confusion and avoid future changes enabling data reads.

Therefore, assessments must inspect requests, responses, cookies, and business outcomes rather than looking at a single header.

## 4. Detection and verification

### 4.1. Initial indicators

Signals that can lead to detection:

- The API returns `Access-Control-Allow-Origin` matching origins not on the approved frontend list.
- Responses include `Access-Control-Allow-Credentials: true` across many different origins.
- Middleware logs all origins without allow/deny events or a policy list.
- A security report indicates an external origin can read account endpoints.
- Profile endpoints receive requests from unknown origins and return successful responses.

A request with an unfamiliar `Origin` does not by itself prove exploitation. Verify whether that origin can read the response in a browser using a test session and dummy data.

### 4.2. Checking headers with curl

Using dummy data and a staging endpoint:

~~~bash
curl -i \
  -H 'Origin: https://untrusted.example.test' \
  https://api.example.test/api/profile
~~~

Check:

- Whether `Access-Control-Allow-Origin` reflects the untrusted origin.
- Whether `Access-Control-Allow-Credentials` is present.
- Whether `Vary: Origin` is set when responses vary by `Origin`.
- Whether headers permit methods or request headers beyond what is needed.

Note: `curl` does not enforce CORS. It only displays the server's response. Seeing `Access-Control-Allow-Origin` does not prove a browser allows JavaScript to read the response; real browser testing is required.

### 4.3. Checking preflight

Send an OPTIONS request in staging:

~~~bash
curl -i -X OPTIONS \
  -H 'Origin: https://untrusted.example.test' \
  -H 'Access-Control-Request-Method: PATCH' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token' \
  https://api.example.test/api/profile
~~~

The response should be evaluated against the requested origin, method, and headers. For an untrusted origin, the server must not return CORS headers permitting that request. For a valid origin, return only the required methods and headers.

Do not use `curl` to conclude whether a browser sends the actual request after preflight. Use DevTools Network to observe both the OPTIONS request and the subsequent request.

### 4.4. Browser testing

In staging, create two test origins:

- Allowed origin: https://app.example.test.
- Disallowed origin: https://untrusted.example.test.

Use a test account populated with dummy data. From each origin, call the endpoint with `credentials: "include"`. Observe:

1. Is the request sent?
2. Is the cookie attached? DevTools may mask or limit display of certain details; do not capture cookie values.
3. Is there a preflight? If so, does the OPTIONS response allow the origin, method, and headers?
4. Is the actual request sent, and what status does the API return?
5. Can JavaScript read the response body and headers?
6. Does the API perform a state change?

Expected outcome: the allowed origin can read the response per the integration contract; the disallowed origin cannot read the response. State-changing endpoints still reject requests missing a CSRF token or failing `Origin`/`Referer` checks as designed.

### 4.5. Testing dangerous Origin variants

Test the following cases in staging to confirm the allowlist cannot be bypassed:

| Origin value | Flaw to look for |
|---|---|
| https://untrusted.example.test | Arbitrary origin reflected |
| https://app.example.test.attacker.test | String suffix check missing hostname boundary |
| https://evil-app.example.test | Unmanaged or untrusted subdomain mistakenly allowed |
| http://app.example.test | HTTP scheme mistakenly allowed |
| https://app.example.test:8443 | Unapproved port mistakenly allowed |
| null | Opaque origin such as a sandboxed document unexpectedly allowed |
| Missing Origin | Middleware mishandles non-CORS requests or non-browser clients |

The allowlist must compare normalized origins by scheme, hostname, and port. Do not use string checks like `endsWith("example.test")` without a strict hostname boundary; even with proper suffix checks, every accepted subdomain must share the same trust level. Never allow `null` unless a specific use case has been analyzed and strictly scoped.

## 5. Impact assessment

Impact depends on the API data, authentication model, and actual cookie configuration. Classify evidence as follows:

| Evidence level | Example | How to conclude |
|---|---|---|
| Vulnerable configuration | Arbitrary origin reflected with credentials | Confirms misconfiguration and potential response-sharing exposure |
| Readable in lab | Untrusted origin reads dummy data using a test session | Confirms an exploitable path under lab conditions |
| Production requests observed | Logs record requests from unfamiliar origins to the endpoint | Only confirms requests occurred; insufficient to prove responses were read |
| Data access indicators | Logs/API audits show responses contained data or endpoints succeeded | Identifies data types and scope; server-side logs do not prove JavaScript read the response |
| Evidence of abuse | Multiple correlated sources show unauthorized data access or actions | Confirms the proven scope while explicitly noting undetermined gaps |

Questions to answer:

- Which endpoints return personal or privileged data?
- Does the API allow untrusted origins to read responses with credentials?
- Which cookies are sent in cross-origin/cross-site contexts? Do `SameSite` and browser policies vary across browsers?
- Are any state-changing endpoints affected by CSRF?
- Are tokens stored in response bodies or headers readable by JavaScript?
- Does a CDN or reverse proxy improperly cache responses by `Origin`?
- How many origins and user groups are potentially affected?
- Are existing logs sufficient to determine whether data was read?

CORS typically leaves no server-side evidence showing whether the calling origin's JavaScript read the response. The server sees the incoming request and outgoing response, while the decision to expose the response to JavaScript is enforced by the browser. Therefore, without reliable client-side telemetry, you may only be able to determine potential exposure rather than prove definitively that responses were read.

## 6. Root cause and contributing factors

Example analysis:

| Layer | Finding |
|---|---|
| Direct cause | Middleware reflected every `Origin` value into `Access-Control-Allow-Origin` |
| Credential permission | Middleware enabled `Access-Control-Allow-Credentials: true` for every reflected origin |
| Missing control | No approved origin allowlist and no scheme/host/port validation |
| Testing gap | Browser integration tests ran only from the primary frontend |
| Contributing factor | Integration docs described CORS as "allowing frontends to call the API" without explaining response-reading boundaries and credentials |
| Monitoring gap | No dashboard for granted origins or alerts when unfamiliar origins appear |
| Caching risk | Origin-varying dynamic responses lacked `Vary: Origin` on some delivery paths |

Do not conclude that missing `Vary: Origin` is the sole cause of data exposure. Uncontrolled origin reflection combined with credentials is the direct CORS authorization flaw. Missing `Vary` can cause caches to misroute headers or responses across origins, depending on cache keys and configuration.

## 7. Remediation

### 7.1. Build an exact allowlist

Permit only necessary, approved origins with designated owners. For example:

- https://app.example.test
- https://partner-portal.example.test

Each origin must document its environment, integration purpose, owning team, and review date. Do not automatically trust all subdomains or origins simply because they share a parent domain.

Never reflect an `Origin` value without validating it against the allowlist. Never create a credentialed wildcard. Never accept the `null` origin by default.

### 7.2. Configure responses for valid origins

Illustrative pseudocode:

~~~javascript
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://partner-portal.example.test",
]);

function corsForTrustedOrigins(req, res, next) {
  const origin = req.headers.origin;

  if (origin && allowedOrigins.has(origin)) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Access-Control-Allow-Credentials", "true");

    // The framework should merge Vary rather than overwrite existing values.
    res.vary("Origin");

    res.setHeader("Access-Control-Allow-Methods", "GET, POST");
    res.setHeader("Access-Control-Allow-Headers", "Content-Type, X-CSRF-Token");
    res.setHeader("Access-Control-Expose-Headers", "X-Request-Id");
  }

  next();
}
~~~

This is an illustrative Express-style response API example; adapt it to your actual framework. For requests from disallowed origins, do not return permissive CORS headers. Omitting CORS headers does not replace endpoint authentication and authorization.

### 7.3. Validate preflight requests

For OPTIONS requests, the server must validate the requested origin, method, and request headers before returning a permissive response. Example flow:

~~~javascript
function handlePreflight(req, res) {
  const origin = req.headers.origin;
  const requestedMethod = req.headers["access-control-request-method"];
  const requestedHeaders = (req.headers["access-control-request-headers"] || "")
    .split(",")
    .map((value) => value.trim().toLowerCase())
    .filter(Boolean);

  const allowedMethods = new Set(["GET", "POST", "PATCH"]);
  const allowedHeaders = new Set(["content-type", "x-csrf-token"]);

  if (!origin || !allowedOrigins.has(origin)) {
    return res.sendStatus(403);
  }

  if (!allowedMethods.has(requestedMethod)) {
    return res.sendStatus(403);
  }

  if (requestedHeaders.some((header) => !allowedHeaders.has(header))) {
    return res.sendStatus(403);
  }

  res.setHeader("Access-Control-Allow-Origin", origin);
  res.setHeader("Access-Control-Allow-Credentials", "true");
  res.setHeader("Access-Control-Allow-Methods", requestedMethod);
  res.setHeader("Access-Control-Allow-Headers", requestedHeaders.join(", "));
  res.vary("Origin");
  res.vary("Access-Control-Request-Method");
  res.vary("Access-Control-Request-Headers");

  return res.sendStatus(204);
}
~~~

This is pseudocode; `res.vary()` and `sendStatus()` depend on the framework. Handle empty methods/headers, malformed formats, duplicate headers, and framework-specific OPTIONS routing rules. Do not return `Access-Control-Allow-Methods: *` or `Access-Control-Allow-Headers: *` simply to avoid maintaining explicit lists.

### 7.4. Restrict data and credentials

- Only enable `Access-Control-Allow-Credentials: true` when the frontend genuinely requires cookies or credentials.
- If data is public, consider `Access-Control-Allow-Origin: *` without credentials.
- For user-specific APIs, continue enforcing authentication and authorization on every request.
- Consider `Cache-Control: private, no-store` for sensitive responses.
- If CORS responses vary by `Origin`, include `Vary: Origin`; for preflights varying by requested method/headers, include the corresponding fields in `Vary`.
- Never expose `Set-Cookie`, tokens, or internal headers to JavaScript. JavaScript cannot read `Set-Cookie` via CORS; do not design features assuming this header can be exposed.

### 7.5. Maintain CSRF protection

CORS does not replace CSRF protection. For state-changing endpoints:

- Use session-bound CSRF tokens validated on the server.
- Validate `Origin` or `Referer` per endpoint policy when appropriate.
- Choose cookie `SameSite` attributes based on business flows; use `Secure` and `HttpOnly` for session cookies.
- Never use GET for state-changing operations.
- Require confirmation or re-authentication for sensitive actions.
- Test simple requests that can be sent cross-origin even when the response cannot be read.

## 8. Post-fix test plan

### 8.1. Origin matrix

| Request Origin | Expected result |
|---|---|
| https://app.example.test | Permitted per API contract |
| https://partner-portal.example.test | Permitted if still on the integration list |
| https://untrusted.example.test | No permissive ACAO/ACAC headers; JavaScript cannot read response |
| https://app.example.test.attacker.test | Rejected |
| http://app.example.test | Rejected if only HTTPS is allowed |
| https://app.example.test:8443 | Rejected if port is not approved |
| null | Rejected unless a special case is designed and approved |
| Missing Origin | Handled via standard API flow; authentication and authorization still required |

### 8.2. Credentials and request matrix

| Case | Expected result |
|---|---|
| GET request from valid origin, credentials include | Response has exact ACAO and ACAC `true`; data returned per session permissions |
| GET request from invalid origin, credentials include | JavaScript cannot read response; API does not bypass authentication |
| Simple POST request from unfamiliar origin | May reach server; CSRF protection must reject unauthorized state change |
| PATCH request from unfamiliar origin | Preflight rejected; browser does not send actual PATCH request |
| Request using non-allowlisted header | Preflight rejected |
| Request without credentials | Data shared only under public policy or for allowed origins |
| Response varies by Origin | Cache serves correct variant via `Vary` and cache policy |
| Expired session | API returns appropriate authentication error; CORS does not turn errors into access |

### 8.3. Cache verification

If responses are generated dynamically per `Origin`:

1. Send a request from valid origin A.
2. Send another request from valid origin B to the same URL.
3. Verify `Access-Control-Allow-Origin` in each response matches the respective origin.
4. Check whether the CDN serves a cached HIT of A's response to B.
5. Verify `Vary: Origin` and the effective cache key.
6. For personal data, confirm responses are not stored in shared caches or reused across sessions.

`Vary: Origin` differentiates variants by `Origin`; it does not distinguish two users sharing the same origin. Therefore, personal responses still require private caching policies such as `private` or `no-store` and CDN controls.

After updating preflight policies, test using a fresh browser profile or wait for the old policy's `Access-Control-Max-Age` to expire. Browsers may retain cached preflight results; an immediate test after deploy might not issue a new OPTIONS request. Even while preflight cache remains valid, the API must enforce authentication and authorization on the actual request.

## 9. Post-deployment monitoring

After remediation, monitor over a window long enough to cover integration flows:

- Counts of allowed and rejected origins per route.
- Preflight 2xx/4xx rates and frequently rejected methods/headers.
- Client-side CORS error rates by browser family and app version, if telemetry collects them.
- API requests arriving from unlisted origins.
- Integration failures on legitimate frontends after narrowing the allowlist.
- CDN cache status and response headers.
- State-changing requests rejected by CSRF protection.

Do not log cookies, tokens, full URLs with query strings, or response contents in telemetry. `Origin` data should be normalized, length-bounded, and categorized against the allowlist; logging endpoints must defend against spoofing and log injection.

When a legitimate origin is rejected, verify ownership and business need before adding it to the allowlist. Never widen to a wildcard just for a quick integration fix.

## 10. Lessons learned

1. **CORS is a browser response-sharing policy.** It does not replace authentication, authorization, or CSRF protection.
2. **Do not reflect `Origin` arbitrarily.** For credentialed APIs, return only a specific origin from an exact allowlist.
3. **Origin and site differ.** Cookie `SameSite` is not the sole defense protecting APIs from untrusted origins.
4. **Requests and responses are separate concerns.** Simple requests can reach the server even when JavaScript cannot read the response.
5. **Caching is part of the CORS boundary.** Origin-varying responses require appropriate `Vary`; private data still needs private cache policies.
6. **Testing must run in browsers.** `curl` shows what headers the server returns, not how a browser enforces CORS decisions.
7. **Allowlists need owners and lifecycles.** Partner origins must have a documented purpose, environment, responsible owner, and review date.

## 11. Case study closure checklist

- [ ] Identified affected endpoints, origins, data, and credentials.
- [ ] Reproduced in staging using dummy data.
- [ ] Distinguished requests being sent from responses JavaScript can read.
- [ ] Reviewed cookie `SameSite`, `Secure`, `HttpOnly`, and cross-site contexts.
- [ ] Audited for wildcards, `Origin` reflection, suffix-based allowlists, and `null` origins.
- [ ] Verified preflight handling, allowed methods, and request headers.
- [ ] Confirmed CORS does not replace CSRF protection, authentication, or authorization.
- [ ] Restricted allowlist by exact scheme, host, and port.
- [ ] Added appropriate `Vary` headers and caching policies for personal responses.
- [ ] Tested two valid origins, one invalid origin, and dangerous variants.
- [ ] Verified CDN/caches do not cross-serve responses across origins or sessions.
- [ ] Established regression tests, dashboards, and allowlist ownership.

The case study may only be closed when untrusted origins cannot read sensitive responses in the browser, state-changing requests remain protected by CSRF controls and authorization, caches cannot mix responses across origins or sessions, and every permitted origin has a clear business justification and owner.
