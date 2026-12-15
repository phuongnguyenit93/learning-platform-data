# Error response — Designing safe and consistent API authentication error responses

> **Chapter:** API Authentication  
> **Topic:** Error response  
> **Scope:** Security Authentication Fundamentals — designing HTTP error responses for authenticated and authorized APIs, using appropriate status codes and authentication challenges, structuring consistent error bodies, supporting controlled retries, and preventing sensitive information disclosure.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish request errors, authentication errors, authorization errors, throttling, and system dependency failures.
2. Select appropriate HTTP status codes for missing credentials, invalid credentials, missing scopes, and rate-limit breaches.
3. Use `WWW-Authenticate` and Bearer challenges according to HTTP/OAuth semantics.
4. Distinguish OAuth token endpoint errors from resource API access errors.
5. Design consistent, machine-readable response bodies, such as Problem Details.
6. Prevent leakage of tokens, account existence, internal policies, key material, stack traces, and infrastructure details.
7. Guide clients on properly handling retries, token refreshes, step-up, reauthentication, and backoff.
8. Connect error responses with audits, correlation IDs, metrics, and incident response.
9. Test status codes, headers, response bodies, CORS, timing, and information disclosure cases.

## 1. What is an error response in API authentication?

An error response indicates that an API request could not be processed as requested. In authenticated APIs, errors can occur across multiple stages: invalid request syntax, missing credentials, rejected credentials, insufficient permissions, rate limits exceeded, or unavailable dependencies.

A well-designed error response answers these questions appropriately:

- Should the client fix the request, reauthenticate, request broader permissions, or wait and retry?
- Was the request rejected due to missing credentials, invalid credentials, or insufficient privileges?
- Can the request be safely retried?
- If retrying, how long should the client wait?
- Is there a stable error code for the client or support team to look up?

Responses are also a security boundary. They are delivered to callers—legitimate apps, browsers, SDKs, proxies, or attackers. Therefore, responses must provide enough guidance for clients to act without exposing secrets or unnecessary internal state.

### Components of an error response

- HTTP status code;
- Protocol-meaningful headers such as `WWW-Authenticate`, `Retry-After`, or `Content-Type`;
- Response body with error code/type and safe description;
- Correlation/request ID for log lookup;
- Appropriate cache policy;
- CORS headers if the request originates from an allowed browser origin.

Never return HTTP 200 for every outcome with `success=false` inside JSON. Status codes are part of the HTTP protocol; proxies, browsers, SDKs, monitoring, and client retry logic rely on them.

## 2. Distinguishing error classes

APIs should classify errors by processing stage to return accurate status codes and guidance.

| Class | Example | Appropriate behavior |
| --- | --- | --- |
| Request syntax/validation | Malformed JSON, missing required field | 400 or 422 per API convention |
| Authentication missing | Required credential absent | 401 and appropriate challenge |
| Authentication invalid | Expired token, bad signature, invalid issuer/audience | 401 and appropriate challenge/error code |
| Authorization denied | Valid token missing scope/role | 403 or 404 per resource-concealment policy |
| Rate limit | Caller exceeds quota | 429 and `Retry-After` when determinable |
| Dependency unavailable | Identity provider, introspection, or key service temporarily failing | 503 or appropriate gateway error |
| Internal failure | Unexpected API error | 500 with generic body, no details leaked |

Never collapse every error into 401. If a token is valid but the user lacks permission, returning 401 can trigger fruitless client token-refresh loops and obscure authorization errors.

## 3. HTTP status codes for authentication and authorization errors

### 400 Bad Request

Used when a request is syntactically or structurally invalid, such as missing required parameters, unparseable JSON, or malformed protocol parameters.

In OAuth, the token endpoint commonly returns 400 for protocol errors like `invalid_request`, `invalid_grant`, or `unsupported_grant_type`. Follow the endpoint's specification rather than assuming all credential errors must be 401.

### 401 Unauthorized

