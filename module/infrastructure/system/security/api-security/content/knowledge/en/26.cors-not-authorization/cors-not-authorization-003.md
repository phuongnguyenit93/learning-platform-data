# Do Not Use Origin as the Sole Identity

In the **CORS Does Not Replace Authorization** chapter of the `SECURITY_API_SECURITY` module, the `Origin` header only indicates the origin that a browser attaches to a request in a web context. It does not prove who the user is, which tenant the request belongs to, what permissions the client holds, or whether the request was even sent by a real browser. An API that uses `Origin` as its sole identity can be called directly by HTTP clients that fabricate the header, exploited via requests that do not require reading the response, or bypassed when the header is absent or carries the value `null`.

CORS (Cross-Origin Resource Sharing) is the mechanism by which a browser decides which origin's JavaScript is allowed to read a cross-origin response. CORS is neither a caller authentication mechanism nor an authorization rule on endpoints, objects, or data fields. The API must still authenticate the principal and verify permissions and tenant scope on every request. With cookies/sessions, CSRF protection is also required because the browser may automatically send credentials in a request initiated by a malicious page.

## 1. What is Origin and what does it tell you?

A web origin is defined by the tuple of **scheme, host, and port**. For example:

| URL | Origin |
|---|---|
| `https://app.example.com/dashboard` | `https://app.example.com` |
| `https://app.example.com:443/settings` | `https://app.example.com` (default port for HTTPS) |
| `http://app.example.com` | `http://app.example.com` |
| `https://api.example.com` | `https://api.example.com` |
| `https://app.example.com:8443` | `https://app.example.com:8443` |

Path, query, and fragment are not part of the origin. Two URLs with different paths but the same scheme, host, and port share the same origin. Conversely, differing in scheme, hostname, or port makes them cross-origin.

Origin differs from commonly confused concepts:

- **Site** is a concept used in certain browser mechanisms such as `SameSite` cookies; same-site does not mean same-origin.
- **Host** is only the hostname, excluding scheme and port.
- **Referer** may contain the source URL and is governed by Referrer Policy; it does not replace Origin or authentication.
- **User identity** is an identity verified by a session, token, certificate, or workload identity.
- **Client identity** is an application or workload verified by mechanisms such as OAuth client authentication or mTLS.

For example, `https://app.example.com` and `https://admin.example.com` are different origins even though they may be same-site. Do not infer that an origin is trusted merely because hostnames share a suffix or belong to the same organizational domain.

### 1.1. When do browsers send Origin?

Browsers typically send `Origin` on cross-origin requests and on certain same-origin requests depending on the method/context. This header is managed by the browser; ordinary JavaScript cannot freely set or overwrite `Origin` like a custom header. However, that restriction only limits scripts running inside a browser.

Tools such as `curl`, Postman, server-side scripts, bots, or custom programs can send any `Origin` value. A request can self-declare:

```http
POST /v1/transfers HTTP/1.1
Host: api.example.com
Origin: https://trusted-app.example.com
Content-Type: application/json
Authorization: Bearer <token>
```

The server cannot conclude that the request truly came from `trusted-app.example.com` solely from this header. A direct caller can forge the header, omit it, or substitute another origin.

### 1.2. Origin can be absent or `null`

Not every request has a normal origin:

- Some non-browser clients do not send `Origin`.
- Some same-origin requests or special contexts may lack the header under browser semantics.
- Sandboxed documents, `file:`, `data:` URLs, and certain opaque origins can serialize as `null`.
- A request may pass through a proxy or intermediary that alters headers if misconfigured.

`Origin: null` does not mean "no risk" or "anonymous user." It is a valid value in certain opaque-origin contexts, but generally should not be allowlisted for APIs holding sensitive data. If an API uses `Origin` to check browser source for CSRF, it must clearly define how absent, `null`, and malformed values are handled; never silently treat them as trusted.

## 2. What does CORS control?

