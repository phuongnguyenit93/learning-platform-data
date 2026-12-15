# CORS setting

CORS (Cross-Origin Resource Sharing) is a mechanism enabling servers to declare which web origins browsers are permitted to share responses with. CORS grants controlled extensions to the browser's same-origin policy for cross-origin requests—for instance, a web page at `https://portal.example.com` calling an API at `https://api.example.net`. The server returns HTTP response headers so the browser decides whether JavaScript on the calling page may read the response.

Within the configuration surface, CORS settings form a security configuration at the boundary between browser clients and web resources. Misconfiguration can let an untrusted website read data belonging to a logged-in user, or break application behavior due to inconsistent handling by preflights, caches, and proxies. CORS does not authenticate users, grant API permissions, or replace server-side access controls. A request can still reach the server even when the browser denies JavaScript access to the response.

Protecting CORS requires defining valid origins per environment, permitting only necessary methods and headers, handling credentials deliberately, enforcing policies at a single authoritative layer, controlling caching, and testing with real browsers. Evaluate APIs, webhooks, gateways, CDNs, subdomains, and error responses—not merely successful requests from the official frontend.

## 1. Origins and the same-origin boundary

An origin is defined by three components: scheme, host, and port. For example, `https://app.example.com:443` and `https://api.example.com` are two distinct origins even though both belong to the same organizational domain. `http://app.example.com` also differs from `https://app.example.com` because the scheme differs. Different ports also produce different origins.

Paths are not part of an origin. Two URLs with different paths sharing the same scheme, host, and port have the same origin. Browsers compare origins under URL normalization rules, so configurations should use canonical origins rather than manually splitting strings on colons or performing prefix checks.

Concepts to distinguish:

- **Same-origin:** matching scheme, host, and port.
- **Cross-origin:** at least one origin component differs.
- **Same-site:** concept tied to site and cookies; may be cross-origin yet still same-site.
- **Origin `null`:** can arise from opaque contexts such as sandboxed documents or certain special URLs.

Do not conflate same-site with same-origin. For example, `https://app.example.com` and `https://api.example.com` are cross-origin yet typically same-site. CORS is evaluated by origin, whereas `SameSite` cookies use the site concept and follow separate rules.

## 2. What problem CORS solves

The same-origin policy restricts scripts from one origin from reading data from another origin. CORS lets the target server declare which responses may be shared with a calling origin.

Basic flow:

1. A web page runs JavaScript and initiates a request to another origin.
2. The browser determines whether the request requires a preflight.
3. If needed, the browser sends an `OPTIONS` request asking the server about planned methods and headers.
4. The server returns CORS response headers.
5. The browser evaluates the policy and decides whether to send the actual request or allow JavaScript to read the response depending on request type.
6. For the actual response, the browser again checks CORS headers before exposing the response to scripts.

CORS is enforced by browsers. An HTTP client such as `curl`, backend service, or non-browser script is not bound by the same-origin policy. Therefore, CORS is not a firewall, not API authentication, and not authorization.

## 3. Simple requests and preflights

Certain cross-origin requests are sent by browsers without a preflight. These are commonly termed simple requests under Fetch/CORS criteria, consisting of safelisted methods and headers alongside certain `Content-Type` constraints.

Requests using methods like `PUT`, `PATCH`, or `DELETE`, using custom headers, or non-safelisted `Content-Type` values typically trigger a preflight. The browser sends `OPTIONS` with headers such as:

~~~http
OPTIONS /v1/profile HTTP/1.1
Origin: https://portal.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

The server replies confirming permitted origins, methods, and headers. Once preflight succeeds, the browser sends the actual request according to the flow.

Key point: a simple request can still reach the server even when JavaScript is ultimately blocked from reading the response. Consequently, CORS does not prevent all cross-site requests and does not by itself protect state-changing endpoints against CSRF.

## 4. Primary CORS response headers

| Header | Meaning | Configuration notes |
|---|---|---|
| `Access-Control-Allow-Origin` | Origin permitted to read response | One specific origin or `*`; not a comma-separated list |
| `Access-Control-Allow-Credentials` | Lets browser share responses of credentialed requests | Valid value is `true`; requires specific origin |
| `Access-Control-Allow-Methods` | Methods permitted in preflight | Declare only necessary methods |
| `Access-Control-Allow-Headers` | Request headers permitted in preflight | Explicitly list required custom headers |
| `Access-Control-Expose-Headers` | Additional response headers readable by JavaScript | Expose only necessary headers |
| `Access-Control-Max-Age` | Duration browser may cache preflight results | Browsers may apply their own caps |
| `Vary: Origin` | Tells caches response depends on `Origin` | Critical when server sets `ACAO` dynamically per request |