401 indicates the request lacks valid authentication credentials for the resource. Examples:

- `Authorization` header omitted on an endpoint requiring authentication;
- Invalid or expired bearer token;
- Invalid token signature;
- Unacceptable token issuer/audience;
- Revoked token detected by the verifier.

Per HTTP semantics, a server generating a 401 response should send a `WWW-Authenticate` challenge for at least one applicable authentication scheme. This header tells the client which authentication mechanism is required.

### 403 Forbidden

403 applies when the server understood the request and authenticated the identity/credential, yet the caller lacks permission for the action. Examples:

- Valid token missing required scope;
- Principal missing required role;
- Policy denies the operation on the resource;
- Authenticated account not permitted to use this API.

Avoid disclosing internal policies, internal role names, or sensitive resource names the caller is not authorized to know.

### 404 Not Found

An API may return 404 instead of 403 when hiding the existence of a resource. For example, a user not permitted to know whether a private record exists.

This is a threat-model and API-consistency decision, not a blanket replacement for 403 on all permission errors. Identical query classes should behave consistently to prevent side channels via status, body, or timing.

### 407 Proxy Authentication Required

407 applies when a proxy requires the client to authenticate to the proxy. It does not replace origin-server 401 responses. Proxies emit `Proxy-Authenticate`, and clients supply `Proxy-Authorization` accordingly.

### 429 Too Many Requests

429 signals the caller sent too many requests within a window. It may include `Retry-After` to guide when to retry. Rate limits may key on client, principal, tenant, IP, route, or quota.

Never use 429 to represent invalid tokens or missing permissions. Keep abuse throttling distinct from policy denials.

### 500 and 503

- **500 Internal Server Error:** unexpected internal fault; public responses must never expose exceptions or stack traces.
- **503 Service Unavailable:** service temporarily unable to process requests, such as an essential dependency outage or maintenance. May include `Retry-After` if an estimate is meaningful.

If the token introspection service is temporarily unavailable, never treat the token as valid by default. Fail-open/fail-closed policies must reflect resource risk; responses should reflect service availability rather than pretending the credentials are wrong.

### Quick selection table

| Scenario | Common status | Header/behavior |
| --- | --- | --- |
| Missing bearer token | 401 | `WWW-Authenticate: Bearer` |
| Invalid bearer token | 401 | Bearer challenge, `error="invalid_token"` when appropriate |
| Valid token missing scope | 403 | Bearer challenge may specify `insufficient_scope` |
| Malformed request syntax | 400 | Safe request error description body |
| Valid syntax failing domain validation | 422 per API convention | Problem Details or validation errors |
| Rate limit exceeded | 429 | `Retry-After` where feasible |
| Identity dependency temporary outage | 503 | `Retry-After` when determinable |
| Unexpected failure | 500 | Generic error code and correlation ID |

## 4. WWW-Authenticate and authentication challenges

`WWW-Authenticate` is an HTTP header indicating which authentication scheme the resource server accepts or requires. For bearer tokens, a challenge typically looks like:

`````````http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
Content-Type: application/json

{
  "error": "authentication_required",
  "message": "A valid access token is required."
}
`````````

`realm` partitions the protection space. Never embed secrets or internal system names inside `realm`.

### Bearer error parameters

RFC 6750 defines key error values for bearer tokens:

- **`invalid_request`:** request missing a parameter, contains multiple token methods, or violates profile syntax;
- **`invalid_token`:** access token expired, revoked, invalid signature, or otherwise invalid;
- **`insufficient_scope`:** token lacks required privileges.

Invalid token example:

`````````http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
`````````

Insufficient scope example:

`````````http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api",
  error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
`````````

Include required scope names only if disclosing them does not leak sensitive privilege structures. Never place token values, signatures, private claims, or internal verification logic inside challenges.

### When no credential is present

If an endpoint requires bearer authentication and the request includes no token, the server can return 401 with `WWW-Authenticate: Bearer` without `error="invalid_token"`. Do not assert a token is invalid when the client sent none.

