# CORS, Preflight, and Coordinating with Application CORS Policies

A frontend running at `https://app.example.com` calls an API at `https://api.example.com`. Although both addresses belong to the same product system, the browser treats them as two different origins because the hostnames differ. Frontend JavaScript can dispatch the request, yet the browser lets the script read the response only when the API returns appropriate Cross-Origin Resource Sharing (CORS) headers.

CORS is a browser-enforced mechanism driven by server response headers. For certain requests, the browser first sends an `OPTIONS` request called a **preflight** to ask whether the API permits the intended origin, method, and request headers. Nginx can inject CORS headers or answer preflights, yet that policy must coordinate with the application to avoid duplicate headers, broken caching, or overly permissive access.

This lesson belongs to the **Access Controls** chapter of the `NETWORK_PROXY_NGINX` module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends. The focus here is **understanding CORS and preflight, configuring response headers at Nginx when appropriate, and defining clear boundaries of responsibility with the application's CORS policy**.

After studying, you can:

- Explain an origin as scheme, host, and port.
- Distinguish same-origin policy, CORS, and authentication/authorization.
- Identify simple requests versus requests requiring preflight.
- Read `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
- Configure `Access-Control-Allow-Origin`, `Allow-Methods`, `Allow-Headers`, `Allow-Credentials`, and `Expose-Headers`.
- Use `map` to strictly allowlist origins rather than reflecting arbitrary origins.
- Handle OPTIONS preflights in Nginx or in the application.
- Design CORS when cookies/credentials are present and cache responses by `Origin`.
- Avoid emitting duplicate CORS headers from Nginx and the backend.
- Test using curl, browser DevTools, and a production checklist.

## 1. Origin and the Same-Origin Policy

An origin is defined by the tuple:

- Scheme: `http` or `https`.
- Host: domain name or server address.
- Port: connection port.

The following three URL pairs do not share the same origin:

| URL A | URL B | Difference |
| --- | --- | --- |
| `https://app.example.com` | `https://api.example.com` | Host |
| `https://app.example.com` | `http://app.example.com` | Scheme |
| `https://app.example.com` | `https://app.example.com:8443` | Port |

Paths do not participate in the definition of an origin. Therefore, `https://app.example.com/page-a` and `https://app.example.com/page-b` share the same origin.

The Same-Origin Policy (SOP) is a browser security rule restricting how a document or script reads resources from another origin. CORS is a mechanism allowing a server to relax cross-origin response-reading restrictions under a browser-verified policy.

### 1.1. CORS Is Not a Firewall

CORS does not block every cross-origin request from being sent. Some requests can be dispatched by browsers without preflight, yet JavaScript cannot read the response if valid CORS headers are absent.

CORS also does not govern:

- Requests from curl, Postman, or server-to-server programs.
- Native clients that do not enforce browser CORS policies.
- Users calling the API directly with network tools.
- Identity authentication and permission checks inside the backend.

Therefore, APIs must still validate tokens/sessions, check authorization, validate inputs, and prevent CSRF when using cookies according to the architecture. Never use CORS in place of access control.

### 1.2. Request and Response in an API Call

Suppose the frontend calls:

```javascript
fetch("https://api.example.com/v1/profile", {
  method: "GET"
});
```

The browser may attach the `Origin` header:

```http
GET /v1/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
```

