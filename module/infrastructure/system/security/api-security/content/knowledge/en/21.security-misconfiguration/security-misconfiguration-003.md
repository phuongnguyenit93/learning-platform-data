# CORS, TLS, and security headers

An API may validate tokens and enforce authorization properly yet still be misconfigured at the browser, transport, or HTTP response layer. Overly broad CORS can let untrusted websites read data that the browser sends with cookies; weak TLS or unverified certificates can expose or tamper with data in transit; missing security headers can leave API documentation pages, login pages, or admin interfaces vulnerable to exploitation.

These configurations typically span multiple layers: the application, Spring Security, reverse proxy, API gateway, ingress controller, load balancer, and CDN. Fixing only the controller while the gateway overwrites headers, or terminating TLS at the gateway while sending traffic to the backend over an untrusted network, can still leave the system failing to meet its intended security policy.

In the `SECURITY_API_SECURITY` module, API security is designed per endpoint, data object, and business flow rather than relying solely on login or HTTPS. CORS, TLS, and security headers must be configured according to client type, data sensitivity, and actual trust boundaries. They complement authentication, authorization, CSRF protection, and output filtering; they do not replace those controls.

## Learning objectives

After this lesson, you will be able to:

- Explain the same-origin policy and the true role of CORS in browsers.
- Design accurate origin allowlists and handle preflight, credentials, and caching safely.
- Distinguish CORS from authentication, authorization, and CSRF protection.
- Configure appropriate TLS versions, certificates, hostname verification, and TLS termination.
- Understand HSTS, its limitations, and how to roll out `includeSubDomains` safely.
- Select appropriate security headers for JSON APIs, login pages, and API documentation.
- Configure CORS, Spring Security, and reverse proxies without introducing bypass paths.
- Test headers on success, error, redirect, and preflight responses; monitor certificates and TLS configurations.

## 1. Security misconfiguration at the HTTP layer

Security misconfiguration occurs when a security component is misconfigured, missing, or inconsistent across layers. Examples:

- CORS allows every origin and enables credentials.
- The application reflects any `Origin` value into `Access-Control-Allow-Origin`.
- Preflight permits all methods and headers without a specific policy.
- TLS still allows obsolete protocols or cipher suites.
- Clients skip certificate hostname checks, or services calling downstream endpoints disable TLS verification.
- HTTP is not redirected to HTTPS and sensitive cookies lack `Secure`.
- HSTS is configured on the backend but stripped by the gateway.
- JSON responses or API docs pages lack appropriate headers.
- Security headers appear on 200 responses, but disappear on 401, 403, 404, or 500 responses.
- The gateway and application both write the same header with conflicting values.

These bugs rarely reside in a single endpoint. Trace the response path from client through CDN/gateway to the application and back, then inspect the configuration where the response is actually emitted.

## 2. Same-origin policy and CORS

### 2.1. What is the same-origin policy?

Browsers enforce the same-origin policy (SOP) to restrict a web page from reading data belonging to another origin. An origin is defined by the tuple:

- Scheme, such as `https`.
- Hostname, such as `app.example.com`.
- Port, such as `443`.

Thus, `https://app.example.com` and `https://api.example.com` are two different origins; `http://app.example.com` and `https://app.example.com` also have different origins. Two URLs with the same hostname but different ports are likewise cross-origin.

CORS (Cross-Origin Resource Sharing) is a mechanism for a server to declare which origins are permitted by browsers to read cross-origin responses. The server returns HTTP response headers such as `Access-Control-Allow-Origin` so the browser can decide whether to share the response with the calling page's JavaScript.

### 2.2. CORS is not authentication or authorization

CORS does not verify user identity, grant access to resources, or block all cross-origin requests. It primarily controls whether the browser lets JavaScript read the response.

Key points to remember:

- `curl`, backend services, non-browser scripts, and custom clients are not constrained by browser CORS in the same way.
- Simple cross-origin requests can still be sent by the browser; the browser merely prevents JavaScript from reading the response if CORS disallows it.
- CORS does not stop an attacker from calling the API directly using stolen tokens or credentials.
- CORS does not replace user, tenant, object, or property authorization checks.
- For cookie-based authentication, CORS also does not replace CSRF tokens and anti-CSRF controls.