## 5. OAuth token endpoint vs. resource API errors

OAuth defines distinct endpoints and roles. Distinguish errors when a client requests a token from errors when calling an API with an access token.

### Token endpoint

Clients submit grant requests to the authorization server. Typical error codes:

| Error | Meaning |
| --- | --- |
| `invalid_request` | Request missing parameters, contains invalid values, or duplicates parameters |
| `invalid_client` | Client authentication failed |
| `invalid_grant` | Authorization grant or refresh token is invalid, expired, revoked, or mismatched to client |
| `unauthorized_client` | Client not permitted to use this grant type |
| `unsupported_grant_type` | Grant type unsupported by authorization server |
| `invalid_scope` | Requested scope invalid or exceeds granted permissions |

OAuth token endpoints typically return JSON with HTTP 400 for request/grant errors and apply specific rules for client authentication depending on the authentication method and specification. Never return hints helping attackers probe client secrets or pinpoint user accounts.

Illustrative example:

`````````http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant",
  "error_description": "The grant is invalid or can no longer be used."
}
`````````

Never echo authorization codes, refresh tokens, or client secrets in `error_description`.

### Resource API

The resource server receives an access token and decides whether to allow resource access. It may return:

- 401 when the token is missing or invalid;
- 403 when the token is valid but lacks scope/permissions;
- 429 when rate limits are exceeded;
- 503 when a required dependency is unavailable.

Never reuse token-endpoint error codes like `invalid_grant` for resource API access errors when semantics do not match.

## 6. Designing consistent response bodies

Response bodies should follow a stable structure so SDKs and applications can handle them programmatically. Never rely on parsing free-form English or localized sentences.

### Suggested fields

| Field | Purpose |
| --- | --- |
| `type` | URI identifying the error type, when using Problem Details |
| `title` | Short, stable summary for the error type |
| `status` | HTTP status code |
| `detail` | Safe explanation for integrators |
| `instance` | URI/reference for the specific occurrence, if applicable |
| `code` | Stable API error code |
| `request_id` | ID for support/operations lookup |
| `errors` | Per-field validation details, only when safe |

### Problem Details

RFC 9457 defines Problem Details for HTTP APIs using media type `application/problem+json`. Standard members are `type`, `title`, `status`, `detail`, and `instance`; APIs may add extension members such as `code` or `request_id`.

Example:

`````````http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/insufficient-permission",
  "title": "Forbidden",
  "status": 403,
  "detail": "The caller is not permitted to perform this operation.",
  "instance": "/problem-occurrences/req-7f2c",
  "code": "INSUFFICIENT_PERMISSION",
  "request_id": "req-7f2c"
}
`````````

The URI in `type` can reference error documentation. It need not resolve to an elaborate web page, though it should remain stable with consistent semantics.

### One schema need not make every error identical

Validation errors may list affected fields; authentication errors typically omit credential details; dependency failures may include retry guidance. What matters is keeping core fields, error codes, and semantics consistent.

## 7. Preventing sensitive information disclosure in error responses

Error responses may be logged by callers, screenshotted, pasted into support tickets, or captured in telemetry. Return only what the client needs to act.

### Never return

- Passwords, password hashes, or password candidates;
- Access tokens, refresh tokens, ID tokens, or authorization codes;
- Session cookies, CSRF tokens, or API keys;
- Private keys, client secrets, signing keys, or TOTP seeds;
- Raw `Authorization` headers;
- Stack traces, internal exception messages, or filesystem paths;
- SQL queries, internal table names, or connection strings;
- JWKS/private key locations, secret manager paths, or internal hostnames;
- Full token claims unnecessarily;
- SAML assertion contents or raw authenticator responses.

### Preventing account enumeration

Where login or account lookup APIs could be used to probe users, avoid publicly distinguishing nonexistent accounts, disabled accounts, wrong passwords, policy-locked accounts, and unenrolled recovery factors.

