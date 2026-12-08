# Specific Origin Allowlist

Cross-Origin Resource Sharing (CORS) is the browser mechanism used to decide whether JavaScript from one origin is allowed to read the response of a request to another origin. For APIs called from a web frontend, misconfiguring CORS can expose responses containing sensitive data to untrusted websites. A common mistake is reflecting any value in the `Origin` header into `Access-Control-Allow-Origin` or using a wildcard together with credentials.

The secure design is to declare an allowlist of specific origins by environment and purpose, perform an exact match on the normalized origin, enable credentials only when truly needed, restrict allowed methods/headers, and handle preflight properly. CORS is a browser response-access policy; it does not replace authentication, authorization, object/tenant checks, or CSRF protection.

## 1. What is an Origin?

An origin is defined by the tuple:

- Scheme: the protocol, for example `https`.
- Host: the hostname or host address.
- Port: the effective port.

Examples:

| URL | Origin |
|---|---|
| `https://app.example.com/dashboard` | `https://app.example.com` |
| `https://app.example.com:443/orders` | `https://app.example.com` |
| `http://app.example.com` | `http://app.example.com` |
| `https://admin.example.com` | `https://admin.example.com` |
| `https://app.example.com:8443` | `https://app.example.com:8443` |

The path, query string, and fragment are not part of the origin. Two URLs that differ only by path are still same-origin; differing in scheme, host, or port makes them cross-origin.

Browsers send the `Origin` header in applicable cross-origin requests. The server responds with CORS headers, such as `Access-Control-Allow-Origin`. The browser checks these headers before letting JavaScript read the response. For certain simple requests, the request may already have been sent to the server before the browser blocks JavaScript from reading the result.

### 1.1. Origin is not site

Origin and site are two different concepts. For example, `https://app.example.com` and `https://admin.example.com` are two different origins, even though they may be considered the same site under the browser's schemeful same-site rules. CORS compares origins; `SameSite` cookies use the concept of site.

This matters when designing cookies and CSRF defenses: two subdomains on the same site can still be two separate origins, and a compromised subdomain can pose risks to cookies or authentication flows of the parent domain.

### 1.2. Origin normalization

An allowlist should store origins in canonical form, without a path or trailing slash. Valid examples:

~~~text
https://app.example.com
https://admin.example.com
https://partner.example.net:8443
~~~

Do not use values such as:

~~~text
https://app.example.com/
https://app.example.com/dashboard
*.example.com
example.com
~~~

When processing requests, use a proper URL/URI parser to extract the origin and match according to consistent rules. Avoid splitting headers manually with string operations or simple regexes. For internationalized domain names (IDNs), normalize using the same IDNA profile at registration time and at verification time; avoid having two Unicode/A-label representations interpreted differently.

## 2. Why must a specific origin allowlist be used?

An untrusted website can run JavaScript and attempt to call an API using the user's browser. If the API allows any origin to read the response, that script can obtain data for which the browser sends the victim's cookies or credentials, depending on cookie and authentication policies.

Example malicious website:

~~~javascript
fetch("https://api.example.com/account/profile", {
  credentials: "include"
})
  .then(response => response.json())
  .then(data => sendToAttacker(data));
~~~

If the API reflects this website's origin and allows credentials, the browser can let JavaScript read the response. In that case, the CORS policy has opened data read access to an untrusted origin.

A specific allowlist limits which web applications are allowed to read responses. Each origin should be tied to a verified application, environment, and owner. Do not include experimental origins, preview deployments, or domains no longer under control in the production allowlist.

### 2.1. Dangerous configuration patterns

| Configuration | Risk |
|---|---|
| Reflecting any `Origin` value | Any website can be granted permission to read responses |
| `Access-Control-Allow-Origin: *` for APIs returning private data | Every origin is allowed to read uncredentialed responses |
| Wildcard origin with credentials | Browsers reject this configuration; attempting to work around it by reflecting origin creates a vulnerability |
| Substring-based allowlist | May accept spoofed domains such as `app.example.com.attacker.test` |
| Allowing all subdomains | A compromised subdomain or one controlled by a third party may be mistakenly trusted |
| Arbitrarily allowing `null` | Opaque origins such as sandboxed documents or local files can be granted access |
| Allowing all methods/headers | Expands the API and preflight surface beyond what is needed |
| Using CORS as authorization | Non-browser clients can bypass the browser CORS mechanism |

