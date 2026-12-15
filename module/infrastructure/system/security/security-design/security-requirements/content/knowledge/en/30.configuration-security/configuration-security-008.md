# CORS configuration

## 1. CORS must be specified as a trust relationship

In the **Configuration security** chapter, Cross-Origin Resource Sharing (CORS) configuration determines which websites browsers allow to read responses from another origin. For APIs with sensitive data, allowing an origin means accepting that code running at that origin can access responses within the shared scope.

The statement "enable CORS so the frontend can call the API" lacks critical decisions: which frontend, which API, which data, whether cookies are included, which methods and headers are needed, who may change the policy, and how to revoke sharing rights.

In the security requirements module, the goal is turning those decisions into an implementable and verifiable contract:

**Browser integration need → data-sharing risk → scoped policy → observable requirements → testing via real browsers and systems.**

After this lesson, learners can:

- Distinguish origin from hostname, URL, site, and user identity.
- Explain the role of preflight and the protection limits of CORS.
- Specify allowlists, credentials, methods, request headers, and response headers.
- Control configuration sources, caches, proxies, policy changes, and revocation.
- Link CORS requirements to authentication, authorization, data protection, CSRF, and operational evidence.

The routes, domains, timeframes, IDs, and schemas in this lesson are design examples. They are not configuration for a specific framework or universal safe values for all systems.

## 2. Understanding origin and protection boundaries

### 2.1. An origin is not just a domain name