Example response for an authorized frontend:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.com
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin
~~~

This is an illustrative example. Enable `Access-Control-Allow-Credentials` only when the application genuinely needs browsers to send cross-origin credentials. Do not blindly copy methods and headers if the API does not use them.

## 5. Building an origin allowlist

For APIs serving data or functionality to designated frontends, maintain an explicit per-environment origin allowlist. An allowlist should record origin, owner, purpose, environment, review date, and status.

Example:

| Environment | Allowed origin | Purpose |
|---|---|---|
| Production | `https://portal.example.com` | Official web portal |
| Production | `https://admin.example.com` | Separately managed admin UI |
| Staging | `https://portal.staging.example.com` | Pre-release testing |
| Development | `http://localhost:3000` | Developer local frontend |

Never add `localhost` or staging into the production allowlist merely for debugging convenience. When an origin is retired, remove it and check related caches/CDNs.

Allowlists must be managed as owned configuration. Adding an origin requires business justification, verification that the organization controls the domain, and review of the data that origin can read.

## 6. Exact origin matching

Never use naive string checks like `origin.includes("example.com")` or `origin.endsWith("example.com")` without checking hostname boundaries. Such checks can accept names like `attacker-example.com` or `example.com.attacker.test`.

Proper handling:

1. Parse the origin value using a standard URL parser.
2. Reject invalid URLs or ones containing components outside origin format.
3. Canonicalize scheme, hostname, and port per URL rules.
4. Compare the serialized origin against the normalized allowlist.
5. Echo `ACAO` only with the verified origin.
6. Log denial reasons without logging sensitive data.

Canonical origins contain no path, query, or fragment. Do not strip those parts and accept the remainder, as that can mask malformed input.

Consider Unicode/IDN hostnames, punycode, case sensitivity, default ports, trailing dots on hostnames, and IPv6 literals. Use a URL parser and compare normalized values instead of writing custom parsers or broad regexes.

## 7. Wildcards and origin reflection

`Access-Control-Allow-Origin: *` allows any origin to read responses where CORS rules permit. This configuration can make sense for genuinely public resources that do not rely on user cookies or credentials.

For private data or credentialed APIs, never use wildcards. Browsers reject combining `Access-Control-Allow-Origin: *` with `Access-Control-Allow-Credentials: true`.

A frequent flaw is reflecting any received `Origin` header into `Access-Control-Allow-Origin`. If the server also allows credentials, an attacker-controlled site can read responses tied to the user's logged-in session. Only echo an origin after an exact match against an allowlist.

Never return multiple origins in a single comma-separated `ACAO` value. To support multiple origins, the server must select one valid origin per request and configure caching properly.

## 8. Handling `Origin: null`

Certain browser contexts send `Origin: null`, such as opaque-origin documents or certain sandbox modes. Never automatically allow `null` simply to silence integration errors.

If a valid use case requires supporting it, pinpoint the exact request source, permitted readable data, and supplemental restrictions. `Origin: null` does not identify a specific website and is generally unsuitable as a trust anchor for APIs serving user data.

By default, reject `null` for private APIs. Never treat the string `null` as a trusted origin merely because the request came from a browser.

## 9. Credentialed requests and cookies

Credentialed CORS lets browsers send matching credentials and share responses with scripts if permitted by the server. In the Fetch API, clients typically set `credentials: "include"` to send cross-origin cookies; in `XMLHttpRequest`, the equivalent is `withCredentials`.

Example:

~~~javascript
fetch("https://api.example.com/v1/profile", {
  method: "GET",
  credentials: "include"
});
~~~

The server must return the specific verified origin and:

~~~http
Access-Control-Allow-Origin: https://portal.example.com
Access-Control-Allow-Credentials: true
~~~

Never use wildcards for `ACAO` on credentialed requests. `Access-Control-Allow-Credentials` takes the exact value `true`; omit this header if credentials are unnecessary.

