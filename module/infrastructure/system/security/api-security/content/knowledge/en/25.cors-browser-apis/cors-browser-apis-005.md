# CORS Does Not Replace Authentication

An API can use CORS configuration to allow only JavaScript from `https://app.example.com` to read responses, yet that does not prove a request came from a logged-in user. CORS is the mechanism browsers use to control whether a web page at one origin may read responses from another origin. Authentication verifies the caller's identity; authorization decides what the caller may do on endpoints and objects. These are distinct responsibilities.

For example, a malicious website can submit a form POST to `https://api.example.com/transfer`. If the request qualifies as a simple request under CORS rules, the browser can send the request to the server even though that website's JavaScript cannot read the response. If the API relies on a session cookie without CSRF protection, the operation can still be executed under certain conditions. CORS does not automatically prevent requests and does not replace checks on sessions, tokens, object permissions, or CSRF tokens.

In API Security, CORS is a browser-facing configuration that must be restricted to the proper origins, methods, headers, and credentials. Every actual request must still be authenticated and authorized on the server. Neither `Origin` nor passing a preflight may be treated as proof of identity.

After this lesson, the reader can:

- Distinguish Same-Origin Policy, CORS, authentication, authorization, and CSRF protection.
- Explain preflight requests and simple requests.
- Understand why CORS does not block all cross-origin requests and does not authenticate callers.
- Safely configure origin allowlists, credentials, methods, headers, and caching.
- Avoid arbitrarily reflecting `Origin` or misusing wildcards.
- Combine CORS with session/token authentication, object authorization, and CSRF defense.
- Test CORS in a browser and verify the server still protects direct requests.

## 1. What are the Same-Origin Policy and CORS?

Browsers enforce the **Same-Origin Policy (SOP)** to restrict how a document or script from one origin interacts with resources on another origin. An origin is defined by the tuple:

- Scheme, for example `https`.
- Host, for example `app.example.com`.
- Port, for example `443` or a specified port.

Therefore, `https://app.example.com`, `http://app.example.com`, and `https://api.example.com` are different origins. Different ports also create different origins. The path is not part of the origin: `https://app.example.com/page-a` and `https://app.example.com/page-b` share the same origin.

**Cross-Origin Resource Sharing (CORS)** is an HTTP-header mechanism allowing a server to specify which origins the browser permits to read cross-origin responses. The browser inspects response headers and decides whether to expose the response to the script.

For example, the server returns:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Content-Type: application/json

{"message":"Hello from API"}
```

If JavaScript running from `https://app.example.com` calls the API, the browser allows the script to read the response. If a script runs from `https://evil.example`, the origin does not match the allowlist, so the browser prevents the script from reading the response.

Key point: CORS is a rule enforced client-side by the browser. It is not a user authentication mechanism, does not prove the caller is a legitimate application, and does not stop non-browser clients such as `curl`, Postman, mobile apps, or service-to-service callers from invoking the API.

## 2. What does CORS do and what does it not do?

| Mechanism | Question answered | Does not prove |
|---|---|---|
| CORS | Which origins are allowed by the browser to read responses? | That the user is logged in or authorized for the data |
| Authentication | Who is the caller or are the credentials valid? | That the caller may access every object |
| Function authorization | Is the caller permitted to invoke this function? | That the caller has permission on a specific object |
| Object/property authorization | Which objects or fields may the caller manipulate or read? | Whether the browser origin is permitted to read responses under SOP |
| CSRF protection | Was the request genuinely initiated with legitimate user/application intent? | That the caller's identity was verified if authentication is missing |
| Rate limiting | Did requests exceed frequency/quota? | That the request is valid in identity and business logic |

CORS helps control cross-origin response reading inside browsers. It does not replace any server-side security layer.

### 2.1. CORS is not authentication

A server may return `Access-Control-Allow-Origin: https://app.example.com`, yet anyone can send an HTTP request directly to the API and set the `Origin` header themselves using a non-browser client. `Origin` is not a secret credential and is not proof of identity.

Even within a browser, origin only represents where a script was loaded from, not the user performing the action. A shared computer can open the same origin for multiple users; an allowed website can be compromised via XSS; an allowed subdomain can suffer takeover. Therefore, the server must still verify access tokens/sessions and corresponding permissions.

### 2.2. CORS is not authorization

If `app.example.com` is in the allowlist, that only permits JavaScript from this origin to read responses if other CORS conditions are satisfied. User A in the application still must not read User B's orders. The API must check object, tenant, and property permissions just as for any other request.

Do not write logic like:

```java
if (request.getHeader("Origin").equals("https://app.example.com")) {
    return allCustomerData;
}
```