For HTTP(S) URLs, an origin is defined by scheme, hostname, and effective port. Paths do not create new origins. For example, `https://workspace.example.invalid/home` and `https://workspace.example.invalid/settings` share the same origin; changing to HTTP, another hostname, or port 8443 creates a different origin. Default ports follow URL rules rather than string guessing. [MDN: Origin](https://developer.mozilla.org/en-US/docs/Glossary/Origin)

In this lesson, the frontend origin is canonically represented as:

```text
https://workspace.example.invalid
```

The example's allowlist contract accepts only canonical origin representations and rejects URLs with paths, queries, fragments, user information, or trailing slashes. Configuration data must be parsed and checked using proper URL rules; never use substring matching to decide trust.

| Config value or test input | Decision in the illustrative baseline |
|---|---|
| `https://workspace.example.invalid` | Acceptable if included in the route's policy |
| `https://workspace.example.invalid:8443` | Separate origin, must be explicitly granted |
| `http://workspace.example.invalid` | Not within production HTTPS baseline |
| `https://workspace.example.invalid/path` | Rejected at allowlist input because it has a path |
| `https://workspace.example.invalid.attacker.invalid` | Does not match granted origin |
| `https://attacker-workspace.example.invalid` | Does not match granted origin |
| `null` | Not granted in this baseline |

Certain contexts have an opaque origin serialized by browsers as `null`; it does not uniquely identify a trusted website. Therefore, "allowing null to support a special case" can inadvertently cover unrelated contexts. [MDN: Opaque origin](https://developer.mozilla.org/en-US/docs/Glossary/Origin#opaque_origin)

Do not use origin allowlists to partition permissions between two applications sharing scheme, host, and port yet differing by path. If a browser boundary is needed between them, the architecture must consider separate origins and corresponding application controls.

### 2.2. CORS does not replace server-side access control

CORS is enforced by browsers regarding sharing responses with scripts. Non-browser clients can set `Origin` arbitrarily; that value does not prove the calling user or system is authenticated. A form POST can also be sent without a preflight, so a script being unable to read the response does not prove the action never happened. [OWASP: What CORS does and doesn't protect](https://cheatsheetseries.owasp.org/cheatsheets/CORS_Security_Cheat_Sheet.html#what-cors-does-and-doesnt-protect)

Therefore, the document API specification in this lesson must separate four decisions:

| Decision | Question |
|---|---|
| Authentication | Who is the principal calling the API and is the credential valid? |
| Authorization | Does the principal have permission for this action on this document and tenant? |
| CSRF protection | For browser-attached ambient credentials like cookies, did the state-changing request come with accepted intent? |
| Sharing via CORS | May scripts at this origin read responses from this route? |

A valid origin does not grant permission to read every tenant. A valid token likewise does not mean every website is allowed to receive responses in a browser context.

## 3. Understanding the CORS flow to write accurate criteria

### 3.1. Actual requests and preflights have different responsibilities

For certain requests, browsers send a preflight via `OPTIONS`, carrying `Origin`, `Access-Control-Request-Method`, and possibly `Access-Control-Request-Headers`. Per Fetch, preflight requests do not carry credentials of the subsequent cross-origin request. The preflight response supplies CORS metadata; it is not an authentication or authorization decision for the business operation. [Fetch Standard: CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol)

For example, an application wants to create a document using JSON and a CSRF token header:

```text
Browser at frontend origin
    -> OPTIONS: may I POST with Content-Type and X-CSRF-Token?
Server
    -> Returns CORS decision per route and active policy
Browser
    -> If preflight succeeds, sends actual POST
Server
    -> Checks session, permissions, CSRF, and business data
    -> Returns response with appropriate CORS headers
```

Some requests require no preflight, and successful preflights can be cached. Thus, never place permission checks or side-effect prevention solely inside the `OPTIONS` handler.

Do not treat every OPTIONS request as a preflight. Handlers must properly check `Origin` and `Access-Control-Request-Method`, validate target resources, and apply appropriate resource limits. Answering preflights without a session must not create a bypass path for ordinary OPTIONS requests.

### 3.2. Credentials require a separate decision

When a request has credentials mode `include`, to share the response, `Access-Control-Allow-Origin` must be a specific origin and `Access-Control-Allow-Credentials` must have the value `true`. A `*` origin does not satisfy this case; the value `true` is case-sensitive. [Fetch Standard: CORS protocol and credentials](https://fetch.spec.whatwg.org/#cors-protocol-and-credentials)

Whether cookies are actually sent also depends on request mode and browser/cookie policies. CORS does not create cookies, does not bypass cookie restrictions, and does not fix an improper session configuration. Two hosts with different origins can still be same-site, so do not conclude every CORS integration needs the same SameSite value. [MDN: CORS and credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS#requests_with_credentials)

A bearer token attached in `Authorization` by code must be analyzed separately from ambient cookies. Do not infer that `allowCredentials` must be enabled merely because this header name appears.

### 3.3. Header groups solve different problems

| Group | Example in lesson | Meaning to specify |
|---|---|---|
| Shared origin | `Access-Control-Allow-Origin` | One accepted origin, or wildcard in a genuinely public data profile |
| Sharing with credentials mode include | `Access-Control-Allow-Credentials` | Enabled only for profiles that require it |
| Methods announced via preflight | `Access-Control-Allow-Methods` | Methods needed for the route/profile; does not replace server method authorization |
| Request headers announced via preflight | `Access-Control-Allow-Headers` | Non-CORS-safelisted headers the application needs to send |
| Additional response headers readable by script | `Access-Control-Expose-Headers` | Non-default-readable headers the frontend needs |
| Preflight result cache duration | `Access-Control-Max-Age` | Published duration for preflight info, in seconds |

`Authorization` must be explicitly listed when needed for CORS; allow-headers wildcards do not cover it. In this lesson's baseline, all additional request headers are listed explicitly. [MDN: Access-Control-Allow-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Headers)

`Access-Control-Expose-Headers` controls which extra response headers scripts may read; it does not control sending request headers. For instance, `X-Request-Id` can be exposed to aid error correlation without publishing internal diagnostic headers. [MDN: Access-Control-Expose-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Expose-Headers)

## 4. Starting from integration needs and risks

Consider a multi-tenant document service with these components:

- User frontend: `https://workspace.example.invalid`.
- Admin frontend: `https://console.example.invalid`.
- API: `https://documents-api.example.invalid`.
- A public catalog route group serving identical content to everyone.
- Non-browser clients using separate authentication mechanisms.

Domains are illustrative data. Actual tests must provide controlled origins and suitable HTTPS connections.

| Risk ID | Scenario | Impact to prevent |
|---|---|---|
| R-CORS-01 | Reflecting any Origin combined with cookie-based sharing | Unauthorized websites read sensitive user responses |
| R-CORS-02 | Matching origins via prefix, substring, or overly broad patterns | Hosts controlled by others receive sharing rights |
| R-CORS-03 | Using CORS outcome instead of authentication or resource permissions | Unauthorized access via direct clients or wrong tenant |
| R-CORS-04 | Relying solely on browsers blocking response reads to prevent CSRF | Actions still execute even though scripts cannot read results |
| R-CORS-05 | Proxies, caches, and applications use different policies | Responses or headers cross scopes, causing data leaks or outages |
| R-CORS-06 | Allowlist lacks lifecycle management | Domains with expired control or compromised frontends remain trusted |
| R-CORS-07 | Rollback or old instances retain a revoked policy | Sharing permissions persist past accepted deadline |

Each granted origin should have an owner, purpose, required routes, shared data, and proof of domain control. A partner-operated host must be evaluated as a distinct trust relationship.

Even with exact matching, a granted website suffering XSS or domain takeover still poses risk. CORS does not inspect individual scripts at that origin; allowlist governance must align with frontend risk governance.

## 5. Defining policy by route and authentication model

A broad global policy often obscures flows with different trust levels. This lesson's example uses the following profiles:

| Route group | Origin allowed to read | Expected flow credentials mode | Business methods | Additional controls |
|---|---|---|---|---|
| Documents | Workspace only | `include` with session cookie | GET, POST, DELETE | Auth, tenant/document authz; state-changing actions require Origin and CSRF token checks |
| Administration | Console only | `include` with admin session cookie | GET, POST | Separate admin permissions, CSRF protection, audit of sensitive actions |
| Public catalog | Any origin | `omit` | GET | Truly public data, not personalized by session or network location |
| Operations | No CORS granted | No cross-origin script integration in example | Per separate ops contract | Operational auth/authz, restricted access paths |
| Native integration | No CORS needed for non-browser clients | Per client's own mechanism | Per granted API | Client auth and business permissions independent of Origin |

This is a design decision of the illustrative scenario. Use wildcards for public catalog only after proving every response in the profile, including error paths, carries no per-user data or implicit access privileges.

The admin frontend does not automatically gain read rights to the Documents group without an approved need. If one frontend truly needs both groups, sharing rights must be explicitly granted by scope; never reason "they are all company domains."

### 5.1. Distinguishing missing Origin, unlisted Origin, and null

In the example's cookie profile:

- Listed Origin: continue evaluating remaining controls; valid responses may be shared.
- Unlisted Origin or `null`: do not grant CORS; requests to sensitive groups are rejected prior to business processing per this example's server policy.
- Missing Origin: do not auto-grant CORS and do not infer a trusted caller; read requests still require authentication and authorization.
- State-changing operations using cookies: require an allowlisted Origin and valid CSRF token; missing either causes rejection.
- Integrated clients with bearer tokens: follow a separate API contract rather than assuming missing Origin implies an internal client.

CORS does not mandate every server return the same HTTP status for rejected origins. This baseline chooses `403` for requests with unlisted Origins to sensitive groups; criteria must verify both absence of side effects and absence of sharing headers.

For an allowed frontend whose session expired, a `401` response may carry appropriate CORS headers so the frontend can read the public error code. That does not grant business privileges or permit placing internal error details into the body.

### 5.2. CORS and CSRF must have independent criteria

The example specifies document-modifying APIs use JSON, check content type per contract, and require a session-bound CSRF token. Never additionally accept form or plain-text types merely to avoid integration errors.

SameSite and request-origin checks can participate in defense, but must be designed alongside sessions and CSRF tokens. Do not use "we don't enable CORS for unknown sites" as the entire CSRF-protection criterion. [OWASP: CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

## 6. Measurable and verifiable sample requirements set

### 6.1. A complete requirement

**CORS-01 — Share Documents responses using an exact allowlist**

- **Risks:** R-CORS-01, R-CORS-02, and R-CORS-06.
- **Scope:** all serving paths for the Documents route group, including gateways and supported direct paths.
- **Inputs:** resolved route, syntactically valid Origin, and active policy revision.
- **Requirement:** only origins present in the route group's allowlist may receive a response-sharing decision.
- **Matching method:** canonical origin comparison per contract; never match by substring or automatically expand subdomains.
- **Output:** at most one `Access-Control-Allow-Origin` value matching the accepted origin, not a multi-origin list.
- **When invalid:** emit no CORS-granting headers; sensitive requests carrying an Origin are rejected per section 5.1's contract.
- **Evidence:** effective policy revision, selected route/profile, and browser tests from granted origins, unlisted origins, and matcher-spoofing hosts.

Never reflect Origin into the response first and check later. When multiple valid origins exist, the server selects the single origin matching the request; never join them into a comma-separated string in allow-origin.

### 6.2. Additional requirements

| ID | Mandatory behavior in example | Key acceptance criteria |
|---|---|---|
| CORS-02 | Routes lacking a sharing policy do not inherit a permissive global policy. | New routes have no allow-origin; adding routes requires explicit policy decisions. |
| CORS-03 | Cookie profiles share only with specific origins, with explicitly granted credentials; wildcard combined with credentials is rejected. | Invalid candidates do not activate; cookie requests are never shared via wildcard. |
| CORS-04 | Preflights are evaluated by route, Origin, expected method, and expected headers; no business logic executes. | Valid combinations succeed; unlisted methods or headers are rejected; document counts and permissions remain unchanged. |
| CORS-05 | Preflights require neither session cookies nor CSRF tokens of the actual action; actual requests always check corresponding conditions. | Valid preflights need no login; POST lacking session, permission, or CSRF is still denied. |
| CORS-06 | Allowed request headers and exposed response headers are enumerated per each profile's needs. | Out-of-contract headers are not granted; exposing request ID discloses no internal diagnostic headers. |
| CORS-07 | Authentication, resource permissions, and tenant checks are enforced independently of CORS. | Granted origin with wrong tenant is denied; direct client spoofing Origin gains no privileges. |
| CORS-08 | Cookie-based state-changing operations check Origin and CSRF per the profile's contract. | Form POST from an unlisted site changes no data, regardless of whether scripts can read the response. |
| CORS-09 | CORS headers across all response-generating layers are consistent with one authoritative policy. | No duplicate allow-origins, no proxy-added wildcards, and no error paths broadening policy. |
| CORS-10 | Caches must separate necessary variants; document and admin data in the example must not be shared-cached. | Two origins, two sessions, and two tenants do not receive each other's bodies or headers; sensitive responses use chosen no-store policy. |
| CORS-11 | All allowlist changes require management authorization, schema checks, audit, and consistent snapshot activation. | Invalid or unauthorized inputs do not change revision; audits hold filtered outcomes and no tokens. |
| CORS-12 | Post-revocation, all new requests entering protected groups after the committed deadline are evaluated under active policy. | Tested across all serving points, including when browsers hold old preflights and one instance loses connectivity. |

These IDs are identifiers for this lesson. In a project, each requirement needs an owner, version, exception scope, and links to design, tests, and operational evidence.

## 7. Example configuration contract and HTTP exchanges

### 7.1. Explicitly scoped configuration

The example uses a custom-defined schema where route groups are deterministically mapped by the router:

```yaml
schemaVersion: 1
revision: "cors-042"
targetEnvironment: production

cors:
  defaultPolicy: no-cross-origin-sharing
  rejectNullOrigin: true
  preflightMaxAgeSeconds: 300

  profiles:
    documents:
      allowedOrigins:
        - "https://workspace.example.invalid"
      allowCredentials: true
      allowedMethods: [GET, POST, DELETE]
      allowedRequestHeaders: [Content-Type, X-CSRF-Token]
      exposedResponseHeaders: [X-Request-Id]
      rejectUnlistedOriginBeforeBusiness: true
      sensitiveResponseCachePolicy: no-store

    administration:
      allowedOrigins:
        - "https://console.example.invalid"
      allowCredentials: true
      allowedMethods: [GET, POST]
      allowedRequestHeaders: [Content-Type, X-CSRF-Token]
      exposedResponseHeaders: [X-Request-Id]
      rejectUnlistedOriginBeforeBusiness: true
      sensitiveResponseCachePolicy: no-store

    publicCatalog:
      allowedOrigins: ["*"]
      allowCredentials: false
      allowedMethods: [GET]
      allowedRequestHeaders: []
      exposedResponseHeaders: []
      dataClassification: public-identical-for-all

  routeGroups:
    documentResources: documents
    administrationResources: administration
    publicCatalogResources: publicCatalog
    operationsResources: no-cross-origin-sharing
```

The contract must further stipulate:

- Environment is cross-checked against trusted deployment context; editing the environment field does not relax baseline.
- Unknown fields, duplicate keys, mistyped values, non-canonical origins, and negative bounds are rejected.
- An empty `allowedOrigins` means granting no origins, not all origins.
- Sensitive profiles lacking an allowlist must not be served via a broad fallback.
- Wildcards are valid only for profiles classified public, non-personalized, and requiring no credential sharing.
- One route must not inadvertently receive multiple profiles merged into overly broad permissions.
- Updates replace the entire origin set per approved revision rather than silently retaining removed origins.
- `preflightMaxAgeSeconds` is the published bound for preflight caching, not session lifetime or document access duration.

Authentication, authorization, and CSRF policies are specified separately and always apply; this file does not create those controls by itself.

### 7.2. Valid preflight

```http
OPTIONS /v1/documents HTTP/1.1
Host: documents-api.example.invalid
Origin: https://workspace.example.invalid
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Response from the Documents profile:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://workspace.example.invalid
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, DELETE
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 300
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

In the example, proxies are configured not to HTTP-cache OPTIONS responses; browsers still maintain their own protocol preflight cache. Having `Vary` does not replace per-product cache configuration.

Never redirect preflights to a login page under this contract. If the response fails CORS, the browser will block the flow from proceeding as intended; frontends cannot fix this by adding allow-origin on the request.

### 7.3. Actual requests still require all business controls

```http
POST /v1/documents HTTP/1.1
Host: documents-api.example.invalid
Origin: https://workspace.example.invalid
Content-Type: application/json
X-CSRF-Token: test-only-placeholder
Cookie: session=test-only-placeholder

{"title":"Test report"}
```

Once session, CSRF, tenant permissions, and payload are valid, an illustrative response is:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Cache-Control: no-store
Access-Control-Allow-Origin: https://workspace.example.invalid
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: X-Request-Id
Vary: Origin
X-Request-Id: req-generated-123

{"id":"doc-example-01"}
```

Credentials in the example are placeholders, not for use on live systems.

If permission to create documents is missing, the server still returns an error and creates no document. Valid CORS only allows the granted frontend to read that public error response.

### 7.4. A bearer-token profile has a different contract

If adding a browser client using bearer tokens with `credentials: "omit"`, request header `Authorization` must be explicitly granted when needed. Tokens are always authenticated and checked for permissions at the API.

A policy may use explicit origins without enabling credentials and grant only required methods. Never automatically swap it to a wildcard merely because cookies are unused: tokens can still grant access to sensitive data.

`mode: "no-cors"` is not a solution for frontends to read JSON from a misconfigured API. It imposes other Fetch restrictions and does not grant the desired response-reading permission. [MDN: CORS guide](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)

## 8. Caches, proxies, and revocation capability

### 8.1. Distinguishing preflight caches from data caches

`Access-Control-Max-Age` specifies how long preflight outcomes may be cached; browsers may enforce their own caps. It does not govern caching of document bodies. [MDN: Access-Control-Max-Age](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Max-Age)

When responses vary by Origin, separate variants via `Vary: Origin` and ensure caches actually respect it. If preflight responses depend on requested method/headers and an HTTP cache layer is permitted to store them, the cache contract must also account for those input headers. `Vary` describes which request parts affect response variants. [MDN: Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary)

CORS does not protect against a cache returning tenant A's body to tenant B's user. Hence test content, sessions, tenants, and cache-key generation independently.

In the illustrative baseline:

- Documents and Administration responses use `Cache-Control: no-store`.
- Shared caches do not store those sensitive responses.
- Public catalog may be cached only when truly serving identical public content to every caller.
- Granted Origin, rejected Origin, and requests missing Origin are all tested through the same proxy path.
- Existing `Vary` values such as compression-related fields must not be overwritten and lost.

### 8.2. Choosing where headers are generated

A system may decide CORS at the gateway or within the application. Regardless of choice, specify the policy source and how other layers preserve the decision.

Never let the application return a specific origin while a CDN adds `*`. Also never let error handlers or rate limiters apply a broader default policy than business handlers.

A passing preflight at the gateway does not prove actual requests received the right policy. Every supported serving path, including direct paths, must exhibit matching behavior or be blocked by architecture.

If valid redirects exist inside an integration flow, test the entire chain across supported browsers. Never infer that headers at the first step grant sharing rights to the redirect target.

### 8.3. Revocation cannot rely solely on clearing preflight caches

Suppose project requirements pick a 60-second deadline from when the policy management service accepts the revocation command. The example's contract applies to new requests entering protected groups past that mark.

Serving points must receive the new revision or stop serving affected flows before the deadline. If a point loses connectivity, mechanisms like bounded leases or enforced isolation must keep it from retaining the old policy indefinitely.

Browsers may hold cached preflights and send actual requests without re-asking OPTIONS. The server must still evaluate Origin against active policy on actual requests; never continue sharing merely because an earlier preflight succeeded.

CORS cannot revoke data a frontend already read or stored earlier. In-flight requests at the moment of policy change need a separate contract: whether to block before returning bodies or allow completion within a bound. Do not lump them into the new-request commitment without saying so explicitly.

Rollbacks must also check revocation status. A previously valid old policy must not automatically regain effect if it contains an origin removed due to loss of control.

## 9. Change management, logging, and recovery

### 9.1. Lifecycle of an allowlist change

A conceptual workflow can be:

1. Record integration need, origin owner, routes, and data classification.
2. Verify the proposing source is authorized to edit policy in that scope.
3. Validate schema, origins, credentials, methods, headers, and route conflicts.
4. Assess the trust-relationship change and confirm authentication and CSRF requirements.
5. Record durable change intent with before/after revisions.
6. Activate consistent snapshot, monitor every serving point, and record outcome.
7. Test granted behavior, rejected behavior, and recovery.

When reload receives an invalid candidate, retain the old snapshot only while it remains permitted for use. When startup lacks a valid snapshot, never auto-open CORS; if sensitive routes require policy to operate safely, keep those routes unready.

Audits need not contain entire requests. Appropriate fields include managing principal, revision, profile, validated origin identity, decision, reason code, and timestamp.

### 9.2. Origin data is also an input requiring control

Do not serialize all headers into logs to investigate CORS. Origins sent by non-browser clients can be untrusted; logs must bound length, format, and handle control characters.

Never log session cookies, Authorization headers, or CSRF tokens. Rejection counters should bound cardinality so arbitrary inputs do not bloat metrics systems.

Operational evidence should report active policy revisions at each serving point, decision counts per profile, and convergence status. A "deployed" log line does not prove proxies, applications, and caches all use the accepted policy.

### 9.3. Recovering when an origin was wrongly granted

When an origin is found no longer trustworthy, determine:

- Routes, data, and time window potentially shared.
- Points still serving old policies, cache paths, and related connections.
- Likelihood the origin read data or exploited sessions during the granted window.
- Actions to revoke policy, isolate, or rotate credentials if impact evidence exists.
- Re-test evidence after fixing and controls preventing recurrence.

Do not assume deleting an allowlist line deletes data at the recipient. Incident response must account for consequences of data potentially accessed.

## 10. Risk-based test plan

Checking headers with an HTTP client helps for servers, yet that client does not fully simulate browsers letting scripts read responses. Sharing criteria must be verified with real browsers across controlled origins.

| Case | Input or action | Acceptance outcome |
|---|---|---|
| T01 | Workspace calls Documents with valid session, permissions, and CSRF | Flow succeeds; script reads right-tenant data and exposed headers |
| T02 | Unlisted website calls sensitive groups, including requests with and without preflight | No sharing decision; server policy rejects prior to business logic with no side effects |
| T03 | Use hosts with deceptive suffixes, prefixes, different schemes, or ungranted ports | Does not match granted origin |
| T04 | Send `Origin: null`, malformed Origins, and multiple invalid values | Rejected per contract; input is never reflected into sharing rights |
| T05 | Candidate uses wildcard for cookie profile or adds mistyped fields | Not activated; effective revision unchanged |
| T06 | Valid preflight without session or CSRF token | Returns matching CORS decision; runs no business logic and creates no new session to bypass checks |
| T07 | Preflight requests a method/header outside policy | Combination not granted; browser does not run intended request via this preflight |
| T08 | After valid preflight, POST lacks session, permissions, or CSRF token | Each variant denied; no document created |
| T09 | Valid workspace yet tenant A principal accesses tenant B document | Denied per resource policy; no content exposed despite valid CORS |
| T10 | Direct client self-sets an allowlisted Origin without valid credentials | Does not bypass authentication or authorization |
| T11 | Form POST from unlisted site to state-changing endpoint | No changes occur; outcome does not rely solely on whether scripts can read the response |
| T12 | 401, 403, 404, validation errors, rate limits, and dependency errors | Granted frontend receives public error contract; other origins receive no broader grants |
| T13 | Repeat requests through proxy with varying origins, sessions, and tenants | No cross-returning of bodies, headers, or policies; no-store enforced on sensitive data |
| T14 | Public catalog from any origin with credentials mode omit | Reads truly public data; no personalized or internal content |
| T15 | Warm preflight cache, then revoke origin and isolate one serving point | New requests past deadline are handled under active policy or flow stops serving |
| T16 | Rollback to revision containing revoked origin | Does not restore prohibited trust relationship |
| T17 | Read X-Request-Id and attempt reading out-of-contract diagnostic headers from frontend | Only permitted headers available to script; responses contain no unneeded secrets |
| T18 | Probe supported direct entry paths and gateway-generated responses | Identical policy boundary; no duplicate allow-origins or layer-added wildcards |

In T02, for requests needing no preflight, inspect server-side data to prove no side effects occurred. Browser console "CORS error" messages are merely a browser-side observation.

In T15, record revocation acceptance time, revisions at each serving point, and start time of new requests. Lowering Max-Age or clearing test caches does not replace the browser variant retaining an old preflight.

### 10.1. Given–When–Then example

```gherkin
Given Documents grants only origin https://workspace.example.invalid
And a request uses tenant A's session cookie in a test environment
When a page at https://workspace.example.invalid.attacker.invalid sends POST
Then the origin does not match the allowlist
And the actual request, if reaching the server, is blocked before business logic
And no new document is created
And the response grants no Access-Control-Allow-Origin to that origin
And the rejection event contains no session cookie or CSRF token
```

Add positive cases with granted origins so a system blocking everything is not mistakenly passed. Add variants with valid origin yet wrong permissions to prove CORS does not replace authorization.

## 11. Specification patterns prone to causing flaws

| Phrasing or configuration | Missing element | Clarification |
|---|---|---|
| "Allow company domains" | Does not specify schemes, hosts, ports, and owners of each host | Enumerate exact origins with profile, purpose, and owner |
| "Let Origin containing example.invalid through" | Fails to verify full origin | Parse per contract and match against granted origin set |
| "Allow all origins since only logged-in users can read" | Other sites can receive session-scoped responses under permissive sharing policy | Separate session from sharing rights; cookie profiles use explicit origins |
| "OPTIONS passing means authorized" | Does not check actual requests or resources | Authenticate, authorize, and verify CSRF on actual operations |
| "CORS error means request didn't run" | Some requests reached the server and can cause side effects | Inspect data state and independent server controls |
| "Add all headers to stop errors" | Unclear which data and capabilities are being granted | Specify request headers and exposed headers per need |
| "Set low Max-Age for instant revocation" | Fails to handle actual-request policy and points holding old revisions | Commit convergence/isolation deadlines and test stale caches |
| "Config inside app is enough" | Gateways, CDNs, and error paths can alter headers | Designate authoritative source and test responses at actual edges |

## 12. Practice exercise and requirement traceability

A service currently uses configuration described as:

> Every origin is reflected into allow-origin. Credentials are enabled globally. OPTIONS checks neither methods nor headers. When the frontend hits errors, the proxy adds a wildcard. When removing a partner, only the domain is deleted in the repository.

Rewrite the specification by:

1. Dividing routes into sensitive cookie, public, and operational groups.
2. Specifying origins, credentials, methods, request headers, and exposed headers for each group.
3. Stating behavior for unlisted Origins, null, missing Origin, and invalid candidates.
4. Setting independent authentication, tenant authorization, and CSRF requirements.
5. Designating policy source, header emission point, caching, and revocation deadline.
6. Creating positive, negative, error-path, proxied, and cached-preflight revocation test cases.

A sample traceability chain:

| Link | Content |
|---|---|
| Risk | R-CORS-01: unlisted website reads session-scoped responses |
| Requirement | CORS-01 restricts origins; CORS-03 restricts credentialed sharing |
| Architecture | Per-route profile selector and authoritative CORS decision point |
| Additional controls | Session authentication, resource authorization, and CSRF protection |
| Testing | T01, T02, T05, T08, and T09 |
| Operational evidence | Policy revisions, serving-point states, and allowlist change audits |

The target deliverable is an implementable contract: which websites may read which responses, under which authentication mechanisms, which operations must still be blocked, and how to prove those decisions remain accurate across changes, incidents, or recovery.