For example: a malicious website submits a cross-origin form to a money-transfer endpoint. The request can still be sent even if the website cannot read the response. If the browser automatically attaches the session cookie and the server lacks CSRF protection, the operation can still execute. Therefore, protect state-changing endpoints with CSRF tokens, cookie policies, appropriate origin/referer checks, and server-side authorization.

### 2.3. When is CORS needed?

CORS is only needed when a browser client on a different origin must call the API and read responses. If the frontend and API share the same origin behind a reverse proxy, CORS may not need to be enabled at all. For server-to-server integrations, CORS is not an access-control mechanism.

List the origins actually needed, for example:

| Client | Origin | Need |
|---|---|---|
| Production web application | `https://app.example.com` | Reads API using session cookie or bearer token |
| Admin portal | `https://admin.example.com` | Calls administrative API with dedicated permissions |
| Local development | `http://localhost:3000` | Enabled only in the development profile |
| Partner backend | No browser origin | Uses server-to-server authentication and authorization; no CORS needed |

Do not add staging origins, localhost, or partner domains to the production allowlist without a clear need. Development environments require a separate policy rather than sharing a permissive configuration with production.

## 3. Designing a secure CORS allowlist

### 3.1. Allow only specific origins

For APIs handling private data or using credentials, compare the origin against a configured allowlist. For example:

```text
allowedOrigins = {
    "https://app.example.com",
    "https://admin.example.com"
}

if request.origin exactly matches an allowed origin:
    return Access-Control-Allow-Origin: that exact origin
else:
    do not grant CORS access
```

An origin is a scheme/host/port tuple, excluding the path. Perform exact matching against parsed and canonicalized origins; do not use `contains`, broad regexes, or boundary-less suffix checks.

Examples of dangerous checks:

```java
origin.contains("example.com")
origin.endsWith("example.com")
```

These can accept `https://example.com.attacker.test` or `https://notexample.com`. If subdomains must be supported, explicitly specify the allowed subdomains or validate the hostname suffix with a dot boundary after canonicalization, while also restricting scheme and port.

### 3.2. Do not reflect arbitrary Origins

A common mistake is reading the `Origin` header and echoing it straight back into `Access-Control-Allow-Origin` without validation. That allows every website to be permitted by browsers to read responses.

Do not do this:

```text
Access-Control-Allow-Origin: <value received from request Origin>
```

unless the value has been verified against an allowlist. If the origin is disallowed, omit the CORS grant headers for that origin. Do not fall back to `*`.

The `Origin` header is set by browsers in CORS contexts, but non-browser clients can send any value they want. Therefore, never treat it as an identity or proof of authorization.

### 3.3. Be careful with the `null` origin

Browsers can send `Origin: null` in certain contexts such as sandboxed iframes, `file:` documents, or opaque origins. Do not broadly allow `null` to “support local files” because many untrusted contexts produce this origin.

If a special use case genuinely requires it, isolate it to its own environment and flow, and never enable it on production APIs containing sensitive data.

### 3.4. Wildcards are only suitable for public resources without credentials

For APIs serving public, non-sensitive data without cross-origin credentials, you may consider:

```http
Access-Control-Allow-Origin: *
```

Browsers reject the wildcard `Access-Control-Allow-Origin: *` when a request is made in credentialed mode. Never combine a wildcard with `Access-Control-Allow-Credentials: true`.

Do not assume that a public read endpoint makes all methods public. Write endpoints, quota-bound endpoints, or cost-incurring endpoints still require authentication, authorization, and business rules even if read responses use a wildcard.

## 4. Credentialed CORS and cookies

### 4.1. When is `Access-Control-Allow-Credentials` needed?