CORS is a policy enforced by the browser. The server returns response headers to tell the browser which origin's JavaScript may read the response. CORS does not prevent a non-browser client from sending requests to the API.

For example, the server allows the frontend at `https://app.example.com` to read the response:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

If the response lacks matching CORS headers, the browser may block JavaScript from reading the response. That does not mean the server did not receive the request or execute side effects.

### 2.1. Simple requests can reach the server even when CORS blocks reading the response

Certain cross-origin requests do not require a preflight. The browser may send the request first, then inspect the response headers and block JavaScript from reading the body if CORS does not permit it.

For instance, a form on a malicious website can submit a POST request with a form content type to an endpoint if the endpoint accepts that request type. The browser may include matching cookies with the request. Even though the script cannot read the response, the server can still process the transaction if CSRF protection is absent.

Thus, "CORS blocks the response" is not equivalent to "CORS blocks the request." This is why CORS must never replace CSRF protection or authorization.

### 2.2. Preflight is not authorization

For certain requests, the browser sends an `OPTIONS` preflight first to ask the server whether the intended origin, method, and request headers are allowed:

```http
OPTIONS /v1/profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
```

The server may return:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
```

Preflight only tells the browser whether the intended request complies with CORS policy. It does not prove the user is signed in, does not verify `PATCH` permission on the specific profile, and does not replace authenticating the actual request. Preflight requests typically do not carry the actual request's credentials; hence the server should not treat preflight as a login session or an authorization grant.

The actual `PATCH` request must still pass authentication, function authorization, object authorization, validation, and CSRF controls if cookies/sessions are used.

### 2.3. CORS does not protect APIs from curl, backends, or mobile apps

Browsers enforce CORS; ordinary HTTP clients are not required to obey it. An attacker can call the API using a server-side script or HTTP tool without needing CORS response headers. Native mobile apps also do not rely on CORS the way browsers do.

If an endpoint only runs when `Origin` is in the allowlist, that is still insufficient to authenticate the caller. An attacker can set the exact header manually. The endpoint must have an independent authentication mechanism and principal-based authorization.

## 3. Why is Origin not an identity?

An identity must be bound to a subject that can be verified, revoked, scoped with least privilege, and audited. Origin does not satisfy any of those properties.

### 3.1. The header can be spoofed outside the browser

Browsers control `Origin` in requests initiated by web pages, but the server cannot tell whether a request came from a browser or an HTTP client solely from headers. Any client able to connect to the API can send:

```bash
curl https://api.example.com/v1/admin/users \
  -H "Origin: https://trusted-app.example.com" \
  -H "Authorization: Bearer <token>"
```

If the server permits the call because Origin matches without verifying the token and permissions, an attacker only needs to declare a trusted origin.

### 3.2. Origin identifies a web source, not a user

Thousands of users can access the same frontend origin. From `https://app.example.com`, the server does not know which user made the request, which tenant they belong to, their role, or whether their membership is still active.

Even when the origin is the official frontend, a regular user still must not call admin functions, read another tenant's data, or view internal fields. Authorization must be based on the authenticated principal and the operation/resource policy.

### 3.3. Origin does not identify an installed app or genuine client

A hostname can be accessed from any browser, suffer subdomain takeover, point to unmanaged hosting, or be compromised via XSS. An origin being in the allowlist does not prove the code running on it is safe.

In particular, allowlisting `*.example.com` as a whole can inadvertently trust user-created subdomains, preview deployments, marketing systems, or legacy services. If a subdomain is taken over, an attacker can run JavaScript under a trusted origin and read CORS-permitted responses.

### 3.4. Origin does not prove a request has not been replayed or forged

Origin has no nonce, signature, or replay protection. The same header value can appear across countless independent requests. Do not use Origin as proof for transactions, request signing, or webhook replay protection.

## 4. Authentication and authorization must be independent of CORS

Every endpoint needs its own policy. An API may allow only the official browser frontend to read responses, yet still must verify the caller and data permissions.

