# No Credentials with Wildcard Origin

In the **CORS and browser APIs** chapter of the `SECURITY_API_SECURITY` module, one rule to remember is: responses to requests with credentials must not use `Access-Control-Allow-Origin: *`. When a browser handles a request with credentials mode `include`, the server must return a specific verified origin and must permit credentials with `Access-Control-Allow-Credentials: true`.

This rule limits which websites can read the response of a request carrying user authentication credentials. If a server reflects any `Origin` value or uses a wildcard indiscriminately, an untrusted website could read private data from the API through the user's browser.

## What problem does CORS solve?

The Same-Origin Policy (SOP) is a browser protection mechanism that restricts how a document or script from one origin accesses resources from another origin. An origin is defined by the tuple **scheme, host, and port**. For example, the following addresses are different origins:

- `https://app.example.com`
- `http://app.example.com`
- `https://api.example.com`
- `https://app.example.com:8443`

Cross-Origin Resource Sharing (CORS) is a mechanism that lets the server declare which origins are allowed by the browser to read responses. CORS is primarily a policy enforced by the browser; it is not a user authentication mechanism and does not replace authorization at the API.

When JavaScript from `https://app.example.com` calls `https://api.example.com`, the browser sends a cross-origin request. The server can return response headers such as `Access-Control-Allow-Origin` to tell the browser whether that origin is permitted to read the response.

```mermaid
sequenceDiagram
    participant B as Browser: app.example.com
    participant A as API: api.example.com
    B->>A: Request + Origin: https://app.example.com
    A-->>B: Response + Access-Control-Allow-Origin
    Note over B: Browser checks CORS headers
    alt Origin is allowed
        B-->>B: JavaScript can read response
    else Origin is not allowed
        B-->>B: JavaScript cannot read response
    end
```

The server may still receive and process the request before the browser decides whether to let JavaScript read the response. This is why CORS must not be used as the sole protection layer for data-modifying operations.

## What are credentials in browser requests?

In the Fetch API, the `credentials` property determines whether the browser sends credentials associated with the request and processes `Set-Cookie` from the response. Common values:

| Value | Behavior |
|---|---|
| `omit` | Does not send browser-managed credentials and does not process cookies from the response |
| `same-origin` | Sends credentials only for same-origin requests; this is Fetch's default value |
| `include` | Allows sending credentials for cross-origin requests as well, subject to cookie and browser policies |

Credentials can include cookies, browser-managed HTTP authentication information, and TLS client certificates. Example request using a login session cookie:

```javascript
const response = await fetch("https://api.example.com/me", {
  method: "GET",
  credentials: "include"
});
```

With XMLHttpRequest, the corresponding property is `xhr.withCredentials = true`.

An application can also explicitly set an `Authorization: Bearer ...` header. This header typically causes the request to require a preflight and must be permitted by the server in `Access-Control-Allow-Headers`. Distinguish a header explicitly set by the application from Fetch's credentials mode; do not infer that simply having or omitting `Authorization` automatically turns credentials mode on or off in the browser.

Even when Fetch specifies `credentials: "include"`, cross-site cookies must still comply with cookie attributes and browser policies. Cookies used in a cross-site context typically require `SameSite=None; Secure`; some browsers or privacy modes may still block third-party cookies. `Access-Control-Allow-Credentials` cannot override those cookie policies.

## Core rule: credentialed requests require a specific origin