## 3. Designing an accurate origin allowlist

### 3.1. Matching the full origin

If only the production frontends are allowed, configure them explicitly:

~~~text
https://app.example.com
https://admin.example.com
~~~

Compare the full origin consisting of scheme, host, and port. Do not compare only the hostname, because `http://app.example.com` and `https://app.example.com` are two different origins; `https://app.example.com:8443` also differs from the default origin.

Do not use checks like:

~~~java
origin.contains("example.com")
~~~

or:

~~~java
origin.endsWith("example.com")
~~~

These approaches can accept spoofed hostnames or domain names with misleading suffixes. If subdomain support is required, parse the hostname, check DNS label boundaries, and apply it only to domains fully controlled by the organization. For credentialed APIs, prefer an explicit list of specific origins rather than a subdomain wildcard.

### 3.2. Do not reflect Origin unconditionally

Dangerous pattern:

~~~java
response.setHeader("Access-Control-Allow-Origin",
                   request.getHeader("Origin"));
response.setHeader("Access-Control-Allow-Credentials", "true");
~~~

This turns every origin sending a request into a trusted origin. The right approach is to check the origin against the allowlist first and only then return the exact accepted origin:

~~~java
if (allowedOrigins.contains(parsedOrigin)) {
    response.setHeader("Access-Control-Allow-Origin",
                       parsedOrigin.toString());
    response.setHeader("Vary", "Origin");
}
~~~

This only illustrates the logic. Use the framework's CORS processor instead of writing header handling manually, so that preflight, duplicate headers, and protocol edge cases are handled according to standards.

If the origin is not in the allowlist, do not return `Access-Control-Allow-Origin` for that origin. Rejected requests can be recorded at an appropriate metadata level, without reflecting the input value into the response or uncontrolled logs.

### 3.3. Handling missing, null, or malformed Origin

- **Missing Origin:** may be a same-origin request, a non-browser client, or a request outside a CORS flow. Do not automatically reject solely because the header is missing; authentication and authorization must still be enforced.
- **Origin: null:** can appear from opaque origins such as a sandboxed iframe, data URL, or certain local file contexts. Allow it only if there is an evaluated and specifically controlled use case.
- **Malformed or multi-valued Origin:** reject CORS processing and do not emit an allow-origin header.
- **Origin not matching the allowlist:** do not grant permission to read the response for that origin.

The `Origin` header is generated by the browser in normal flows, but non-browser clients can set this header themselves. Therefore, `Origin` is neither proof of identity nor proof that the request came from a trusted frontend.

### 3.4. Development, staging, and production environments

Separate allowlists by environment:

| Environment | Example origin | Rule |
|---|---|---|
| Local development | `http://localhost:3000` | Use only in the local/dev profile |
| Staging | `https://staging-app.example.com` | Grant access only for the staging API |
| Production | `https://app.example.com` | Approved production list |
| Admin production | `https://admin.example.com` | Separate origin; admin scopes and permissions are still checked |

Do not leave localhost, preview URLs, or staging origins in the production allowlist unless there is an explicit need. Do not use a single shared wildcard configuration across all profiles to reduce deployment effort.

## 4. Credentialed CORS

A credentialed request is a request in which the browser may send credentials such as cookies, HTTP authentication, or client certificates according to the credentials mode. In the Fetch API, the frontend typically requests cross-origin cookies using:

~~~javascript
fetch("https://api.example.com/account", {
  credentials: "include"
});
~~~

For the browser to allow JavaScript to read a credentialed response, the server must return both appropriate headers:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
~~~

`Access-Control-Allow-Origin` must be a specific origin; `*` cannot be used together with `Access-Control-Allow-Credentials: true`. Browsers will not accept a wildcard for this credentialed case.

### 4.1. Enable credentials only when needed

If an API uses a bearer token explicitly attached by the frontend in the `Authorization` header and does not use cross-origin cookies, `allowCredentials` may not need to be enabled for CORS. The `Authorization` header will still typically trigger a preflight request because it is not a CORS-safelisted request header; this header must be declared in the allowed request headers list.