When a browser performs a cross-origin fetch in credentialed mode, such as sending a session cookie, the server must return:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
```

The valid value for `Access-Control-Allow-Credentials` is the string `true`. The origin must be a specific allowed origin, not `*`.

Browser-side example:

```javascript
fetch("https://api.example.com/me", {
  method: "GET",
  credentials: "include"
});
```

The server must still authenticate the session and enforce permissions as usual. CORS only permits the browser to share the response with the calling page; it does not turn an allowed origin into an authenticated user.

### 4.2. CORS and cookie SameSite are two distinct layers

Whether cookies are sent in cross-site contexts also depends on `SameSite`, `Secure`, domain, path, and browser policies. For instance, `SameSite=None` cookies require `Secure`; `SameSite=Lax` or `Strict` cookies behave more restrictively in cross-site requests.

Do not treat `SameSite` as an absolute CSRF solution for every architecture. Consider same-site subdomains, navigation flows, browser compatibility, and authentication methods. With cookie authentication, use CSRF tokens or appropriate anti-CSRF mechanisms for state-changing operations.

Session cookies should typically include:

```http
Set-Cookie: SESSION=...; Path=/; Secure; HttpOnly; SameSite=Lax
```

Use `SameSite=None` only when sending cookies in cross-site contexts is truly required and proper CSRF protection is in place. Limit `Domain` so cookies are not shared across unnecessary subdomains.

### 4.3. Do not use CORS to protect write endpoints

For `POST`, `PUT`, `PATCH`, or `DELETE`, enforce:

- Server-side authentication and authorization.
- CSRF protection if credentials are sent automatically by the browser, especially session cookies.
- Input validation and business-state checks.
- Idempotency/rate limiting when operations create side effects or costs.
- Auditing for sensitive actions.

Do not rely on the browser blocking responses to assume a request cannot cause impact. Misconfigured CORS can leak responses; missing CSRF controls can allow valid HTTP requests to execute on the user's behalf.

## 5. Preflight requests

### 5.1. What is a preflight request?

Before certain cross-origin requests, the browser sends an `OPTIONS` preflight request to ask the server whether the intended origin, method, and headers are allowed.

Example:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type, x-request-id
```

The server can respond with:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

The browser uses this response to decide whether to send the actual request. Preflight requests normally do not carry cookies or credentials from the actual request. Therefore, CORS handling must be positioned correctly in the security filter chain so `OPTIONS` preflight requests can be processed without exposing or granting access to endpoints.

### 5.2. Allow only required methods and headers

Do not default to allowing all methods such as `GET, POST, PUT, PATCH, DELETE, OPTIONS, TRACE`. `TRACE` is rarely needed for APIs. Allow only the exact methods the frontend actually uses.

Similarly, `Access-Control-Allow-Headers` should restrict to needed headers such as `Authorization`, `Content-Type`, `X-Request-ID`, or versioning headers. Do not allow every header just to avoid updating configuration.

`Access-Control-Expose-Headers` should only expose response headers that browser JavaScript needs to read, such as `X-Request-ID` or `Content-Disposition` when a filename is needed. Do not expose cookies, internal routing headers, or metadata not meant for clients.

### 5.3. Caching preflight responses properly

`Access-Control-Max-Age` tells the browser to cache the preflight result for a specified duration. Long durations reduce `OPTIONS` volume but delay policy updates from taking effect in browsers that already cached the result. Choose the lifetime based on operational needs and revocation responsiveness.

If CORS responses vary by `Origin`, return `Vary: Origin` so shared caches do not serve one origin's response to another origin. If preflight responses also vary by `Access-Control-Request-Method` or `Access-Control-Request-Headers`, include those headers in `Vary` when intermediary caches may store the response.

Do not cache responses containing personal data as public resources. CORS caching and HTTP response caching are separate concerns; sensitive data still needs appropriate `Cache-Control`.

### 5.4. Do not blindly permit all OPTIONS requests

Some frameworks must process preflight requests before authentication. However, do not turn every `OPTIONS` request into endpoint access or disable authorization. Handle CORS preflight strictly according to the origin/method/header policy; the actual request must still pass through authentication, authorization, and validation.

## 6. `Vary: Origin` and cache correctness

When a server returns a specific origin based on the request, the response requires:

```http
Vary: Origin
```

Otherwise, a CDN or reverse proxy may cache a response containing `Access-Control-Allow-Origin: https://app.example.com` and serve it to a request from a different origin. This is a cache policy defect that can cause inconsistent CORS behavior.

For preflight responses cached by method and request headers, consider:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Ensure gateways/CDNs do not strip `Vary` or merge multiple values incorrectly. When multiple layers generate CORS headers, designate one primary owner to avoid duplicate or conflicting headers.

## 7. TLS: protecting connections and verifying servers

### 7.1. What does TLS protect?