An API permitting this origin can respond with:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json
```

The browser inspects the headers before letting JavaScript read the response. If the header is missing or invalid, the request may still have reached and been processed by the server, yet the script receives a CORS error and cannot read the response.

### 1.3. The Origin Header

Browsers send `Origin` on relevant cross-origin requests. The value is typically scheme + host + port, with no path or trailing slash.

Example:

```http
Origin: https://app.example.com
```

Some requests may carry `Origin: null`, such as from opaque origins or certain sandbox/file contexts. Do not automatically permit `null` without a clear business requirement. Allowing `null` origins can expose responses to documents from unexpected sources.

The `Origin` header is client-supplied data. When deciding ACAO, the server must match against a trusted allowlist rather than reflecting unverified values verbatim.

## 2. Simple Requests and Preflight

Not every cross-origin request requires a preflight. Browsers classify requests by method, request headers, and `Content-Type`.

### 2.1. Simple Requests

A request can be sent without preflight when it satisfies CORS-safelisted request conditions, generally:

- Method is GET, HEAD, or POST.
- Request headers are on the safelist and within value limits.
- If `Content-Type` is used, its value is one of the safelisted types: `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain`.
- No other condition disqualifies the request from being safelisted.

Simple GET example:

```javascript
fetch("https://api.example.com/public/news", {
  method: "GET"
});
```

The browser sends the request directly with `Origin`. The API must still return ACAO for the browser to let the script read the response.

### 2.2. When Is a Preflight Triggered?

Cases commonly triggering preflight:

- Methods such as PUT, PATCH, or DELETE.
- Custom request headers such as `Authorization`, `X-Request-ID`, or `X-Client-Version`.
- `Content-Type` is `application/json`.
- Non-safelisted headers or header values exceeding permitted bounds.

Example:

```javascript
fetch("https://api.example.com/v1/profile", {
  method: "PUT",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer example-token"
  },
  body: JSON.stringify({ displayName: "An" })
});
```

Before PUT, the browser sends OPTIONS to ask whether the API permits this origin, method, and headers.

### 2.3. Preflight Request

A preflight looks like:

```http
OPTIONS /v1/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type
```

Meaning:

| Header | Purpose |
| --- | --- |
| `Origin` | Frontend's origin |
| `Access-Control-Request-Method` | Method the browser wants to use for the actual request |
| `Access-Control-Request-Headers` | Request headers the browser wants to send |

Preflight is not the real PUT request. It is the browser querying CORS policy. Only if preflight succeeds does the browser dispatch the actual request.

### 2.4. Preflight Response

The API can respond with:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

The browser verifies:

- Whether the request Origin is permitted.
- Whether method PUT is in the allowed list.
- Whether `Authorization` and `Content-Type` are permitted.
- If the request uses credentials, whether the response permits credentials.

If any condition fails, the browser will not send the actual request or will deny JavaScript access to the response per CORS rules.

### 2.5. Preflights Do Not Carry Credentials Like Actual Requests

Preflights normally do not carry the real request's credentials. Therefore, servers should not require user session cookies or bearer tokens on `OPTIONS` preflights. Servers can evaluate preflight policy using `Origin`, requested method, and requested headers; actual requests must still be fully authenticated and authorized.

Never turn an OPTIONS endpoint into a data-access path. Preflights return only policy metadata, never profiles or private data.

## 3. CORS Response Headers

CORS is not a single header. Servers must return headers matching the request type and granted permissions.

### 3.1. Access-Control-Allow-Origin

`Access-Control-Allow-Origin` (ACAO) specifies which origin may read the response.

Allow a specific origin:

```http
Access-Control-Allow-Origin: https://app.example.com
```

Allow any origin:

```http
Access-Control-Allow-Origin: *
```

Wildcards suit public data requiring no credentials. Never use `*` when requests require credentials; browsers mandate a specific origin in the response.

ACAO does not accept comma-separated lists of origins. If multiple origins are needed, the server must check the request `Origin` against an allowlist and return the single matching origin.

Avoid blind reflection:

```nginx
# Unsafe: reflects every Origin
add_header Access-Control-Allow-Origin $http_origin always;
```

That configuration allows any website to request reading responses. Instead, use an allowlist and emit ACAO only when the origin matches.

### 3.2. Access-Control-Allow-Methods

`Access-Control-Allow-Methods` lists methods permitted by preflight:

```http
Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS
```

This is CORS metadata for browsers. It does not replace method routing or authorization at the backend. The API must still reject unsupported or business-disallowed methods.

### 3.3. Access-Control-Allow-Headers

`Access-Control-Allow-Headers` lists request headers the browser may send in cross-origin requests:

```http
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
```

Header names are case-insensitive. List only headers the frontend actually requires; do not blindly echo all `Access-Control-Request-Headers`.

### 3.4. Access-Control-Allow-Credentials

`Access-Control-Allow-Credentials: true` lets the browser expose responses to credentialed requests when all other checks pass.

Credentials can include cookies, HTTP authentication, and client certificates under Fetch/browser rules. Example frontend using cookie sessions:

```javascript
fetch("https://api.example.com/v1/profile", {
  credentials: "include"
});
```

The response requires:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
```

Two important notes:

- The valid value for ACA-Credentials is the exact string `true` (case-sensitive).
- When credentials are allowed, ACAO must be a specific origin; `Access-Control-Allow-Origin: *` is invalid.

Do not return ACAC `true` unless needed. Cross-site cookies also remain subject to `SameSite`, `Secure`, and browser third-party cookie policies; CORS does not override cookie policies.

### 3.5. Access-Control-Expose-Headers

Browsers expose only CORS-safelisted response headers to JavaScript by default. If the frontend needs to read other headers, the API can declare:

```http
Access-Control-Expose-Headers: X-Request-ID, Content-Disposition, ETag
```

For example, the frontend may read a request ID for diagnostics or `Content-Disposition` to display a download filename.

For credentialed requests, do not rely on `*` wildcard to expose all headers; list required headers explicitly.

### 3.6. Access-Control-Max-Age

`Access-Control-Max-Age` sets how long browsers may cache preflight results:

```http
Access-Control-Max-Age: 600
```

The value is in seconds. Browsers may enforce their own upper caps, so caching for the exact server-specified duration is not guaranteed.

`Max-Age` caches only the preflight decision, not API responses and not session lifetimes. When changing CORS policy, browsers may keep using stale preflight results until expiration or cache eviction.

### 3.7. Vary: Origin

If a server returns different ACAO values depending on `Origin`, shared caches must know the response varies by the `Origin` request header.

Example:

```http
Vary: Origin
```

For preflight responses cached by intermediaries, representations may also depend on requested method and requested headers. You may need:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Preserve other `Vary` values emitted by the application or upstream. Do not overwrite existing `Vary` headers arbitrarily, as they may include `Accept-Encoding` or other headers affecting representation.

### 3.8. Quick Reference for CORS Headers

| Abbreviation | Full Header | Role |
| --- | --- | --- |
| ACAO | `Access-Control-Allow-Origin` | Origin allowed to read response |
| ACAM | `Access-Control-Allow-Methods` | Methods allowed in preflight |
| ACAH | `Access-Control-Allow-Headers` | Request headers allowed in preflight |
| ACAC | `Access-Control-Allow-Credentials` | Allows sharing response for credentialed requests |
| ACEH | `Access-Control-Expose-Headers` | Response headers readable by JavaScript |
| ACMA | `Access-Control-Max-Age` | Duration browser caches preflight result |