Sending cookies also depends on cookie attributes such as `SameSite`, `Secure`, `Domain`/`Path`, and browser third-party cookie policies. CORS allows response sharing per policy, yet does not override all cookie rules. Test on target browsers because cross-site cookie behavior can vary.

## 10. Preflight and authentication

`OPTIONS` preflights are normally sent by browsers prior to actual requests without carrying the actual request's credentials. Therefore, servers must not require cookie or session authentication in a way that rejects valid preflights before returning CORS policy.

However, preflights must still validate required CORS parameters:

- Is `Origin` in the allowlist?
- Is the requested method allowed?
- Are the requested headers allowed?
- Does the endpoint support CORS?
- Does policy permit credentialed actual requests?

A successful preflight does not grant data access. The actual request must still undergo normal authentication and authorization. Never treat `OPTIONS` returning `204` as evidence that a user has rights to read or modify resources.

## 11. Allow methods and allow headers

Declare only methods the frontend genuinely uses. For instance, a read-only view may only need `GET`; if updates are needed, add `PATCH` or `PUT` per the API contract.

For headers, explicitly list needed headers such as `Authorization`, `Content-Type`, or `X-Request-ID`. The `Authorization` header is not safelisted and usually must be explicitly listed in `Access-Control-Allow-Headers` when preflight occurs.

Never open all methods or headers merely to avoid preflight errors. Distinguish the actual request's method from the `OPTIONS` method used for preflight queries. `Access-Control-Allow-Methods` describes permitted actual request methods.

Avoid relying on wildcards for methods or headers when requests carry credentials. Explicit declarations make policies easier to review and less sensitive to browser implementation differences.

## 12. Exposing response headers

By default, JavaScript can read only a safelisted set of response headers. If the frontend needs additional headers such as request IDs, pagination metadata, or rate-limit details, the server can declare `Access-Control-Expose-Headers`.

Expose only required headers. Never include internal details, debug metadata, topology, secrets, or sensitive operational headers in the list.

Certain response headers are browser-protected and cannot be exposed normally, including `Set-Cookie`. Do not design frontends around JavaScript reading cookies directly from response headers. Use proper cookie attributes and session mechanisms.

## 13. CORS and CSRF are distinct controls

CORS governs whether browsers share responses with JavaScript on the calling origin. CSRF concerns whether another website can cause the browser to send credentialed requests executing unintended actions.

With simple requests, browsers can send cross-origin requests before blocking JavaScript from reading responses. Thus, state-changing endpoints cannot rely solely on CORS to prevent CSRF.

Combine appropriate protections:

- CSRF tokens or request-binding mechanisms for state-changing operations.
- `SameSite` cookies aligned with login and integration flows.
- `Origin`/`Referer` checks as an additional signal per threat model.
- Server-side authentication and authorization.
- Never using `GET` for state-changing actions.
- Content-type and request structure validation per API contract.
- Re-authentication or confirmation for sensitive actions.

Never treat a browser CORS error as proof the request never reached the server. For sensitive operations, the server must protect itself against forged requests.

## 14. Authentication and authorization must remain on the server

CORS does not replace API authentication, authorization, or tenant isolation. Non-browser clients can call APIs unconstrained by browser CORS policies. Attackers can also issue direct requests with HTTP tools.

Every endpoint must independently verify:

- Identity and session/token.
- Permissions on the resource and operation.
- Tenant or account scope.
- Business state and state-transition rules.
- CSRF protection when using cookie credentials.
- Rate limits and abuse controls.
- Input and output validation.

Never use `Origin` as proof of identity. While browsers manage `Origin` on browser requests, non-browser clients can set this header arbitrarily. A request with an allowlisted `Origin` still requires authentication and authorization.

## 15. Redirects and error responses

CORS policies must be consistent across success and error responses. If an API emits CORS headers only on status `200`, the frontend may be unable to read `401`, `403`, `404`, or `500` errors to handle them properly.

Verify:

- `OPTIONS` is not redirected to a login page or another hostname.
- Error handlers attach CORS headers under the same verified policy.
- Redirects do not forward credentials or data to unapproved origins.
- Error responses do not disclose stack traces, secrets, or internal details.
- CORS headers are not stripped by reverse proxies or CDNs.
- Preflights are not misrouted into business handlers.
- Browsers handle redirects per supported behavior.