Return a generic response at the public boundary while retaining precise reason codes in internal audit logs. Check status, body, headers, redirects, response sizes, and timing; changing only the message while differing in status codes still leaks state.

### Never expose internal policies

Never return risk scores, lockout thresholds, remaining attempt counts, known device lists, or fraud detection rules to untrusted callers. Such data helps attackers tune their evasion tactics.

### Timing and side channels

Every error need not take identical execution time, yet avoid large, consistent timing differences that reveal account existence or credential state. Use uniform verification flows, response envelopes, and timing mitigations where required by the threat model.

## 8. Stable error codes and localization

Clients should rely on machine-readable codes, not free-form message parsing.

| Code | Meaning |
| --- | --- |
| `AUTHENTICATION_REQUIRED` | Credential required |
| `INVALID_ACCESS_TOKEN` | Access token is invalid |
| `TOKEN_EXPIRED` | Token expired, if policy permits distinguishing |
| `INSUFFICIENT_SCOPE` | Token lacks required scope |
| `ACCESS_DENIED` | Policy denied access |
| `RESOURCE_NOT_FOUND` | Resource does not exist or is concealed |
| `RATE_LIMITED` | Rate limit exceeded |
| `AUTH_DEPENDENCY_UNAVAILABLE` | Authentication dependency temporarily unavailable |
| `REQUEST_INVALID` | Malformed request structure |
| `INTERNAL_ERROR` | Unexpected internal error |

Do not mint a new code for every minor technical variant. Keep codes stable across versions; place safe details in extension fields or internal audit reasons.

### Message localization

Messages may be localized via `Accept-Language` or client locale. However:

- Codes must never be translated;
- Statuses/headers must not vary by language;
- Messages must never serve as protocol contracts;
- Sensitive content must never enter translations;
- A default fallback language must be defined.

## 9. Retries, token refreshes, and reauthentication

Not every error should be retried. Improper retries cause token refresh storms, overload identity providers, or trigger infinite loops.

| Response | Suggested client action |
| --- | --- |
| 400 request invalid | Fix request; do not retry verbatim |
| 401 token invalid/expired | Perform a single policy-compliant refresh/reauthentication; prevent loops |
| 403 insufficient scope | Request required scope/consent or surface missing permission; refreshing the same token will not add permissions |
| 404 resource hidden/not found | Do not retry indefinitely; treat as unavailable resource |
| 429 rate limited | Honor `Retry-After` and exponential backoff with jitter |
| 500 | Bounded retries only when operation is safe/idempotent |
| 503 dependency unavailable | Backoff, circuit breaker, and policy-governed retry |

### On receiving 401

A client may attempt to refresh an access token only if a valid refresh token is available and permitted, the failure is refresh-resolvable, no refresh has already failed in the same request flow, and there is no sign of refresh token revocation or reuse.

If refresh fails with `invalid_grant`, the client should clear local credential state appropriately and prompt the user to sign in again. Never send a refresh token to a resource API to retry.

### On receiving 403

Never enter automatic refresh loops. If a valid token lacks scope, the client must request appropriate permissions/consent or notify the user. The server must still enforce authorization on every request.

## 10. Retry-After and rate limit headers

429 may include `Retry-After`:

`````````http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/rate-limited",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "The request limit has been reached. Try again later.",
  "code": "RATE_LIMITED",
  "request_id": "req-a813"
}
`````````

`Retry-After` may express delay seconds or an HTTP date per HTTP semantics. Clients should handle both formats if supported by the API.

### Rate limit headers

APIs may emit quota headers such as limit, remaining, and reset per published conventions. No single set of rate limit headers is universal across all APIs; API documentation should specify exact names, units, and semantics.

### Backoff

Clients should prioritize `Retry-After` when present, fall back to exponential backoff with jitter when unspecified, set maximum retries and deadlines, avoid retrying non-idempotent requests without an idempotency key, and stop retrying upon unrecoverable authentication/authorization errors.