### 4.1. Authentication verifies the principal

Common mechanisms:

- Server-managed and protected session cookies.
- OAuth 2.0/OIDC access tokens with appropriate signature/introspection, issuer, audience, expiry, and scopes.
- mTLS or workload identity for service-to-service calls.
- API keys for controlled integrations, with owner, scope, rotation, and revocation.

Do not accept `userId`, `tenantId`, role, or permissions from `Origin`, query parameters, or the request body as proof of identity. These values must be derived from the verified principal/context or checked via policy.

### 4.2. Function authorization checks the action

After authentication, verify whether the principal is allowed to invoke the operation. For example, `GET /v1/profile` may require `profile:read`, while `PATCH /v1/profile` requires `profile:write`. An allowlisted origin does not grant a user additional scopes.

### 4.3. Object authorization checks the resource

A user with `orders:read` may still only read orders within their authorized scope. Queries must be bound to tenant/owner or policy relationships from the verified principal. Do not use the frontend origin as a substitute for owner checks.

### 4.4. Property authorization filters fields

Responses must return only fields the principal is allowed to view. CORS can let JavaScript read the entire response body if the origin is allowed; therefore, if the response contains sensitive fields, authorization or DTO bugs will cause cross-origin data leaks. CORS is not a field filter.

### 4.5. Examples of independent decisions

| Origin | Principal | Permission/resource | CORS | API decision |
|---|---|---|---|---|
| Trusted frontend | Authenticated User A | Read A's order | Browser allowed to read | Allowed if policy passes |
| Trusted frontend | Authenticated User A | Read tenant B's order | Browser allowed to read | Denied by object/tenant authorization |
| Trusted frontend | Regular user | Call admin mutation | Browser allowed to read | Denied by function authorization |
| Unknown website | Authenticated User A | Read A's data | Browser not allowed to read | API must still authenticate and decide; do not rely on CORS to replace policy |
| No Origin | Valid service token | Call granted service operation | CORS not applicable | Allowed if service authorization passes |
| Spoofed Origin via curl | No credentials | Read private data | CORS not enforced by client | Denied by authentication |

Note: "CORS does not allow the browser to read" does not necessarily mean the request never reached the server. API decisions in the table remain based on authentication/authorization and other controls.

## 5. CORS allowlists must validate origins strictly

If an API serves browser frontends, the CORS allowlist defines which origins may read responses via the browser. The allowlist should be small, explicit, and managed as security configuration.

### 5.1. Compare origin tuples, not substrings

Do not use checks such as:

```java
origin.contains("example.com")
origin.endsWith("example.com")
origin.startsWith("https://app.example.com")
```

Those checks can accept `https://evil-example.com`, `https://app.example.com.attacker.test`, or `https://app.example.com@attacker.test`. Compare parsed and canonicalized origins by the scheme, host, port tuple.

Example policy:

```text
Allowed origins:
  https://app.example.com
  https://admin.example.com
  https://partner.example.net

Not allowed:
  http://app.example.com
  https://app.example.com:8443
  https://evil-example.com
  https://app.example.com.attacker.test
  null
```

Scheme and port are part of the origin. If production only uses HTTPS, do not permit HTTP merely because the hostname is identical. Do not use wildcard ports or wildcard hosts without an assessed need.

### 5.2. Parse and canonicalize safely

When validating Origin server-side, parse the value according to origin grammar rather than ad-hoc regexes. Reject malformed values, multiple origins in a single header unless explicitly supported by the framework, userinfo, path, query, or fragment. Normalize hostnames/IDN under the same rules as the allowlist and compare the effective port.

For CORS, prefer configuring literal origins in the framework over manually reflecting headers. If a dynamic per-tenant allowlist is needed, load origins from verified server configuration, normalize upon saving, and perform exact matching at runtime. Do not let tenants add wildcards or arbitrary origins without an ownership verification process.