When a request uses credentials mode `include`, the browser requires the response to satisfy two critical conditions:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
```

The value of `Access-Control-Allow-Origin` must be the exact allowed origin, including scheme, host, and port when present. The `Access-Control-Allow-Credentials` header must have the exact lowercase value `true`.

The following response is invalid for a credentialed request:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

The browser will not allow JavaScript to read that response. A wildcard means every origin, whereas credentials can carry a login session or user identity; those two meanings cannot be combined in a CORS credential check.

Key points to remember:

- `Access-Control-Allow-Origin` contains only a single origin or `*`; do not list multiple origins separated by commas.
- `Access-Control-Allow-Credentials` is not a way to enable cookies on the client. The client must use the appropriate credentials mode and the browser must still permit sending the cookie.
- If credentials are not needed, public APIs can use `Access-Control-Allow-Origin: *` and typically do not need `Access-Control-Allow-Credentials`.
- If the API returns private data or depends on a login session, use a specific origin allowlist.
- Do not return `Access-Control-Allow-Credentials: true` on every route just because part of the application needs cookies.

## How to select an origin safely

When multiple frontends are allowed, the server often has to read `Origin`, check it against the allowlist, and return the exact approved origin. This is a dynamic origin response, but it is only safe if validation is performed strictly.

### 1. Use an exact allowlist

Example allowed list:

```text
https://app.example.com
https://admin.example.com
https://partner.example.net
```

Upon receiving `Origin: https://app.example.com`, the server performs an exact match and then returns:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Do not use simple string checks such as `origin.endsWith("example.com")`. This check can accept `https://evil-example.com` or a hostname not belonging to the intended domain. Broad regexes such as `.*example.com` should also be avoided.

An origin is a scheme/host/port tuple, not an arbitrary URL with a path. Validation should parse the origin, normalize it according to the URL/IDN rules supported by the system, and compare it against the configured origin list. Do not infer an origin is valid merely because the hostname contains a trusted string.

### 2. Do not reflect Origin blindly

Dangerous handling snippet:

```javascript
// Unsafe: every website is reflected back.
response.setHeader("Access-Control-Allow-Origin", request.headers.origin);
response.setHeader("Access-Control-Allow-Credentials", "true");
```

If an attacker controls a website and the victim is logged into the API, the browser may send cookies with the cross-origin request. When the server reflects the attacker's origin and allows credentials, that website's JavaScript can read private responses if other cookie/browser conditions also allow it.

Check before responding:

```javascript
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

const origin = request.headers.origin;

if (origin && allowedOrigins.has(origin)) {
  response.setHeader("Access-Control-Allow-Origin", origin);
  response.setHeader("Access-Control-Allow-Credentials", "true");
  response.setHeader("Vary", "Origin");
}
```

This is an example illustrating allowlist logic; in real applications ensure the `Vary` header is merged with other `Vary` values rather than overwriting them, and CORS middleware must handle both preflight and error responses.

### 3. Handle the `null` origin cautiously

Browsers may send `Origin: null` in certain opaque origin contexts such as sandboxed documents, `file:`, or special URLs. Do not add `null` to the allowlist just to make a request work. If a genuine business requirement needs support, analyze the threat model and restrict specifically to that case.

### 4. CORS policy is not authorization

The `Origin` header is not proof of user authentication. Non-browser clients can send or spoof this header directly. The server must still validate tokens/sessions and check functional and object-level permissions on every request.

Do not use an origin's presence in the allowlist as the sole condition to read or update tenant data. CORS only controls whether browser JavaScript can read the response; it does not prove the caller has business authorization.

## Preflight and credentialed requests

Browsers send an `OPTIONS` preflight before certain cross-origin requests, such as requests using non-CORS-safelisted methods or custom headers like `Authorization`, `X-CSRF-Token`, or `Idempotency-Key`.

Preflight example:

```http
OPTIONS /api/transfers HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type,idempotency-key
```

A preflight request does not carry the actual request's credentials. However, if the actual request will use credentials mode `include`, the preflight response must still reflect the policy allowing the specific origin and credentials:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, Idempotency-Key
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Only after the preflight succeeds does the browser send the actual request. The actual request's response must also include appropriate CORS headers for JavaScript to read the data.

Principles for preflight:

- Do not require a session cookie to answer `OPTIONS`, because preflight does not send credentials. Policy can be applied by origin and route without executing business logic.
- Allow only the methods and headers truly needed; do not open `PUT`, `DELETE`, or arbitrary headers to every origin.
- If the frontend uses `Authorization`, that header must be explicitly permitted.
- Do not perform side effects during preflight.
- Ensure the gateway, WAF, and security middleware do not block `OPTIONS` before the CORS handler processes it.
- If caching preflights, declare request fields affecting the response in `Vary` and set an appropriate `Access-Control-Max-Age`. When policy changes, consider the remaining cache lifetime.

