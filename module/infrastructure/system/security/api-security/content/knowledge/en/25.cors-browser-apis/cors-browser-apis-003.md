# Preflight Methods and Headers

When a web page running on one origin calls an API on another origin, the browser applies Cross-Origin Resource Sharing (CORS) to decide whether JavaScript may read the response. For certain requests, the browser first sends an `OPTIONS` request called a **CORS preflight**. This request asks the server whether the current origin is permitted to send the intended method and request headers. The server returns CORS response headers so the browser can decide whether to send the actual request.

Preflight commonly occurs when a frontend calls an API using `PATCH`, `PUT`, `DELETE`, sends `Content-Type: application/json`, or adds headers such as `Authorization`, `If-Match`, or `X-Request-Id`. If the server is misconfigured, the browser may block the actual request or prevent JavaScript from reading the response. If configured too broadly, the application may inadvertently allow untrusted websites to read API data.

Within the scope of `SECURITY_API_SECURITY`, CORS must be designed by origin, endpoint, method, header, and business flow. CORS is a browser response-sharing policy; it does not authenticate users, grant object-level permissions, or replace CSRF protection. The API must still perform authentication, function/object authorization, validation, and side-effect control on the actual request.

## 1. Origin and same-origin policy

An origin is defined by the tuple:

- Scheme, for example `https`.
- Hostname, for example `app.example.com`.
- Port, for example `443` or `8443`.

Two URLs have the same origin when all three components match after applying URL normalization rules. Examples:

| URL A | URL B | Relationship |
|---|---|---|
| `https://app.example.com` | `https://app.example.com/api` | Same origin |
| `https://app.example.com` | `http://app.example.com` | Different scheme |
| `https://app.example.com` | `https://api.example.com` | Different host |
| `https://app.example.com` | `https://app.example.com:8443` | Different port |
| `https://app.example.com` | `https://app.example.com:443` | Same origin per default HTTPS port |

The same-origin policy restricts how a document reads resources from another origin. CORS lets the server advertise which origins may read responses through the browser. CORS is not a mechanism that blocks all network connections between two origins; it is part of the browser security model.

The `Origin` header is normally added automatically by the browser on cross-origin requests. Its value is in origin format, not a full URL with path/query. Some contexts can send `Origin: null`, such as sandboxed documents or special schemes. Allow `null` only if there is a clear use case and risk assessment; do not use it as a wildcard for local applications.

## 2. When does a browser send a preflight?

A browser automatically sends a preflight when a cross-origin request does not qualify as a CORS-safelisted request. Common cases:

- Non-safelisted method, such as `PUT`, `PATCH`, or `DELETE`.
- Request with a non-safelisted header, such as `Authorization`, `X-Request-Id`, `If-Match`, or a custom header.
- `Content-Type` with a value outside the safelisted media types, such as `application/json`.
- Request with other properties or headers that disqualify it from being a simple request under Fetch/CORS rules.

The common safelisted methods are `GET`, `HEAD`, and `POST`. The set of safelisted request headers is restricted; `Content-Type` is safelisted only for certain media types such as `application/x-www-form-urlencoded`, `multipart/form-data`, and `text/plain`, along with value constraints. Therefore, a `POST` request does not automatically avoid preflight simply because its method is `POST`.

Frontend example:

```javascript
fetch("https://api.example.com/v1/orders/42", {
  method: "PATCH",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer eyJ...",
    "If-Match": "\"version-7\"",
    "X-Request-Id": "req-123"
  },
  body: JSON.stringify({ status: "CONFIRMED" })
});
```

Because the method is `PATCH` and non-safelisted headers are present, the browser sends a preflight before sending the actual `PATCH` request. If the preflight is not accepted, the browser does not send the actual request in this flow.

### 2.1. Simple requests are still subject to CORS

A simple request can be sent by the browser without a preflight. However, the response must still pass the CORS check for JavaScript to read it. Thus, the absence of a preflight does not mean the request is trusted or authorized to perform business operations.

For example, an HTML form can send certain cross-origin requests without a preflight. The server must still protect side effects using CSRF tokens, `SameSite` cookies, authorization, and appropriate controls. Do not rely on preflight as an anti-CSRF layer.

## 3. Structure of a CORS preflight request

A preflight typically looks like:

```http
OPTIONS /v1/orders/42 HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type,if-match,x-request-id
```

Key fields:

| Header | Meaning |
|---|---|
| `Origin` | Origin of the page making the request |
| `Access-Control-Request-Method` | Method the browser wants to use for the actual request |
| `Access-Control-Request-Headers` | List of non-safelisted request headers the browser intends to send |

`OPTIONS` is the preflight's method. `Access-Control-Request-Method` is the intended business method, such as `PATCH`. The server must evaluate this requested method and not confuse it with the `OPTIONS` method.

The list in `Access-Control-Request-Headers` is commonly sent by browsers in lowercase. Header name comparison must be case-insensitive according to HTTP rules. The server should parse it into a list of tokens, normalize them, and compare against the allowlist; do not match by substring.

A preflight is not a business request. It does not carry the actual request's body, and browsers do not send cookies or HTTP credentials of the actual request in the preflight. Consequently, a CORS preflight handler cannot rely on the user's session cookie to decide whether the user is permitted to modify an order. It can only decide whether the origin, method, and headers are allowed under the CORS policy.

## 4. Structure of a CORS preflight response

A successful response can be:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH, DELETE
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match, X-Request-Id
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Meaning:

| Response header | Role |
|---|---|
| `Access-Control-Allow-Origin` | Origin permitted to make CORS requests and read responses |
| `Access-Control-Allow-Methods` | Methods permitted under the CORS policy |
| `Access-Control-Allow-Headers` | Non-safelisted request headers permitted to be sent |
| `Access-Control-Allow-Credentials` | Lets the browser share responses for requests with credentials mode `include` when the value is `true` |
| `Access-Control-Max-Age` | Duration for which the browser may cache the preflight result |
| `Vary` | Tells intermediate caches which request headers the response depends on |

A preflight response generally needs no body; `204 No Content` is an appropriate choice. `200 OK` can also be used. What matters is a success status and that the CORS response headers satisfy the requested attributes.

### 4.1. Validating the origin

The server compares `Origin` against the configured origin allowlist. An origin consists of scheme, host, and port; not just a domain. For example, `https://app.example.com` differs from `http://app.example.com` and differs from `https://app.example.com:8443`.

Do not reflect any received `Origin` into `Access-Control-Allow-Origin`. A pattern of "take `Origin` from the request and return it verbatim" is equivalent to allowing every website to access responses via a browser.

If multiple origins are valid, the server selects the exact origin being permitted and returns a single `Access-Control-Allow-Origin` value. Do not return a comma-separated list in this header.

### 4.2. Validating the method

Read `Access-Control-Request-Method`, normalize it according to method token rules, and verify it belongs to the allowlist for the corresponding route. For example, an order read endpoint might allow `GET`, while an update endpoint might allow `PATCH` and require separate permissions on the actual request.

`Access-Control-Allow-Methods` advertises which methods the browser is permitted to send via CORS. It does not grant business permissions. If `PATCH` appears in this list, the user must still have the `orders:update` permission and permission on the specific order when the actual request arrives.

### 4.3. Validating request headers

Parse `Access-Control-Request-Headers` into a header list and check each name against the allowlist. Example:

```text
Allowed request headers:
  Authorization
  Content-Type
  If-Match
  X-Request-Id
```

Do not allow every header just to avoid frontend errors. Headers such as `X-Tenant-Id`, `X-Admin-Override`, or `X-Internal-Role` could be abused by clients if the backend trusts them as security context. If a header is genuinely needed, define clearly who produces it, who is permitted to send it, and how the server verifies its value.

The `Authorization` header must be explicitly permitted when clients send bearer tokens. Do not assume a wildcard in `Access-Control-Allow-Headers` will cover all special headers; explicitly list `Authorization` and the required headers.

## 5. Distinguishing allow methods, allow headers, and expose headers

Three header groups are frequently confused:

- `Access-Control-Allow-Methods`: methods the browser is allowed to send.
- `Access-Control-Allow-Headers`: request headers the browser is allowed to send.
- `Access-Control-Expose-Headers`: non-safelisted response headers JavaScript is allowed to read.

For example, an API returns `ETag` and `X-Request-Id`. The browser receives the response, but JavaScript cannot necessarily read these two headers unless the server exposes them:

