# CORS Policy

## 1. CORS is a decision to share data with an origin

A learning platform has its UI at `https://portal.learning.example` and its API at `https://api.learning.example`. The UI's JavaScript needs to read profiles, progress, and enrollment lists from the API. The two addresses belong to different origins, so the browser needs an appropriate response-sharing decision.

Cross-Origin Resource Sharing, abbreviated as CORS, is the mechanism by which a server declares when code running in a browser from an origin is allowed to access cross-origin responses. For certain types of requests, the browser also asks first via a preflight before sending the actual request.

In security requirements design, CORS must answer: what data is shared with which web application, in which credential mode, over which methods and headers? The answer must tie to endpoints, session models, and origin owners, rather than a wildcard configuration just to stop UI errors.

After this lesson, learners can:

- Distinguish origin, site, user identity, and business permissions.
- Explain simple requests, preflight, and browser response-read authorization.
- Specify origin allowlists, credentials, methods, headers, and caching policies.
- Identify arbitrary Origin reflection, inappropriate wildcards, and wrong subdomain trust.
- Write acceptance criteria using both HTTP checks and real browsers.

## 2. Origin is not a general domain, path, or role

### 2.1. The scheme, host, and port tuple

For standard HTTP URLs, an origin is defined by scheme, host, and effective port. Two URLs can be same-site under the cookie model while still being cross-origin.

Using `https://portal.learning.example` as the baseline:

| URL | Origin relation to baseline | Reason |
| --- | --- | --- |
| `https://portal.learning.example/courses` | Same origin | Only path differs |
| `https://portal.learning.example:443/profile` | Same origin | Default HTTPS port is equivalent |
| `http://portal.learning.example` | Cross-origin | Different scheme |
| `https://portal.learning.example:8443` | Cross-origin | Different port |
| `https://admin.learning.example` | Cross-origin | Different host |
| `https://api.learning.example` | Cross-origin | Different host |

A CORS allowlist contains origins, not full URLs with paths. Allowing `https://portal.learning.example` does not mean only scripts from `/courses` can read the API. Code running in the same origin shares this decision's sharing boundary.

### 2.2. Origin does not authenticate users

An allowed origin can serve many users with different roles. The server must still verify sessions or tokens, tenants, functional permissions, and data permissions.

An `Origin` value is also not a credential for server-to-server clients. A program outside a browser can craft requests and headers in its own way; its declaring an allowlisted origin must not be treated as proof of identity.

### 2.3. Site and origin must be modeled separately

Cookie policies and SameSite do not share the same boundary as CORS. Cross-origin subdomains may still sit within the same site. Hence, "cookies were sent" does not prove scripts can read responses, and "CORS allowed" does not guarantee cookies were sent.

Requirements must evaluate both layers in actual browser environments, including related cookie restrictions. Do not infer one layer from the outcome of the other.

## 3. What does CORS control?

### 3.1. Response read access and sending requests do not always go together