TLS provides encryption in transit, integrity verification, and server authentication via certificates. With mutual TLS, clients also present certificates so the server verifies the caller's identity.

TLS does not decide which objects a user may read, does not prevent BOLA/BFLA, and does not verify business permissions. A valid HTTPS connection can still carry unauthorized requests or excessive data.

### 7.2. TLS versions and cipher suites

For modern production systems, prefer TLS 1.3 and support TLS 1.2 when compatibility is required. Disable SSLv3, TLS 1.0, and TLS 1.1; remove weak cipher suites, obsolete key-exchange algorithms, and unnecessary downgrade configurations.

Prefer cipher suite profiles managed by modern TLS/server platforms rather than maintaining long custom lists manually. Check listeners at the CDN, load balancer, ingress, gateway, and application server; one weak layer can become the effective entry point.

Do not enable TLS 1.3 at a single tier and assume the entire path is secure. Verify the actual negotiated TLS version from client to public edge and from edge to backend.

### 7.3. Certificate chains and hostname verification

Servers need certificates that:

- Are issued by a CA that clients expect to trust.
- Are valid and include a complete chain to an appropriate trust anchor.
- Have a Subject Alternative Name (SAN) matching the hostname clients connect to.
- Use keys and algorithms compliant with current policy.
- Have protected private keys and a renewal/rotation process.

Clients must verify both the certificate chain and hostname. Do not disable hostname verification in production to “fix” certificate errors. For service-to-service traffic, certificates may be issued by a private CA or workload identity system, but clients must still verify identity according to trust policy.

Do not check only expiration dates. Monitor upcoming expirations, chain errors, SAN mismatches, key rotations, and CA changes. Wildcard certificates have broad scope; use them only when the corresponding domains/subdomains and private keys are tightly governed.

### 7.4. Client-side TLS verification

Backends calling external APIs must verify the target server's certificate. Do not configure trust-all managers, always-true hostname verifiers, or disable certificate validation in production. For private CAs, install the proper trust anchor and scope trust rather than trusting every self-signed certificate.

If service-to-service communication needs mutual authentication, use mTLS with dedicated workload certificates. This authenticates the workload at the transport layer; the service must still enforce scope, endpoint, object, and tenant authorization.

## 8. TLS termination and trust boundaries

### 8.1. Where does TLS terminate?

In many architectures, TLS terminates at a CDN, load balancer, ingress, or API gateway. From that point to the application server, traffic may use HTTP or a second TLS hop.

```mermaid
flowchart LR
    C[Browser / API Client] -->|HTTPS + TLS| E[CDN / Load Balancer]
    E -->|HTTPS or HTTP within trusted network| G[API Gateway / Ingress]
    G -->|HTTPS or HTTP per trust boundary| A[Application]
    A -->|TLS / mTLS| D[Internal Service]
```

Using HTTP between two components is acceptable only when the link lies within a controlled trust boundary with proper network isolation and is permitted by the threat model. If traffic traverses shared networks, multi-tenant nodes, or untrusted infrastructure, require TLS between hops.

### 8.2. Forwarded headers must come from trusted proxies

Gateways may send `Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host`, or `X-Forwarded-For` so the application knows the original request attributes. If the backend trusts these headers from any client, attackers can spoof scheme/host/IP, affecting redirects, secure cookies, audits, or generated URLs in responses.

Process forwarded headers only when requests arrive from trusted proxies or load balancers. Proxies should strip client-supplied headers and write verified values; the backend should restrict its trusted proxy list and block direct access that bypasses the proxy if required by the design.

Never use `X-Forwarded-Proto: https` as proof that the client connected over HTTPS if clients can supply that header directly. TLS state must be established at a trusted edge and conveyed across a protected trust boundary.

### 8.3. Redirecting HTTP to HTTPS

Public endpoints should redirect HTTP requests to HTTPS at the edge or appropriate listener. Redirects do not protect sensitive requests already sent over HTTP before the redirect happens; therefore, never send credentials or sensitive data over HTTP expecting a server redirect to protect them.

Do not construct redirect URLs from an arbitrary `Host` header. Use a configured public hostname or a forwarded host strictly from a trusted proxy. If an API endpoint does not need to support HTTP at all, reject HTTP connections instead of redirecting.