```http
Access-Control-Expose-Headers: ETag, X-Request-Id
```

`Access-Control-Expose-Headers` does not permit the client to send request headers. Conversely, `Access-Control-Allow-Headers` does not make response headers visible to JavaScript. Expose only headers that are genuinely needed; do not expose `Set-Cookie` for JavaScript to read cookies, as browsers do not allow normal access to this header.

## 6. Credentials and wildcards

A credentialed request may carry cookies, HTTP authentication, or TLS client certificates depending on the browser mechanism. In the Fetch API, frontends typically request sending cross-origin credentials with `credentials: "include"`.

Example:

```javascript
fetch("https://api.example.com/v1/profile", {
  method: "GET",
  credentials: "include"
});
```

When the server allows a credentialed CORS request, the response needs:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
```

The value of `Access-Control-Allow-Credentials` must be `true` in the exact specified form. When credentials mode is `include`, `Access-Control-Allow-Origin: *` cannot be used; the server must return the specific verified origin. A wildcard must not be used to open read access for credentialed responses.

### 6.1. Cookies remain subject to SameSite and Secure

CORS does not automatically cause cookies to be sent. Cookies are still governed by `SameSite`, `Secure`, domain/path, and browser privacy policies. Cross-site cookies typically require `SameSite=None; Secure`, though browser policies and third-party cookie restrictions can affect usability. Test in real browsers and do not treat CORS headers as sufficient to establish a session.

### 6.2. Do not combine wildcards with credentials

The following configuration is invalid for credentialed CORS:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Do not fix this by reflecting `Origin` arbitrarily. Use an exact allowlist, return the verified origin, and restrict credentialed endpoints to frontends that truly need them.

### 6.3. Authorization header and credentials mode

A bearer token sent in the `Authorization` header is a request header that must be permitted in preflight. Sending this header does not mean the browser automatically sends cookies. `Access-Control-Allow-Headers` must list `Authorization`; `Access-Control-Allow-Credentials` depends on the request's credentials mode, not merely on the presence of a header named `Authorization`.

In all cases, the server must still verify token signature/issuer/audience/expiry and check permissions on the endpoint/object. CORS only lets the browser execute the request and read the response according to the origin policy.

## 7. Secure origin allowlist

An origin allowlist should be a server-side configuration with an owner and a change process. Example:

```text
Production:
  https://app.example.com
  https://admin.example.com

Staging:
  https://staging-app.example.com
```

Principles:

- Match the full origin including scheme, host, and port.
- Do not use `contains("example.com")` to validate domains.
- Do not accept `https://example.com.attacker.invalid` as a valid subdomain.
- If allowing dynamic subdomains, define exact domain boundaries and IDN/punycode handling.
- Do not automatically add every preview deployment or tenant-supplied domain to a credentialed allowlist.
- Do not take allowed origins from query parameters, request bodies, or client-sent headers.
- Do not allow `Origin: null` unless there is a specific use case and threat review.
- Separate production/staging/local allowlists; avoid putting `localhost` or dev domains in production.

If multiple tenants have custom domains, verify domain ownership before allowing them. When a domain is removed from a tenant or ownership expires, update the CORS policy and cache in a controlled manner.

## 8. Preflight is not authentication or authorization

Preflight requests generally do not carry the cookies or credentials of the actual request. Therefore, the server cannot use them to determine whether the current user has the `orders:update` permission. They only determine whether the browser may send a request with the requested origin, method, and headers.

For example, a server may allow origin `https://app.example.com` to send `PATCH` to `/v1/orders/{id}`. When the actual `PATCH` request arrives, the server must still:

1. Authenticate the bearer token/session.
2. Determine the principal and tenant from a trusted security context.
3. Check the `orders:update` permission.
4. Load the order within the permitted tenant scope.
5. Check object-level authorization and workflow state.
6. Validate the body, version/ETag, and business rules.
7. Execute the update within a transaction and record an audit log.

Do not treat a successful preflight as proof that the actual request is authorized. An origin permitted to call the API does not mean every user from that origin has permissions on every object.

## 9. CORS does not replace CSRF protection

CORS and CSRF solve different problems:

| Mechanism | Objective |
|---|---|
| CORS | Controls which browser origins can read cross-origin responses and under what conditions non-simple requests may be sent |
| CSRF protection | Prevents another website from abusing credentials automatically sent by the browser to perform unintended actions |
| Authentication | Identifies who the caller is |
| Authorization | Determines what the caller may do on which functions/objects |

A cross-origin form can send certain simple requests without a preflight. The browser may block JavaScript from reading the response, yet side effects on the server can still occur. Therefore, APIs using cookies/sessions for data-modifying operations need CSRF tokens or an equivalent defense, appropriate `SameSite` cookies, and `Origin`/`Referer` validation per the threat model.

Do not disable CSRF protection simply because CORS is configured. For APIs using bearer tokens in the `Authorization` header explicitly attached by JavaScript, CSRF risk generally differs from automatically sent cookies, though XSS, token storage, and credential flows still need evaluation.

## 10. Preflight and HTTP OPTIONS in APIs

`OPTIONS` is an HTTP method used to query the communication capabilities of a target resource. A CORS preflight is one case where browsers use `OPTIONS` with `Origin`, `Access-Control-Request-Method`, and possibly `Access-Control-Request-Headers`.

Do not confuse every `OPTIONS` request with a CORS preflight. A non-browser client may call `OPTIONS` to query capabilities, or an API may define custom `OPTIONS` behavior. The server should identify preflights by the appropriate header combination, apply CORS policy, and perform no side effects.

### 10.1. Preflight must be processed before appropriate authentication filters

Because a preflight lacks the actual request's session cookie, authentication middleware requiring login on every request may return `401` for `OPTIONS` before the CORS filter handles it. The browser then does not send the actual request even if the token in the actual request is valid.

Configure CORS middleware/filters to run before authorization filters handling business requests. This does not mean opening every `OPTIONS` endpoint to every behavior; the CORS handler only returns preflight responses per the origin/method/header policy. Actual `OPTIONS` requests with business semantics must still be protected per the endpoint contract.

### 10.2. Do not redirect preflights

Avoid letting `OPTIONS` preflights be redirected due to trailing slashes, HTTP-to-HTTPS, or canonical hosts. Browsers may handle preflight redirects differently or reject the flow depending on the case. The frontend should call the final HTTPS URL directly; the gateway should return the CORS response directly for `OPTIONS` on the canonical route.

### 10.3. Do not perform side effects during preflight

Preflight is only a check of request eligibility. Do not create records, update state, send emails, consume business quota, or trigger jobs in this handler. If the handler logs, record only necessary metadata and do not log sensitive tokens/bodies.

## 11. CORS and caching

If the server dynamically selects `Access-Control-Allow-Origin` based on the request `Origin`, the response depends on that header. In that case, return:

```http
Vary: Origin
```

For preflight responses computed from the requested method/headers, intermediate caches may also need:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Omitting `Vary` can cause a proxy/CDN to serve a response generated for a different origin or method. This can break clients or expose responses through cache misconfiguration.

### 11.1. Access-Control-Max-Age

`Access-Control-Max-Age` indicates how long the browser may cache the preflight result, in seconds. Example:

```http
Access-Control-Max-Age: 600
```

A value that is too low makes browsers send `OPTIONS` frequently, increasing latency and load. A value that is too high causes CORS policy changes to take time before taking effect on cached preflight results. Browsers may enforce their own maximum cap; do not assume every browser caches for the exact duration sent by the server.

When revoking an origin or header from the allowlist, account for preflight caches, CDN/proxy caches, and multi-instance rollout. Do not use `Access-Control-Max-Age` as an immediate permission-revocation mechanism. If emergency blocking is needed, policy at the actual-request and authorization layers must still deny access; CORS is not the primary access-control layer.

## 12. CORS on actual responses and error responses

A successful preflight only permits the browser to send the actual request. The actual response also needs appropriate CORS headers so JavaScript can read it. This includes `200`, `400`, `401`, `403`, `404`, `409`, `422`, and certain `5xx` responses if the frontend needs to read the error body.

If CORS headers are attached only when the controller succeeds, the frontend may see a generic CORS error instead of the real status/error code when the backend returns `401` or `403`. Place CORS middleware where it applies consistently to responses, including when authentication/authorization or exception handlers reject a request.