Do not use `Access-Control-Allow-Headers: *` as a substitute for an allowlist if requests require `Authorization`. `Authorization` is a non-wildcard CORS request-header name and must be listed explicitly. With credentials, list other request headers explicitly as well for auditability.

## 4. CORS Policies with Credentials

CORS with cookies or authorization requires stricter precision than public credential-less APIs.

### 4.1. Wildcards and Credentials Do Not Mix

The following configuration is invalid for credentialed browser requests:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

The browser refuses to expose the response because the server used a wildcard origin alongside credentials.

The configuration must return a specific origin:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
```

Never return multiple ACAO values in one response. The following is invalid:

```http
Access-Control-Allow-Origin: https://app.example.com, https://admin.example.com
```

If multiple frontends are needed, the server matches the request origin against an allowlist and returns one single value for the current request.

### 4.2. Credentials Are Not Sent Automatically

The frontend must choose the appropriate credentials mode, such as Fetch `credentials: "include"`. Cookies must also satisfy domain/path, `Secure`, `SameSite`, and browser policies.

Even when the server returns ACAC `true`, the browser may still withhold cookies if cookie policies forbid sending them. CORS governs only response sharing; it does not replace cookie rules.

### 4.3. Never Trust Origin as User Identity

`Origin` helps the server enforce browser-facing policies. It is not proof of user authentication. Non-browser clients can set `Origin` arbitrarily; a malicious website can also fire requests at the API even if prevented from reading the response.

The backend still requires:

- Token/session authentication.
- Permission checks per resource and action.
- CSRF checks when using automatically attached cookies.
- Input validation and rate limiting.
- Security event logging correlated by request ID.

### 4.4. CORS and CSRF

CORS and CSRF address two separate problems. CORS primarily controls whether browsers let JavaScript read cross-origin responses. CSRF is when another website causes the browser to send an effective request under the user's session.

Simple requests can be dispatched without preflight. Never assume "blocking preflight means the API receives no requests" or "enabling CORS eliminates CSRF tokens". With cookie authentication, enforce proper `SameSite`, CSRF tokens, or `Origin`/`Referer` validation per threat model.

### 4.5. Null Origins and Wildcard Subdomains

Avoid broad rules like permitting every subdomain unless explicitly required. A compromised subdomain or one hosting user-controlled content could become a trusted origin.

Avoid allowlisting `null` by default. For permitted origins, list exact host, scheme, and port. When supporting staging, local development, or multiple environments, manage per-environment origins rather than enabling wildcards in production.

## 5. Configuring CORS at Nginx with an Allowlist

Nginx can centralize CORS at the reverse proxy when policies are uniform across a group of APIs or when applications do not emit CORS headers themselves. The safe method checks `Origin` against an allowlist, emits one ACAO, and exposes only required methods/headers.

### 5.1. Using map to Allowlist Origins

The `map` directive must be placed in the `http` context. Example:

```nginx
http {
    map $http_origin $cors_allow_origin {
        default "";
        "https://app.example.com"   $http_origin;
        "https://admin.example.com" $http_origin;
    }

    map $cors_allow_origin $cors_allow_credentials {
        default "";
        ~.+ "true";
    }

    map "$request_method:$http_origin:$http_access_control_request_method" $cors_preflight {
        default 0;
        ~^OPTIONS:.+:.+$ 1;
    }

    map $cors_preflight $cors_allow_methods {
        default "";
        1 "GET, POST, PUT, PATCH, DELETE, OPTIONS";
    }

    map $cors_preflight $cors_allow_headers {
        default "";
        1 "Authorization, Content-Type, X-Request-ID";
    }

    map $cors_preflight $cors_max_age {
        default "";
        1 "600";
    }

    map $cors_preflight $cors_vary {
        default "Origin";
        1 "Origin, Access-Control-Request-Method, Access-Control-Request-Headers";
    }

    upstream api_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 443 ssl;
        server_name api.example.com;
        ssl_certificate /etc/nginx/tls/api.example.com.crt;
        ssl_certificate_key /etc/nginx/tls/api.example.com.key;

        location /api/ {
            proxy_pass http://api_backend;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;

            add_header Access-Control-Allow-Origin $cors_allow_origin always;
            add_header Access-Control-Allow-Credentials $cors_allow_credentials always;
            add_header Access-Control-Allow-Methods $cors_allow_methods always;
            add_header Access-Control-Allow-Headers $cors_allow_headers always;
            add_header Access-Control-Max-Age $cors_max_age always;
            add_header Access-Control-Expose-Headers "X-Request-ID, Content-Disposition, ETag" always;
            add_header Vary $cors_vary always;

            if ($cors_preflight = 1) {
                return 204;
            }
        }
    }
}
```

The certificate/key paths are examples; replace them with valid TLS files used by your virtual host. The CORS section can sit inside your existing API HTTPS server block.

Explanation:

- An origin is accepted only if it matches one of the two map entries. Other origins evaluate to an empty string.
- Nginx does not blindly reflect `$http_origin`. The variable is used as ACAO only after the map confirms the allowlist.
- `$cors_allow_credentials` becomes `"true"` only when the origin is permitted.
- Maps keyed on `$cors_preflight` produce `Allow-Methods`, `Allow-Headers`, and `Max-Age` only for requests identified as preflights; empty values are omitted from the response.
- `Vary` adapts by method: normal responses vary by `Origin`; preflights also vary by requested method and requested headers.
- `if` in this example performs only `return 204`; never use `if` to rewrite proxy routing or execute complex logic.

Nginx returns 204 for OPTIONS inside the location without forwarding preflights upstream. If the `Origin` is not allowlisted, ACAO is empty and therefore omitted; the browser rejects the preflight. Non-OPTIONS requests still proxy to the backend, which continues enforcing authentication and authorization normally.

This pattern assumes the upstream does not emit CORS headers itself. If the application already adds them, hide upstream headers per section 5.7 or move the entire policy to the application to prevent duplicate ACAOs.

### 5.2. Why Use Empty Strings in map?

`add_header` suppresses the header whenever its evaluated value is an empty string. Thus, disallowed origins receive no ACAO. This prevents the common bug of echoing the request `Origin` back to every client.

Verify behavior on your exact Nginx version. Never replace the allowlist map with a loose regex like `~^https://.*example.com` without anchoring the hostname and escaping dots; loose regexes can match forged domains like `example.com.attacker.test`.