### 5.3. Be cautious with wildcard subdomains

Wildcards such as `https://*.example.com` can match preview subdomains, customer-hosted subdomains, or unmanaged subdomains. If a wildcard is genuinely required, define clear rules for label count, depth, port, and scheme; assess every subdomain that could be created by users or pipelines outside your control.

Prefer a list of specific hostnames. Remove origins from the allowlist when services are decommissioned or subdomains change ownership. DNS/domain ownership workflows must stay aligned with the CORS configuration lifecycle.

### 5.4. Do not reflect Origin arbitrarily

A dangerous pattern is reading `Origin` from the request and returning it verbatim in `Access-Control-Allow-Origin` without validation:

```java
response.setHeader("Access-Control-Allow-Origin", request.getHeader("Origin"));
response.setHeader("Access-Control-Allow-Credentials", "true");
```

Reflecting any origin lets an attacker-controlled website read responses for a cookie-logged-in user if the browser sends credentials and other CORS conditions are met. Only return the origin after an exact-match allowlist check. Do not treat `null` as a general trusted origin.

### 5.5. `Vary: Origin` when responses depend on Origin

If the server returns different `Access-Control-Allow-Origin` values depending on Origin, the response needs `Vary: Origin` so intermediate caches distinguish representations by request header. Without it, a CDN/proxy might cache a response bearing CORS headers for origin A and serve it to origin B.

`Vary: Origin` only handles cache variation; it does not validate origins or fix allowlist flaws. For responses containing personal data or depending on the principal, appropriate cache policies such as `Cache-Control: private` or `no-store` are still required depending on the use case.

## 6. CORS with credentials and cookies

When the browser sends cross-origin credentials, the policy must be stricter because the response may contain data bound to the user's session.

### 6.1. Do not use wildcards with credentials

If a response uses:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

the browser will not allow JavaScript to read the response for a credentialed CORS request. Do not try to work around this by reflecting any Origin. Return only a specific allowlisted origin and enable credentials only when genuinely needed.

Example response for an allowed origin:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

`Access-Control-Allow-Credentials: true` has the exact literal syntax `true`. Do not use a wildcard for `Access-Control-Allow-Origin` when allowing credentials.

### 6.2. Cross-site cookies need a dedicated policy

If the frontend and API are genuinely cross-site, cookies often require `SameSite=None; Secure` for browsers to send them in cross-site contexts, which increases the need for CSRF protection. Set `HttpOnly`, `Secure`, appropriate `SameSite`, and the narrowest possible domain/path. Do not scope cookies to the entire parent domain unnecessarily.

SameSite is a CSRF mitigation layer, not authorization. CORS does not replace CSRF tokens or request origin checks either. Browser privacy policies and third-party cookie restrictions can affect whether cookies are sent; do not rely on that behavior as a security boundary.

### 6.3. Allow only required headers and methods

Restrict `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` to the frontend contract. There is no need to allow every method/header if the client only uses `GET`, `POST`, `PATCH`, and specific headers.

`Access-Control-Allow-Methods` does not grant API permissions to users. It only tells the browser which methods may be used in cross-origin requests. The server must still validate method, route, principal, and permissions.

### 6.4. Expose response headers intentionally

Browser JavaScript can only read a default set of response headers. `Access-Control-Expose-Headers` opens additional headers to scripts. Expose only headers the client needs, such as `X-Request-Id` or `Content-Disposition` when justified. Do not expose headers containing internal topology, debug metadata, or credentials.

## 7. Origin checks can assist CSRF defense but do not replace identity

Origin can serve as a signal for the server to verify the browser source of state-changing requests. However, it is a CSRF defense layer, not authentication or authorization.

### 7.1. When should the server check Origin?

For cookie/session endpoints, Origin can be checked on state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) to accept only identified browser origins. If Origin is absent, the policy may inspect Referer under strict rules or require a CSRF token; never treat a missing Origin as trusted by default.