`Origin` must not be used to grant data access permissions. It serves only the CORS decision and can be logged as an auxiliary signal.

## 3. Simple requests and preflight requests

CORS distinguishes requests that browsers can send directly from requests requiring a preflight.

### 3.1. Simple requests

Certain cross-origin requests are treated as simple under rules for methods, headers, and content types. The common group includes `GET`, `HEAD`, and `POST` with a safelisted set of headers and content types under the Fetch Standard. For example, a form POST using `application/x-www-form-urlencoded` or `multipart/form-data` can usually be sent without a preflight.

For a simple request:

1. The browser sends the request to the server.
2. The server processes the request per normal logic.
3. The browser checks the CORS response headers.
4. If the response does not allow the origin, JavaScript cannot read the response.

The request can already reach the server and produce side effects before the browser blocks reading the response. This is why CORS is not a CSRF countermeasure.

### 3.2. Preflight requests

For requests outside the simple category, the browser sends an `OPTIONS` request beforehand to ask the server whether the intended method/headers are permitted.

For example, JavaScript sends JSON along with an `Authorization` header:

```javascript
fetch("https://api.example.com/v1/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer <access-token>"
  },
  body: JSON.stringify({ productId: "P-10", quantity: 1 })
});
```

The browser may send a preflight:

```http
OPTIONS /v1/orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type
```

The server may return:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH, DELETE
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
```

If the preflight succeeds, the browser proceeds to send the actual request. If it fails, the browser does not send the actual request for that preflighted flow. However, one cannot conclude that every cross-origin request must preflight; simple requests can still be sent. Non-browser clients also do not perform preflight.

### 3.3. Preflight is not user authentication

Preflight is a browser request checking CORS permissions, not a business request from an authenticated user. Browsers typically do not send cross-origin credentials in a preflight. Therefore, the server should handle preflight in CORS middleware before the normal authentication layer; the actual request must still go through authentication and authorization.

Do not open all `OPTIONS` endpoints for every purpose simply to enable CORS. Distinguish preflights carrying `Origin` and `Access-Control-Request-Method` from a business `OPTIONS` API if the system uses one.

## 4. Important CORS response headers

| Header | Role |
|---|---|
| `Access-Control-Allow-Origin` | Origin allowed to read the response; can be a specific origin or `*` when appropriate |
| `Access-Control-Allow-Methods` | Methods permitted for cross-origin requests |
| `Access-Control-Allow-Headers` | Request headers the browser is allowed to send in the actual request |
| `Access-Control-Allow-Credentials` | Allows the browser to expose responses of credentialed requests when the value is `true` |
| `Access-Control-Expose-Headers` | Non-safelisted response headers that JavaScript is allowed to read |
| `Access-Control-Max-Age` | Duration the browser may cache preflight results |
| `Vary: Origin` | Tells caches that the response may vary by request `Origin` |

These headers control browser CORS behavior. They do not authenticate bearer tokens, session cookies, or API keys.

### 4.1. Access-Control-Allow-Origin

If the API serves only one frontend, specify the full origin:

```http
Access-Control-Allow-Origin: https://app.example.com
```

An origin consists of scheme, host, and port when the port is non-default. Do not append arbitrary paths or trailing slashes (`/`). If multiple origins are supported, the server must match the request origin against an allowlist and return the exact accepted origin.

Do not reflect every `Origin` value into `Access-Control-Allow-Origin` without validation. A configuration like this is dangerous:

```java
// Unsafe: reflects the Origin sent by the caller.
response.setHeader("Access-Control-Allow-Origin", request.getHeader("Origin"));
```

An attacker can set the origin of a malicious website, and the browser will receive the response if other headers allow it.

### 4.2. Wildcard `*`

`Access-Control-Allow-Origin: *` allows every origin to read responses when credentialed CORS is not used. Do not use a wildcard for APIs returning private data or responses requiring cookie/session credentials.

When a request uses credentials, browsers reject `Access-Control-Allow-Origin: *` alongside `Access-Control-Allow-Credentials: true`. The server must return a specific allowlisted origin.

A wildcard can be appropriate for public, non-sensitive resources that do not require credentials. Even then, the API must still protect write operations and non-public resources via server-side policy.

### 4.3. Access-Control-Allow-Credentials

For credentialed CORS, the response requires:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
```

The valid value for this header is the string `true`. Do not use `*` in place of the boolean value. Enabling credentials means the browser can share the response of a credentialed request if other conditions are met; it does not prove credentials are valid and does not replace session/token verification.

### 4.4. Allow only needed methods and headers