Do not enable credentials globally just "to be safe." For cookie/session APIs, credentialed CORS requires a narrow allowlist and CSRF protection. For public APIs without private data, consider keeping credentials disabled and returning only publicly permitted data.

### 4.2. Cookies remain subject to browser policies

CORS alone does not determine whether a cookie is sent. Cookies are also subject to attributes:

- `Secure`: sent only over HTTPS connections.
- `HttpOnly`: JavaScript cannot read the cookie directly.
- `SameSite`: controls cookies in cross-site contexts.
- `Domain` and `Path`: define cookie scope.
- `Expires`/`Max-Age`: cookie lifetime.

Cross-site cookies typically require `SameSite=None; Secure`, though browsers may apply additional third-party cookie blocking mechanisms. Do not rely on CORS as a substitute for secure session/cookie design.

### 4.3. Credentials do not mean an origin is unconditionally trusted

An origin in the allowlist is only permitted to read responses under the CORS policy. The API must still authenticate the session/token and verify functional permissions, object ownership, tenant, and business state. If an account is compromised or a legitimate frontend has an XSS flaw, a CORS allowlist cannot prevent every unauthorized action.

## 5. Preflight requests

Browsers send a preflight before certain cross-origin requests, typically when a request uses a non-safelisted method, custom headers, or a non-safelisted content type. A preflight is an `OPTIONS` request containing headers:

~~~http
OPTIONS /api/orders/123 HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type, x-request-id
~~~

The server may respond with:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
Access-Control-Max-Age: 600
Vary: Origin
~~~

The browser uses this response to decide whether to send the actual request. A preflight is not a business operation and should not require a session cookie like a regular request; CORS middleware must handle it before authorization filters that might block `OPTIONS`. The subsequent actual request must still be authenticated and authorized as usual.

### 5.1. Restrict methods

Declare only the methods required by the API:

~~~text
GET, POST, PATCH, DELETE
~~~

Do not grant all methods just because the framework supports them. If a route is read-only, there is no reason to allow that origin to invoke `DELETE` or `PATCH`. Note that the CORS method allowlist only governs what the browser is permitted to send cross-origin; the server must still enforce method and business permissions.

### 5.2. Restrict request headers

Allow only the headers the frontend genuinely needs to send, for example:

~~~text
Authorization, Content-Type, X-Request-ID, X-CSRF-TOKEN
~~~

Do not reflect every value in `Access-Control-Request-Headers` sent by the browser. If a requested header is not permitted, the preflight must fail under the CORS policy.

### 5.3. Max age

`Access-Control-Max-Age` lets the browser cache the preflight result for a period of time. A large value reduces the number of `OPTIONS` requests, but causes policy changes not to take effect immediately in browsers holding cached entries. Choose a duration suitable for policy change frequency and revocation requirements. Browsers may enforce their own cap on the max-age value.

## 6. Response headers and caching

Key CORS headers:

| Header | Role |
|---|---|
| `Access-Control-Allow-Origin` | Origin allowed to read the response |
| `Access-Control-Allow-Credentials` | Allows the browser to expose the response of a credentialed request |
| `Access-Control-Allow-Methods` | Methods allowed for cross-origin requests |
| `Access-Control-Allow-Headers` | Allowed request headers |
| `Access-Control-Expose-Headers` | Response headers JavaScript is allowed to read |
| `Access-Control-Max-Age` | Duration the browser may cache preflight results |
| `Vary: Origin` | Tells caches that the response depends on `Origin` |

### 6.1. Vary: Origin

If the server selects `Access-Control-Allow-Origin` dynamically from an allowlist, the response needs `Vary: Origin` so a shared cache/CDN does not serve a response generated for origin A to origin B.

Example:

~~~http
Vary: Origin
Access-Control-Allow-Origin: https://app.example.com
~~~

If the response varies along multiple dimensions, merge `Vary` rather than overwriting headers already set by a proxy or framework. For preflight responses, caches may also need to distinguish `Access-Control-Request-Method` and `Access-Control-Request-Headers` when the response depends on those two values.

Do not publicly cache responses containing session/credential-scoped data merely because CORS has been configured. `Cache-Control` and the cache key must reflect the privacy sensitivity of the data.

