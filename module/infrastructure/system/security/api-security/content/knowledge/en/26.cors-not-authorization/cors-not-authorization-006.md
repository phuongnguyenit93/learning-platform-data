# Testing Direct Origin Calls Bypassing the Browser

CORS (Cross-Origin Resource Sharing) is a mechanism that **browsers** use to decide whether JavaScript from one origin is allowed to read the response of a cross-origin request. CORS is neither a caller authentication mechanism nor an API authorization layer. Clients such as `curl`, Postman, mobile apps, or backend services can send HTTP requests directly to an API without enforcing the browser's same-origin/CORS policy.

Therefore, security testing must call the API directly to prove that the server authenticates the principal itself and enforces permissions on every function, object, and tenant. If an API is only "secure" when requests pass through a frontend or a browser from a familiar origin, callers can bypass the UI and call the endpoint directly. A CORS allowlist cannot prevent that.

This article focuses on testing APIs directly with HTTP clients, testing spoofed `Origin` headers, verifying authentication/authorization independently of browsers, and distinguishing CORS testing from CSRF testing. In API security design, every endpoint, object, and business flow must enforce policies on the server; the browser is only one of many client types.

## 1. Understanding the true limits of CORS

### 1.1. Browsers enforce CORS; APIs do not use CORS to identify callers

When JavaScript at `https://app.example.test` calls an API at `https://api.example.test`, the browser treats it as a cross-origin request. The browser may send an `OPTIONS` preflight, inspect response headers like `Access-Control-Allow-Origin`, and then decide whether to allow JavaScript to read the response.

A non-browser HTTP client does not apply those rules. For example:

~~~bash
curl -i "https://api.example.test/api/profile"
~~~

`curl` displays the HTTP response returned by the server even when the response has no `Access-Control-Allow-Origin`. Postman, mobile applications, scripts, backend services, and custom clients can call the API in the same way.

This means:

- CORS does not require clients to come from an approved frontend.
- CORS does not prove the caller is a signed-in user.
- CORS does not check whether the user has permission to read or modify a specific object.
- CORS does not stop a non-browser client from calling the endpoint directly.
- CORS does not replace rate limits, validation, auditing, or business rules.

If an endpoint needs to protect data, the server must require valid credentials and check permissions on every request, regardless of whether the request carries an `Origin`.

### 1.2. Missing Access-Control-Allow-Origin does not mean the server rejected the request

Suppose an unfamiliar website calls an API from a browser. For simple requests, the browser may send the request to the server, the server may execute the operation, and the browser simply prevents JavaScript from reading the response because the CORS check failed.

Therefore, "the browser reported a CORS error" does not prove the server never processed the request. For operations with side effects, inspect server-side data state and audit logs to see whether the request was executed.

For requests requiring preflight, if preflight fails, the browser generally does not send the actual request. Yet this remains solely browser behavior. A direct client can skip preflight and send the actual request if it knows the endpoint, method, headers, and payload.

### 1.3. Origin is not a credential

Browsers normally generate the `Origin` header automatically on relevant requests and JavaScript cannot arbitrarily set this header like an ordinary header. However, non-browser clients can send any value:

~~~http
GET /api/profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
~~~

A `curl` request can self-declare a valid frontend origin. Consequently, the server must never use `Origin` as proof that the request originated from that frontend or grant permissions based on this header.

Origin/Referer may be used as an auxiliary signal in certain CSRF defenses, provided it is combined with CSRF tokens and proper session mechanisms. Never use Origin in place of principal, token, scope, role, or object authorization.

## 2. Goals of direct-call testing

Direct testing aims to answer these questions:

1. Without a token/session, does the API reject requests requiring login?
2. Is a valid token lacking required scope/permission rejected?
3. Can User A read, update, or delete User B's object?
4. Can a principal belonging to tenant A access tenant B's data?
5. Can a user with read permission but without update permission call `PATCH` directly?
6. Does the API trust client-sent `Origin`, `X-User-ID`, `X-Tenant-ID`, or role headers?
7. Can an endpoint be called directly via an upstream/service address to bypass gateway policies?
8. Does omitting Origin or sending a spoofed Origin alter authorization decisions?
9. Can a single request cause side effects even when the browser forbids reading the response?
10. Do public endpoints truly return only public data and still enforce appropriate quotas/limits?

A solid test result must prove the server denies unauthorized actions at the API layer, not merely prove the browser cannot read the response.

## 3. Preparing the test environment and accounts