Permit only the methods and request headers the frontend actually needs. For example, do not allow `DELETE` or `X-Admin-Override` if the application does not use them. The CORS allowlist does not replace authorization: if `DELETE` is listed, the actual request must still authenticate and verify deletion permission on the object.

`Access-Control-Expose-Headers` should list only headers needed by the client, such as `X-Request-Id` or `ETag`. Do not expose headers containing secrets, internal details, or unnecessary data.

## 5. Credentialed CORS and cookies

A browser request may send credentials such as cookies or HTTP authentication depending on the API and client configuration. In the Fetch API, `credentials` defaults to `same-origin`; to send cookies cross-origin, the application generally must specify `credentials: "include"`.

Example:

```javascript
fetch("https://api.example.com/v1/me", {
  method: "GET",
  credentials: "include"
});
```

The server must return a specific origin and `Access-Control-Allow-Credentials: true` for the browser to let the script read the response. Yet cookies remain subject to `SameSite`, `Secure`, third-party cookie restrictions, and browser settings. CORS does not automatically cause cookies to be sent, nor does it guarantee cookies are sent in every environment.

For session cookies:

- Set `Secure` so they are sent only over HTTPS.
- Set `HttpOnly` so JavaScript cannot read cookies directly.
- Choose `SameSite=Lax` or `Strict` where appropriate; if cross-site cookies are needed, `SameSite=None; Secure` is generally required and browser limitations must be accepted.
- Use CSRF tokens or an appropriate CSRF defense for state-changing operations.
- Rotate session IDs after login or privilege changes; expire and revoke sessions properly.

Do not enable `allowCredentials` globally just so the frontend "stops throwing errors." Enable it only for origins and endpoints that truly require cross-origin cookies/credentials.

## 6. CORS does not replace CSRF protection

CSRF (Cross-Site Request Forgery) occurs when a user's browser sends a request to a site where the user has an active session, while the request was initiated from another page without the user's intent.

For instance, a user is logged into `bank.example.com` with cookies. A malicious website can create a form submitting a POST to a transfer endpoint. The browser may attach cookies per current cookie policy. If the endpoint lacks CSRF protection, the server may process the request even though the malicious website cannot read the response.

This demonstrates that:

- CORS primarily controls whether scripts can read cross-origin responses.
- CSRF protection controls state-changing requests sent on a user's behalf.
- Authentication verifies the session/token.
- Authorization verifies permission to execute the transaction.

Common CSRF defenses for cookie-based authentication:

- Synchronizer token pattern or signed double-submit cookie per an appropriate design.
- Checking `Origin`/`Referer` as an additional layer, with explicit handling when headers are missing.
- `SameSite` cookies to reduce certain cross-site requests.
- Never using `GET` for state-changing operations.
- Requiring custom headers/CSRF tokens on write requests where suited to the architecture; custom headers typically trigger browser preflight, though the security benefit comes from server-side token/validation, not solely from preflight.

Do not treat `SameSite` or CORS as the sole layer for sensitive operations. For bearer tokens attached to headers by JavaScript and not automatically sent like cookies, the CSRF model differs from session cookies, yet tokens must still be protected from XSS and authorization must still be enforced on the server.

## 7. Origin is not identity and must not be the sole trust boundary

Browsers automatically set `Origin` on many cross-origin requests, but non-browser clients can craft this header themselves. Therefore, the server must not use `Origin` as a credential or proof of user identity.

Incorrect example:

```java
if ("https://admin.example.com".equals(request.getHeader("Origin"))) {
    // Must not infer that the caller is an admin.
    grantAdminAccess();
}
```

Properly, the server verifies the access token/session, derives a trusted principal, and checks roles/scopes and object permissions. CORS only determines which browser origins may read responses.

### 7.1. `null` Origin

Some browser contexts can send `Origin: null`, such as sandboxed documents or certain opaque schemes. Do not add `null` to the allowlist arbitrarily. If the application has a legitimate requirement, understand the exact request source and risks; generally reject this origin for APIs containing private data.

### 7.2. Subdomains and wildcard origins

Allowing all of `*.example.com` can be dangerous if there are user-controlled subdomains, weak staging subdomains, static hosting allowing uploads, or subsystems vulnerable to takeover. A trusted origin can become a data-reading vector if compromised.

Prefer an exact origin allowlist. If patterns are necessary, strictly constrain scheme, hostname boundaries, and port; do not use string checks like `endsWith("example.com")`, which `evil-example.com` can bypass. Validate using a URL parser and compare exact hostnames or proper subdomain boundaries.

## 8. Secure CORS configuration across multiple environments