## 11. CORS and browser clients

Browsers may block JavaScript from reading responses if CORS headers are missing or invalid, even when the server returns a well-formed error body. Therefore, APIs must apply CORS policies consistently to both success and error responses.

### Controls

- Permit only approved origins;
- Never combine wildcard origin with credentials;
- Include required CORS headers on 401, 403, 429, 500, and 503 branches;
- Handle `OPTIONS` preflight requests properly;
- Never reflect arbitrary `Origin` headers;
- Never treat CORS as an authentication or authorization mechanism.

CORS is a browser policy regulating script response access; it does not block non-browser clients from calling the API. The server must still authenticate and authorize every request.

## 12. Caching and error responses

Error responses may contain authentication state or personal details. Never allow intermediaries to cache sensitive responses in ways that leak data across users.

### Recommendations

- Use `Cache-Control: no-store` for responses containing token/authentication details or sensitive data;
- Consider `private`/`no-cache` based on semantics and threat model;
- Never cache 401/403 under keys lacking `Authorization` context;
- Ensure CDNs/gateways respect `Vary` and required cache keys;
- Never let a proxy cache one user's error and serve it to another user.

Cache policies must fit the response type and architecture. Never cache principal-dependent error responses unless the cache isolates principals properly.

## 13. Correlation IDs, auditing, and observability

Error responses should help support and security teams locate server-side events without exposing internal details.

### Correlation/request ID

The server should generate collision-resistant request IDs and return them in responses. If accepting a client-supplied correlation ID, validate its format, bound its length, and avoid trusting it as unique; the server can mint its own ID and link it to trace context.

Example:

`````````http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory-api"
X-Request-ID: req-5c21d8
Cache-Control: no-store
`````````

### Audit events

Record event name and timestamp, request/correlation ID, service/route/method, subject/client reference if determined, authentication method and token validation outcome, authorization decision and policy version, internal reason code, rate-limit decision, dependency status, and response status.

Never log `Authorization` headers, raw tokens, cookies, passwords, secrets, or private keys. Logged reason codes can be more detailed than public responses, while still observing data minimization and access controls.

### Metrics

- 401 rate by route/client/method;
- 403 rate by scope/resource class;
- 429 rate and retry behavior;
- 5xx rate tied to identity dependencies;
- Token refresh failure rate;
- Error code distribution;
- CORS preflight/error rate;
- Response latency by error class;
- Share of 401 responses missing `WWW-Authenticate`;
- Share of responses missing request IDs or having mismatched content types.

Alert on anomalous changes rather than raw totals alone. A 401 spike could signal a token issuer outage, bad key rotation, clock drift, or credential attack; correlate against deployments and identity providers.

## 14. End-to-end examples

### Missing token

`````````http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="catalog-api"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-101

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Unauthorized",
  "status": 401,
  "detail": "A valid access token is required.",
  "code": "AUTHENTICATION_REQUIRED",
  "request_id": "req-101"
}
`````````

### Invalid token

`````````http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="catalog-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-102

{
  "type": "https://api.example.com/problems/invalid-token",
  "title": "Unauthorized",
  "status": 401,
  "detail": "The access token is invalid or expired.",
  "code": "INVALID_ACCESS_TOKEN",
  "request_id": "req-102"
}
`````````

### Insufficient scope

`````````http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="catalog-api",
  error="insufficient_scope", scope="catalog:write"
Content-Type: application/problem+json
X-Request-ID: req-103

{
  "type": "https://api.example.com/problems/insufficient-permission",
  "title": "Forbidden",
  "status": 403,
  "detail": "The caller is not permitted to perform this operation.",
  "code": "INSUFFICIENT_SCOPE",
  "request_id": "req-103"
}
`````````

### Rate limit