Origin checks must perform exact origin comparison. Do not allow all subdomains simply for sharing a domain. Do not use `Referer` containing a domain substring as a substitute comparison.

### 7.2. CSRF tokens remain necessary depending on the session model

With cookies sent automatically by the browser, use CSRF tokens per your framework and session model, combined with SameSite and Origin/Referer checks as defense in depth. The CSRF token must be bound to the session or a proper verification mechanism—never place it in a cookie that the browser sends in the exact same automatic way and treat it as a proven secret.

Do not disable CSRF simply because the API has CORS. If only bearer tokens in the `Authorization` header explicitly set by JavaScript are used and tokens are not automatically attached by the browser, CSRF risk differs from cookie sessions; however, you must still evaluate token storage, XSS, other automatic credentials, and any endpoints accepting cookies.

### 7.3. Do not treat preflight as a CSRF token

Preflight is not proof that the user intentionally approved the actual request. Some simple requests do not trigger preflight; preflight results can also be cached. Therefore, never use "the request passed OPTIONS" as the sole condition for allowing a mutation.

### 7.4. Do not use Origin to protect service-to-service endpoints

Service-to-service requests generally have no browser origin. If an endpoint requires service identity, use mTLS, workload identity, or access tokens with audience/scope. Do not force every service to spoof a frontend Origin to pass policy.

## 8. Safe CORS configuration in Spring