For credentialed requests, do not use a wildcard for `Access-Control-Allow-Headers` or `Access-Control-Allow-Methods` intending to allow everything. List the needed headers and methods explicitly. Similarly, if JavaScript needs to read non-safelisted response headers, list their exact names in `Access-Control-Expose-Headers`.

## CORS does not replace CSRF protection

CORS and Cross-Site Request Forgery (CSRF) solve two different problems:

- CORS decides whether JavaScript on another origin may read the response.
- CSRF is when a victim's browser is abused to send a potentially state-changing request while the victim has an active login session.

Some simple requests, such as form submissions with a suitable content type, can be sent by the browser without a preflight. If the server performs side effects before the browser blocks JavaScript from reading the response, data can still be modified. Therefore, a CORS configuration that rejects unknown origins is not sufficient to prevent CSRF.

For APIs using cookie sessions:

- Use CSRF tokens or an anti-CSRF mechanism suited to the architecture.
- Set cookies with `Secure` and `HttpOnly`; choose `SameSite` appropriately. `SameSite=None` requires `Secure` and should only be used when cross-site cookies are genuinely needed.
- Check `Origin` or `Referer` for state-changing requests as an additional defense layer, with a clear policy for handling missing headers.
- Do not use `GET` to create, modify, or delete data.
- Enforce server-side authentication and authorization for each operation.

A custom header can force the browser to perform a preflight, but it should not be treated as a universal replacement for a CSRF token. Design CSRF protection according to the application's authentication mechanism and how the browser sends credentials.

## Configuring Spring Security with specific origins

The example below uses Spring Security and `CorsConfigurationSource` to allow only registered frontends to call the API using cookies/sessions:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration configuration = new CorsConfiguration();
    configuration.setAllowedOrigins(List.of(
        "https://app.example.com",
        "https://admin.example.com"
    ));
    configuration.setAllowedMethods(List.of(
        "GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"
    ));
    configuration.setAllowedHeaders(List.of(
        "Content-Type", "Authorization", "X-CSRF-Token", "Idempotency-Key"
    ));
    configuration.setExposedHeaders(List.of(
        "Location", "X-Request-Id"
    ));
    configuration.setAllowCredentials(true);
    configuration.setMaxAge(600L);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", configuration);
    return source;
}
```

In `SecurityFilterChain`, enable CORS integration so Spring Security uses the declared configuration:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .cors(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll()
        )
        .build();
}
```

This is a skeleton example; matchers, CSRF policy, authentication, and authorization must be adapted to the application. If using cookie sessions, do not disable CSRF just because CORS is configured. CORS processing must happen early enough that `OPTIONS` preflight requests are handled before the step requiring authentication for the actual request.

Do not replace `setAllowedOrigins` with `setAllowedOriginPatterns(List.of("*"))` for APIs containing private data. Some frameworks may reflect the pattern-matched origin instead of emitting a literal wildcard, yet an overly broad pattern still turns the allowlist into allowing every website. If multiple origins are needed, declare each origin or manage a controlled configuration list.

## Caching and response headers

When a server responds with a specific origin based on the request `Origin`, caches need to know the response depends on that header. Add:

```http
Vary: Origin
```

If the preflight response varies by method and request headers, consider:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Omitting `Vary: Origin` can cause a shared cache to serve a response carrying one origin's CORS headers to another origin. For responses containing per-user/session data, configure appropriate caching such as `Cache-Control: private` or `no-store`; `Vary: Origin` does not replace cache isolation by identity and access rights.

CORS headers should be handled consistently across success responses and `401`/`403` errors for valid origins. This lets trusted frontends read the necessary error codes. However, do not add a wildcard or reflect origins onto error responses from a proxy merely so the browser stops reporting a CORS error.

## When is a wildcard origin appropriate?

A wildcard can be appropriate for genuinely public resources that do not depend on user cookies or credentials, such as a public image file or public lookup data. Example:

```http
Access-Control-Allow-Origin: *
```