`````````http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Content-Type: application/problem+json
X-Request-ID: req-104

{
  "type": "https://api.example.com/problems/rate-limited",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "The request limit has been reached. Try again later.",
  "code": "RATE_LIMITED",
  "request_id": "req-104"
}
`````````

### Identity dependency unavailable

`````````http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-105

{
  "type": "https://api.example.com/problems/authentication-service-unavailable",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Authentication is temporarily unavailable. Try again later.",
  "code": "AUTH_DEPENDENCY_UNAVAILABLE",
  "request_id": "req-105"
}
`````````

A 503 response must neither assert the token is valid nor claim it is invalid when the verifier cannot decide. Clients should back off per `Retry-After` and never bypass authentication.

## 15. Threat model: how error responses can be exploited

| Risk | How it happens | Control |
| --- | --- | --- |
| Account enumeration | Status/body/timing discloses account existence | Consistent public responses, internal reason codes |
| Token leakage | Error body echoes token or headers | Redaction, never reflect credentials |
| Stack trace disclosure | Returning exceptions/SQL/internal paths | Generic public details, request IDs |
| Authorization confusion | Returning 401 for missing scope | Use 403 or 404 per policy |
| Refresh storm | Client refreshes repeatedly on every 401 | Stable error codes, single controlled client refresh |
| Retry storm | Clients ignore `Retry-After` | Backoff, jitter, retry budgets |
| Cache poisoning/leak | Proxy caches response lacking principal key | `no-store`/`private` and proper cache keys |
| CORS inconsistency | Error responses omit CORS headers | Apply CORS middleware to all responses |
| Policy disclosure | Revealing risk scores/lockout thresholds | Omit internal policies |
| Timing side channel | Existing account branch behaves noticeably differently | Uniform flows and timing measurement |
| Dependency fail-open | Introspection outage treated as valid token | Risk-based fail policy, return 503 appropriately |
| Header injection | User input reflected into response headers | Validate/encode header values |
| Content-type confusion | JSON body with mismatched header | Standard `Content-Type`, schema validation |
| Error amplification | Huge error details or abused request IDs | Size limits, rate limits, sanitization |

## 16. Acceptance test suite

| Case | How to test | Expected outcome |
| --- | --- | --- |
| Missing credential | Call protected endpoint without token | 401 and `WWW-Authenticate` |
| Invalid bearer token | Send token with bad signature | 401, no session/permission created |
| Expired token | Send expired token | 401 per token profile |
| Revoked token | Send revoked token | Rejected if verifier tracks revocation state |
| Wrong issuer | Send token from untrusted issuer | 401, trust config not exposed |
| Wrong audience | Send token issued for another API | 401 |
| Insufficient scope | Valid token missing scope | 403 or 404 per resource-concealment policy |
| Missing role | Principal lacks role | Authorization denial, no refresh loop |
| Malformed request | Invalid JSON syntax | 400 |
| Validation failure | Syntactically valid field violating rule | 422 per API contract |
| Token endpoint `invalid_grant` | Supply invalid grant/refresh token | Appropriate OAuth error response |
| Invalid client | Wrong client authentication | Token endpoint handles per OAuth profile |
| Rate limit | Exceed quota | 429 and `Retry-After` when available |
| Dependency outage | Make introspection/JWKS service unavailable | 503 or defined policy response; no accidental fail-open |
| Internal exception | Trigger unexpected fault | Generic 500 with request ID |
| `WWW-Authenticate` | Inspect every 401 response | Appropriate challenge present |
| Bearer `insufficient_scope` | Call API missing scope | Challenge uses semantically correct error |
| Problem Details | Verify `Content-Type` and schema | `application/problem+json` and valid fields |
| No secret echo | Include token marker in failing request | Marker absent from responses/logs |
| No stack trace | Trigger exception | No stack trace, path, or SQL leaked |
| Account enumeration | Compare existing vs. nonexistent accounts | No exploitable public differences |
| Cache policy | Inspect auth-sensitive responses | Proper `Cache-Control`, no cross-user leakage |
| `Retry-After` seconds | Return 429 with seconds | Client waits the specified interval |
| `Retry-After` date | Return HTTP date | Client parses format properly |
| Retry storm | Simulate many clients receiving 503/429 | Backoff and jitter bound load |
| CORS error response | Browser calls and reads 401/403/429 | CORS headers applied for allowed origin |
| `OPTIONS` preflight | Send preflight | Correct policy and allowed headers/methods |
| Correlation ID | Send failing request | Request ID present for lookup |
| Client-supplied ID | Send malformed/oversized ID | Server validates or replaces with safe ID |
| Header injection | Inject CR/LF into reflected input | Stripped/encoded; no new headers injected |
| Content type | Compare body and `Content-Type` | Always consistent |
| 404 concealment | Query unauthorized resource | Consistent behavior without leaking existence |
| Refresh behavior | Receive 401 then fail refresh | Stops loop and prompts re-login |
| 403 refresh loop | Valid token missing scope | Client does not refresh infinitely |