### 6.2. Expose response headers

Browsers do not let JavaScript read arbitrary response headers. If the frontend needs to read headers such as `Location` or `X-Request-ID`, declare them explicitly:

~~~http
Access-Control-Expose-Headers: Location, X-Request-ID
~~~

Do not expose all headers unnecessarily. Avoid leaking internal headers containing operational metadata, traces, backend topology, or sensitive data.

### 6.3. Do not return multiple Access-Control-Allow-Origin values

`Access-Control-Allow-Origin` accepts only a single selected origin or a wildcard in appropriate cases. Do not return a comma-separated list such as:

~~~http
Access-Control-Allow-Origin: https://app.example.com, https://admin.example.com
~~~

Instead, parse the request's `Origin`, verify that it is in the allowlist, and return that exact single origin. If the origin is invalid, do not return an allow-origin header.

## 7. CORS does not replace CSRF protection and authorization

This is the most easily misunderstood point when configuring browser-facing APIs.

### 7.1. CORS primarily controls reading the response

For certain simple requests, the browser may send the cross-origin request but withhold the response from JavaScript if the CORS check fails. Therefore, CORS does not guarantee the server will not execute side effects.

For example, a malicious website could submit a cross-site HTML form to an endpoint that changes an email address or creates a transaction. If the endpoint uses cookies automatically sent by the browser and lacks CSRF defense, the operation may be executed even though the attacker cannot read the response.

### 7.2. CSRF protection

If the API authenticates using cookies/sessions, appropriate CSRF protection is required:

- Use a properly designed synchronizer token or double-submit cookie.
- Validate the CSRF token on state-changing requests.
- Use `SameSite` cookies as a risk-reduction layer, not as the sole defense.
- `Origin`/`Referer` checks may be used as defense in depth for sensitive requests.
- Do not allow safe methods such as `GET` to cause side effects.
- Do not disable CSRF simply because CORS has been configured.

For APIs using a bearer token in the `Authorization` header without relying on automatically sent cookies, the CSRF model differs; tokens must still be protected from XSS, insecure storage, and log exposure.

### 7.3. Server-side authorization

Every request must still pass through:

1. Authentication: verify the principal/session/token.
2. Function authorization: check permission to invoke the operation.
3. Object authorization: check permission on the specific object.
4. Tenant isolation: restrict data to the verified tenant.
5. Business validation: verify state and business rules.

An allowlisted origin does not mean every user of that frontend is authorized to access every resource. CORS is not access control for API clients in general.

## 8. Configuring CORS in Spring Security

With Spring MVC/Spring Security, CORS should be configured centrally, letting Spring handle preflight requests. Example:

~~~java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();

    config.setAllowedOrigins(List.of(
            "https://app.example.com",
            "https://admin.example.com"
    ));
    config.setAllowedMethods(List.of(
            "GET", "POST", "PATCH", "DELETE"
    ));
    config.setAllowedHeaders(List.of(
            "Authorization",
            "Content-Type",
            "X-Request-ID",
            "X-CSRF-TOKEN"
    ));
    config.setExposedHeaders(List.of(
            "Location",
            "X-Request-ID"
    ));
    config.setAllowCredentials(true);
    config.setMaxAge(Duration.ofMinutes(10));

    UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
~~~

Wire the configuration into Spring Security:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    http
        .cors(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .requestMatchers("/api/**").authenticated()
        );

    return http.build();
}
~~~

The example above assumes the API uses a cookie/session or credentialed browser flow, so `allowCredentials` is enabled. If credentialed CORS is not needed, set it to `false` or omit that setting. The CSRF configuration must match the actual authentication mechanism; do not disable CSRF just to make CORS work.

### 8.1. Why must CORS run before authorization filters?

A preflight is an `OPTIONS` request automatically sent by the browser before the actual request. It typically does not carry session credentials like the actual request. If an authentication filter blocks `OPTIONS` before the CORS processor returns the preflight response, the browser will report a CORS error even though the actual endpoint may be properly protected.

Spring Security integrates CORS when `http.cors` is called and a matching `CorsConfigurationSource` is found. If registering a `CorsFilter` manually or configuring at a proxy, ensure there is only one consistent policy and that CORS runs before security filters that might reject preflight requests. Avoid broadly permitting all `OPTIONS` requests if the application also has `OPTIONS` endpoints with business semantics.