In this case, do not send `Access-Control-Allow-Credentials: true` and do not design the endpoint around user sessions. If a route can return different data based on cookies, tenant, or caller permissions, it should not be treated as a public resource just to use a wildcard.

Separating public routes from credentialed routes makes the policy easier to understand:

| Endpoint type | Recommended CORS |
|---|---|
| Public resource, no credentials | May use `Access-Control-Allow-Origin: *` |
| Private API using cookies/sessions | Exact origin allowlist and `Access-Control-Allow-Credentials: true` |
| API using bearer token set by frontend | Allow origins as needed; permit `Authorization` via preflight; still validate token and permissions on the server |
| Internal server-to-server-only API | CORS not needed if there are no browser clients |

## Testing CORS and credential behavior

`curl` can send an `Origin` header and help inspect response headers, but it does not enforce the Same-Origin Policy or CORS. A successful `curl` result does not prove JavaScript in a browser can read the response. Browser integration tests are required for critical flows.

| Scenario | Expected result |
|---|---|
| Valid origin, request with credentials | ACAO returns exact origin; ACAC is `true`; browser lets JavaScript read response |
| Origin not in allowlist | No CORS permission granted; origin is not reflected |
| ACAO is `*`, request credentials mode `include` | Browser refuses to let JavaScript read the response |
| Origin is `null` | Rejected unless there is an approved special policy |
| Preflight from valid origin | OPTIONS returns specific methods/headers; does not require cookies and produces no side effects |
| Preflight requests disallowed header | Browser does not send the actual request |
| State-changing simple request from unknown origin | Server-side CSRF protection still prevents unauthorized action |
| Cross-site cookie blocked by browser | Application does not assume ACAC can bypass cookie policies |
| Response cached for multiple origins | Cache honors `Vary: Origin`; private data is not shared via shared cache |
| `401` or `403` response from valid origin | Frontend can read error under CORS policy without leaking internal details |
| Server-to-server API call | CORS is not used in place of authentication/authorization |

Test across modern browsers, real cookie flows, preflight caches, redirects, error responses, and CDN/gateway configurations. Tests must verify both whether the response is readable and whether the server executed side effects.

## Common mistakes

- Using `Access-Control-Allow-Origin: *` with `Access-Control-Allow-Credentials: true` and expecting browsers to accept it.
- Reflecting every `Origin` value without checking an allowlist.
- Using `endsWith`, substring checks, or broad regexes to validate domains.
- Thinking that `Access-Control-Allow-Credentials: true` automatically makes browsers send cookies.
- Treating CORS as authentication, authorization, or CSRF protection.
- Assuming preflight requests carry cookies and requiring login to answer `OPTIONS`.
- Allowing all methods and headers even though clients only need a small subset.
- Forgetting `Vary: Origin` when responses vary by origin.
- Testing only with `curl` without running browser tests.
- Allowing a wildcard origin on endpoints returning per-user or per-tenant data.

## Implementation checklist

- [ ] Classify endpoints into public, credentialed browser APIs, and server-to-server.
- [ ] Credentialed requests receive only specific origins from an allowlist.
- [ ] `Origin` is not reflected before validation; `null` is not allowed arbitrarily.
- [ ] `Access-Control-Allow-Credentials` is set to `true` only when needed and with a specific origin.
- [ ] Methods, request headers, and exposed response headers are declared explicitly.
- [ ] Preflight `OPTIONS` is handled before authentication, with no side effects.
- [ ] Cookies have appropriate `Secure`, `HttpOnly`, and `SameSite` attributes and CSRF protection is in place.
- [ ] Server-side authentication and object/function authorization are always enforced.
- [ ] Dynamic origin responses include `Vary: Origin`; caching of private data is configured properly.
- [ ] CORS headers on error responses are consistent and do not leak internal information.
- [ ] Browser integration tests cover valid/invalid origins, credentials, preflight, and CSRF.

Credentials and wildcard origins must never be combined in CORS. Clearly identify which endpoints genuinely require cookies or credentials, use an exact origin allowlist for those endpoints, and keep authentication, authorization, and CSRF protection on the server side. This configuration ensures browsers only allow trusted frontends to read the data returned by the API.