Production, staging, and local development typically require different origins. Do not use a broad dev configuration in production.

Example policy:

| Environment | Allowed origin | Credentials |
|---|---|---|
| Production | `https://app.example.com` | Enable only if using cross-origin cookies/sessions |
| Admin production | `https://admin.example.com` | Only admin endpoints that need it, with separate authentication |
| Staging | `https://staging-app.example.net` | Separate staging credentials, staging data |
| Local development | `http://localhost:3000` | Only in dev profile, never ship to production |

Do not allow `http://localhost:*` or all subdomains in production just for developer convenience. Also never share cookies, tokens, or credentials between staging and production.

### 8.1. Dynamic allowlist and Vary: Origin

If the server supports multiple origins, it can check the request origin against the allowlist and return the specific origin. When responses vary by `Origin`, send:

```http
Vary: Origin
```

This helps caches distinguish representations by origin. If `Vary: Origin` is missing, a shared cache could serve a response generated for one origin to another origin. For sensitive or credentialed responses, consider `Cache-Control: private, no-store` instead of shared caching.

Do not construct `Access-Control-Allow-Origin` from arbitrary strings. Do not add an origin to the allowlist merely because requests come from an organizational subdomain; verify the owner, trust level, and takeover risk.

## 9. Spring Boot and Spring Security configuration example

Example specific-origin configuration for an API:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration configuration = new CorsConfiguration();
    configuration.setAllowedOrigins(List.of(
            "https://app.example.com",
            "https://admin.example.com"
    ));
    configuration.setAllowedMethods(List.of(
            "GET", "POST", "PATCH", "DELETE", "OPTIONS"
    ));
    configuration.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
    ));
    configuration.setExposedHeaders(List.of(
            "X-Request-Id", "ETag"
    ));
    configuration.setAllowCredentials(true);
    configuration.setMaxAge(600L);

    UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", configuration);
    return source;
}
```

Enable CORS integration in the Spring Security filter chain:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/public/**").permitAll()
                    .anyRequest().authenticated()
            )
            .build();
}
```

This is a skeleton example. In applications using cookies/sessions, do not disable CSRF just because CORS is configured; configure CSRF tokens and cookies according to the authentication model. `/api/public/**` endpoints still need validation, rate limiting, and authorization if non-public resources exist. Actual non-public requests must remain authenticated.

Spring Security must process CORS before authentication so preflights are not rejected simply because they carry no session/access token. Configuration must be verified against the actual filter chain, especially when multiple `SecurityFilterChain` beans, a gateway, or custom CORS filters exist.

### 9.1. Avoid overly broad configuration

Never combine `allowedOrigins("*")` with `allowCredentials(true)`. Never enable `allowedOriginPatterns("*")` to bypass wildcard restrictions. Never allow every method/header just because a frontend hits a preflight error. Inspect actual requests in DevTools to determine the required origin, methods, and headers.

## 10. Authentication must still run on the actual request

With bearer tokens, the frontend may send:

```http
Authorization: Bearer <access-token>
```

The server must verify the signature or introspection, issuer, audience, expiry, and scopes per design. CORS only lets the browser send the `Authorization` header via preflight when policy allows and read the response if the CORS response is valid. CORS does not validate tokens.

With session cookies, the server must verify the session on every request and apply CSRF protection for state-changing operations. With API keys, the server verifies the key and restricts permissions per client. For service-to-service calls, use workload identity/mTLS or appropriate tokens; CORS is generally irrelevant because the client is not a browser.

After authentication, the API must verify:

1. Does the caller have functional permission to call the endpoint?
2. Does the caller have permission on the requested object?
3. Which properties is the caller permitted to read or write?
4. Do object state and business rules allow the operation?
5. Are quotas/rate limits exceeded?

Do not use a CORS allowlist as a substitute for any of these questions.

## 11. Common dangerous CORS configurations

| Configuration/mistake | Risk | Remediation |
|---|---|---|
| Reflecting any `Origin` | Any website can read responses if credentials/headers align | Match exact allowlist |
| Wildcard with credentials | Browsers reject credentialed CORS configuration; easily leads to unsafe workarounds | Return specific origin and enable credentials selectively |
| Allowing all subdomains | Weak/taken-over subdomain can read the API | Allow only needed origins; manage subdomains |
| Trusting `Origin` to grant permissions | Non-browser clients can spoof the header | Server-side authentication and authorization |
| Arbitrarily allowing `null` | Opaque origins can access responses | Reject by default or apply a very specific policy |
| Allowing all methods/headers | Unnecessarily expands browser API surface | Minimal allowlist |
| Enabling credentials API-wide | Increases data exposure risk through trusted origins | Split endpoints and enable selectively |
| Missing `Vary: Origin` | Caches may mix up responses by origin | Add `Vary: Origin` or disable shared cache |
| Protecting CORS only at the gateway | Direct access paths may not enforce policy | Enforce edge policy properly and keep server authz |
| Assuming preflight blocks CSRF | Simple requests can still be sent and create side effects | CSRF tokens/SameSite/Origin validation |

