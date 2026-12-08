# Requests from Servers or Mobile Apps Are Not Restricted by CORS

Cross-Origin Resource Sharing (CORS) is a web browser mechanism that controls whether JavaScript at one origin is allowed to read a response from another origin. CORS relaxes or restricts response-reading permissions according to a policy published by the server; it does not authenticate the caller and does not decide whether the caller has permission to access the data.

An API can still be called directly using `curl`, Postman, a backend service, a script, or a native mobile application without being subject to the browser's CORS mechanism. Therefore, if the server relies solely on CORS to protect an endpoint, data can still be accessed via non-browser clients. API security must enforce authentication, function authorization, object authorization, and tenant isolation on the server for every request, regardless of whether the request comes from a browser, a mobile app, or another service.

## 1. What problem does CORS solve?

Browsers apply the Same-Origin Policy (SOP) to restrict a web page from reading data from another origin. An origin is defined by the tuple:

- Scheme, for example `https`.
- Host, for example `app.example.test`.
- Port, for example `443`.

Accordingly, `https://app.example.test` and `https://api.example.test` are two different origins even though they share the same root domain. `http://app.example.test` is also different from `https://app.example.test` because the scheme differs.

SOP prevents a web page from arbitrarily using JavaScript to read responses from another website. CORS allows the server to specify which origins the browser permits to read a response using response headers such as:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
```

The browser reads these headers and decides whether to allow JavaScript to access the response. The server still receives requests under normal HTTP mechanics; CORS is not an authentication layer sitting in front of the controller.

## 2. Why are requests from servers or mobile apps not restricted by CORS?

CORS is a policy enforced by the browser's user agent. A standard HTTP client has no obligation to enforce CORS. For example:

| Client | Subject to browser CORS enforcement? | What must protect the API? |
|---|---|---|
| JavaScript `fetch` in a browser | Yes | CORS for response-reading permission; server still needs authentication/authorization |
| `XMLHttpRequest` in a browser | Yes | Same as `fetch` |
| HTML form or navigation | Not like `fetch` response-reading mechanics; browsers have separate SOP restrictions | CSRF protection and server-side authorization |
| `curl` or Postman | No | Authentication, authorization, rate limit, and validation |
| Backend service calling an HTTP API | No | Workload identity, mTLS/OAuth, permission, and object policy |
| Mobile app using a native HTTP stack | Typically no | Secure token storage, TLS, authentication, and authorization |
| WebView running JavaScript | Possibly yes, depending on the engine and how network calls are made | CORS for web content inside the WebView; API still needs authorization |
| React Native or hybrid framework | Depends on networking implementation | Do not assume CORS is always applied; verify the actual stack and protect the server |

For example, a user can call the API from a terminal:

```bash
curl -i https://api.example.test/api/invoices/INV-1001 \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

`curl` does not need `Access-Control-Allow-Origin` to send a request or read the response. If the token is valid and the server does not check permissions on the invoice, the request can still return out-of-scope data.

Similarly, a native mobile app can call the API using the operating system's networking library. Running outside a browser does not make the app's API automatically safer; the server must still verify the token, scope, tenant, and object permissions.

## 3. CORS is not authentication or authorization

These mechanisms have different goals:

| Mechanism | Question answered | Where it is enforced |
|---|---|---|
| CORS | Is JavaScript from this origin allowed by the browser to read the response? | Browser based on server response headers |
| Authentication | Who is the caller? Is the credential valid? | Server or identity-aware gateway/service |
| Function authorization | Is the caller allowed to invoke this function? | Server-side policy |
| Object authorization | Is the caller allowed to operate on this specific object? | Service/domain/data layer |
| Tenant isolation | Is the request restricted to a valid tenant? | Server-side context, query, cache, and storage policy |
| CSRF protection | Is the request exploiting another site to make the browser automatically send credentials? | Server and browser cookie/request controls |

Do not write logic like "if the origin is in the allowlist, allow reading the data." A CORS-allowed origin does not prove the user is signed in or has permission on the object. A request from a valid origin can still carry a token belonging to a user without permission.