### 5.3. Exact Allowlists and Subdomains

If multiple organization-controlled subdomains exist, you can use an anchored regex with escaped dots:

```nginx
map $http_origin $cors_allow_origin {
    default "";
    ~^https://[a-z0-9-]+\.apps\.example\.com$ $http_origin;
}
```

Use this rule only when all matching subdomains are centrally managed and do not host user-controlled content capable of executing scripts. Otherwise, listing explicit origins is easier to audit.

Never use regexes lacking a trailing anchor or dot escaping. Origins must match scheme, host, and port; `https://app.example.com:8443` differs from `https://app.example.com`.

### 5.4. Return 204 for Preflight or Proxy to the Application?

Two valid models exist:

1. **Nginx answers preflight:** suited when CORS policy is static, centralized at the gateway, and independent of user/session.
2. **Application answers preflight:** suited when policy depends on tenant, route, user role, or runtime configuration.

When Nginx answers OPTIONS with 204, the application does not receive preflights. This does not mean actual requests bypass authorization; PUT/POST/DELETE after preflight still travel to the backend and must be protected.

### 5.5. add_header always and Error Statuses

By default, `add_header` applies only to certain status codes. Append `always` so headers attach to error responses like 401, 403, or 500 when policy allows:

```nginx
add_header Access-Control-Allow-Origin $cors_allow_origin always;
```

Without `always`, browsers may show only a CORS error instead of letting the frontend read the API's status/error body, making debugging harder.

Not every error response should be shared with every origin. Use the same allowlist and avoid leaking sensitive info in error bodies.

### 5.6. add_header Inheritance

`add_header` directives are inherited from the parent configuration level only when the current level defines no `add_header` directives of its own. If a location defines a new `add_header`, parent-level `add_header` directives on `server`/`http` are no longer inherited by default.

Therefore, when adding CORS to a location that already carries security headers like HSTS, `X-Content-Type-Options`, or `Cache-Control`, inspect the full config and redeclare required headers in the same location or via a managed snippet/include. Never assume adding one `add_header` in a location preserves all parent-level headers.

### 5.7. Avoiding Duplicate CORS Headers from Upstreams

If the backend already emits ACAO or other CORS headers, adding them again at Nginx can produce multiple ACAO values. Browsers may reject responses because ACAO is not a list of origins.

Choose one policy owner. If Nginx is the sole emitter of CORS, hide upstream CORS headers:

```nginx
location /api/ {
    proxy_hide_header Access-Control-Allow-Origin;
    proxy_hide_header Access-Control-Allow-Credentials;
    proxy_hide_header Access-Control-Allow-Methods;
    proxy_hide_header Access-Control-Allow-Headers;
    proxy_hide_header Access-Control-Expose-Headers;
    proxy_hide_header Access-Control-Max-Age;

    proxy_pass http://api_backend;

    # CORS headers added here by Nginx.
}
```

Use `proxy_hide_header` only when Nginx truly owns the policy. If the application must determine CORS per tenant or user, let the application emit headers and remove corresponding CORS config from Nginx. Preserve other `Vary` headers from upstream; never strip `Vary` blindly.

### 5.8. Never Use a Comma-Separated List in Access-Control-Allow-Origin

Multiple origins cannot be expressed in one header containing multiple URLs. For an allowlisted `Origin`, return that exact origin. For disallowed origins, omit ACAO or reject the preflight per policy.

If dynamic origins from a database or tenant settings are required, consider making the application the policy owner. Static Nginx maps suit origin lists deployed alongside configuration; do not turn gateway configs into complex dynamic authorization engines.

## 6. Coordinating CORS Policies Between Nginx and Applications

CORS can be implemented at the gateway, application, or an API management tier. The key is designating **one clear policy owner per route**. When Nginx and the application emit headers independently without coordination, responses can suffer duplicate ACAOs or conflicting policies.

### 6.1. When Should the Application Manage CORS?

Make the application the policy owner when:

- Access depends on tenant or workspace.
- Origin lists are configured by admins and change at runtime.
- Routes have varying policies per user role or data type.
- The application must route OPTIONS via its framework/router and return errors matching the same contract.
- The backend must tailor exposed headers or credentials per resource type.

In this model, Nginx forwards OPTIONS and CORS response headers from the application. Do not add ACAO/ACAC again at Nginx. Ensure the backend emits headers on both success and error responses the frontend needs to read.

### 6.2. When Should Nginx Manage CORS?

Nginx can be the policy owner when:

- The CORS policy is static and uniform across an API's routes.
- The gateway centralizes the list of approved origins.
- Preflights can be answered without session or tenant lookups.
- Multiple backends behind Nginx share one browser-facing policy.

When Nginx owns the policy, disable/hide upstream-emitted CORS headers to prevent duplication. Keep the backend responsible for authentication, authorization, CSRF, and validation.

### 6.3. Avoid Splitting One Policy into Two Out-of-Sync Halves

For example, Nginx allows PUT while the application allows only GET and POST. Browser preflight succeeds, then the PUT request hits the backend and gets 405. That is not a CORS bug; it is a mismatch between the CORS policy and actual method routing.

Similarly, if Nginx permits `Authorization` in ACA-Headers yet a backend gateway strips that header, browsers can send the real request while the backend never receives the expected credential.

Manage these values from a single source of configuration or validate synchronization on deployment:

- Allowed origins.
- Allowed methods.
- Allowed request headers.
- Credentials policy.
- Exposed response headers.
- Preflight max-age.

### 6.4. Forwarding Headers Upstream

Nginx forwards client request headers upstream by default, including `Origin` and `Access-Control-Request-*` when present. If the application handles preflight itself, do not block or overwrite those headers.

Basic proxy config example:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
```

Never fabricate `Origin` from the API's `Host`. `Origin` belongs to the frontend; `Host` is the target host of the request. They have completely different meanings.

### 6.5. Handling CORS on Error Responses

If Nginx itself returns 401/403/404/502 before the request reaches the application, the application cannot add CORS headers to that response. When frontends must read gateway-generated error statuses, the gateway must apply the matching CORS policy with `always`.

If the application owns CORS while Nginx serves custom error pages, establish a consistent design: pass error responses from the application where appropriate, or let the gateway attach agreed headers. Never let custom error pages silently strip CORS headers.

## 7. CORS and Caching

Responses whose ACAO depends on `Origin` must be cached in a way that preserves distinct representations. If a CDN caches a response for origin A and serves it to origin B, the browser will reject the response or the cache may leak wrong metadata.

### 7.1. Vary: Origin

When ACAO is selected based on `Origin`, add `Vary: Origin`. Intermediary caches use this header to distinguish representations by request `Origin`.

If the same URL also varies by language, encoding, or tenant header, preserve those other `Vary` dimensions. Do not replace the entire `Vary` header with `Origin` if the upstream declared additional dimensions.

### 7.2. Preflight Cache Differs from HTTP Response Cache

`Access-Control-Max-Age` controls the browser's preflight cache. It is not synonymous with `Cache-Control: max-age` for API responses and does not configure CDN caching of OPTIONS.

If an intermediary caches preflights, the cache key must consider at least:

- Request URI.
- `Origin`.
- `Access-Control-Request-Method`.
- `Access-Control-Request-Headers`.

Use matching `Vary` headers and verify the CDN truly respects OPTIONS/`Vary`. If uncertain, do not cache OPTIONS in shared caches.

### 7.3. CORS Policy Changes and Propagation Delay

If an origin is revoked while browsers hold cached preflights within `Max-Age`, browsers may keep using the old preflight result until expiration. Actual requests must still undergo backend authentication and authorization. Thus, avoid long `Max-Age` values if origin lists change frequently or revocations must take effect quickly.

### 7.4. Do Not Cache Private Responses Just Because CORS Is Valid

CORS permits browsers to read responses; it does not mean responses may be shared across users. Responses containing profiles, orders, or session data still require private caching policies such as `private`/`no-store`, and Nginx proxy caches need appropriate bypass/no-cache rules.

Never place tokens or session cookies in CORS allowlists. CORS policy and cache privacy are independent decisions.

## 8. Testing CORS and Preflight

Use curl to inspect request/response headers, keeping in mind that curl does not enforce CORS. The browser enforces SOP/CORS and decides whether JavaScript may read responses.

### 8.1. Testing Preflight with curl

Simulate a browser wishing to send PUT with `Authorization` and `Content-Type`:

```bash
curl -i -X OPTIONS https://api.example.com/v1/profile \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type'
```

Inspect the response:

- Status is usually 200 or 204.
- ACAO must match the allowlisted origin.
- ACAM must include PUT.
- ACAH must include `Authorization` and `Content-Type`.
- If credentials are used, ACAC must be `true` and ACAO must not be a wildcard.
- `Vary` must include `Origin` and requested headers if preflight responses are cached along those dimensions.

### 8.2. Testing a Disallowed Origin

```bash
curl -i -X OPTIONS https://api.example.com/v1/profile \
  -H 'Origin: https://evil.example' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type'
```

If Nginx uses the example allowlist map, the response has no ACAO. curl still shows status 204 because curl does not enforce CORS; browsers will reject the preflight due to the missing valid ACAO.

Do not confuse "curl got 204" with "the origin is allowed by browsers".

### 8.3. Testing the Actual Request Response

```bash
curl -i https://api.example.com/v1/profile \
  -H 'Origin: https://app.example.com'
```

Check ACAO and `Vary` on the actual response. If the endpoint requires cookies, curl can send cookies to inspect headers, yet that does not prove browsers will accept credentialed CORS.

### 8.4. Checking Browser DevTools

Open Developer Tools → Network:

1. Filter API requests by URL.
2. Locate the OPTIONS preflight and inspect Request Headers.
3. Inspect `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
4. Inspect Response Headers on OPTIONS.
5. Locate the actual request immediately after preflight.
6. If the actual request returned a response, inspect CORS headers on that response.
7. Check Console for exact browser messages identifying disallowed origin, method, or header.