Browsers exhibit differing behavior on redirects after preflights. A simpler design has preflight endpoints respond directly without redirects and uses canonical API URLs from the start.

## 16. Caching and `Vary: Origin`

If a server dynamically returns `Access-Control-Allow-Origin` based on the request's `Origin`, responses can vary by the `Origin` header. Send `Vary: Origin` so HTTP caches know responses depend on `Origin`.

Example:

~~~http
Access-Control-Allow-Origin: https://portal.example.com
Vary: Origin
~~~

If a CDN or reverse proxy caches responses without keying on `Origin`, a response generated for one origin can be replayed to another origin. Inspect cache keys, cache policies, and how CDNs handle `Vary`.

Preflight responses can also be cached based on `Origin`, requested method, and requested headers. For intermediate caches, consider corresponding `Vary` headers depending on how platforms handle `OPTIONS`. `Access-Control-Max-Age` governs browser preflight caching within browser-enforced caps; it is not an authorization lifetime.

When modifying allowlists, consider purging or waiting out caches so the updated policy takes effect consistently.

## 17. CORS at API gateways, reverse proxies, and applications

CORS headers may be emitted by frontend servers, API gateways, ingress controllers, reverse proxies, CDNs, or application middleware. If multiple layers add headers, responses can contain duplicate or conflicting values.

Requirements:

- Designate one authoritative layer to manage policy.
- Document which layer handles each route.
- Avoid emitting `ACAO` at both gateway and application without an explicit design.
- Inspect final responses after all proxies and CDNs.
- Ensure `OPTIONS` routes properly and is not blocked by inappropriate auth middleware.
- Synchronize policies across success, error, and redirect paths.
- Audit CORS config when changing gateways, ingress, or deployments.
- Check for duplicate headers, overwritten headers, and cache behavior.

Do not inspect only source configs. Browsers evaluate the final response after all middleware and proxies run; that is the effective policy.

## 18. Subdomains and third-party domains

Different subdomains are different origins. Allowing wildcard subdomains like `*.example.com` is convenient, yet implies trusting every matching subdomain—including ones managed by other teams, legacy environments, or hostnames vulnerable to takeover.

Before permitting wildcard subdomains, verify:

- Every subdomain in scope has an owner.
- No abandoned subdomains or DNS records point to unowned services.
- Subdomain creation and deletion processes are controlled.
- Each application has a security posture commensurate with the data the API can return.
- No tenant-controlled subdomains or user-content hosts fall under the wildcard.

Prefer explicit origins. If a group of subdomains must be allowed, parse hostnames and verify domain boundaries accurately; avoid regexes or suffix checks that easily accept spoofed hostnames.

## 19. CORS by environment and change management

Development, staging, and production typically have different frontend origins. CORS configurations must be separated by environment, tracked in source/configuration management, and reviewed.

Recommendations:

- Maintain separate allowlists per environment.
- Never copy wildcards from local development to production.
- Never allow `localhost` in production without an approved use case.
- Attach owners and justifications to every origin.
- Review when adding frontends, domains, partners, or regions.
- Verify domain ownership before granting access.
- Version policies and audit changes.
- Maintain rollbacks if a new policy breaks integrations.
- Remove obsolete origins when applications retire.
- Test policies in deployment pipelines.

If using environment variables or config files, validate origin formats at startup. Invalid configurations should make the service fail clearly rather than falling back to `*` or permitting all origins.

## 20. CORS and internal resources

Some browsers are developing or enforcing additional safeguards for requests from public websites to private network addresses, including mechanisms related to Private Network Access. Behavior and support levels can vary across browsers and versions.

Do not rely on CORS to protect internal networks. Internal APIs require authentication, authorization, network segmentation, ingress policies, and proper caller verification. Never allow public websites to access administrative services merely because preflights or CORS headers are broadly configured.

Check target browsers and platform documentation when implementing Private Network Access requirements. Even with extra preflight mechanisms, it never replaces server-side network and identity protection.

## 21. Distinguishing CORS from other response policies

CORS is one part of the cross-origin protection model and does not replace other headers or policies.