Conversely, a request without an `Origin` header does not mean the request is trusted. Server-to-server clients, `curl`, and many mobile clients do not send `Origin`; any client can also fabricate this header itself.

## 4. How does browser CORS work?

For certain simple cross-origin requests, the browser may send the request directly and only allow JavaScript to read the response if the CORS response headers match. For requests requiring a preflight, the browser sends `OPTIONS` first to ask the server whether the intended method and headers are allowed.

```mermaid
sequenceDiagram
    participant JS as JavaScript at app.example.test
    participant B as Browser
    participant API as api.example.test
    JS->>B: cross-origin fetch (PATCH + Authorization)
    B->>API: OPTIONS preflight + Origin + requested method/headers
    API-->>B: Access-Control-Allow-Origin/Methods/Headers
    alt Preflight allowed
        B->>API: Actual PATCH request
        API->>API: Authentication + authorization + business logic
        API-->>B: Response
        B-->>JS: Allow reading response if CORS is valid
    else Preflight denied
        B-->>JS: CORS error; actual request is not sent
    end
```

Preflight is typically triggered by methods such as `PUT`, `PATCH`, `DELETE` or requests containing headers outside the CORS-safelisted group, such as `Authorization` or `Content-Type: application/json`. The exact details depend on the actual method, headers, and content type.

The key point: preflight is a step where the browser asks ahead of time before sending certain types of requests. It does not replace server-side permission checks on the actual request. A non-browser client can skip preflight entirely and call the method directly.

## 5. Simple requests can still reach the server even when JavaScript cannot read the response

This is an easily misunderstood point. For requests in the simple request category, the browser can send a cross-origin request without a preflight. If the response lacks matching CORS headers, JavaScript cannot read the response, but the request may already have been processed by the server.

For example, a malicious page can create a form that submits a request to a website where the user is logged in. The browser may automatically attach matching cookies according to cookie policy. CORS may stop the malicious page from reading the response, but it does not necessarily stop the request from changing state.

Therefore, do not use CORS as CSRF protection. For state-changing endpoints based on cookies/sessions, you need a CSRF token or equivalent mechanism, `Origin`/`Referer` checks according to policy where appropriate, proper `SameSite` configuration, and avoiding state-changing operations via `GET`.

## 6. The `Origin` header is not proof of identity

Browsers normally set `Origin` automatically for CORS-related requests. However, a non-browser HTTP client can send an arbitrary `Origin` header:

```http
GET /api/admin/users HTTP/1.1
Host: api.example.test
Origin: https://trusted-frontend.example.test
```

An attacker using `curl` can add `Origin` as shown above. Consequently, the server must not use `Origin` as proof that the request actually came from a trusted frontend or that the user holds administrative privileges.

`Origin` is useful for CORS and can serve as a signal in CSRF defense for browser flows. It does not replace credentials, client identity, permissions, or tenant context. If a request requires authentication, the server must verify the token/session/mTLS according to the contract regardless of whether the `Origin` header is valid.

## 7. Misconfigured CORS can create risks for browsers

Even though CORS is not authorization, an overly permissive configuration can still allow a malicious website to read responses containing user data if the browser sends credentials.

Configurations to avoid:

- Reflecting any `Origin` value into `Access-Control-Allow-Origin` without checking an allowlist.
- Using overly broad wildcards or domain regexes, such as accepting all subdomains controlled by third parties.
- Allowing `Origin: null` without a clear need and risk analysis.
- Combining credentialed requests with an invalid allow-origin wildcard or an insecure workaround mechanism.
- Allowing overly broad methods/headers unnecessarily.
- Enabling credentials for staging, preview origins, or legacy domains that are no longer controlled.
- Using naive suffix matching, such as checking whether a string ends with `example.test`, allowing `attackerexample.test` to slip through.

With credentialed CORS, the server must return a specific allowed origin instead of `*`, and typically needs `Access-Control-Allow-Credentials: true`. If the response varies by `Origin`, `Vary: Origin` must be emitted so caches do not serve a response generated for one origin to another origin.

## 8. Configuring CORS with a strict allowlist

Allow only the origins that genuinely need to call the API from a browser. An origin includes scheme, host, and port; do not include a path. For example:

```text
https://app.example.test
https://admin.example.test
https://localhost:3000
```

Development origins should be separated from production. Do not put `http://*`, all subdomains, or uncontrolled preview domains into the production allowlist.

Example response for an allowed request:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-Id
Access-Control-Expose-Headers: X-Request-Id
Access-Control-Max-Age: 600
Vary: Origin
```

`Access-Control-Allow-Headers` tells the browser which request headers are allowed in a cross-origin request requiring preflight. `Access-Control-Expose-Headers` tells JavaScript which response headers beyond the default exposed set may be read. `Access-Control-Max-Age` lets the browser cache the preflight result for a limited time.

Do not add headers just because they "might be needed later." A narrow method/header allowlist makes the policy easier to audit and reduces the configuration surface.

## 9. Credentialed CORS and cookies

If the frontend uses cookies/sessions for cross-origin requests, the browser must be configured to send credentials, for example `fetch(..., { credentials: "include" })`. The server must return the specific origin and:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Under the CORS standard, `Access-Control-Allow-Origin: *` cannot be used together with `Access-Control-Allow-Credentials: true`. Workaround configurations that reflect the origin create risks unless validated strictly against an allowlist.

Cross-site cookies are also governed by `SameSite`, `Secure`, domain/path attributes, and browser policies. CORS does not cause cookies to be sent automatically; the client must request credentials and the cookie must qualify to be sent. Conversely, CORS does not replace CSRF protection when cookies are automatically attached by the browser.

## 10. Example CORS configuration in Spring Boot

CORS can be configured centrally using `CorsConfigurationSource` and enabled in Spring Security:

```java
@Configuration
@EnableWebSecurity
class SecurityConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of(
                "https://app.example.test",
                "https://admin.example.test"));
        config.setAllowedMethods(List.of(
                "GET", "POST", "PATCH", "DELETE", "OPTIONS"));
        config.setAllowedHeaders(List.of(
                "Authorization", "Content-Type", "X-Request-Id"));
        config.setExposedHeaders(List.of("X-Request-Id"));
        config.setAllowCredentials(false);
        config.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/api/public/**").permitAll()
                        .requestMatchers("/api/admin/**")
                            .hasAuthority("SCOPE_admin:access")
                        .anyRequest().authenticated())
                .oauth2ResourceServer(oauth -> oauth.jwt(
                        Customizer.withDefaults()))
                .build();
    }
}
```

This is an illustrative configuration example. Imports, dependencies, and authentication/CSRF policies must be added according to your application. With a bearer token in the Authorization header and a stateless API, CSRF may be configured differently compared to a cookie-based application; do not disable CSRF mechanically if the browser sends credentials automatically.

Spring Security needs to process CORS before the authentication step so `OPTIONS` preflight requests are not rejected like ordinary API requests. Enabling `.cors()` with `CorsConfigurationSource` lets the framework integrate the filter in the appropriate order. Do not use `permitAll()` on all `OPTIONS` requests as a substitute for a CORS policy; the CORS filter must verify the origin, method, and preflight headers.

`anyRequest().authenticated()` only verifies that the caller is signed in. Business endpoints still need specific permissions, object authorization, and tenant filtering in the service layer. A CORS allowlist does not replace those checks.

If the frontend genuinely needs cross-origin cookies, set `setAllowCredentials(true)` and keep `allowedOrigins` as a list of specific origins. Do not enable credentials with a wildcard. At the same time, configure appropriate `Secure`, `HttpOnly`, and `SameSite` cookie attributes as well as CSRF defense.

## 11. Example service-to-service calls without CORS

A backend service calling another API does not need CORS to send requests:

```java
WebClient client = WebClient.builder()
        .baseUrl("https://billing.internal.example.test")
        .defaultHeader(HttpHeaders.AUTHORIZATION,
                "Bearer " + serviceAccessToken)
        .build();

Mono<InvoiceResponse> response = client.get()
        .uri("/internal/invoices/{id}", invoiceId)
        .retrieve()
        .bodyToMono(InvoiceResponse.class);
```

This example only illustrates the HTTP call. In production, do not hardcode tokens; obtain short-lived credentials from workload identity/token exchange or a secret manager according to the architecture. The receiving service must still verify issuer, audience, scope, and service identity, then check tenant/object policies. Do not trust that a request arriving from the internal network or lacking an `Origin` header is authorized.

## 12. Example native mobile app not relying on CORS

A native mobile app can send requests via the platform's HTTP client:

```http
GET /api/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer <mobile-access-token>
Accept: application/json
```

The server does not need to return CORS headers for a native HTTP client to read the response. However, the API must still check the token, scope, account state, and data permissions. The mobile app should store refresh tokens in OS-provided secure storage, use TLS, and have rotation/revocation procedures.

Do not embed confidential client secrets in a mobile binary because users can extract them. Native public clients should use the OAuth Authorization Code Flow with PKCE according to the identity provider's guidance. With a WebView, JavaScript running in the browser engine may be subject to CORS; distinguish between requests made by the native networking stack and requests made by WebView JavaScript.

## 13. CORS and CSRF are not the same

CSRF occurs when the browser automatically sends a user's credentials to a site the user did not intend to interact with, causing that site to trigger an unintended action. Cookie sessions require special attention because browsers can attach cookies automatically.

| Scenario | CORS | CSRF |
|---|---|---|
| Cross-origin JavaScript reading a response | CORS decides whether the browser allows reading | Not the primary goal of CSRF |
| HTML form submitting a state-changing request | CORS does not guarantee the request will not reach the server | Can be a CSRF vector if the server relies on cookies |
| `curl` calling an API | CORS enforcement does not apply | Not browser CSRF; still needs authentication/authorization |
| Native mobile app calling an API | Typically CORS does not apply | Not browser cookie CSRF, but tokens and permissions still need protection |
| Cookies automatically sent cross-site | CORS does not replace cookie policy | Needs SameSite, CSRF token, and/or Origin checks by design |

For cookie-authenticated applications, you can combine:

- A CSRF token for state-changing requests.
- `SameSite=Lax` or `Strict` if product flows allow; `None` requires `Secure` and risk assessment.
- Checking `Origin` or `Referer` for state-changing requests according to policy.
- Not using `GET` to change state.
- Checking content type and custom headers where appropriate, without treating a single custom header as a complete solution.

With bearer tokens explicitly attached by JavaScript to the Authorization header and not sent automatically by the browser, the CSRF model differs from cookie sessions. However, XSS can still steal tokens or call APIs within a controlled origin. CORS is not an XSS defense.

## 14. Do not use CORS to protect internal APIs

An internal endpoint does not become secure simply because it has no CORS headers. Server-to-server clients do not need CORS to send requests. If an endpoint is exposed over a private network, an attacker can exploit it via a compromised service, SSRF, or another network path.

Internal APIs still need:

- Workload identity or mTLS to verify the service caller.
- Dedicated audience and scopes for services.
- Function authorization and object/tenant authorization.
- Network segmentation and egress/ingress policies as an additional layer.
- Rate limits, timeouts, and validation.
- Auditing, monitoring, and credential rotation.

Do not allow every request that lacks an `Origin` header. That condition is easily spoofed by clients and can inadvertently open the API to unauthorized scripts or services.

## 15. Testing CORS and authorization with multiple client types

To prove an API is secure, separate browser CORS tests from server-side authorization tests.

| Test | Expected result |
|---|---|
| Browser from an allowlisted origin calling the API | JavaScript can read the response if authentication/authorization succeeds |
| Browser from a non-allowlisted origin calling the API | Browser does not allow JavaScript to read the response; server still applies auth/policy normally |
| Preflight from a valid origin with allowed method/headers | Server returns appropriate CORS preflight headers |
| Preflight with disallowed origin/method/header | Browser does not send the actual request for requests requiring preflight |
| Disallowed simple cross-origin request | Request may reach the server; no CORS permission for JavaScript to read the response |
| `curl` without Origin | Outcome is based on authentication/authorization, not CORS |
| `curl` adding a valid Origin manually | Origin must not be treated as identity or permission |
| Native mobile client calling the API | Outcome is based on token and server-side policy |
| User A reading User B's object with curl | Denied by object authorization |
| Service account calling an out-of-scope function | Denied by function authorization |
| Credentialed CORS with wildcard | Invalid configuration or denied; do not reflect origin arbitrarily |
| `null` origin or spoofed domain suffix | Disallowed unless backed by a clear policy |
| Cross-site cookie state-changing request | CSRF defense blocks unauthorized request |
| Direct request to backend bypassing gateway | Service still verifies identity and authorization |

### Example server-side test with curl

Call the same endpoint with Alice's token but an object ID belonging to Bob:

```bash
curl -i https://api.example.test/api/invoices/INV-BOB \
  -H "Authorization: Bearer $ALICE_ACCESS_TOKEN"
```

The request must be denied by object policy, regardless of whether `Origin` is present. You can add `-H "Origin: https://app.example.test"` to prove the Origin header does not alter the authorization decision.

### Example preflight test

```bash
curl -i -X OPTIONS https://api.example.test/api/invoices/INV-BOB \
  -H "Origin: https://app.example.test" \
  -H "Access-Control-Request-Method: PATCH" \
  -H "Access-Control-Request-Headers: authorization,content-type"
```

`curl` only displays the preflight response; it does not enforce CORS rules like a browser. To verify whether JavaScript is allowed to read the response, browser automation or tests running in a real browser are required.

## 16. Common mistakes

- **"Allowing only the frontend domain makes the API secure."** False: non-browser clients are not subject to CORS enforcement and can call the API directly.
- **"Without CORS headers, requests cannot reach the server."** False: simple requests may still be sent; the browser only blocks JavaScript from reading the response.
- **"A valid Origin proves the request came from the frontend."** False: non-browser clients can set the `Origin` header themselves.
- **"Preflight protects every cross-origin request."** False: not all requests trigger preflight; forms/simple requests behave differently.
- **"CORS replaces CSRF."** False: CORS primarily controls response-reading permission, whereas CSRF concerns the browser automatically sending credentials.
- **"Mobile APIs do not need authorization because the app is installed from the store."** False: APIs can be called by scripts or custom clients; the binary is not a trust boundary.
- **"Internal APIs do not need authentication."** False: internal networks can be compromised or accessed via SSRF/other services.
- **"Enabling CORS in the gateway means the backend does not need permission checks."** False: services must protect objects and business operations at every entry point.

## 17. Design checklist

- [ ] CORS is treated strictly as a browser response-sharing policy, not authentication/authorization.
- [ ] The API checks tokens/sessions/workload identity for all clients according to contract.
- [ ] Function permissions, object permissions, and tenant scope are enforced on the server.
- [ ] `Origin` is not trusted as proof of identity; requests without Origin must still be protected.
- [ ] Origin allowlists match exact scheme/host/port; no arbitrary reflection or weak suffix matching.
- [ ] Credentialed CORS uses specific origins, appropriate `Access-Control-Allow-Credentials`, and `Vary: Origin` when needed.
- [ ] Allowed methods/headers are restricted to the minimum required.
- [ ] Preflight is processed in the proper order before the authentication filter without granting API access.
- [ ] Simple requests and CSRF are evaluated separately; cookie flows have appropriate SameSite/CSRF controls.
- [ ] Native mobile, server-to-server, and direct backend access are tested as browser-independent clients.
- [ ] Both real browser tests for CORS and curl/integration tests for server-side authorization are in place.
- [ ] CORS is not used to protect internal APIs or administrative endpoints.
- [ ] Logs and telemetry do not record tokens/cookies when testing multiple clients.

## Conclusion

CORS is a browser mechanism that controls whether JavaScript may read cross-origin responses. `curl`, Postman, backend services, and native mobile HTTP clients are not constrained by browser CORS enforcement, so they can call APIs directly. Therefore, CORS is solely a response-sharing configuration for frontends; authentication, function authorization, object authorization, tenant isolation, and CSRF protection must be designed separately on the server and in the corresponding browser flows. Test with a browser to verify CORS and with non-browser clients to prove the API still rejects unauthorized callers.