A passing preflight does not guarantee the actual request succeeds. The actual request can still return 401, 403, 404, 405, or 500; CORS headers must appear on that response if the frontend needs to read the error.

### 8.5. Distinguishing Preflight Failures from Actual Request Failures

| Symptom | Likelihood |
| --- | --- |
| No actual request follows OPTIONS | Preflight failed or browser blocked actual dispatch |
| OPTIONS returns 404/405 | Gateway/backend does not handle preflight |
| OPTIONS lacks ACAO | Origin disallowed or CORS policy missing |
| ACAO is `*` on credentialed request | Wildcard invalid with credentialed requests |
| ACA-Headers missing `Authorization` | Preflight omits header requested by frontend |
| OPTIONS passes yet PUT returns 405 | CORS passed; backend does not support method or route |
| API returns 401 and browser reports CORS | Error response lacks CORS headers or credentials invalid |
| curl succeeds yet browser fails | curl ignores CORS; inspect browser preflight/response headers |
| ACAO appears twice | Nginx and upstream or multiple middlewares emit headers |
| Only CDN fails | CDN mishandles `Vary`, OPTIONS, or `Origin` forwarding |

### 8.6. Validating Nginx Configuration

Before reloading:

```bash
nginx -t
nginx -T
```

Use `nginx -T` to audit the merged configuration, especially `map` blocks in `http`, `add_header` inheritance, `proxy_hide_header`, and locations handling OPTIONS. Exercise caution when sharing output because configs may contain internal hostnames or sensitive details.

After reloading, retest preflights for valid origins, invalid origins, methods, and actual headers.

## 9. Lab: Nginx Handling CORS for a Backend API

This lab uses a simple Python origin and a dedicated Nginx reverse proxy on loopback. Nginx owns the CORS policy, answers preflights with 204, and proxies actual requests to the application. The backend emits no CORS headers to avoid two layers emitting headers.

The lab runs on a Linux VM/container with Nginx and Python 3. Do not modify production Nginx configs.

### 9.1. Create Sample Backend API

Create `cors_origin.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def _send_json(self):
        body = b'{"message":"api response"}'

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Request-ID", "lab-123")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send_json()

    def do_PUT(self):
        self._send_json()


server = ThreadingHTTPServer(("127.0.0.1", 18083), Handler)
print("API origin listening on 127.0.0.1:18083", flush=True)
server.serve_forever()
```

Run the backend:

```bash
python3 cors_origin.py
```

The backend simply returns JSON to observe reverse proxying. It performs no token validation and is not a production application template.

### 9.2. Create Lab Nginx

Create directory:

```bash
mkdir -p cors-lab/logs
```

Create `cors-lab/nginx.conf`:

```nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log info;

events {
    worker_connections 256;
}

http {
    map $http_origin $cors_allow_origin {
        default "";
        "https://app.example.com" $http_origin;
        "https://admin.example.com" $http_origin;
    }

    map $cors_allow_origin $cors_allow_credentials {
        default "";
        ~.+ "true";
    }

    map "$request_method:$http_origin:$http_access_control_request_method" $cors_preflight {
        default 0;
        ~^OPTIONS:.+:.+$ 1;
    }

    map $cors_preflight $cors_allow_methods {
        default "";
        1 "GET, PUT, OPTIONS";
    }

    map $cors_preflight $cors_allow_headers {
        default "";
        1 "Authorization, Content-Type, X-Request-ID";
    }

    map $cors_preflight $cors_max_age {
        default "";
        1 "600";
    }

    map $cors_preflight $cors_vary {
        default "Origin";
        1 "Origin, Access-Control-Request-Method, Access-Control-Request-Headers";
    }

    upstream cors_app {
        server 127.0.0.1:18083;
    }

    server {
        listen 127.0.0.1:18084;
        server_name localhost;

        location /api/ {
            proxy_pass http://cors_app;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;

            add_header Access-Control-Allow-Origin $cors_allow_origin always;
            add_header Access-Control-Allow-Credentials $cors_allow_credentials always;
            add_header Access-Control-Allow-Methods $cors_allow_methods always;
            add_header Access-Control-Allow-Headers $cors_allow_headers always;
            add_header Access-Control-Max-Age $cors_max_age always;
            add_header Access-Control-Expose-Headers "X-Request-ID" always;
            add_header Vary $cors_vary always;

            if ($cors_preflight = 1) {
                return 204;
            }
        }
    }
}
```

The lab permits two origins. Other origins receive no ACAO. Both listeners bind only to loopback.

### 9.3. Validate and Start Lab Nginx

From the parent directory containing `cors-lab`:

```bash
nginx -p "$PWD/cors-lab/" -c nginx.conf -t
nginx -p "$PWD/cors-lab/" -c nginx.conf
```

If Nginx requires an absolute prefix, pass the absolute path to the lab directory. Confirm listener `127.0.0.1:18084` and Python origin `127.0.0.1:18083` are active.

### 9.4. Send Preflight from Allowed Origin

```bash
curl -i -X OPTIONS http://127.0.0.1:18084/api/profile \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type'
```

Expected result:

- Status 204 No Content.
- ACAO is `https://app.example.com`.
- ACAC is `true`.
- ACAM contains PUT.
- ACAH contains `Authorization` and `Content-Type`.
- ACMA is 600.
- `Vary` contains `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.

The Python backend records no OPTIONS because Nginx answered the preflight at the gateway.

### 9.5. Send Actual Request

```bash
curl -i -X PUT http://127.0.0.1:18084/api/profile \
  -H 'Origin: https://app.example.com' \
  -H 'Authorization: Bearer sample-token' \
  -H 'Content-Type: application/json' \
  --data '{"displayName":"An"}'
```

Expected result is the JSON response from the Python backend alongside ACAO, ACAC, and `Vary` added by Nginx. The token is sample data only; the lab backend does not validate tokens.

### 9.6. Test Disallowed Origin

```bash
curl -i -X OPTIONS http://127.0.0.1:18084/api/profile \
  -H 'Origin: https://evil.example' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type'
```

Nginx still returns 204 for the OPTIONS preflight, yet without ACAO or ACAC. Browsers will reject the preflight. curl still prints the response because it does not enforce CORS.

### 9.7. Check Actual and Error Headers

Call GET from an allowed origin:

```bash
curl -i http://127.0.0.1:18084/api/profile \
  -H 'Origin: https://admin.example.com'
```

Then call from a different origin and compare response headers. Disallowed origins can still reach the backend via curl or other clients; CORS only dictates whether browsers expose responses to scripts.

Open browser DevTools to confirm the browser dispatches OPTIONS, accepts the preflight, and subsequently sends the actual request. Use a frontend hosted on an allowlisted origin for end-to-end verification.

### 9.8. Stop Lab

Stop lab Nginx:

```bash
nginx -p "$PWD/cors-lab/" -c nginx.conf -s quit
```

Stop the Python origin with Ctrl+C. Delete the lab directory only after confirming the exact path and ensuring no data needs to be kept.

## 10. Common Errors and Remedies

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Browser reports CORS yet API returns 200 | Response lacks ACAO or origin misses allowlist | Inspect `Origin` and ACAO on actual response |
| OPTIONS returns 404/405 | Backend/gateway fails to route OPTIONS or preflight unhandled | Inspect location, `proxy_pass`, and preflight handler |
| OPTIONS returns 204 yet browser still blocks | Missing ACAO, ACAM, ACAH, or mismatched ACAC | Compare preflight request against response headers |
| PUT blocked despite OPTIONS succeeding | ACAM lacks PUT or backend route lacks method support | Check both CORS policy and method routing |
| `Authorization` blocked | ACAH lacks `Authorization` | Add exact request header to allowlist |
| Wildcard fails with cookies | ACAO is `*` with credential mode `include` | Return specific origin and ACAC `true` |
| Cookies not sent | Fetch credentials mode, `SameSite`, `Secure`, or third-party cookie policy | Check browser cookie settings and request credentials |
| 401/403 error responses unreadable | CORS headers absent on error status | Use `add_header ... always` or fix app middleware |
| ACAO appears twice | Nginx and app both emit CORS headers | Pick policy owner; remove one layer or use `proxy_hide_header` |
| CORS works on GET yet fails on PUT | PUT requires preflight; ACAM lacks PUT or OPTIONS blocked | Check OPTIONS and requested method |
| Only CDN fails | CDN fails to forward `Origin` or respect `Vary` | Check cache key, `Vary`, and OPTIONS behavior |
| `null` origin unexpectedly allowed | Overly broad allowlist or unsafe wildcard/regex | Remove `null` from allowlist unless explicitly evaluated |
| Nginx returns 204 to non-CORS OPTIONS | Preflight condition checks only method OPTIONS | Check `Origin` and `Access-Control-Request-Method` before intercepting |
| Security headers vanish after adding CORS | Location `add_header` inheritance changed | Check `nginx -T` and redeclare required headers |
| curl works yet browser fails | curl ignores CORS | Check DevTools, preflight cache, and response headers |

### 10.1. Diagnostic Sequence

1. Identify the exact frontend origin: scheme, host, and port.
2. Determine whether the request requires a preflight.
3. If so, inspect the OPTIONS request and the three `Origin`/`Access-Control-Request-*` headers.
4. Confirm the preflight response status and corresponding `Access-Control-Allow-*` headers.
5. Check whether the actual request is sent and what status the backend returns.
6. Inspect CORS headers on the actual response, including error responses.
7. Look for duplicate ACAO headers and headers stripped via `proxy_hide_header`.
8. Check `Vary`, CDN caching, and `Access-Control-Max-Age`.
9. Confirm authorization/CSRF are still enforced in the application.

## 11. Production Deployment Checklist

1. **Origin model:** Identify exact scheme, host, and port of each frontend.
2. **Allowlist:** List trusted origins; avoid reflecting arbitrary `Origin`s.
3. **Wildcard:** Use ACAO `*` only for public resources without credentials.
4. **Credentials:** When cookies/credentials are needed, return a specific origin and ACAC `true`.
5. **Methods:** Permit only methods the frontend actually uses.
6. **Request headers:** List only `Authorization`, `Content-Type`, and required custom headers.
7. **Expose headers:** Expose only response headers the frontend needs to read.
8. **Preflight:** Handle OPTIONS before the actual request when needed; do not demand session credentials on preflight.
9. **Preflight cache:** Choose `Max-Age` appropriate for policy change frequency.
10. **Vary:** Add `Origin` when ACAO depends on origin; preserve other `Vary` dimensions.
11. **Shared cache:** Audit CDN/proxy caching of both OPTIONS and actual responses.
12. **Policy owner:** Choose Nginx or application per route; avoid two layers emitting headers.
13. **Error responses:** Ensure readable error responses carry appropriate CORS headers.
14. **Nginx inheritance:** Audit `add_header` across all configuration levels.
15. **Security:** CORS does not replace authorization, CSRF protection, rate limiting, or input validation.
16. **Null origin:** Disallow unless a clear evaluated use case exists.
17. **Subdomains:** Allow subdomain wildcards only when every subdomain is trusted and managed.
18. **Testing:** Test valid origins, invalid origins, simple requests, preflights, and actual requests.
19. **Observability:** Log request ID, normalized/permitted `Origin`, method, and upstream status; avoid logging tokens/cookies.
20. **Change management:** Run `nginx -t`, staging, canary, and keep rollback ready prior to broad rollout.

## 12. Practice Exercises with Answers

**Question 1.** What components make up an origin?

**Answer:** Scheme, host, and port. Path does not belong to the origin.

**Question 2.** Why are `app.example.com` and `api.example.com` cross-origin?

**Answer:** Because the hostnames differ, even when sharing the same scheme and belonging to the same organization.

**Question 3.** Who enforces CORS?

**Answer:** The browser enforces CORS policy based on response headers sent by the server.

**Question 4.** Which requests generally trigger a preflight?

**Answer:** Requests using methods like PUT/PATCH/DELETE, custom request headers, or a `Content-Type` outside the CORS safelist, such as `application/json`.

**Question 5.** Which header indicates the method the browser wants to send after preflight?

**Answer:** `Access-Control-Request-Method`.

**Question 6.** Which header in a preflight lists intended request headers?

**Answer:** `Access-Control-Request-Headers`.

**Question 7.** Why do preflights commonly return 204?

**Answer:** Preflights only need to return CORS metadata without a response body. 204 No Content fits this purpose.

**Question 8.** Can `Access-Control-Allow-Origin: *` be used together with credentials?

**Answer:** No. Credentialed CORS requires ACAO to be a specific origin and ACAC `true`.

**Question 9.** Why must `$http_origin` not be reflected directly?

**Answer:** Because clients can send arbitrary origins; blind reflection grants response-reading access to unapproved origins.

**Question 10.** Why is `Vary: Origin` needed?

**Answer:** Because responses can differ by `Origin`. Shared caches must distinguish representations by this header.

**Question 11.** Does `Access-Control-Max-Age` cache API responses?

**Answer:** No. It caches the preflight result in the browser, not the API response body.

**Question 12.** Does CORS prevent curl or other servers from calling an API?

**Answer:** No. CORS is a browser policy; APIs still require authentication and authorization.

**Question 13.** Does CORS replace CSRF protection?

**Answer:** No. Simple requests can be sent cross-origin without preflight; cookie authentication still requires proper CSRF defenses.

**Question 14.** Why can duplicate ACAO headers cause errors?

**Answer:** ACAO is not a list of multiple origins. Both Nginx and upstream emitting the header can cause browsers to reject the response.

**Question 15.** When should the application own the CORS policy?

**Answer:** When policy depends on tenant, user, route, runtime configuration, or application business rules.

**Question 16.** Does curl receiving 204 from a preflight prove browsers will accept CORS?

**Answer:** No. curl only prints the response; the browser evaluates ACAO, ACAM, ACAH, and credentials under CORS rules.

## 13. Operational Takeaways

```text
Frontend browser
      |
      | Cross-origin request + Origin
      v