However, do not add `Access-Control-Allow-Origin` indiscriminately to every response if the origin is not allowed. Return CORS headers only for origins passing the policy. Error bodies must still follow a safe error contract, leaking neither stack traces nor out-of-scope data.

## 13. Configuration example with Spring Boot and Spring Security

Spring Security requires CORS to be configured so that CORS processing occurs before the appropriate authentication/authorization steps. Example:

```java
@Configuration
class CorsConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        org.springframework.web.cors.CorsConfiguration config =
            new org.springframework.web.cors.CorsConfiguration();

        config.setAllowedOrigins(List.of(
            "https://app.example.com",
            "https://admin.example.com"
        ));
        config.setAllowedMethods(List.of(
            "GET", "POST", "PATCH", "DELETE"
        ));
        config.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "If-Match", "X-Request-Id"
        ));
        config.setExposedHeaders(List.of(
            "ETag", "X-Request-Id"
        ));
        config.setAllowCredentials(true);
        config.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
```

Security filter chain:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .cors(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .anyRequest().authenticated()
        )
        .build();
}
```

This is an illustrative configuration. Use the proper `CorsConfiguration` class from Spring Web (do not confuse it with identically named classes in other frameworks), and verify the Spring Security version and actual filter chain configuration. When CORS is integrated properly, preflights are handled by CORS processing before authorization. There is no need to broaden `permitAll()` across the entire API just to make preflight work.

### 13.1. Separating policies by route

Not all endpoints need to share the same allowlist. Example:

| Route | Origin | Method | Header | Credentials |
|---|---|---|---|---|
| `/api/public/**` | Approved public websites | `GET` | Minimal headers | No |
| `/api/profile/**` | Application frontend | `GET`, `PATCH` | `Authorization`, `Content-Type`, `X-Request-Id` | Per auth model |
| `/api/admin/**` | Dedicated admin portal | Minimal methods | Required headers | Possibly, with strong authz |

For admin routes, restricting the origin to the admin portal does not replace authentication, MFA/step-up, or `admin:*` permissions. If the admin API is called only server-to-server, browser CORS access may not need to be enabled.

### 13.2. Caution with `allowedOriginPatterns`

Some frameworks allow origin patterns. A broad pattern such as `https://*.example.com` can include subdomains managed by third parties or tenants. When credentials are used, a pattern can cause the framework to reflect matching origins in responses. Use patterns only when domain ownership and subdomain lifecycles are controlled; whenever possible, prefer an exact origin list.

### 13.3. Do not add CORS headers at multiple layers arbitrarily

If CDN, API gateway, reverse proxy, and application all independently add CORS headers, responses may end up with multiple `Access-Control-Allow-Origin` headers or inconsistent policies. Choose one layer as the primary owner or clearly define how they coordinate. Ensure preflight and actual requests pass through the same policy; do not let the gateway allow an origin while the service reflects any origin.

## 14. Testing preflight from the command line and browser

`curl` can be used to inspect server response headers:

```bash
curl -i -X OPTIONS 'https://api.example.com/v1/orders/42' \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: PATCH' \
  -H 'Access-Control-Request-Headers: authorization,content-type,if-match,x-request-id'
```

The response should include the exact origin, the `PATCH` method, all requested headers, and the credentials header if the actual request uses credentials mode `include`. `curl` only shows the server response; it does not execute the browser CORS algorithm and does not prove JavaScript can read the response.

### 14.1. Testing in browser DevTools

In the Network panel:

1. Find the `OPTIONS` request issued before the actual request.
2. Inspect `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
3. Check the response status and `Access-Control-Allow-*` headers.
4. Confirm whether the actual request was sent or stopped by the browser at preflight.
5. Check that the actual response has the appropriate `Access-Control-Allow-Origin`.
6. Check the console for specific CORS error details.

Do not test only with Postman or `curl`. Those tools are not subject to browser same-origin/CORS enforcement like JavaScript in a web page.

### 14.2. Required test matrix

| Scenario | Expected result |
|---|---|
| Origin in allowlist | Preflight succeeds if method/headers are permitted |
| Disallowed origin | No CORS permission returned for that origin |
| `Origin: null` | Rejected unless an approved dedicated policy exists |
| Allowed method | `Access-Control-Allow-Methods` includes the requested method |
| Disallowed method | Preflight fails; actual request is not sent by the browser in that flow |
| Allowed headers | All requested headers are in the allowlist |
| Disallowed custom header | Preflight fails |
| `Authorization` | Explicitly listed in allow headers if sent by client |
| Credentials `include` | ACAO is specific origin and ACAC is `true` |
| Wildcard with credentials | Not configured / rejected by browser |
| Actual response `401`/`403` | CORS headers remain correct for valid origin so frontend reads error contract |
| Dynamic origin | `Vary: Origin` is set |
| Preflight dynamic by method/header | Appropriate cache variation, no mis-served responses |
| OPTIONS through gateway | Not redirected and not wrongly blocked by auth filters |
| Simple cross-origin request | CSRF and authorization still protect side effects |
| Non-preflight OPTIONS | Handled per API contract and separate access control |
| Browser preflight cache | Policy rollout/revocation accounts for max-age |

## 15. Common CORS mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Reflecting any Origin | Any website can read responses | Exact origin allowlist |
| `Access-Control-Allow-Origin: *` with credentials | Browser rejects credentialed responses; configuration may cause confusion | Return specific origin and proper ACAC when needed |
| Forgetting `Authorization` in allow headers | Preflight fails when frontend sends bearer token | Explicitly list required headers |
| Confusing OPTIONS with the actual method | Allowing wrong method or mis-handling preflight | Read `Access-Control-Request-Method` |
| Requiring login on preflight | OPTIONS gets `401`, actual request is not sent | Place CORS processing before appropriate authz |
| Adding CORS headers only to 2xx responses | Frontend cannot read 401/403 errors | Apply CORS policy consistently to valid error responses |
| Treating preflight as CSRF protection | Simple requests can still cause side effects | CSRF tokens/SameSite and authorization |
| Using `contains()` for domain | Spoofed origins can bypass check | Parse origin and perform exact match |
| Missing `Vary: Origin` | Cache may serve another origin's CORS response | Set `Vary` properly for dynamic responses |
| Configuring CORS at multiple layers | Duplicate/conflicting headers | Choose policy owner and test end-to-end |
| Opening `OPTIONS /**` unconditionally | Other OPTIONS routes may be exposed unintentionally | Identify preflights properly with clear policy |
| Testing only with Postman/curl | Misses browser enforcement and cookie behavior | Test with real browsers |

## 16. CORS preflight review checklist

- [ ] Origin is defined by scheme, host, and port; allowlist has an owner.
- [ ] `Origin` is not reflected arbitrarily and wildcards are not used with credentialed requests.
- [ ] `Origin: null` is rejected unless there is an approved use case.
- [ ] Preflight is identified via `OPTIONS` and `Access-Control-Request-*` headers.
- [ ] Method is checked via `Access-Control-Request-Method`, not confused with `OPTIONS`.
- [ ] Request headers are parsed into a list and checked against the allowlist; `Authorization` is explicitly declared when needed.
- [ ] `Access-Control-Allow-Origin`, `Allow-Methods`, `Allow-Headers`, and credentials are returned with proper semantics.
- [ ] `Access-Control-Expose-Headers` includes only response headers JavaScript needs to read.
- [ ] Preflight does not require session credentials and performs no side effects.
- [ ] CORS filter runs before authentication/authorization filters handling business requests.
- [ ] Actual requests still enforce authentication, function/object authorization, validation, and appropriate CSRF protection.
- [ ] CORS headers are present on actual responses and error responses for allowed origins.
- [ ] `Vary` and `Access-Control-Max-Age` match caching and policy revocation procedures.
- [ ] Gateway/proxy/application do not emit duplicate or conflicting CORS headers.
- [ ] `OPTIONS` is not redirected; actual routes and methods are tested through a browser.
- [ ] Positive/negative tests cover origins, methods, headers, credentials, caching, and CSRF.

Preflight is an exchange between the browser and the server to determine whether an origin may send a specific method along with specific headers. The server must validate the origin, method, and each header against the endpoint's policy, return accurate CORS response headers, and handle caching appropriately. Afterward, the actual request must still pass through authentication, function/object authorization, validation, and required CSRF protection. When these two phases are cleanly separated, the API both supports cross-origin frontends properly and avoids misusing CORS as an authorization or business-protection mechanism.