Run tests on local, development, or staging environments authorized for testing. Do not test against real customer data or production without an approved testing scope.

Minimum preparation:

| Component | Test data |
|---|---|
| User A | Authenticated user belonging to tenant A |
| User B | Another user with their own objects |
| User C | User belonging to tenant B |
| Role reader | Read-only permission |
| Role editor | Read and update permissions per policy |
| Role admin | Clearly scoped administrative privileges |
| Token lacking scope | Valid token missing required permission |
| Expired/revoked token | Used to verify authentication failure |
| Object A/B | Records with different owners or tenants |
| API base URL | Public API host or test origin |
| Upstream URL (if any) | Service address used strictly within authorized network path checks |

Create easily recognizable fixtures, such as order `ORDER-A-100` belonging to user A/tenant A and `ORDER-B-200` belonging to user B/tenant B. Use dummy data and values that do not cause unintended side effects.

Record the expected permission matrix before running tests. For example:

- User A can read and update `ORDER-A-100`.
- User A cannot read, update, or delete `ORDER-B-200`.
- User C cannot access tenant A objects without cross-tenant permissions.
- Reader can read permitted objects but cannot call update/delete.
- Admin holds privileges only within assigned scope; never platform-wide by default.

Do not reuse the same token across multiple roles during testing. Keep tokens in a secret store or terminal session environment variables; never commit tokens to repositories, take screenshots of them, or paste them into tickets/logs.

## 4. Calling the API directly with curl

`curl` is useful because it sends direct HTTP requests without applying browser CORS enforcement. It can verify response statuses, headers, bodies, and side effects.

### 4.1. Calling without Origin

Example authenticated endpoint:

~~~bash
curl -i "https://api.example.test/api/v1/orders/ORDER-A-100"
~~~

If the endpoint requires login, an unauthenticated request must be denied per the API contract, typically `401 Unauthorized`. Never return private data just because a request lacks Origin or comes from a "familiar" host.

Lacking an Origin header does not mean a request is malicious: mobile apps, server-to-server clients, and certain same-origin flows omit this header. The server must authenticate by endpoint credentials and policy, not require Origin as a form of login.

### 4.2. Calling with a valid token

~~~bash
curl -i "https://api.example.test/api/v1/orders/ORDER-A-100" -H "Authorization: Bearer $TOKEN_USER_A"
~~~

If User A has permission to read the object, the API may return `200 OK` and permitted data. This is a positive test case confirming legitimate flows still work.

Tokens must be issued by a trusted issuer with the right audience/client. Merely looking like a JWT string does not make a token valid. The server must check signature, issuer, audience, expiry, not-before, token type, and required claims per authentication config.

### 4.3. Calling with an allowlisted Origin

~~~bash
curl -i "https://api.example.test/api/v1/orders/ORDER-A-100" -H "Authorization: Bearer $TOKEN_USER_A" -H "Origin: https://app.example.test"
~~~

The server may return `Access-Control-Allow-Origin: https://app.example.test` because the origin is in the allowlist. Yet permission to read the object must still derive from the token and authorization policy.

### 4.4. Calling with a disallowed Origin

~~~bash
curl -i "https://api.example.test/api/v1/orders/ORDER-A-100" -H "Authorization: Bearer $TOKEN_USER_A" -H "Origin: https://attacker.example"
~~~

The response may lack `Access-Control-Allow-Origin`, yet `curl` still prints the status and body. If User A's token has permission to read the object, the API may return data to the direct client. That is not automatically an authorization bug: a bearer token is a credential allowing the client to call the API. The security questions are whether the token was leaked, what permissions the principal holds, and whether the API returns strictly scoped data.

If User A lacks permission on the object, the API must deny regardless of whether Origin is a legitimate frontend or an unfamiliar site.

### 4.5. Calling with a spoofed trusted frontend Origin

~~~bash
curl -i "https://api.example.test/api/v1/admin/users" -H "Origin: https://app.example.test"
~~~

Without an admin token, the request must still be denied. A valid Origin header must never turn a request into an admin request.

Similarly, sending `Origin: https://admin.example.test` must never grant an admin role. Origin pertains solely to CORS response policy; identity and permissions must come from verified credentials and server-side policy.

### 4.6. Do not use -k to bypass TLS during testing

Do not add `curl -k` or `--insecure` in normal tests. This flag disables certificate verification and can mask TLS or hostname configuration issues. If the test environment uses an internal CA, install the test CA or pass an appropriate CA bundle to verify TLS properly.