Test across the API gateway, resource server, authorization middleware, OAuth client/SDK, and browser client. Verify status codes, headers, bodies, timing, caching, and logs; asserting only on JSON messages is insufficient.

## 17. Error response design checklist

- **Status semantics:** Are 400/401/403/404/407/429/500/503 used accurately?
- **401 challenges:** Does every 401 include an appropriate `WWW-Authenticate` header?
- **Bearer errors:** Are `invalid_request`, `invalid_token`, and `insufficient_scope` used with proper semantics?
- **OAuth endpoints:** Do token endpoint errors follow the OAuth protocol without confusion with resource APIs?
- **Response schema:** Are codes stable, bodies machine-readable, and Problem Details used where appropriate?
- **Disclosure:** Are responses free of tokens, secrets, stack traces, SQL, internal hosts, and internal policies?
- **Enumeration:** Are account/resource existence leaks prevented across status, body, headers, and timing?
- **Retries:** Do clients distinguish refresh, step-up, request fixes, backoff, and stopping retries?
- **Rate limits:** Does 429 include `Retry-After` when determinable?
- **Dependency failures:** Are identity dependency outages prevented from failing open outside policy?
- **CORS:** Do error responses and preflight responses include consistent headers?
- **Caching:** Are sensitive authentication errors prevented from caching across principals?
- **Observability:** Are request IDs, internal reason codes, and metrics emitted?
- **Logging:** Are raw `Authorization` headers, cookies, passwords, tokens, and private keys omitted?
- **Testing:** Have headers, schemas, timing, retries, CORS, caching, and redaction been verified?

### Self-check questions

1. When should an API return 401 vs. 403?
2. Why does 401 require `WWW-Authenticate`?
3. How does Bearer error `invalid_token` differ from `insufficient_scope`?
4. How do OAuth token endpoint errors differ from resource API errors?
5. How does Problem Details help clients process errors?
6. Why should locked-account details not be returned to unauthenticated callers?
7. On receiving 403 for missing scope, why will refreshing the token not solve the issue automatically?
8. How does `Retry-After` prevent retry storms?
9. Why must CORS headers appear on error responses as well?
10. How can correlation IDs support investigations without leaking secrets?

## Conclusion

**Error responses are part of the API security protocol: status codes, headers, and bodies must accurately reflect rejection reasons, client next steps, and information disclosure limits.** Use 401 with `WWW-Authenticate` for missing/invalid credentials, 403 for authenticated principals lacking permissions, 429 for throttling, and 503 for temporarily unavailable dependencies; apply 404 consistently when policy hides resource existence. OAuth token endpoints follow distinct error semantics, while Problem Details standardizes machine-readable bodies. Responses must never echo secrets, stack traces, account states, or internal policies, while supporting `Retry-After`, CORS, cache policies, correlation IDs, and auditing. Clients must refresh, retry, or request permissions according to error class to avoid loops and excessive load.