## 9. HSTS (HTTP Strict Transport Security)

### 9.1. How does HSTS work?

HSTS tells browsers that a domain should only be accessed over HTTPS for a specified duration. The browser stores the policy and automatically upgrades HTTP navigations to HTTPS before sending requests on subsequent visits.

Example:

```http
Strict-Transport-Security: max-age=31536000
```

HSTS is accepted by browsers only from valid HTTPS responses. Sending this header over HTTP does not establish a trusted policy. HSTS does not replace a valid TLS certificate, does not protect clients that do not support HSTS, and does not automatically apply to all HTTP clients such as `curl` or mobile applications.

### 9.2. `includeSubDomains` and preload

You can use:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

`includeSubDomains` applies the policy to subdomains. Enable it only when every subdomain in scope reliably supports HTTPS, including legacy systems, auxiliary service domains, and browser-accessible environments. If any subdomain only supports HTTP, users may lose access once the policy is cached.

`preload` can place a domain into browser HSTS preload lists. This is a long-term operational commitment with its own submission and removal process; do not add it merely to satisfy a checklist. Ensure all covered domains/subdomains are ready before registering.

### 9.3. Choosing max-age and rolling out in stages

When rolling out initially, start with a short duration on domains confirmed to serve HTTPS cleanly, monitor for issues, and then increase gradually. For stable domains, longer lifetimes keep the browser policy active. If removal is ever needed, browsers retain the policy until `max-age` expires, so plan transitions carefully.

HSTS is most relevant for browser-facing domains. For APIs called only by services or native clients, HTTPS and certificate validation are still essential; HSTS is not a substitute for TLS policy in those clients.

## 10. Security headers for APIs and browser-facing endpoints

Not every header makes sense on every response. Distinguish pure JSON APIs, HTML login/admin pages, Swagger/OpenAPI UIs, and file downloads.

### 10.1. `X-Content-Type-Options: nosniff`

This header instructs browsers not to guess MIME types from content when handling certain resource types. APIs should return an accurate `Content-Type`, such as `application/json`, and may include:

```http
X-Content-Type-Options: nosniff
```

This is particularly useful when endpoints return content that browsers might interpret as scripts/styles or when serving files. `nosniff` does not replace upload/download content validation and does not make untrusted HTML safe.

### 10.2. `Cache-Control` for sensitive data

Responses containing profiles, tokens, payment details, or private tenant data should carry an appropriate cache policy. For example:

```http
Cache-Control: no-store
```

`no-store` instructs caches not to store the response. For data that may be cached privately for a single user in specific scenarios, `private` with a short lifetime may be used after evaluating shared caches, browser caches, and sensitivity. Never set `public` or long cache lifetimes on personal responses just for gateway performance.

`Cache-Control` does not replace authorization. If a CDN caches private responses under the wrong key or ignores cookies/`Authorization`, data can leak across users or tenants. Inspect both CDN cache keys and cache-bypass policies.

### 10.3. Content Security Policy (CSP)

CSP primarily applies to HTML documents rendered by browsers, such as:

- Login or administrative pages.
- Swagger UI / OpenAPI documentation UIs.
- OAuth/OIDC callback pages.
- Frontend web pages served on the same domain as the API.

A CSP can start with a restrictive policy such as:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

Actual policies must reflect the application's script, style, image, font, connect, and frame dependencies. Use nonces or hashes for inline scripts when needed; avoid `unsafe-inline`/`unsafe-eval` wherever possible. `Content-Security-Policy-Report-Only` can be deployed first to observe violations before enforcing.

Pure JSON APIs do not need a complex CSP because browsers do not render JSON as HTML documents in the same way. Apply CSP to HTML/UI responses; do not blindly copy an arbitrary policy onto every endpoint without understanding its effect.

### 10.4. `frame-ancestors` and `X-Frame-Options`

To prevent sensitive HTML pages from being embedded in frames for clickjacking, CSP can use:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Or restrict to specific parent origins. `X-Frame-Options: DENY` is an older mechanism still useful for legacy browser compatibility, while CSP `frame-ancestors` is the modern choice. Both headers apply to browser-rendered content such as login/admin/docs pages, not as an authorization layer for JSON APIs.