## 12. Testing CORS properly

Testing requires a real browser or browser automation because CORS is a browser-enforced mechanism. `curl` can send an `Origin` header and show the response, yet it does not apply browser CORS rules.

### 12.1. Origin test matrix

| Origin/request | Expected result |
|---|---|
| Allowlisted production origin | Browser reads response if other conditions are met |
| Non-allowlisted origin | Browser blocks JavaScript from reading response |
| Similar-looking origin with different hostname | Disallowed |
| `null` Origin | Rejected unless an approved special policy exists |
| Credentialed request from valid origin | Specific origin and `Allow-Credentials: true` |
| Credentialed request from unknown origin | Response not exposed; server still validates request/CSRF |
| Request with disallowed method | Preflight fails; browser does not send actual request in preflighted flow |
| Request with disallowed header | Preflight fails |
| Simple cross-origin POST | Verify server still enforces CSRF/authentication; do not assume preflight occurs |

### 12.2. Testing authentication and authorization independently

Key tests:

- Call the API with `curl` without a token; the server must return `401` even if the client sends a valid `Origin`.
- Send an expired token or wrong audience; the server must reject it.
- Logged-in User A calls User B's object ID; the server must deny per object authorization.
- User with read permission but no update permission; `PATCH` must be rejected.
- Call from an allowlisted origin without a session/token; private data must not be granted.
- Call from a non-allowlisted origin with valid credentials; browser does not read the response, and the server must still enforce authentication/authorization and CSRF policy properly.
- Submit a cross-site simple form POST to a state-changing operation; CSRF defense must block the unauthorized request.
- Send an `OPTIONS` preflight without credentials; CORS middleware returns the proper policy without executing business logic.
- Verify `Vary: Origin`, caching, and responses when changing origins.

### 12.3. Testing via DevTools

In Browser DevTools:

1. Open the Network tab and filter requests to the API.
2. Check whether an `OPTIONS` request carries `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
3. Check whether the preflight response allows the appropriate origin/method/headers.
4. Check whether the actual request is sent.
5. Inspect response headers, credentials mode, and cookie policy.
6. Read the Console to see which CORS error the browser reports; remember that JavaScript normally receives only a generic error and cannot read responses blocked by CORS.

Do not conclude the server did not process a request solely because JavaScript reports a CORS error. Check access logs and business events to see whether the request reached the server and produced side effects.

## 13. CORS and API Security configuration checklist

- [ ] CORS is understood as a browser response-sharing policy, not authentication.
- [ ] Every actual request still verifies session/token/API key or service identity.
- [ ] Function, object, and property authorization is enforced on the server.
- [ ] Cookie-based authentication has appropriate CSRF protection.
- [ ] Origin allowlist uses exact scheme/host/port; no arbitrary reflection.
- [ ] Wildcards are never used for credentialed CORS.
- [ ] Credentials are enabled only for origins/endpoints that genuinely need them.
- [ ] Only necessary methods and request headers are permitted.
- [ ] `Access-Control-Expose-Headers` lists only headers the client needs to read.
- [ ] Dynamic origin responses include `Vary: Origin` and an appropriate cache policy.
- [ ] `Origin: null` and subdomain wildcards are handled intentionally.
- [ ] Preflight is processed before authentication filters; actual requests remain protected.
- [ ] Preflight is not treated as a CSRF defense or proof of a trusted caller.
- [ ] Production/staging/development have separate origins and credentials.
- [ ] Browser tests cover allowed/disallowed origins and server-side tests cover authn/authz/CSRF.
- [ ] Logs/business events are checked when browsers report CORS errors to detect whether side effects occurred.

## Conclusion

CORS controls whether the browser lets JavaScript read cross-origin responses. It does not verify user identity, grant object-level permissions, or guarantee requests are not sent to the server. Simple requests can be sent without preflight; non-browser clients can bypass CORS completely. Configure specific origins, restrict credentials/methods/headers, handle preflight in the right order, and continue enforcing authentication, authorization, and CSRF protection on the server. When these layers are kept distinct, CORS becomes a controlled browser resource-sharing mechanism instead of a misunderstood security boundary.