The example below uses literal origins and allows only necessary methods/headers. Adjust it to match your actual frontend, authentication mechanism, and Spring Framework/Spring Security version.

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of(
        "https://app.example.com",
        "https://admin.example.com"
    ));
    config.setAllowedMethods(List.of("GET", "POST", "PATCH", "DELETE"));
    config.setAllowedHeaders(List.of(
        "Authorization", "Content-Type", "X-CSRF-TOKEN", "X-Request-Id"
    ));
    config.setExposedHeaders(List.of("X-Request-Id", "Content-Disposition"));
    config.setAllowCredentials(true);
    config.setMaxAge(600L);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/v1/**", config);
    source.registerCorsConfiguration("/v2/**", config);
    return source;
}
```

Integrating with Spring Security:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .cors(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.OPTIONS, "/v1/**", "/v2/**").permitAll()
            .requestMatchers("/v1/**", "/v2/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
        .build();
}
```

This example only illustrates the structure. CORS processing must run before authentication so preflight requests are not rejected merely for lacking credentials; `OPTIONS permitAll` must not be interpreted as allowing mutations. Actual requests must still be authenticated and authorized. If cookies/sessions are used, keep CSRF protection enabled and configure tokens; do not disable CSRF just because CORS is enabled. If there are public-by-design routes, declare them individually per operation rather than broadening matchers for all routes.

Do not configure `allowedOriginPatterns("*")` with `allowCredentials(true)` for development convenience. If local development needs its own origin, add the exact development origin in an appropriate profile and ensure that profile cannot accidentally be enabled in production.

### 8.1. Dynamic per-tenant origin allowlists

Some products allow tenants to register custom frontend domains. In that case, load domains only from a configuration table whose ownership has been verified and bound to the tenant. You must:

- Verify the tenant controls the domain before activating it.
- Normalize scheme, hostname, and port when saving.
- Exact-match the origin when processing requests.
- Revoke immediately when a domain expires or ownership changes.
- Prevent tenants from using `null`, global wildcards, or another tenant's origin.
- Cache configurations with explicit TTL/invalidation so allowlist changes take effect promptly.

Dynamic origins still only decide which browser may read the response. They do not grant access to tenant data; principal and tenant authorization must still be checked independently.

## 9. Common CORS configuration mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using Origin as authentication | Clients spoofing the header can bypass it | Authenticate via token/session/mTLS |
| Checking only CORS, omitting authorization | Signed-in users can call unauthorized objects/actions | Function, object, and property authorization |
| Assuming CORS blocks requests | Simple requests can still reach the server and cause side effects | CSRF protection and server-side authorization |
| Reflecting every Origin | Attacker websites can read credentialed responses | Exact allowlist before returning ACAO |
| `endsWith("example.com")` | Accepts fake hostnames with similar suffixes | Parse and compare origin tuples |
| Allowing `Origin: null` | Trusts opaque origins unnecessarily | Reject `null` except for evaluated use cases |
| Wildcard with credentials | Browser rejects response; devs might reflect all origins as a workaround | Specific origins and clear credential policy |
| Allowing all methods/headers | Expands browser API surface beyond needs | Minimal method/header allowlist |
| Missing `Vary: Origin` | Caches may serve CORS headers to the wrong origin | Add `Vary: Origin` when responses vary by Origin |
| Allowing all subdomains | Subdomain takeover can open response reading | Allowlist specific hostnames, manage ownership |
| Treating preflight as permission | Actual requests are not properly authorized | Check actual requests and CSRF |
| Disabling CSRF because CORS is enabled | Cookie sessions can still be sent automatically | Keep CSRF token/SameSite/Origin checks |
| Relying on Origin for service APIs | Service clients have no browser Origin | Workload identity, mTLS, or OAuth tokens |

## 10. Testing CORS, Origin, and authorization

Testing must separate three layers: browser CORS behavior, server authentication/authorization, and CSRF behavior. A single test checking `Access-Control-Allow-Origin` does not prove an endpoint is secure.

### 10.1. Origin matrix

| Request Origin | Expected CORS response | Server-side trust/authorization |
|---|---|---|
| Exact origin in allowlist | Return specific ACAO | Still authenticate and check permissions/resources |
| Origin not in allowlist | Do not return matching ACAO | Request may still reach server; authz policy unchanged |
| Spoofed Origin from curl | Do not rely on browser CORS | Token/session and authorization decide |
| `Origin: null` | Reject except approved exceptions | Do not treat `null` as identity |
| No Origin | Do not add ACAO arbitrarily | Service/client still authenticated normally |
| Origin with wrong scheme/port | Disallow | Do not infer trust from matching hostname |
| Unregistered subdomain | Disallow | No permission merely for sharing parent domain |
| Malformed/multi-value header | Reject or handle per defined parser/framework | Never fall back to trusted |

### 10.2. Browser testing

From a real browser, verify:

- Allowlisted origins can read required responses.
- Non-allowlisted origins cannot read responses.
- Credentialed requests only work with specific origins and proper cookie configuration.
- Preflight returns accurate methods/headers and leaks no data.
- Simple requests cause no unauthorized side effects when CSRF tokens are missing/invalid.
- CORS headers are not corrupted by caches or gateways.

Do not rely solely on unit tests of the CORS configuration. Browser integration tests confirm the behavior actually enforced by browsers.

### 10.3. Non-browser client testing

Use `curl` or an HTTP client to send spoofed Origins, missing Origins, and `Origin: null`. Verify that changing Origin does not change authentication or permissions. Requests without credentials must be denied even if they declare a trusted origin.

This is a critical test to prove the server does not use Origin as identity. Also verify the API does not return sensitive data merely because the request has an allowlisted `Origin`.

### 10.4. CSRF testing for cookies/sessions

Create a test page on another origin and attempt to send state-changing requests using the test browser's cookie session. Verify the CSRF token/Origin policy blocks the request. Include form/simple content types, preflighted requests, and absent/null Origin cases per policy.

Tests must verify that database state and downstream side effects remain unchanged when CSRF is rejected. Do not only check that the browser cannot read the response.

### 10.5. Independent authorization testing

With a valid Origin, test:

- Anonymous calling an authenticated endpoint.
- Regular user calling an admin action.
- User A reading tenant B's object.
- User without permission reading sensitive fields.
- Token with wrong audience/expired/revoked.

All cases must be denied per policy even though CORS permits the origin. With an invalid Origin but a valid token, the server still must not grant permissions beyond the principal; CORS only decides whether the browser can read the response.

### 10.6. Combined test matrix

| Layer | Case | Result to verify |
|---|---|---|
| CORS | Allowed origin | ACAO matches origin, `Vary: Origin` if dynamic |
| CORS | Disallowed origin | No ACAO for that origin |
| CORS | Credentials | No wildcard; correct cookie policy |
| CORS | Preflight | Accurate method/header allowlist |
| Authentication | No token | Denied even with trusted Origin |
| Authentication | Token wrong audience/expiry | Denied even with trusted Origin |
| Authorization | Wrong role/scope | Denied even with trusted Origin |
| Object/tenant | Out-of-scope resource | Denied, no data leak |
| Property | Sensitive fields | Omitted from response |
| CSRF | Cross-site cookie request | Denied with no side effects |
| Non-browser | Curl spoofing Origin | Cannot impersonate user/client |
| Cache | Multiple Origins | Never serve cached CORS response from another origin |

## 11. Logging and operations

Origin may be logged for investigating CORS/CSRF, but never use it as a principal or authorization key. Logs should include:

- Parsed/canonicalized Origin (or absent/null/malformed status).
- CORS decision: allowed/denied and policy version.
- Authentication result and internal principal ID per logging policy.
- Authorization decision, operation, and resource scope.
- CSRF decision if applicable.
- Correlation ID and gateway/service instance.

Do not log access tokens, cookies, CSRF secrets, or full request bodies. Client-supplied Origin is also untrusted input; bound its length and sanitize it before logging to prevent log injection.

Monitor:

- CORS denial rate by origin and endpoint.
- Newly appearing origins or unusual subdomains.
- Cookie-authenticated mutation requests rejected by CSRF.
- Rate of requests lacking Origin on browser-only routes if the contract requires Origin.
- Token/authz failures by operation, not only by origin.
- CORS allowlist changes and who approved them.

Do not automatically add unfamiliar Origins to the allowlist merely because traffic increases or customers report errors. Verify domain ownership, consumer, environment, and business requirement before making changes.

## 12. Pre-release review checklist

- [ ] `Origin` is treated as browser request metadata, not user/client identity.
- [ ] Every endpoint has authentication independent of CORS.
- [ ] Function, object, tenant, and property authorization are enforced server-side.
- [ ] Permissions are never granted based solely on `Origin`, `Referer`, or `Sec-Fetch-Site`.
- [ ] CORS allowlist uses specific origins with exact scheme/host/port matching.
- [ ] No substring/suffix regexes or arbitrary Origin reflection.
- [ ] `Origin: null`, absent, and malformed have explicit policies; none are trusted by default.
- [ ] Wildcard subdomains are used only with threat assessment and ownership management.
- [ ] Credentialed CORS never uses `Access-Control-Allow-Origin: *`.
- [ ] Methods, request headers, and exposed response headers are restricted.
- [ ] Responses varying by Origin include `Vary: Origin`; private data caching is controlled.
- [ ] Preflight is processed before authentication when needed, yet actual requests still require authn/authz.
- [ ] Cookies/sessions have CSRF protection; CORS is not used to replace CSRF.
- [ ] Service-to-service uses workload identity, mTLS, or tokens with audience/scope.
- [ ] Tests cover both browsers and non-browser clients spoofing Origin.
- [ ] Tests verify rejected requests create no side effects.
- [ ] Origin logs are bounded/redacted and never treated as a principal.

## Conclusion

`Origin` indicates the web source a browser attaches to a request, but it does not verify the user, application, or access permissions. CORS only controls whether a browser may read cross-origin responses; requests can still reach the server, and non-browser clients are not bound by CORS. Use an accurate Origin allowlist to configure browser access, authentication to verify principals, authorization to govern actions/objects/fields, and CSRF protection for automatic credentials like cookies. Separating these responsibilities prevents turning a spoofable header into the API's security boundary.