### 10.5. `Referrer-Policy` and `Permissions-Policy`

For HTML pages, `Referrer-Policy: no-referrer` or a less strict policy can limit URLs sent in `Referer` during navigation. Choose a policy aligned with analytics and privacy needs; avoid letting query strings containing secrets leak to external sites.

`Permissions-Policy` restricts browser features such as camera, microphone, or geolocation within documents. It is intended for UIs and does not replace server-side API permissions.

### 10.6. Removing technology-disclosing headers

You can disable or normalize `Server`, `X-Powered-By`, and unnecessary debug headers. Hiding version headers only marginally reduces fingerprinting; real security depends on keeping frameworks, dependencies, and TLS configurations updated and properly configured.

Do not remove HTTP headers needed for semantics or security such as `WWW-Authenticate`, `Retry-After`, `Content-Type`, or `Vary` just to make responses look minimal.

## 11. Cookies and related response headers

If the API uses session cookies, consider:

| Attribute | Purpose | Notes |
|---|---|---|
| `Secure` | Send cookie only over HTTPS | Enable for production session cookies |
| `HttpOnly` | Prevent JavaScript from reading the cookie | Reduces cookie theft via XSS; does not prevent CSRF |
| `SameSite` | Restrict cookies in cross-site contexts | Choose `Lax`, `Strict`, or `None` per flow; `None` requires `Secure` |
| `Path` | Limit paths where the cookie is sent | Do not treat as a strong security boundary |
| `Domain` | Specify hosts receiving the cookie | Avoid sharing cookies with all subdomains unnecessarily |

Do not return session tokens in JSON if the architecture uses `HttpOnly` cookies. Conversely, if using client-supplied bearer tokens, protect token storage in the browser and never log tokens. The CORS allowlist must reflect the exact origins allowed to read responses, while cookie policies and CSRF protection handle the remaining risks.

## 12. Configuring CORS and security headers in Spring

### 12.1. Explicit CORS configuration

In Spring, centralize CORS configuration by required origins, methods, headers, and credentials. Example:

```java
@Configuration
class ApiCorsConfig {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of(
            "https://app.example.com",
            "https://admin.example.com"
        ));
        config.setAllowedMethods(List.of(
            "GET", "POST", "PATCH", "DELETE", "OPTIONS"
        ));
        config.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-Request-ID"
        ));
        config.setExposedHeaders(List.of("X-Request-ID"));
        config.setAllowCredentials(true);
        config.setMaxAge(Duration.ofMinutes(10));

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
```

This example uses fixed origins for production. Never enable `allowedOrigins("*")` with `allowCredentials(true)`. If dynamic origins are needed, use an allowlist and normalized origin comparison; do not reflect arbitrary request values.

### 12.2. Positioning CORS properly in Spring Security