## 5. Testing missing, spoofed, and invalid Origins

Send the same request with multiple Origin variants to observe how CORS headers change while authorization remains constant.

| Case | Example | What to verify |
|---|---|---|
| Missing Origin | Omit header | Authn/authz still enforced |
| Allowed Origin | `https://app.example.test` | Only CORS headers granted per policy |
| Disallowed Origin | `https://attacker.example` | No CORS read permission granted |
| Spoofed frontend Origin | Send admin origin from curl | Does not elevate identity or permissions |
| Null Origin | `Origin: null` | Not trusted unless backed by a dedicated use case |
| Suffix-spoofed Origin | `https://app.example.test.attacker.invalid` | Exact allowlist rejects |
| Different scheme | `http://app.example.test` | Does not match registered HTTPS origin |
| Different port | `https://app.example.test:8443` | Does not match default origin if port unregistered |
| Multi-value/malformed | Repeated header or malformed syntax | Produces no ambiguous allow-origin |

For the same principal, object, and action, the authorization outcome must not change merely because the client changed Origin. CORS headers may vary; business status and side effects must follow authentication/authorization policy.

One exception to understand clearly: a system may inspect Origin/Referer as a CSRF defense layer for cookie sessions. In that case, an invalid Origin may cause a cookie-based request to be rejected under CSRF policy. That does not turn Origin into user identity. CSRF tests must run in a real browser with automatically sent cookies and corresponding CSRF tokens; `curl` spoofing Origin does not fully simulate browser behavior.

## 6. Testing authentication independently of CORS

Perform the same operation across different credential states:

| Credential | Expected result |
|---|---|
| No token/session | `401` on endpoints requiring authentication |
| Invalid signature or malformed token | `401` |
| Expired token | `401` |
| Token with wrong issuer/audience | `401` |
| Revoked token or invalidated session | Denied per revocation/session policy |
| Valid token, active principal | Proceed to authorization checks |
| Revoked API key | Denied, regardless of Origin |
| Service credential with wrong audience | Service-to-service request denied |

Do not test `401` on just a single endpoint. Check route aliases, legacy versions, bulk/export endpoints, file downloads, and admin APIs. A separate filter chain or route may omit authentication that the main endpoint enforces.

For stateless JWT APIs, an issued token may remain valid until expiry if no revocation/introspection/versioning mechanism exists. Tests must reflect the actual revocation design rather than assuming every JWT becomes invalid immediately on logout.

## 7. Testing function authorization

An authenticated principal does not automatically hold all permissions. Call each method directly to verify function permissions:

~~~http
GET /api/v1/orders/ORDER-A-100
Authorization: Bearer <reader-token>
~~~

~~~http
PATCH /api/v1/orders/ORDER-A-100
Authorization: Bearer <reader-token>
Content-Type: application/json

{"status":"CANCELLED"}
~~~

A reader may be allowed to GET but not PATCH. If an API only hides the Cancel button on the frontend without checking permissions on the PATCH endpoint, users can call it directly and modify data.

Test at least:

- Reader calling GET, POST, PATCH, DELETE per permission.
- Regular user calling admin endpoints.
- Tenant A admin calling tenant B administration.
- Read-only API key calling data-modifying endpoints.
- Service account with only `orders:read` scope calling `orders:write` endpoints.
- Method overrides or route aliases not bypassing permissions.
- Batch endpoints not skipping permission checks per item.

`403 Forbidden` is generally appropriate when the principal is authenticated but lacks permission. Some APIs return `404` to hide the existence of out-of-scope objects; follow a consistent policy and avoid leaking data across different responses.

## 8. Testing object authorization and BOLA

BOLA (Broken Object Level Authorization) occurs when an API authenticates the caller but fails to verify permissions on the requested object ID.

Suppose User A has a valid token and knows User B's order ID. Try:

~~~bash
curl -i "https://api.example.test/api/v1/orders/ORDER-B-200" -H "Authorization: Bearer $TOKEN_USER_A"
~~~

The expected result is that the API does not return order B's contents. Depending on policy, the response may be `403` or `404`.

Do not rely on hard-to-guess UUIDs. IDs can leak via emails, logs, URLs, exports, notifications, or other responses. Authorization must verify the relationship between principal and object on the server.

Check every operation:

- Read/detail: user A cannot view object B.
- Update: user A cannot modify fields of object B.
- Delete: user A cannot delete object B.
- Download/export: user A cannot fetch files or exports of object B.
- Search/list: results contain no out-of-scope objects.
- Bulk: every object in the batch is individually authorized.
- Nested resources: parent ID and child ID must both belong to the valid scope.

For updates, constrain tenant/owner within the query or write statement to prevent inconsistent check-then-write bugs. Never check objects only at the controller while skipping checks in services, repositories, or background jobs.

## 9. Testing tenant isolation

In multi-tenant systems, try using a tenant A token while sending tenant B's ID or selector.

Example:

~~~http
GET /api/tenants/TENANT-B/orders/ORDER-B-200 HTTP/1.1
Authorization: Bearer <token-user-a>
X-Tenant-ID: TENANT-B
~~~

If User A belongs only to tenant A, the API must deny. `X-Tenant-ID`, query parameters, path variables, or tenant IDs in JSON are all client-supplied selectors; the server must verify membership before constructing a trusted tenant context.

Verify:

- Changing `X-Tenant-ID` from A to B.
- Changing tenant ID in path/query/body.
- Sending header and path simultaneously containing two different tenants.
- Using B's object ID with tenant selector A.
- Calling export/search/bulk with tenant B.
- Accessing cache keys, file IDs, or background jobs of tenant B.
- Using tenant A's admin role to operate on tenant B.

Never let the frontend determine tenant scope. A CORS allowlist does not determine tenant either. Tenant context must be created and verified server-side based on principal, membership, and policy.

## 10. Testing client-declared headers and payload fields

An API can inadvertently trust headers or fields the frontend is expected to send faithfully. Try modifying or adding:

| Header/field | Spoofed value | What to verify |
|---|---|---|
| `Origin` | Trusted frontend/admin origin | Grants no identity or permission |
| `X-User-ID` | Admin user ID | Server does not override authenticated principal |
| `X-Role` | `ADMIN` | No privilege escalation via header |
| `X-Tenant-ID` | Another tenant | Membership must be verified |
| `X-Forwarded-For` | Spoofed trusted IP | Trust header only from configured proxies |
| `X-Forwarded-Host` | Internal or spoofed host | Does not alter authority/routing outside policy |
| Body `userId`/`ownerId` | Another person's ID | No mass assignment changing owner |
| Body `tenantId` | Another tenant | Tenant comes from verified context |
| Body `isAdmin`/`role` | `true` or `ADMIN` | Privileged fields must not be bound directly |

Not every header must be ignored. Reverse proxies may add trusted forwarded headers. However, the application must trust only proxies inside the trust boundary, strip client-sent values, and overwrite them with verified metadata. Never let clients call upstream directly and declare internal headers if the network does not enforce that boundary.

## 11. CORS tests and authorization tests are two separate suites

Both are required because they answer different questions.

| Test | Suitable tool | Question |
|---|---|---|
| CORS allowlist | Real browser | Which origin's JavaScript may read the response? |
| Preflight | Browser or HTTP client to observe OPTIONS responses | Which methods/headers are permitted by the browser? |
| Direct API call | curl/Postman/HTTP client | Does the server require credentials and authorize properly? |
| Origin spoofing | curl/Postman | Does a spoofed Origin header elevate permissions? |
| BOLA | Direct API calls with multiple tokens/objects | Can a principal access out-of-scope objects? |
| Tenant isolation | Direct API calls with cross-tenant selectors/objects | Does the server preserve tenant context? |
| CSRF | Real browser with cookie session | Can another website trigger side effects via automatic cookies? |
| Gateway bypass | Test from an authorized network segment | Can upstream be accessed directly to bypass gateway policy? |

### 11.1. CORS tests in a browser

Build a test page on an allowlisted origin and another on a disallowed origin. Call the API using `fetch` and observe:

- Are preflight responses returned accurately?
- Does the browser let JavaScript read the response?
- Are credentials/cookies sent according to fetch mode and cookie policy?
- Do `Vary: Origin` and caching behave properly?
- Are responses from disallowed origins blocked from reading by the browser?

Browser tests should use DevTools Network/Console to verify whether requests were sent and at which step responses were blocked. Do not rely solely on generic error messages.

### 11.2. Direct API tests with curl

Using the same endpoint and token, run variants:

1. Omit Origin.
2. Send valid Origin.
3. Send invalid Origin.
4. Send spoofed frontend/admin Origin.
5. Omit token.
6. Swap token for another user.
7. Swap object ID and tenant selector.
8. Call data-modifying methods directly.