| Mechanism | Primary purpose |
|---|---|
| CORS | Permits browsers to share responses with specific origins |
| CSP | Restricts script sources, resources, and document content behavior |
| CORP | Allows/blocks embedding certain cross-origin resources per policy |
| COEP | Enforces requirements on resources embedded inside a document |
| COOP | Isolates browsing context groups per policy |
| CSRF token/SameSite | Mitigates forged credentialed requests |
| API authorization | Decides what a principal may do on a resource |

Select mechanisms based on your threat model. Adding CORS headers does not protect applications from XSS; CSP likewise does not replace API authorization.

## 22. Logging, monitoring, and auditing

CORS logs help detect unfamiliar origins, misconfigurations, or integration changes. However, never log tokens, cookies, or sensitive payloads merely to debug CORS.

Suitable fields to log:

- Normalized origin or invalid status.
- Route and environment.
- Requested method and requested headers.
- Allow/deny outcome and policy version.
- Request ID, timestamp, and policy enforcement layer.
- Preflight rates, errors, and response statuses.
- Changes to allowlists, wildcards, credential flags, and cache settings.

Monitor for signals:

- New origins appearing at high frequency.
- Requests from unapproved origins hitting sensitive endpoints.
- CORS policy abruptly switching to wildcard or credentials.
- Spike in preflight failures post-deployment.
- Responses containing duplicate `ACAO` or origins outside allowlists.
- CDNs returning responses differing from the application origin.
- Permitted subdomains losing owners.
- CORS changes outside review processes.

CORS logs do not prove who successfully read responses. Correlate with authentication, API audits, browser telemetry, and incident evidence when investigating.

## 23. CORS security testing

Testing must run in real browsers because `curl` and HTTP clients do not enforce the same-origin policy. `curl` can inspect headers or server responses, yet cannot prove whether browser JavaScript can or cannot read a response.

Test categories:

1. **Allowed origins:** official origins can read required responses.
2. **Unapproved origins:** origins outside the allowlist receive no valid `ACAO`.
3. **Wildcards:** public resources intentionally use wildcards without credentials enabled.
4. **Credentialed requests:** cookies are sent and responses shared only under exact configs.
5. **Origin reflection:** arbitrary origins are not reflected.
6. **`Origin: null`:** rejected unless an approved use case exists.
7. **Preflight:** valid methods and headers are allowed; others are rejected.
8. **`Authorization` header:** required headers are explicitly declared.
9. **Error responses:** `401`/`403`/`404`/`500` have consistent CORS behavior without leaking contents.
10. **CSRF:** state-changing operations remain protected when cross-site requests arrive.
11. **Caching:** responses are not served cross-origin by CDN/proxy caches.
12. **Redirects:** `OPTIONS` and actual requests do not redirect to unexpected hosts.
13. **Subdomains:** unmanaged or spoofed subdomain origins are rejected.
14. **Environments:** staging/local origins are disallowed in production.
15. **Duplicate headers:** final responses lack conflicting or duplicate `ACAO`.
16. **Policy changes:** allowlist updates take effect properly across caches and deployments.

Use test accounts and synthetic data. Verify successful requests, errors, preflights, cookies, and response headers in DevTools or browser automation. Record browser/version, origin, route, policy version, and evidence.

## 24. Handling CORS configuration incidents

When discovering overly broad CORS or frontends blocked from calling APIs, determine the actual response and the layer emitting headers.

Reference procedure:

1. Identify route, environment, browser, request `Origin`, and timestamp.
2. Collect request/response headers, status codes, redirects, and cache metadata.
3. Determine whether policy originates from the application, gateway, proxy, or CDN.
4. Compare the origin against approved allowlists.
5. Check wildcards, credential flags, methods/headers, and `Vary`.
6. If unauthorized origins were granted access, narrow the allowlist and purge related caches.
7. Inspect API audits to assess which requests and data may have been accessed.
8. Review sessions/cookies, CSRF, and API permissions if sensitive data could have been read.
9. Verify subdomain ownership and legacy origins.
10. Deploy updated policy, test in browsers, and save evidence.
11. Document root cause, owner, and preventive actions.

CORS errors can stem from missing server headers, blocked preflights, redirects, caching, or duplicate headers. Never "fix" them by turning on `*` across all routes. First identify which requests need cross-origin access and what data responses could expose.

## 25. CORS setting management metrics

Metrics to track:

- **Percentage of APIs with owners and CORS inventories:** measures governance coverage.
- **Percentage of routes using explicit origin allowlists:** reduces overly broad policies.
- **Number of routes enabling credentialed CORS:** identifies scope needing deep review.
- **Number of wildcard origins on endpoints with sensitive data:** catches misconfigurations.
- **Percentage of origins reviewed and verified for ownership:** reduces stale origins.
- **Preflight success rate by route/method:** tracks stability.
- **Requests from origins outside allowlists:** detects integrations or abnormal activity.
- **Percentage of responses with `Vary: Origin` when `ACAO` is dynamic:** reduces cache mix-ups.
- **Number of endpoints with duplicate or conflicting CORS headers:** catches multi-layer conflicts.
- **Browser CORS test pass rate:** measures real-world testing quality.
- **Time to narrow policy after detecting misconfiguration:** measures responsiveness.

Do not optimize metrics by blocking all cross-origin requests. The goal is policies matching product needs and data sensitivity that can be explained, tested, and reviewed.

## 26. Common mistakes

- **Permitting all origins out of habit:** expands which websites can read responses.
- **Reflecting every `Origin`:** lets attacker websites read logged-in session data.
- **Combining wildcards with credentials:** browsers reject it and policy is misaligned.
- **Treating CORS as authentication:** non-browser clients are unconstrained by CORS.
- **Treating CORS as CSRF protection:** simple requests can still be transmitted.
- **Using regex/suffix checks on domains:** can accept spoofed hostnames.
- **Allowing `Origin: null`:** trusts unidentified opaque contexts.
- **Opening all methods/headers:** widens integration scope unnecessarily.
- **Failing to handle preflights:** `OPTIONS` blocked by auth middleware or proxies.
- **Adding CORS only to `200` responses:** frontends cannot read errors to handle them cleanly.
- **Omitting `Vary`:** caches can replay responses to wrong origins.
- **Configuring CORS at multiple layers:** causes duplicate or conflicting headers.
- **Allowing all subdomains:** trusts abandoned or tenant-controlled subdomains.
- **Using production wildcards to fix local development:** unintentionally opens production policy.
- **Using `curl` to judge browser behavior:** ignores browser CORS enforcement.
- **Not auditing allowlists:** retired origins remain trusted after apps shut down.

## 27. Practical checklist

When designing or reviewing CORS settings, check:

- [ ] Frontend origins, API origins, and data flows are identified per environment.
- [ ] Origins are matched on scheme, host, and port using a standard URL parser.
- [ ] Allowlist includes owners, purposes, and review timestamps.
- [ ] Invalid origins, `null`, and out-of-allowlist origins are rejected.
- [ ] Arbitrary `Origin` values are never reflected into `Access-Control-Allow-Origin`.
- [ ] Wildcards are used only for genuinely public resources needing no credentials.
- [ ] Credentialed requests use specific origins and `Access-Control-Allow-Credentials: true` only when required.
- [ ] Cookie `SameSite`, `Secure`, sessions, and third-party browser policies have been evaluated.
- [ ] Methods and request headers are minimally allowlisted.
- [ ] `Authorization` and required custom headers are explicitly declared in preflights.
- [ ] `OPTIONS` routes cleanly without requiring sessions in ways that break preflights.
- [ ] Actual requests still undergo authentication, authorization, and CSRF protection.
- [ ] Error responses and redirects maintain consistent CORS behavior.
- [ ] Exposed response headers include only what the frontend strictly needs.
- [ ] Dynamic `ACAO` includes `Vary: Origin` and proper CDN cache keys.
- [ ] CORS policy has a single authoritative layer or explicitly coordinated layers.
- [ ] Permitted subdomains have owners and no takeover risk.
- [ ] Localhost/staging origins are excluded from production unless approved.
- [ ] Browser tests cover valid origins, invalid origins, credentials, preflights, and errors.
- [ ] Tests cover caching, redirects, duplicate headers, and policy updates.
- [ ] Logs/audits record policy decisions and allowlist changes without logging secrets.
- [ ] Procedures exist to narrow policies, purge caches, and investigate misconfigurations.

CORS settings form part of the security boundary between websites and APIs. When origins are accurately verified, credentials are enabled only as needed, methods/headers are constrained, preflights and caches are handled consistently, and authentication, authorization, and CSRF protection remain independently enforced on the server, organizations can support required browser integrations without expanding data read access beyond intended boundaries.