### 8.2. Be careful with allowedOriginPatterns

Spring supports origin patterns in some versions. Patterns are convenient for environments with many subdomains, but a broad wildcard with credentials can inadvertently trust every subdomain. Use patterns only when domain boundaries are controlled, parsing/canonicalization is explicit, and rules cannot match spoofed domains. For known production frontends, `setAllowedOrigins` with an exact list is easier to audit.

### 8.3. Do not configure conflicting CORS at multiple layers

CORS can be configured at the CDN, API gateway, reverse proxy, servlet container, and application. If multiple layers add headers, responses can end up with duplicate headers or differing policies. Choose one place as the primary policy source; other layers should forward or apply the exact same configuration. Verify actual responses downstream of the gateway/CDN, not only beans in the application.

## 9. Designing configuration by environment and tenant

### 9.1. Separate configuration per profile

Logical configuration example:

~~~yaml
app:
  cors:
    allowed-origins:
      - https://app.example.com
      - https://admin.example.com
    allowed-methods:
      - GET
      - POST
      - PATCH
      - DELETE
    allow-credentials: true
~~~

Development can add localhost in a separate profile. Production must not accidentally inherit wildcards or dev lists. Configuration should be validated at startup: origins must be absolute origins, use permitted schemes, have no path/query/fragment, and contain no wildcards if policy requires an exact allowlist.

### 9.2. Multi-tenant frontend origins

A SaaS platform may have many custom domains for tenants. Do not automatically allow any hostname merely because the request carries a corresponding tenant ID.

Appropriate workflow:

1. The tenant registers the domain via the admin interface.
2. The server verifies domain ownership using an appropriate method.
3. The domain is linked to the tenant and its verification status.
4. The CORS policy returns allow-origin only when the canonical domain is in the verified registry and the tenant is active.
5. Domains that are revoked or lose verification must be removed from the allowlist.
6. Cache policy must reflect domain changes and not serve responses to other origins.

A CORS origin only determines which browser origin may read responses. It does not identify the user's tenant and does not replace tenant membership checks. A valid custom domain can still have a user who lacks permissions on the tenant.

### 9.3. Preview deployments

Preview URLs may be generated dynamically per pull request. Do not use a pattern matching every subdomain of a hosting provider if multiple teams or external users can create subdomains. A short-lived registry can be used instead, issuing origins only for authenticated previews, restricting to test data, and expiring automatically once the deployment is deleted.

## 10. Observing and troubleshooting CORS errors

CORS errors are often displayed by the browser to JavaScript as network errors, while the server still received the request. To investigate, inspect both the browser console/network tab and server/gateway logs.

Monitor:

- Requested origin and allowlist evaluation result, in redacted/normalized form.
- Requested method and request headers in preflight.
- Route, environment, response status, and CORS policy ID.
- Preflight volume, rejection rate, and sudden spikes by origin.
- Actual CORS headers downstream of the gateway/CDN.
- Duplicate header errors or responses with multiple allow-origin values.

Do not log tokens, cookies, or sensitive bodies solely to debug CORS. Do not return internal configuration details or the entire allowlist in error responses.

Some common causes:

| Symptom | Causes to check |
|---|---|
| Browser reports missing Allow-Origin | Origin is not in the allowlist, the CORS filter did not run, or a proxy stripped the header |
| Credentialed request blocked by browser | Missing `Allow-Credentials: true` or `Allow-Origin` is a wildcard |
| OPTIONS returns 401/403 | Preflight is blocked by an authentication/authorization filter before CORS |
| GET request works but PATCH fails | Preflight method is not yet allowed |
| Authorization header blocked | Header is missing from `Allow-Headers` |
| Frontend cannot read Location | Header is missing from `Expose-Headers` |
| Error occurs only via CDN | Cache key/`Vary: Origin` issue or header overwritten by the CDN |
| Unexpected subdomain accepted | Pattern/suffix allowlist is too broad or `Origin` is reflected |

## 11. Testing CORS in browsers and APIs