Nginx / API gateway
      |
      +--> Simple request ----------------------+
      |                                         |
      +--> Preflight OPTIONS                    |
              |                                 |
              v                                 |
        Check origin/method/headers             |
              |                                 |
        +-----+-----+                           |
        |           |                           |
      Allow        Deny                          |
        |           |                           |
      204 + CORS   No valid ACAO                 |
        |           |                           |
        v           v                           |
   Browser sends   Browser blocks                |
   actual request                                |
        |                                         |
        v                                         |
Application authentication + authorization <----+
        |
        v
Response + CORS headers
        |
        v
Browser checks CORS and exposes response to JS
```

Three essentials to keep clear:

- **CORS is a browser policy:** servers return headers; browsers decide whether scripts may read cross-origin responses.
- **Nginx and the application need one policy owner:** prevent duplicate ACAOs, out-of-sync methods/headers, and missing headers on error statuses.
- **CORS is not authorization:** every actual request must still be authenticated, authorized, and protected against CSRF per threat model.

**Conclusion:** CORS lets a cross-origin frontend read responses when the server advertises matching origin, method, request-header, and credentials policies. OPTIONS preflights allow browsers to check non-simple requests beforehand. Nginx can centralize CORS via `map` allowlists, `add_header`, and 204 responses, or delegate ownership to the application when policies depend on business logic. Whichever model you choose, maintain a single clear policy owner, preserve `Vary`/cache semantics, and always enforce authorization on the backend.

## References

- [Nginx — ngx_http_map_module](https://nginx.org/en/docs/http/ngx_http_map_module.html)
- [Nginx — ngx_http_headers_module: add_header](https://nginx.org/en/docs/http/ngx_http_headers_module.html)
- [Nginx — ngx_http_proxy_module: proxy_hide_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en/docs/Web/HTTP/Guides/CORS)
- [MDN — CORS-safelisted request header](https://developer.mozilla.org/en/docs/Glossary/CORS-safelisted_request_header)
- [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin)
- [Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol)