Some requests do not require preflight. They can reach the server before the browser decides whether to share the response with scripts. The browser blocking scripts from reading does not mean the server never received the request or never performed side effects. [MDN on CORS requests not needing preflight](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS#simple_requests).

This is why a CORS error in the console is insufficient to conclude a business operation was prevented.

### 3.2. Does not replace authentication, authorization, and CSRF defense

| Control | Primary question | Does CORS replace it? |
| --- | --- | --- |
| Authentication | Who is calling? | No |
| Authorization | What may the principal do on which data? | No |
| CSRF defense | Does the request match user intent and session model? | No |
| Rate limiting | How many resources are permitted to be consumed? | No |
| CORS | Code from which origin may receive responses under browser protocol? | This is this mechanism's scope |

For cookie-based APIs, requests from another page can leverage automatic credentials under cookie conditions. State-changing operations need appropriate CSRF protections; merely omitting read-allowing headers does not stop all such requests. [MDN on CSRF model and defenses](https://developer.mozilla.org/en-US/docs/Web/Security/Attacks/CSRF).

### 3.3. Not a firewall for all clients

CORS is enforced by browsers. Backend services, command-line tools, or other applications are not automatically subject to the same read restrictions as JavaScript in web pages.

APIs must not drop authorization because "only the portal has CORS". Every call path must still enforce server-side policy even when requests lack `Origin` or come from non-browser clients.

### 3.4. Does not protect a trusted but compromised origin

If an origin in the allowlist is compromised or has XSS, code running at that origin can exercise read capabilities granted by CORS under matching conditions. An allowlist is a trust decision toward a web application and its owner.

Therefore, adding an origin requires assessing who deploys content there, whether tenant- or user-controlled arbitrary content exists there, and who is accountable for retirement.

## 4. Two flows to distinguish

### 4.1. Requests not needing preflight

Example of the portal fetching a profile using cookies:

```javascript
const response = await fetch("https://api.learning.example/v1/me", {
  mode: "cors",
  credentials: "include",
  headers: {
    "Accept": "application/json"
  }
});

if (!response.ok) {
  throw new Error("Unable to read profile");
}

const profile = await response.json();
```

With GET and standard header conditions in the example, the request does not require preflight merely because it uses credentials. Cookie transmission also depends on cookie policies and browsers.

A response compliant with the illustrative profile can be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://portal.learning.example
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store

{"displayName":"Learner A"}
```

`no-store` here is an illustrative choice for profile data; not every CORS response must share the same cache policy.

### 4.2. Preflight for a request outside the exempt set

Suppose the portal sends JSON and an anti-CSRF header to update preferences:

```http
OPTIONS /v1/preferences HTTP/1.1
Host: api.learning.example
Origin: https://portal.learning.example
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, x-csrf-token
```

The server evaluates origin, method, and header names against the route's profile. If permitted:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.learning.example
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PATCH
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 300
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

The 300-second cache value is an example illustrating configuration, not a mandatory default. `Vary` values related to preflight must match how the server and infrastructure generate or cache responses.

Then comes the business request:

```http
PATCH /v1/preferences HTTP/1.1
Host: api.learning.example
Origin: https://portal.learning.example
Content-Type: application/json
X-CSRF-Token: <token-per-application-mechanism>
Cookie: <session-cookie-if-browser-allowed-to-send>

{"emailNotifications":false}
```

The server still authenticates, authorizes, and checks CSRF and data. The actual response also needs matching CORS headers so the portal can read the outcome; a successful preflight does not replace checking the subsequent response.

### 4.3. Preflight is not a logged-in session

Under the CORS model, cross-origin preflights do not carry credentials like business requests. If all OPTIONS requests are required by middleware to have session cookies, legitimate flows can fail before reaching the actual action. The valid value of `Access-Control-Allow-Credentials` is `true`; when unneeded, omit the header rather than using `false`. [MDN on Access-Control-Allow-Credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Credentials).

Design must permit evaluating preflight against route policy without executing business logic and without dropping protection on actual requests. Do not interpret this as "disable authentication for all OPTIONS requests", as the application may have other behaviors requiring separate management.

### 4.4. When preflight is rejected

If the origin, method, or header is unpermitted, the server does not emit a response granting permission for that combination. The profile may return an appropriate error or a response failing CORS checks, yet behavior must be explicit and create no business side effects.

Never automatically add `*` when no policy is found to "avoid frontend errors". Missing policy on a new route must have a defined default behavior.

## 5. Headers have distinct roles

| Header | Role in policy | What to specify |
| --- | --- | --- |
| `Access-Control-Allow-Origin` | Origin granted response sharing | Exact value or wildcard only for appropriate profiles |
| `Access-Control-Allow-Credentials` | Allows sharing under corresponding credential mode | Whether `true` is required |
| `Access-Control-Allow-Methods` | Methods approved in preflight | Minimal list per route or profile |
| `Access-Control-Allow-Headers` | Request header names approved in preflight | Headers clients need to send |
| `Access-Control-Expose-Headers` | Additional response headers scripts may read | List needed by UI |
| `Access-Control-Max-Age` | Duration preflight results may be cached | Suitable value and change plan |
| `Vary` | Dimensions varying responses for HTTP caches | Preserve variants across origin and related dimensions |

### 5.1. Allow-Origin does not take an arbitrary list of origins

This header is not a comma-separated string of all allowed origins. Nor is there a value syntax like `https://*.learning.example` for browsers to interpret as a subdomain allowlist. The server picks one valid value per request and policy; `null` should not be opened by default for unidentified contexts. [MDN on Access-Control-Allow-Origin syntax](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin#syntax).

### 5.2. Wildcards and credential mode

For requests with credential mode `include`, `Access-Control-Allow-Origin: *` does not allow sharing responses. This condition relies on the request's mode, not just observing an actual cookie in that transmission. For profiles with credentials, the server needs a specific approved origin and matching credential condition. [Fetch Standard, CORS and credentials](https://fetch.spec.whatwg.org/#cors-protocol-and-credentials).

A configuration combining `*` with `Allow-Credentials: true` is not a way to "let any origin read session data". It creates a configuration failing browser sharing rules. However, do not treat that invalid configuration as proof all side effects were prevented.

### 5.3. Allow-Headers and Expose-Headers are opposite directions

`Access-Control-Allow-Headers` applies to sent requests. If the application uses `Authorization`, that name must be explicitly approved; wildcards do not cover it. There is no need to add every operational header to the list just because one client reports an error. [MDN on Access-Control-Allow-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Headers).

`Access-Control-Expose-Headers` applies to responses readable by scripts. For example, if the UI needs to read `X-Request-Id` or `Content-Disposition`, the profile can expose those exact names. Exposing does not allow reading all secrets; nor does it make `Set-Cookie` readable by scripts. [MDN on Access-Control-Expose-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Expose-Headers).

### 5.4. Allow-Methods does not replace routing or functional permissions

This list participates in preflight decisions. It does not replace router method restrictions or server authorization. A request not needing preflight may bypass that pre-check.

If a profile forbids a method on a route, the server must evaluate actual behavior and read-granting policy accurately while keeping business controls intact. Do not merely put a method list in a header and assume no other path can invoke the server.

## 6. Designing policies by data and consuming applications

### 6.1. Do not use one open profile for the whole API

A platform may need distinct profiles:

| API group | Application receiving shared responses | Credentials | Separate business conditions |
| --- | --- | --- | --- |
| Public, non-personalized catalog | May allow any origin if genuinely public | Do not require include mode | Return no private data when unexpected cookies are present |
| Profile and progress | `https://portal.learning.example` | Per chosen session model | Authentication and user data scoping |
| Tenant administration | `https://admin.learning.example` | Per admin model | Functional permissions and tenant scope |
| Partner browser integration | Approved partner origins | Per token or session contract | Partner scopes, objects, and data boundaries |
| Server-to-server-only API | Not necessarily needing CORS read rights | Per server-to-server mechanism | Authentication and authorization remain mandatory |

Do not add the portal to the admin profile just because both belong to the same organization. If the portal does not need to read admin responses, opening another origin widens trust scope without fulfilling a specific functional need.

For public APIs, verify results are genuinely non-sensitive and do not become personalized under certain conditions. "Accepting wildcards" is a data decision, not a default label for the GET method.

### 6.2. A policy record

```text
POLICY: learner-profile-browser-access
ROUTES: inventoried profile and progress routes
ALLOWED ORIGINS: https://portal.learning.example
CREDENTIAL MODEL: user session per product cookie configuration
METHODS: only methods each route actually supports
REQUEST HEADERS: Content-Type and listed required functional headers
EXPOSED RESPONSE HEADERS: X-Request-Id if UI needs to read it
PREFLIGHT CACHE: value chosen per need and revocation capability
ACTUAL RESPONSE CACHE: dedicated per-route data policy
OWNER: profile API team and portal application team
```

A profile can be shared across multiple routes if data sharing permissions are truly identical. Route lists and exceptions must be explicit so a new API does not automatically inherit a broader policy than intended.

### 6.3. Development environments do not automatically become production origins

Localhost origins, dev ports, or preview names may be needed in testing environments. They must have separate environment scopes and lifecycles.

Do not carry the entire preview list into production just because the UI team previously used them. For preview origins created by many people or pipelines, clarify who can deploy code there and which production data might be read.

## 7. Origin matching and avoiding arbitrary reflection

### 7.1. Exact allowlists are the easiest starting point to verify

Configuration sources should contain parsed, validated origins represented under uniform rules. Browser profiles may require a valid, unambiguous `Origin` value; deny permission when input fails those rules.

Do not use string checks like:

```text
origin contains "learning.example"
origin ends with "learning.example"
```

Checks lacking boundaries or proper parsing can accept unintended hosts. Names with paths, userinfo, or unusual representations must also not be treated as valid origins merely because a generic URL parser accepts the string.

If using wildcards in server configuration to manage an origin set, that is an internal framework matching mechanism, not wildcard syntax emitted in `Allow-Origin`. That rule must be tested separately and must not cover regions with user- or arbitrary-tenant-controlled content.

### 7.2. Reflect only after an allow decision

A dangerous pattern takes any `Origin` in the request and returns it alongside `Allow-Credentials: true`. When cookies and matching browser conditions permit, that can share session data with an unintended page.

A better conceptual pattern:

```text
policy = findPolicyForResolvedRoute(request.route)
origin = parseSingleOriginAccordingToProfile(request)

if policy does not exist:
    do not grant cross-origin sharing
else if origin is not explicitly allowed by policy:
    do not grant cross-origin sharing
else if actual method is not allowed for this route and policy:
    do not grant cross-origin sharing
else:
    grant sharing only for the matched origin and profile
```

This snippet describes only the CORS sharing decision. It is not the entire request-handling pipeline. Authentication, authorization, CSRF, routing, and data validation must still execute per the API contract.

For preflight, add checks for the intended method and requested header name set. No anti-CSRF token value or business content is needed at this step; those are checked on the actual request.

### 7.3. Do not trust every subdomain

A name under the same domain can belong to a legacy service, vendor, tenant, or user-upload area. Allowing every subdomain to read sessioned APIs can extend access to parties outside unified deployment controls.

A useful requirement is that each origin has an owner, purpose, data scope, approval timestamp, and removal conditions. When a hostname is retired, removing it from the allowlist is also part of decommissioning.

### 7.4. Handling null and missing Origin

Browser contexts with opaque origins can send the literal `null`. A private-data profile should not permit this literal by default just to fix an iframe case or local file execution.

Missing `Origin` also does not prove the request came from a trusted backend. APIs must handle requests per supported client models and their authentication mechanisms. If a CSRF defense uses request source info, handling missing or unverifiable values must be defined in that layer itself.

## 8. Applying policies consistently in the processing chain

### 8.1. One owner for the final result

If gateways, CDNs, reverse proxies, and applications all add CORS independently, responses may show multiple `Allow-Origin` values or one layer opening permissions another intended to restrict.

Architecture must specify who produces the final headers, who may change them, and how remaining layers preserve, strip, or forward them. Headers observed at the client are the result requiring verification.

Do not read only one service's config and conclude production CORS is right. Error paths, redirects, or edge-generated responses must also fall within evaluation scope.

### 8.2. Preflight and business requests traverse different layers

Middleware must recognize preflight accurately and evaluate it before steps requiring business request credentials, per framework design. Allowing preflight replies must not create an unauthenticated business execution branch.

Do not allow all `OPTIONS` and reflect every requested method and header. The server must hold policy upfront; requests must not fabricate policy via `Access-Control-Request-*` fields.

### 8.3. Error responses for permitted origins

Legitimate UIs may need to read session-expired, insufficient-permission, rate-limit, or validation-error responses. If these responses lack matching CORS headers, clients may see only response-access errors instead of the business code they need to handle.

Requirements should cover relevant statuses for permitted origins and routes while keeping error messages free of excess data. This does not allow adding sharing headers for invalid origins merely so all clients can read errors.

### 8.4. Redirects do not replace API contracts

Preflights or API requests pushed to a login page or different authority can cause unsuitable behavior with clients. Specify how APIs report missing authentication and which redirects are supported across target browser environments.

Do not treat every console error mentioning CORS as an allowlist bug. TLS, DNS, proxies, redirects, and cookies can all cause flows to fail before data can be read as expected.

## 9. Caching and policy changes

### 9.1. Responses varying by Origin

If responses vary by `Origin` and emit specific `Allow-Origin` headers, represent that variant properly with `Vary: Origin`. Preserve other required `Vary` values rather than overwriting them when adding CORS. [MDN on CORS and caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin#cors_and_caching).

Design should account for requests without `Origin` and unpermitted origins so caches do not mis-reuse a variant for another flow. If CDNs do not handle `Vary` as expected, configure corresponding cache keys or policies instead of adding headers only in the application.

`Vary` does not replace per-user data partitioning. A personal profile body served from a shared cache remains a security bug even if CORS headers match the right origin.

### 9.2. Preflight caching is a separate layer

`Access-Control-Max-Age` controls how long preflight results are cached within browser behavior limits. Choose a value matching call frequency and change needs; do not assume all browsers honor the exact requested duration. [MDN on Access-Control-Max-Age](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Max-Age).

If HTTP infrastructure also caches `OPTIONS`, `Origin`, intended method, and header name dimensions can affect outcomes. Keys, TTLs, and invalidation behavior must be explicitly designed for that cache layer.

### 9.3. Revoking an origin does not magically revoke business permissions

After removing an origin, browsers may still hold cached preflight results and send actual requests in some cases. The server must still evaluate sharing on actual responses per current policy.

If the goal is preventing business actions, corresponding server-side controls such as revoking permissions, sessions, or changing CSRF protections are needed. CORS should not be the sole constraint deciding whether a request can modify data.

When changing policies, also handle stale responses in CDNs or managed caches. Data already read earlier by scripts cannot be retracted merely by changing headers.

### 9.4. Effective time limits must have enforcement mechanisms

A requirement saying "removing an origin takes effect within interval T" must define what T applies to: headers at new instances, CDN responses, preflight caches, or business permissions.

Choose T and measurement methods per real architecture. A merged config change does not prove all edges and instances enforce the same policy yet.

## 10. Translating into verifiable security requirements

### 10.1. State data-sharing objectives accurately

Weak requirement:

> Enable CORS for frontend.

This sentence fails to specify which frontend, which data, whether cookies are used, or which error responses the UI needs to read.

Clearer requirement:

> Catalogued profile APIs share sessioned responses only with `https://portal.learning.example`, per the product's credential profile. Out-of-allowlist origins must not receive CORS read permissions. Actual requests must still enforce authentication, authorization, and appropriate CSRF defenses; preflight must create no business side effects.

Requirements must accompany routes, methods, request headers, exposed response headers, and cache policies. Do not use a generic sentence in place of a scoped contract.

### 10.2. Illustrative requirement set

| ID | Requirement | Expected evidence |
| --- | --- | --- |
| CORS-01 | Each profile has a catalog of routes, data types, and consuming web apps | Consumer map and profile configs |
| CORS-02 | Origins match under defined exact rules; no arbitrary reflection | Valid origin, wrong scheme/port/host, and lookalike string cases |
| CORS-03 | Unpermitted or invalid origins or policy-less routes grant no unintended read rights | Default-deny sharing cases |
| CORS-04 | Credentialed profiles use valid origin values and credential conditions; never wildcards instead of exact origins | Browser tests across credential modes |
| CORS-05 | Approved methods and request headers are minimal per function | Needs catalog and out-of-scope preflight cases |
| CORS-06 | Preflight requires no business request credentials to evaluate policy and performs no business logic | OPTIONS evidence and zero side effects |
| CORS-07 | CORS never bypasses authentication, authorization, or CSRF on actual requests | Direct API cases and sessioned-but-unauthorized cases |
| CORS-08 | Error responses in permitted flows follow profile without leaking excess data | Expired session, insufficient permission, data error, and rate-limit cases |
| CORS-09 | Origin-varying responses are cached with right variants; personal data is never shared via cache | Tests through CDN and across multiple sessions |
| CORS-10 | Final CORS headers stay consistent across edge, proxy, and app with no conflicting grants | Response evidence at live access paths |
| CORS-11 | Allowlist changes have owners, lifecycles, and published effective bounds | Change records, origin removal, and convergence checks |
| CORS-12 | Expose only genuinely needed response headers; no overly broad purpose-free lists | JavaScript header-reading tests per profile |
| CORS-13 | Dev or preview origins keep separate scope from production data per policy | Per-environment configuration checks |
| CORS-14 | APIs never treat valid Origin or missing Origin as client identity proof | Server-to-server and self-declared header cases |

These IDs illustrate specification structure. Conditions, coverage, and time limits must be selected for the real system.

### 10.3. Risk-to-evidence traceability

```text
Asset: learner profiles and progress
    ↓
Threat: unintended page reads data using existing session
    ↓
Requirement: exact origin, credential profile, and no arbitrary reflection
    ↓
Design: per-route policy applied consistently on final responses
    ↓
Evidence: valid portal reads data when authorized;
out-of-allowlist origins cannot read responses via scripts
```

Another threat is unintended requests modifying data. That threat requires separate CSRF and authorization requirements, rather than treating CORS read-blocking evidence as sufficient.

## 11. Acceptance criteria

This section describes tests to run during implementation, not implying those tests were already run for a specific system.

### 11.1. Separate HTTP checks from browser checks

HTTP checks confirm which headers the server returns, on which routes, and with which statuses. Browser checks confirm whether scripts actually can or cannot read responses under CORS mechanics.

A non-browser HTTP tool can read bodies even when responses lack `Allow-Origin`. That alone does not prove CORS failed; the tool does not enforce browser read boundaries.

Conversely, seeing only a CORS error in the browser does not tell whether the request was sent, cookies were present, or the backend modified data. Both client and server must be observed.

### 11.2. Case matrix

| Case | Setup | Result to prove |
| --- | --- | --- |
| Valid origin | Portal, permitted route, authorized identity | Scripts read results per profile |
| Out-of-allowlist origin | An unpermitted test origin | Body not shared with scripts |
| Different scheme or port | HTTP instead of HTTPS or unconfigured port | Does not accidentally match valid origin |
| Lookalike name | Host containing trusted string yet outside allowlist | Not granted permission due to flawed string match |
| Null literal | Test context producing Origin `null` | Obeys explicit policy, not opened by default for private data |
| Invalid origin | Header with path or out-of-profile form via HTTP tool | Not reflected as a trusted value |
| Credential mode include | Valid origin, cookies per test environment | Shared only when profile conditions pass; no Allow-Origin wildcard |
| No session | Valid origin without identity | API still rejects per auth; returns no private data |
| Insufficient permission | Valid origin, wrong user role or tenant | Server authorization remains active |
| Valid preflight | Profile-compliant method and headers | Permits pre-check, creates no side effects |
| Out-of-scope preflight | Unapproved method or header | Grants no permission for that combination |
| Request needing no preflight | Flow reaching server directly | Auth and CSRF still prevent out-of-policy actions |
| Business error | Valid origin, invalid payload | UI reads permitted error without leaking excess details |
| Exposed headers | Response has headers needed by client | Scripts read exact contract-permitted headers |
| Through cache and proxy | Alternate calls across different origins and sessions | No mis-reuse of headers or bodies |
| Origin removal | Caches and instances in differing states | Change takes effect within committed scope and time |

Lookalike host strings must be test data in a controlled environment, such as `https://portal.learning.example.attacker.example`. The goal is testing matching logic, not accessing another party's systems.

### 11.3. Control cookie conditions to avoid wrong conclusions

A negative case may fail to read data simply because cookies were blocked by the browser or the session expired. In that case, you have not proven the CORS allowlist blocks data sharing under credentialed conditions.

Test environments must know precisely which requests carry sessions, which business responses are produced, and what scripts observe. Use appropriate test data and test accounts; never log or leak real cookies.

Similarly, a positive case failing due to TLS or DNS does not confirm broken CORS. Isolate those baseline conditions from the CORS property under verification.

### 11.4. Check side effects independently of readability

For preference-updating operations, observe state before and after requests, audit logs, and server-side results. If scripts cannot read responses yet preferences still changed against policy, CSRF defense or authorization failed its corresponding requirements.

For preflight, confirm zero business updates, zero queued execution jobs, and zero execution of the real request's intended handler. Operational logging events are a separate designed activity.

### 11.5. Insufficient evidence

- Having an `Allow-Origin` header does not prove origin and credentials are right.
- A passing preflight does not prove the business request was authorized.
- Seeing a CORS error does not prove the backend performed no action.
- One allowed origin working does not prove unfamiliar origins are rejected.
- Testing the service directly does not prove responses via CDN match.
- Data unreadable due to missing cookies does not prove credential policy is safe.
- Testing only success statuses does not prove error responses share the same right policy.

Evidence should record browser, origin, route, method, credential mode, session state, final headers, and related cache configs. For sensitive data, use test identifiers and appropriate logging policies.

## 12. Common design mistakes

### 12.1. Enabling wildcards to fix all frontend errors

This ignores whether data is public or sessioned. It also fails to fix protocol-invalid credential combinations. Find the root cause and apply profiles to the right routes.

### 12.2. Reflecting Origin without an allowlist

If every origin is echoed back as approved, the system turns an input field into a trust decision. Verify before issuing sharing permissions.

### 12.3. Trusting an entire domain and all subdomains

Overly broad policies can include previews, abandoned services, or user content areas. Origins must be evaluated by code control and shared data types.

### 12.4. Treating preflight as an authentication mechanism

Preflight only queries cross-origin communication conditions per policy. It does not replace sessions, tokens, or authorization of real requests. Do not take passing `OPTIONS` as a reason to skip subsequent checks.

### 12.5. Adding CORS only to success responses

The UI may fail to read session-expired or rate-limit errors and mishandle states. Cover valid responses per origin and route while keeping error payloads minimal.

### 12.6. Letting proxies and apps grant permissions separately

Multiple configuration sources can produce duplicate, invalid, or unintentionally broad headers. Establish a responsibility contract and verify final responses at live access paths.

### 12.7. Using no-cors mode to read private APIs

Switching Fetch to `no-cors` grants no extra permission to read cross-origin bodies. It is not a solution for an API needing to share data with UIs; fix server and client contracts to match authorized needs.

### 12.8. Using CORS to block server-to-server clients

Non-browser programs are not bound by CORS read restrictions. Real authentication, authorization, and resource protections are needed for every client.

## 13. Operations and allowlist lifecycle

### 13.1. Every origin is an owned trust decision

Change records should state origin, purpose, readable routes, credential model, web-app deployment team, and removal owner. For partners or previews, expiration dates or re-verification triggers may be needed.

When an origin changes owners, shuts down, or shifts function, re-evaluate sharing permissions. Do not keep an origin forever simply because it was once added for a ticket.

### 13.2. Observe errors without logging session data

Track counts of approved preflights, rejected preflights, out-of-allowlist origins, policy versions, and responses missing or duplicating headers. Untrusted inputs like `Origin` must be logged safely against structure injection and bounded in size.

Never log cookies, tokens, or full profile responses just to diagnose CORS. Observability dashboards must also have proper access controls.

### 13.3. Narrow policy during incidents

If a trusted origin is compromised, operations must know how to revoke sharing permissions across all layers, flush managed caches, and update instances. For risks of actions executed via sessions, simultaneously evaluate session, CSRF, and authorization mechanisms.

Rollbacks must never open wildcards to restore the UI. Maintain versioned configurations and paths back to a known-good policy.

### 13.4. Investigate across the whole flow

A diagnostic procedure can inspect in order: actual origin, route and profile, whether preflight is needed, `OPTIONS` result, whether the real request was sent, credential state, final response, and intermediate caches.

The goal is finding the exact layer violating the contract. Do not turn a cookie, auth, or redirect bug into a broader allowlist change beyond actual needs.

## 14. Short specification template

```text
ID: SEC-HTTP-LEARNER-API-CORS

Assets:
Learner profiles and progress served by API to web application.

Scope:
Inventoried routes in the learner-profile-browser-access profile.

Shared origin:
https://portal.learning.example, matched on exact scheme, host, and port.
No arbitrary reflection, no default grants to unfamiliar or null origins.

Credential model:
Per product session and cookie mechanism. When requests use include,
Allow-Origin must be an exact permitted origin and credential conditions
must be valid. Never use wildcards in place of that value.

Methods and headers:
Approve only listed functional methods and request headers.
Expose only response headers the web application genuinely needs to read.

Preflight:
Evaluated per route policy, requiring no business request credentials
and creating zero side effects. Never open policy from query data.

Actual requests:
Retain authentication, authorization, CSRF, and data validation per contract.
CORS is never treated as proof of identity or business permissions.

Responses and caching:
Emit accurate headers across statuses on permitted flows.
Preserve Vary and cache variants; protect bodies per data policy.
Establish effective bounds for changes across instances, edges, and caches.

Evidence:
HTTP and browser tests for valid/invalid origins, credentials, preflight,
error responses, exposed headers, proxy/cache, and post-removal behavior.
Observe side effects separately from script response readability.

Owners:
API and web application teams define needs; platform team ensures consistent
final headers; operations team manages lifecycle, changes, and incidents.
```

CORS policy is a data-sharing contract between APIs and selected web applications. Explicitly specifying origins, credentials, routes, and caching protects that contract; authentication, authorization, and CSRF defenses remain responsible for the identity and business actions of every request.