Spring Security must process CORS before authentication steps that might reject preflight requests, since preflight requests normally carry no cookies. Example configuration:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .cors(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/actuator/health").permitAll()
            .requestMatchers("/api/admin/**").hasAuthority("SCOPE_admin")
            .anyRequest().authenticated()
        )
        .build();
}
```

`cors()` enables CORS integration inside the filter chain; authorization rules still apply to actual requests. Never `permitAll()` all of `/api/**` just to make preflight work. Test `OPTIONS` preflight separately and verify that subsequent `PATCH`/`POST` requests still require credentials, scopes, and object authorization.

If multiple `CorsConfigurationSource` beans, filter chains, or gateway policies exist, verify which configuration actually applies to each route. Avoid configuring CORS simultaneously in both the gateway and the application with two different allowlists.

### 12.3. Security headers in Spring

Spring Security provides several default headers and allows additional customization. Illustrative example:

```java
http.headers(headers -> headers
    .contentTypeOptions(Customizer.withDefaults())
    .httpStrictTransportSecurity(hsts -> hsts
        .includeSubDomains(true)
        .maxAgeInSeconds(31_536_000)
    )
);
```

Enable `includeSubDomains` only after verifying that every subdomain in scope uses HTTPS. HSTS is typically emitted at the public edge; if the gateway terminates TLS, configure the header there and verify the backend does not overwrite or remove it.

For HTML docs/admin pages, configure dedicated CSP and frame policies. Do not assume framework default `X-Frame-Options` or CSP fits every UI; test Swagger UI, OAuth callbacks, and legitimately embedded pages.

## 13. Configuration at reverse proxies, gateways, and ingress

### 13.1. Designate a single owner for each policy

An applicable architecture could assign:

| Policy | Typically appropriate location | What to verify |
|---|---|---|
| Public TLS certificates and protocols | CDN/load balancer/ingress | TLS version, chain, SAN, renewal, and redirect |
| Backend hop TLS | Gateway/ingress and application listener | Encryption across trust boundaries, certificate verification if TLS is used |
| CORS | API gateway or application security layer | Single consistent policy source, preflight, and error responses |
| HSTS | Public HTTPS edge | Header emitted only over HTTPS, not stripped by backend |
| `nosniff`, cache policy | Gateway or application | Applied to both error and success responses |
| CSP/frame policy | Web server serving HTML/docs | Not misapplied to JSON APIs; not overridden |
| Cookie attributes | Component issuing `Set-Cookie` | `Secure`, `HttpOnly`, `SameSite` not lost through proxy |

Whether a policy lives at the gateway or application is less important than having a clear owner, no bypass paths, and final responses matching the contract.

### 13.2. Avoid duplicate or conflicting headers

If the gateway adds `Access-Control-Allow-Origin` while the application also adds a different one, clients may receive invalid multiple values or inconsistent behavior. Similarly, two layers might emit HSTS with different `max-age` values, or one layer might delete `Cache-Control`.

Establish a single authoritative source per header/policy. If the gateway must override, configure it to strip the old header before adding the canonical one. Test responses through the public endpoint, not solely by hitting the application port directly.

### 13.3. Protect direct origin access

If public traffic must traverse a CDN/gateway for TLS, WAF, and CORS enforcement, the origin server should not be directly reachable from the Internet. Use network ACLs/security groups, private listeners, or proper gateway-to-origin authentication. If the origin remains directly reachable, verify that identical headers and security policies apply compared to the public path.

## 14. Testing CORS, TLS, and security headers

### 14.1. Testing CORS

| Test case | Request | Expected result |
|---|---|---|
| Allowed origin | Origin on allowlist | Returns exactly one matching `Access-Control-Allow-Origin` |
| Unknown origin | Origin outside allowlist | Does not grant CORS; does not reflect origin |
| Suffix spoofing | `https://example.com.attacker.test` | Rejected |
| Null origin | `Origin: null` | Rejected unless an approved special use case |
| Credentialed request | Valid origin and credentials mode `include` | Specific origin, `Allow-Credentials: true`, appropriate cookie policy |
| Wildcard + credentials | Configuration with `*` and credentials | Configuration rejected/reviewed; no invalid response emitted |
| Preflight | OPTIONS with valid method/header | Returns allowlisted methods/headers and executes no side effects |
| Disallowed method | Preflight requesting disallowed method | Does not grant `Access-Control-Allow-Methods` for that method |
| Disallowed header | Preflight requesting disallowed header | Does not grant access for that header |
| Cache | Origin A then Origin B through shared cache | `Vary: Origin` prevents mis-serving cached response |
| Actual request authorization | Preflight allowed but missing token or CSRF token | Actual request still rejected per security policy |
| Error responses | API returns 401/403/500 to valid origin | Consistent CORS behavior without leaking error details |

### 14.2. Testing TLS

- Only TLS 1.2/1.3 can be negotiated per policy.
- Certificate chain is valid, SAN matches hostname, and certificate is not expired.
- Wrong-hostname certificates, untrusted self-signed certificates, or incomplete chains are rejected.
- HTTP does not transmit credentials before redirecting to HTTPS.
- Backend hops are encrypted when crossing protected trust boundaries.
- Service clients reject invalid certificates; no trust-all fallback exists.
- Certificate renewal/rotation completes before expiration without outage.
- Gateways and origins reject direct paths that violate the architecture.

### 14.3. Testing security headers

Inspect final responses across route categories:

- Success JSON, error JSON, 401, 403, 404, 429, and 500.
- HTTP-to-HTTPS redirects and inter-route redirects.
- Login/admin pages, Swagger UI/OpenAPI docs, and OAuth callbacks.
- File downloads, upload errors, and cacheable responses.
- Public health endpoints and protected diagnostics endpoints.

Verify `Content-Type`, `X-Content-Type-Options`, `Cache-Control`, HSTS, CSP/frame policies, cookie attributes, and CORS headers. Ensure there are no duplicate headers, conflicting values, or leaked debug headers.

Browser developer tools help inspect preflight requests and console CORS errors, but automated integration tests and external TLS checks are required to verify the real configuration.

## 15. Logging, monitoring, and operations

### 15.1. CORS telemetry

Monitor:

- Rejected origins by route and client type.
- Preflight success/failure rates.
- Requested methods/headers not on the allowlist.
- CORS policy mismatches between gateway and application.
- Miscached responses or missing `Vary: Origin`.

Do not log cookies, bearer tokens, or full request headers just to investigate CORS. Normalized origins, route templates, and policy decisions may be logged under appropriate retention and access controls.

### 15.2. TLS and certificate monitoring

Monitor certificate expiration, chain validation, SAN mismatches, handshake failures, TLS version/cipher distributions, and backend TLS errors. Configure alerts far enough ahead of expiration to allow time for renewal and resolving DNS/CA issues.

Monitor both public certificates and internal/mTLS certificates. Track trust bundle and private CA changes. Never log private keys or secret contents.

### 15.3. Configuration change management

Every CORS/TLS/header change needs an owner, target environment, justification, and rollback plan. Never apply a temporary wildcard to fix a production issue without an expiration deadline. Security header and CORS configurations should be versioned with deployments; certificate renewals should be automated with alerting.

When a misconfiguration is discovered:

1. Identify affected routes, origins/clients, and response paths.
2. Narrow the allowlist or fix headers at the authoritative layer.
3. If credentials/cookies or data were exposed, assess scope and revoke sessions/tokens as needed.
4. Check caches/CDNs to stop serving responses with the old policy.
5. Verify TLS/certificates and backend hops.
6. Add regression tests and monitor after rollout.

## 16. Pre-release checklist

- [ ] Enable CORS only for browser origins that genuinely need to call the API.
- [ ] Parse/canonicalize origins and match against an exact allowlist; never reflect arbitrarily.
- [ ] Do not broadly allow `Origin: null` or wildcards.
- [ ] Never use `Access-Control-Allow-Origin: *` alongside credentialed CORS.
- [ ] Restrict methods, request headers, and exposed response headers to only required values.
- [ ] Position preflight handling properly; actual requests still go through authentication, authorization, and CSRF protection.
- [ ] Dynamic origin responses include `Vary: Origin`; preflight caches include appropriate `Vary` headers.
- [ ] Cookies use `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` aligned with the threat model.
- [ ] TLS 1.0/1.1 and weak protocols are disabled; TLS 1.2/1.3 are configured per policy.
- [ ] Certificate chains and hostnames/SANs are verified; private keys are protected and certificates rotated.
- [ ] TLS termination and backend hops follow trust boundaries; forwarded headers are trusted only from trusted proxies.
- [ ] Clients are never required to send credentials over HTTP or rely on redirects to protect data; HSTS is emitted only over HTTPS.
- [ ] `includeSubDomains`/preload are enabled only after all in-scope domains are ready.
- [ ] `nosniff`, cache policies, and appropriate headers apply to both success and error responses.
- [ ] CSP/frame policies apply to HTML/docs/UI; they are not mistaken for JSON API authorization.
- [ ] Health/debug/actuator endpoints and direct origin access are properly restricted.
- [ ] No duplicate or conflicting headers exist between the gateway and application.
- [ ] Tests cover allowed/denied CORS, preflight, credentials, caching, TLS, and all response categories.
- [ ] Monitoring tracks rejected origins, preflight failures, handshake errors, and certificate expiration.

## Conclusion

CORS decides whether browsers may read cross-origin responses; TLS protects transport connections and authenticates peers; security headers guide browsers to handle responses more safely. Configure each layer according to its true role: exact origin allowlists, bounded preflight, separate credential and CSRF handling, verified TLS/certificates across all trust boundaries, controlled HSTS rollout, and headers tailored to JSON APIs or HTML UIs. Testing final responses through the gateway and monitoring configurations helps prevent mismatches that commonly arise between applications and infrastructure.