Testing must be performed from a real browser because CORS enforcement is executed by the browser. Checking with `curl`/Postman only shows what headers the server returns; those tools do not enforce the same-origin policy like a browser.

| Test category | Scenario | Expected result |
|---|---|---|
| Exact allowlist | Registered production origin | Browser reads response if other controls allow |
| Unknown origin | External website not in allowlist | No matching Allow-Origin; browser does not expose response |
| Scheme mismatch | `http` instead of `https` | Rejected |
| Port mismatch | Port 8443 instead of 443 | Rejected if not registered |
| Suffix attack | `app.example.com.attacker.test` | Rejected |
| Prefix attack | `evil-app.example.com` when only `app.example.com` is allowed | Rejected |
| Subdomain takeover | Subdomain no longer belongs to the organization | Not in allowlist or revoked |
| Null origin | `Origin: null` | Rejected except for approved use cases |
| Missing Origin | Request without Origin | Not treated as a granted browser origin; auth/authz still enforced |
| Credentialed request | Cookie/session and valid origin | ACAO is specific origin and ACAC is `true` |
| Wildcard with credentials | ACAO is `*` and credentials `include` | Rejected by browser |
| Preflight | OPTIONS with PATCH and Authorization | Returns allowed methods/headers before actual request |
| Disallowed method | Valid origin but disallowed method | Preflight fails |
| Disallowed header | Disallowed custom request header | Preflight fails |
| Exposed header | Frontend reads `X-Request-ID` | Readable only when exposed |
| Cache separation | Two origins call through CDN | Cache does not mistakenly serve another origin's CORS headers |
| CSRF | Cross-site form sends state-changing request with cookie | CSRF defense prevents unauthorized operation |
| Authorization | Valid origin calls out-of-scope object | API still returns denial according to policy |
| Non-browser client | `curl` sets spoofed Origin | `Origin` is not treated as identity or access permission |

### 11.1. Inspecting preflight responses with curl

`curl` can be used to inspect what the server returns:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders/123" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PATCH" \
  -H "Access-Control-Request-Headers: authorization,content-type"
~~~

This command only inspects the HTTP response. It does not prove a browser will accept the full flow, does not test cookie policies, and does not replace browser integration tests.

### 11.2. Browser integration testing

Create two test pages at two different origins: one origin in the allowlist and one disallowed origin. Verify:

- JavaScript from the valid origin can read the expected response.
- JavaScript from the invalid origin cannot read the response.
- Preflight is handled properly.
- Credentials are sent only when fetch credentials mode and cookie policy allow.
- Requests with side effects still require a CSRF token/authorization.
- CDN/cache does not mix responses between the two origins.

## 12. Pre-release checklist

- [ ] Each environment has a separate origin allowlist with a confirmed owner.
- [ ] Origins are parsed/canonicalized and matched exactly by scheme, host, and port.
- [ ] `Origin` is not reflected unconditionally.
- [ ] Substring matching or broad subdomain wildcards are not used.
- [ ] `null` Origin and missing Origin are handled under an explicit policy.
- [ ] Credentialed CORS is enabled only when needed; wildcards are never combined with credentials.
- [ ] Allowed methods and allowed headers contain only necessary values.
- [ ] Exposed headers are restricted; internal metadata is not leaked.
- [ ] Preflight `OPTIONS` is processed before appropriate authorization filters.
- [ ] Cache/CDN has `Vary: Origin` when responses depend on origin; credentialed data is not mis-cached.
- [ ] Cookie `Secure`/`HttpOnly`/`SameSite` attributes are designed appropriately.
- [ ] CSRF protection is maintained for cookie-authenticated flows.
- [ ] Authentication, function/object authorization, and tenant isolation remain enforced.
- [ ] CORS policy does not conflict across CDN, gateway, proxy, and application.
- [ ] Browser tests cover valid origins, unknown origins, preflight, credentials, cache, and CSRF.

A specific origin allowlist limits which websites browsers allow to read API responses. The policy must match full scheme, host, and port, avoid reflecting `Origin`, restrict credentials/methods/headers, and handle caching/preflight properly. CORS does not verify caller identity, does not block all cross-origin requests, and does not replace CSRF protection or authorization. When these controls are designed independently and tested in real browsers, the API can serve legitimate frontends without opening responses to unintended origins.