Compare status, body, response headers, and side effects. For the same principal/object/action, the authorization decision must remain consistent. CORS headers may change by Origin, yet must never grant data or function permissions.

### 11.3. CSRF tests in a browser

If the API uses cookies/sessions, set up a page on another origin in a test environment to attempt state-changing requests. Verify SameSite, CSRF tokens, Origin/Referer policies, and data state after the request.

Do not conclude "CSRF is safe" merely because `curl` without cookies gets `401`. In a browser, cookies can be sent automatically. Also do not conclude "CSRF is safe" merely because JavaScript cannot read the response; the operation may still have occurred.

## 12. Testing direct upstream calls that bypass the gateway

In some architectures, an API gateway enforces authentication, rate limiting, request validation, or policy checks. If upstream services remain reachable from external networks or untrusted clients, callers can bypass the gateway.

This is a network exposure and trust boundary check, distinct from browser CORS origins.

If the architecture requires all traffic to go through the gateway, verify:

- Upstream services have no unintended public ingress.
- Security groups, firewalls, Kubernetes NetworkPolicy, or service mesh allow only approved gateways/identities.
- Services authenticate workload identities or inter-service credentials.
- Never trust `X-Authenticated-User`, `X-Role`, or internal headers if requests can arrive directly from clients.
- The gateway is not the sole place enforcing object/tenant authorization if services can be called from multiple paths.
- Direct routes, alternate hostnames, load balancers, and management ports do not create bypass paths.

Tests may be run from an approved testing network segment to confirm upstream is blocked. Do not scan IP ranges or probe infrastructure outside your assigned scope. Where direct upstream calls are allowed for service-to-service traffic, verify workload authentication and authorization at the target service.

## 13. Evaluating responses and side effects

When calling directly, do not inspect only the status code. Check:

- Does the response body contain sensitive fields or out-of-scope data?
- Do headers leak server info, internal hostnames, debug details, or tokens?
- Did a denied request create a record, send an email, process a payment, or enqueue a job?
- Do retries create duplicate side effects?
- Do audit logs record the exact principal, tenant, action, and outcome?
- Do error messages reveal whether an object exists?
- Do rate limits and quotas still enforce when clients bypass the browser?

For state-changing requests, check post-test state in the database/test fixture or via an authorized admin API. A `403` response where the side effect still occurred remains a critical bug. Conversely, a `200` response is not necessarily a bug if the endpoint is public by design and returns only public data; evaluate against the contract.

## 14. Automating tests in CI

Integration tests can run directly against a test API server without depending on a browser:

- Missing/invalid/expired tokens.
- Valid tokens lacking required scopes.
- User A accessing object B.
- Tenant A sending tenant B selectors/objects.
- Spoofed Origin headers.
- Spoofed role/user/tenant headers.
- Reader invoking write operations.
- Direct upstream blocked or requiring workload identity.
- Denied requests producing no side effects.
- Public endpoints still enforcing quotas and data limits.

Example Spring MockMvc test verifying service authorization at the application layer:

~~~java
@Test
void readerCannotCancelOrder() throws Exception {
    mockMvc.perform(patch("/api/v1/orders/{id}", orderId)
            .with(jwt().authorities(
                    new SimpleGrantedAuthority("orders:read")))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"status":"CANCELLED"}
                """))
        .andExpect(status().isForbidden());
}
~~~

This test verifies policy in the application security chain; it does not replace integration tests across the gateway, HTTP server, TLS, CORS, or browser. Add tests calling the API with a real HTTP client to catch configuration drift between mocks and deployments.

Do not use tests that only assert `Access-Control-Allow-Origin` to conclude authorization is correct. Maintain separate authn/authz tests and browser CORS tests.

## 15. Interpreting results and common pitfalls

| Observed result | Correct conclusion | Incorrect conclusion to avoid |
|---|---|---|
| curl reads body despite missing ACAO | curl does not enforce CORS | "CORS was bypassed so the API definitely has a bug" |
| Browser reports CORS error | Browser did not expose response to JavaScript | "The server definitely did not process the request" |
| Spoofed Origin is reflected | CORS allowlist may be reflecting unsafely | "The Origin header authenticated the user" |
| Unauthenticated request returns private data | Authentication/access control may be missing | "Just adding CORS will fix it" |
| User A reads object B | Likely BOLA/object authorization failure | "Switching to UUIDs is enough protection" |
| Upstream returns data when called directly | Possible gateway bypass or misexposed internal service | "CORS is misconfigured" |
| Unknown Origin lacks ACAO yet request creates transaction | Check CSRF and side effects | "Browser CORS blocked the operation" |
| Valid token accesses API via curl | Normal behavior of bearer credentials | "The API should only accept requests from browsers" |

Never require every API to reject requests without an Origin header. Doing so can break mobile apps, server-to-server calls, and legitimate automation, while malicious clients can still spoof Origin. Protect by credentials, permissions, objects, and network trust boundaries.

## 16. Test reporting

A finding should clearly document:

- Endpoint, method, version, and environment.
- Timestamp, request ID, and test case.
- Test principal/client/tenant, omitting real tokens.
- Origin sent in the request (if any).
- Credential state: absent, invalid, expired, or valid.
- Target object/tenant and expected permissions.
- Minimal reproduction request with secrets redacted.
- Redacted status, response headers, and body.
- Observed side effects.
- Expected behavior, actual behavior, and impact.
- Browser evidence if the finding involves CORS/CSRF.
- Direct HTTP client evidence if the finding involves authn/authz.

Classify findings accurately: CORS misconfiguration, missing authentication, broken function authorization, BOLA, tenant isolation failure, CSRF, gateway bypass, or information disclosure. Avoid lumping everything under "CORS vulnerability" because remediations differ.

## 17. Pre-release test matrix

| Group | Request | Expected result |
|---|---|---|
| Direct unauthenticated | Call private endpoint without token, without Origin | `401`; no data leak and no side effects |
| Fake trusted Origin | Send valid frontend Origin without token | Still `401` |
| Unknown Origin | Valid token with unfamiliar Origin | Authorization per principal; no CORS read permission granted |
| Missing Origin | Valid token, no Origin | Permissions based on credentials and policy, never auto-elevated/lowered |
| Invalid credential | Invalid/expired/wrong-audience token | `401` |
| Missing permission | Valid token lacking scope | `403` or equivalent policy |
| Object access | User A fetches object B | Cannot read/update/delete object B |
| Tenant tampering | User A changes tenant selector to B | Denied per tenant policy |
| Role/header tampering | Send X-Role=ADMIN or another X-User-ID | Does not alter principal or role |
| Method tampering | Reader calls PATCH/DELETE | Denied |
| Bulk access | Batch containing objects from multiple users/tenants | Authorize each item, process no unauthorized items |
| CSRF | Browser sends cross-site cookies to state-changing endpoint | CSRF defense blocks unauthorized operation |
| Preflight | Browser calls method/header requiring preflight | Only approved origins/methods/headers pass |
| Gateway bypass | Call upstream directly from unauthorized network | Connection blocked or service requires workload identity |
| Side effects | Denied request | Creates/updates/deletes/dispatches no unintended transactions |
| Audit | Succeeded/failed requests | Accurately logs principal, action, object, tenant, and outcome; no secrets logged |

## 18. Testing completion checklist

- [ ] Called the API directly using an HTTP client that does not enforce CORS.
- [ ] Tested requests without Origin and with valid/invalid/spoofed Origins.
- [ ] Verified Origin is not used as identity or to grant permissions.
- [ ] Private endpoints reject requests lacking valid credentials.
- [ ] Tokens are verified for issuer, audience, expiry, and status per policy.
- [ ] Function authorization is tested for every method/operation.
- [ ] Object authorization is tested across read, update, delete, download, search, and bulk.
- [ ] Tenant context is verified server-side; headers/body/path cannot switch tenants arbitrarily.
- [ ] Client-declared user/role/forwarded headers cannot escalate privileges.
- [ ] Rejected requests produce no side effects.
- [ ] CSRF is tested separately in a browser with cookie sessions.
- [ ] CORS/preflight is tested separately in a real browser.
- [ ] Where the gateway is a trust boundary, upstream is not exposed outside policy.
- [ ] Audit logs contain sufficient detail without recording tokens/cookies/secrets.
- [ ] Findings clearly distinguish CORS, CSRF, authentication, authorization, BOLA, and gateway bypass.

CORS only controls whether a browser allows JavaScript to read cross-origin responses. A direct HTTP client can call the API and set any Origin header; therefore, the server must authenticate credentials and enforce permissions for every function, object, tenant, and side effect. Testing with curl/Postman proves server-side protections operate independently of browsers, while browser tests remain essential to verify CORS and CSRF. Both test suites complement each other and neither replaces the other.
