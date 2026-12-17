# Delegating Authentication via auth_request and an External Auth Service

## 1. Why Delegate Authentication at the Reverse Proxy?

In the **NETWORK_PROXY_NGINX** module, Nginx sits in front of backends to accept HTTP requests, route by virtual host/location, and forward them to applications. In some architectures, before forwarding a request to the backend, Nginx must ask an external authentication service whether the caller is allowed to access the resource.

Nginx provides the **ngx_http_auth_request_module** module with the **auth_request** directive. When a request enters a protected location, Nginx creates a subrequest to an authorization URI. The auth service can inspect bearer tokens, session cookies, identity, roles, tenants, and policies, then return a status code:

- **2xx**: allow the original request to proceed.
- **401 Unauthorized**: reject due to missing authentication or invalid credentials.
- **403 Forbidden**: identity is established, yet lacks permission.
- **Other codes**: Nginx treats the auth result as an error; the original request is not forwarded as an authorized request.

```text
                    Client
                       |
                       | HTTP request
                       v
                    NGINX
                       |
                       | auth_request /_auth
                       v
              External auth service
                 |             |
             2xx allow      401 / 403 deny
                 |             |
                 v             v
           Application       Client error
                 |
                 v
              Response
```

This mechanism centralizes access decisions in a shared service. Multiple virtual hosts or locations can query the same auth service, sparing applications from reimplementing the full authentication step on every route.

`auth_request` is solely an integration point for Nginx to ask for a decision. Nginx does not verify JWTs itself, does not check passwords itself, and does not interpret roles or business permissions itself. Those responsibilities belong to the auth service or application.

This lesson explains how to configure `auth_request`, pass credentials and request context to the auth service, extract identity from the response, protect trust boundaries, handle errors, and test with curl.

After this lesson, learners can:

1. Explain the `auth_request` subrequest flow.
2. Distinguish 2xx, 401, 403, and auth service error codes.
3. Configure an internal location forwarding subrequests to the auth service.
4. Pass `Authorization`, `Cookie`, URI, method, and client address in a controlled manner.
5. Use `auth_request_set` to extract identity headers from the auth result.
6. Forward verified identity to the backend using headers overwritten by Nginx.
7. Distinguish authentication, gateway authorization, and object-level permission checks inside the application.
8. Design fail-closed behavior, timeouts, logging, and test auth service failures.
9. Use curl to test allowed access, 401, 403, and auth service failures.

## 2. The auth_request Module and Prerequisites

### 2.1. Checking That the Module Is Built

`auth_request` belongs to **ngx_http_auth_request_module**. This module is not built by default in every Nginx distribution; it requires the build option **--with-http_auth_request_module**.

Check:

```bash
nginx -V 2>&1
```

Under configure arguments, look for:

```text
--with-http_auth_request_module
```

If the module is absent from the binary, Nginx may report `unknown directive "auth_request"` when testing the configuration. Use a package/build containing the module or rebuild Nginx with the appropriate option. A missing module cannot be enabled merely by adding directives to the config file.

### 2.2. Syntax of auth_request

```nginx
auth_request uri | off;
```

- **uri** is an internal URI Nginx calls via subrequest to obtain a decision.
- **off** disables an `auth_request` directive inherited from a parent context.

The directive is valid in HTTP contexts such as `http`, `server`, or `location`. Common practice is placing it in protected locations so only those routes query the auth service.

Example:

```nginx
location /private/ {
    auth_request /_auth;
    proxy_pass http://app_backend;
}
```

Requests to `/private/` must pass the `/_auth` subrequest before Nginx forwards the original request to `app_backend`.

### 2.3. Subrequest Outcomes

| Status from Auth Service | Result for Original Request |
| --- | --- |
| 200, 204, or other 2xx codes | Allowed to continue processing |
| 401 | Rejected with 401 Unauthorized |
| 403 | Rejected with 403 Forbidden |
| 3xx, 404, 429, 5xx, or other statuses | Auth result treated as an error |

For 401, Nginx forwards the `WWW-Authenticate` header from the auth subrequest so the client knows which authentication scheme to use. The auth service should return an appropriate challenge header, such as Bearer or Basic depending on design.

Codes other than 2xx/401/403 are not treated as permission. Nginx handles them as auth subrequest errors; in many cases the client receives 500. This provides **fail-closed** behavior: when permissions cannot be determined, the request is not granted access by default.

### 2.4. 401 and 403 Are Distinct

- **401 Unauthorized**: the request did not supply credentials, or credentials are expired/invalid. The client may need to log in or send a new token.
- **403 Forbidden**: the auth service identified the caller, yet policy forbids the caller from accessing this resource.

Examples:

- No token sent to `/private/report`: 401.
- Valid token with role `reader` sent to `/private/admin`: 403.
- Valid token with role `admin` sent to `/private/admin`: 2xx from auth service and request is forwarded.

Do not return 401 for every rejection. Distinguishing them properly helps clients handle login/refresh and helps operations analyze policy decisions.

## 3. Subrequest Processing Flow

### 3.1. Original Request and Auth Subrequest

Suppose a client sends:

```http
GET /private/reports/annual?year=2026 HTTP/1.1
Host: app.example.test
Authorization: Bearer example-token
```

Nginx selects the `/private/` location, then creates a subrequest to the auth URI. The subrequest is processed internally inside Nginx and is not a new request sent directly by the client.

What information does the auth service need to decide:

- Credentials from `Authorization` or session cookies.
- Original URI being accessed.
- Original method.
- Host/tenant if meaningful to policy.
- Client address determined by Nginx across the trust boundary.
- Other metadata normalized by the gateway.

Nginx does not automatically forward the full body of the original request into the auth subrequest. In typical auth proxy setups, body forwarding is disabled and `Content-Length` is cleared. If policy needs to inspect the body, let the application check that portion or design a dedicated verification protocol with clear limits.

### 3.2. Auth Service Returns Result

Example auth service response:

```http
HTTP/1.1 204 No Content
X-Auth-User: alice
X-Auth-Roles: reader
Cache-Control: no-store
```

Status 204 is 2xx, so Nginx lets the original request continue. Headers `X-Auth-User` and `X-Auth-Roles` carry metadata Nginx can capture with `auth_request_set`.

If credentials are missing or invalid:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="private-area"
Cache-Control: no-store
```

If credentials are valid yet lack permission:

```http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
```

The auth service should return a short response without a large body. `auth_request` uses the status code as the primary decision; the auth subrequest's body is not used as the original request's response body.

### 3.3. Original Request Proceeds to Application

When the subrequest returns 2xx, Nginx resumes processing the original request and can forward verified identity to the backend:

```nginx
auth_request_set $auth_user $upstream_http_x_auth_user;
auth_request_set $auth_roles $upstream_http_x_auth_roles;

proxy_set_header X-Authenticated-User $auth_user;
proxy_set_header X-Authenticated-Roles $auth_roles;
```

The application receives the identity from the gateway and can use it for audit logging, data filtering, or fine-grained permission checks. The backend may trust these headers only if it accepts traffic solely from a trusted Nginx instance and Nginx always overwrites client-supplied values.

### 3.4. Sequence Diagram

```text
Client          NGINX          Auth service       Application
  |               |                 |                  |
  | GET /private  |                 |                  |
  |-------------->|                 |                  |
  |               | subrequest      |                  |
  |               |---------------->|                  |
  |               |                 | validate token   |
  |               |<----------------| 204 + identity   |
  |               |                                    |
  |               | proxy original request             |
  |               |----------------------------------->|
  |               |<-----------------------------------|
  |<--------------| response                           |
```

If the auth service returns 401 or 403, forwarding to the application does not occur.

## 4. Configuring an Internal Location for the Auth Service

### 4.1. Defining Upstreams

The auth service should be defined via an upstream so endpoints can be updated or multiple instances added:

```nginx
upstream auth_backend {
    server 127.0.0.1:3204;
}

upstream app_backend {
    server 127.0.0.1:3205;
}
```

These upstreams must be declared in the HTTP context. In production, the auth service typically resides on an internal network or a controlled service network.

### 4.2. Protected Location

```nginx
location /private/ {
    auth_request /_auth;

    auth_request_set $auth_user $upstream_http_x_auth_user;
    auth_request_set $auth_roles $upstream_http_x_auth_roles;

    proxy_set_header X-Authenticated-User $auth_user;
    proxy_set_header X-Authenticated-Roles $auth_roles;
    proxy_set_header Authorization "";

    proxy_pass http://app_backend;
}
```

Meaning of each line:

- `auth_request /_auth`: queries the auth service before accessing the backend.
- `auth_request_set`: captures identity headers from the auth subrequest after it completes.
- `proxy_set_header`: overwrites identity headers sent to the app.
- `Authorization ""`: avoids forwarding raw credentials to the app when authentication happens at the gateway and the app does not need the token.
- `proxy_pass`: forwards the request only after the access check succeeds.

If the backend needs a token to call downstream services under a delegation model, design explicit token exchange or forwarding. Never forward raw client credentials to every backend automatically.

### 4.3. Internal Auth Endpoint

```nginx
location = /_auth {
    internal;

    proxy_pass http://auth_backend/verify;

    proxy_pass_request_body off;
    proxy_set_header Content-Length "";

    proxy_set_header Host $host;
    proxy_set_header Authorization $http_authorization;
    proxy_set_header Cookie $http_cookie;

    proxy_set_header X-Original-URI $request_uri;
    proxy_set_header X-Original-Method $request_method;
    proxy_set_header X-Real-IP $remote_addr;
}
```

Key points to understand:

- `internal` allows this URI to be called only via internal redirects/subrequests. Clients calling `/_auth` directly receive 404.
- `proxy_pass http://auth_backend/verify` sends the subrequest to the auth service's `/verify` endpoint.
- `proxy_pass_request_body off` prevents the original request body from being sent to the auth service.
- `Content-Length ""` clears the `Content-Length` header when no body is sent.
- `Authorization` and `Cookie` are forwarded to the auth service for credential verification.
- `X-Original-URI` and `X-Original-Method` supply the original request context.
- `X-Real-IP` passes the client address observed by Nginx.

The auth service must validate credentials and policy. Never treat client-supplied identity headers as trustworthy data. For the client address, use `$remote_addr` only after configuring trusted proxies/real IP matching your topology; never trust arbitrary client-supplied `X-Forwarded-For` chains.

### 4.4. Setting Timeouts for the Auth Service

Dedicated timeouts can be set in the internal location:

```nginx
location = /_auth {
    internal;

    proxy_pass http://auth_backend/verify;
    proxy_pass_request_body off;
    proxy_set_header Content-Length "";

    proxy_connect_timeout 2s;
    proxy_send_timeout 3s;
    proxy_read_timeout 3s;
}
```

These values are lab examples. Production requires choosing timeouts based on real latency, auth service load, and response time requirements. Too short a timeout causes spurious auth errors; too long a timeout holds connections and workers when the auth service is impaired.

### 4.5. Minimal Complete Configuration

```nginx
upstream auth_backend {
    server 127.0.0.1:3204;
}

upstream app_backend {
    server 127.0.0.1:3205;
}

server {
    listen 8080;
    server_name app.lab.test;

    location /private/ {
        auth_request /_auth;

        auth_request_set $auth_user $upstream_http_x_auth_user;
        auth_request_set $auth_roles $upstream_http_x_auth_roles;

        proxy_set_header Host $host;
        proxy_set_header X-Authenticated-User $auth_user;
        proxy_set_header X-Authenticated-Roles $auth_roles;
        proxy_set_header Authorization "";

        proxy_pass http://app_backend;
    }

    location = /_auth {
        internal;

        proxy_pass http://auth_backend/verify;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";

        proxy_set_header Host $host;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header Cookie $http_cookie;
        proxy_set_header X-Original-URI $request_uri;
        proxy_set_header X-Original-Method $request_method;
        proxy_set_header X-Real-IP $remote_addr;

        proxy_connect_timeout 2s;
        proxy_read_timeout 3s;
    }

    location / {
        return 404;
    }
}
```

If the file is included inside an existing `http` block, do not nest a new `http` block. Upstreams and servers must reside in the HTTP context.

## 5. Capturing Identity from Auth Responses with auth_request_set

### 5.1. Syntax

```nginx
auth_request_set $variable value;
```

This directive populates a variable after the auth subrequest completes. It can read variables from the upstream response, such as:

- `$upstream_http_x_auth_user`
- `$upstream_http_x_auth_roles`
- `$upstream_status`

Example:

```nginx
auth_request_set $auth_user $upstream_http_x_auth_user;
auth_request_set $auth_roles $upstream_http_x_auth_roles;
auth_request_set $auth_result $upstream_status;
```

`auth_request_set` retains results from the subrequest for use during original request processing, such as proxy headers or access logs.

### 5.2. Header Names to Variables

Header names are lowercased and hyphens become underscores:

| Header from Auth Service | Nginx Variable |
| --- | --- |
| X-Auth-User | `$upstream_http_x_auth_user` |
| X-Auth-Roles | `$upstream_http_x_auth_roles` |
| X-Auth-Tenant | `$upstream_http_x_auth_tenant` |
| X-Auth-Request-ID | `$upstream_http_x_auth_request_id` |

Capture only headers explicitly returned by the auth service. Never use a client-sent header as an identity source.

### 5.3. Sending Identity to the Backend

Example:

```nginx
auth_request_set $auth_user $upstream_http_x_auth_user;
auth_request_set $auth_tenant $upstream_http_x_auth_tenant;

proxy_set_header X-Authenticated-User $auth_user;
proxy_set_header X-Authenticated-Tenant $auth_tenant;
proxy_set_header X-Authenticated-Roles $upstream_http_x_auth_roles;
```

You can pass roles, tenant, subject ID, or request ID verified by the auth service. Limit header count and size; do not forward entire token claims or unnecessary personal data.

### 5.4. Do Not Trust Spoofed Headers from Clients

A client might send:

```http
X-Authenticated-User: administrator
X-Authenticated-Roles: admin
```

Nginx must overwrite these headers after the auth service returns its result. Do not use a configuration that adds a header while leaving a client-sent header of the same name intact.

In protected locations, set `proxy_set_header` explicitly for every identity header consumed by the backend. The backend must also have network access restricted so clients cannot call it directly and inject forged headers.

### 5.5. 401 Challenge

The auth service may return:

```http
WWW-Authenticate: Bearer realm="private-area"
```

When the subrequest returns 401, Nginx forwards the `WWW-Authenticate` header along with status 401 to the client. This is the standard way to tell clients to send a bearer token or perform an appropriate login flow.

If using cookie sessions instead of bearer tokens, design dedicated login/logout and CSRF flows; `auth_request` does not generate login forms or manage sessions itself.

## 6. Authentication and Authorization Across Different Layers

### 6.1. Authentication

Authentication answers: **Who is the caller?**

The auth service may verify:

- Bearer tokens or API keys.
- Session cookies.
- JWT signatures and expiration.
- Token introspection with an identity provider.
- Session state in a database/cache.
- Client certificates if the architecture conveys identity via mTLS.

Nginx forwards credentials to the auth service; the auth service itself is responsible for verification.

### 6.2. Authorization

Authorization answers: **Is the caller permitted to perform this action on this resource?**

The auth service may use:

- Role-based access control (RBAC).
- Attribute-based access control (ABAC).
- Tenant membership.
- Scopes in an access token.
- Original method and URI.
- Policies based on time, network, or account status.

Example:

| Identity | Resource | Method | Decision |
| --- | --- | --- | --- |
| alice, reader | `/private/reports` | GET | Allow |
| alice, reader | `/private/admin` | GET | Deny |
| root, admin | `/private/admin` | GET | Allow |
| anonymous | `/private/reports` | GET | Deny |

### 6.3. Object-Level Permission Checks Still Belong to the Application

The gateway can decide whether a user may enter the `/private/` route group, yet may not know whether the user is allowed to read every report ID.

For instance, user Alice may access `/private/reports/42` yet lack permission to view `/private/reports/99`. When policy depends on ownership, record state, or business relationships, the application is usually the place holding enough data to decide.

A sound design can consist of:

1. The auth service authenticates identity and broad route/scope permissions.
2. Nginx forwards requests only when permitted by the auth service.
3. The application checks permissions on the specific object and object's tenant.
4. The application records audit entries for business actions.

Do not treat a passing `auth_request` as proof that the user is allowed to read every object behind the route.

### 6.4. Request Body Is Not Forwarded to the Auth Subrequest

The auth service normally decides using credentials, URI, method, and metadata. It does not receive the original body when configured with `proxy_pass_request_body off`.

If authorization depends on body content—such as a money transfer amount or resource ID inside JSON—let the application authenticate and enforce policy after parsing/validating the body. Never allow an auth service to approve a transaction solely from a generic URI.

## 7. Protecting the Auth Service and Trust Boundary

### 7.1. The Auth Service Is Not a Public Endpoint

The internal location should call the auth service over:

- A private network or service mesh.
- Loopback when the auth service runs on the same host.
- TLS/mTLS when traffic crosses networks that cannot be trusted by default.
- Firewalls/security groups allowing only Nginx to connect.
- Suitable service discovery and health monitoring.

Do not expose `/verify` directly to the Internet just because Nginx calls it. Clients access only application routes; the internal auth URI is marked `internal`.

### 7.2. Do Not Trust Identity Headers from Clients

Headers like `X-Authenticated-User`, `X-Auth-Roles`, and `X-Tenant-ID` can be forged by clients. Trust them only when:

- Nginx strips/overwrites client-supplied values.
- The auth service returns verified identity.
- The backend accepts requests only from the trusted gateway.
- No direct path exists to the backend bypassing the gateway.

If another load balancer sits in front of Nginx, configure real IP and trusted proxy CIDRs before using client addresses in policies. Never trust arbitrary addresses in `X-Forwarded-For`.

### 7.3. Forward Minimal Credentials

The auth service needs credentials for verification. The backend does not necessarily need those credentials.

You can use:

```nginx
proxy_set_header Authorization "";
proxy_set_header X-Authenticated-User $auth_user;
```

Nginx sends only verified identity. If the application needs a token to call other services, consider token exchange with appropriate scope/audience rather than forwarding the client's access token to every upstream.

### 7.4. TLS to the Auth Service

If the auth service runs on another host, use TLS to protect tokens/cookies in transit. For sensitive internal systems, mTLS authenticates both the Nginx client and auth service server.

An HTTPS proxy example requires proper CA certificates and server name settings:

```nginx
location = /_auth {
    internal;

    proxy_pass https://auth.internal.example/verify;
    proxy_ssl_server_name on;
    proxy_ssl_name auth.internal.example;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
    proxy_ssl_verify on;
}
```

CA paths and hostnames must match the real environment. Never disable certificate verification to work around TLS errors; inspect chain, SAN, expiry, and trust store.

### 7.5. Do Not Log Credentials

Avoid writing `Authorization` or `Cookie` to access logs, error logs, or debug logs. You can log request ID, auth status, route, latency, and a normalized subject ID if permitted by policy.

If credential auditing is needed, log the outcome or a non-sensitive identifier rather than the verbatim token value.

## 8. Timeouts, Auth Service Errors, and Fail-Closed Behavior

### 8.1. When the Auth Service Is Slow or Unavailable

If the auth service times out, fails to respond, or returns an unexpected status, Nginx has no valid allow decision. The request must be blocked and return an error rather than automatically allowing access.

This is **fail-closed**. It protects resources when the auth dependency fails, though it can temporarily make protected routes unavailable.

### 8.2. Do Not Fail-Open Arbitrarily

A fail-open configuration lets requests pass when the auth service errors. That preserves availability despite dependency failure, yet introduces unauthorized access risks.

Do not convert 5xx into 2xx via `error_page` or ad-hoc logic. If a system requires a degraded mode, define an explicit policy bounded by resources, duration, targets, and audit logging; never treat arbitrary auth service errors as `allow`.

### 8.3. Appropriate Timeouts

Configure:

- `proxy_connect_timeout`: limits time to establish a connection to the auth service.
- `proxy_send_timeout`: limits intervals between writes of the request to the auth service.
- `proxy_read_timeout`: limits intervals between reads of the response from the auth service.

These timeouts are not necessarily an absolute cap on total request duration. Set them according to the auth service's latency and behavior.

Example:

```nginx
location = /_auth {
    internal;
    proxy_pass http://auth_backend/verify;

    proxy_pass_request_body off;
    proxy_set_header Content-Length "";

    proxy_connect_timeout 1s;
    proxy_send_timeout 2s;
    proxy_read_timeout 2s;
}
```

These are lab examples only. Do not copy low timeouts into production without measuring the auth service's p95/p99 latency.

### 8.4. Auth Service Needs Dedicated Capacity

Every request to a protected location may generate an auth subrequest. As traffic scales, the auth service receives a corresponding request volume.

Monitor:

- Auth requests per second.
- p50/p95/p99 latency.
- 2xx, 401, 403, and 5xx counts.
- Timeouts/connect errors.
- Connection pools and queues.
- Dependencies such as identity providers, Redis, or databases.
- Ratio of auth requests per route.

You can deploy multiple auth instances behind upstream load balancing, while maintaining consistent semantics across instances and ensuring session/token state is shared appropriately.

## 9. Logging and Troubleshooting auth_request

### 9.1. Recording Subrequest Status

You can capture the status from the auth subrequest:

```nginx
auth_request_set $auth_status $upstream_status;
```

Then use it in a log format:

```nginx
log_format auth_audit
    'request="$request" status=$status '
    'auth_status="$auth_status" '
    'request_time=$request_time '
    'remote_addr=$remote_addr '
    'request_id="$request_id"';

access_log /var/log/nginx/auth-audit.log auth_audit;
```

Place `log_format` in the HTTP context. Depending on the request and how Nginx handles upstreams, the upstream status variable can contain multiple values; inspect actual logs before automating parsing.

### 9.2. Never Log Tokens or Cookies

Do not include `$http_authorization` or `$http_cookie` in logs. They may contain bearer tokens, session IDs, or personal data.

You may log:

- Request ID.
- URI stripped of sensitive queries if needed.
- HTTP status of the original request.
- Auth subrequest status.
- Latency.
- Trusted/normalized client IP.
- Non-sensitive internal subject ID if allowed by policy.

### 9.3. Distinguishing Auth Errors from Application Errors

| Symptom | Interpretation | Where to Check |
| --- | --- | --- |
| 401 | Missing/expired/invalid credentials | Client credentials, auth service |
| 403 | Policy denied | Roles, scopes, tenant, URI/method |
| 500 on protected route | Auth subrequest returned unsupported status or internal error | Nginx error log, auth service status |
| 502/504 | Unable to connect to auth upstream or timeout depending on flow | Network, DNS, timeouts |
| Backend shows no access log | Request blocked prior to `proxy_pass` | Auth decision and Nginx access log |
| Backend receives wrong user | Identity headers not overwritten or backend bypassed gateway | `proxy_set_header`, network ACL |
| `unknown directive auth_request` | Module not built into binary | `nginx -V`/build options |
| Direct access to `/_auth` returns 404 | `internal` working as expected | Nginx location/`internal` |

### 9.4. Investigation Workflow

1. Determine whether the request entered a protected location.
2. Verify the `auth_request` module is in the binary.
3. Confirm the internal auth location was selected and the auth service received the request.
4. Check what status the auth service returned: 2xx, 401, 403, or an error status.
5. Inspect credentials and policy evaluated by the auth service.
6. Check identity headers captured via `auth_request_set`.
7. Verify Nginx overwrites client-sent headers before proxying to the app.
8. Confirm the backend cannot be accessed directly by clients.
9. Correlate request ID, Nginx logs, and auth service logs; do not log tokens.

## 10. Lab: Nginx Queries a Node.js Auth Service Before the Backend

This lab uses Nginx, Node.js, and curl on Linux. The auth service and application bind only to loopback. The goal is observing 401, 403, allow, identity headers, and behavior when the auth service is unavailable.

### 10.1. Diagram and Ports

```text
Client
  |
  v
NGINX 127.0.0.1:18084
  |
  +---- auth_request /_auth ----> Auth service 127.0.0.1:3204
  |
  +---- allowed request -------> App backend 127.0.0.1:3205
```

| Component | Address |
| --- | --- |
| Nginx | `127.0.0.1:18084` |
| Auth service | `127.0.0.1:3204` |
| Application backend | `127.0.0.1:3205` |
| Test host | `auth.lab.test` |

### 10.2. Create Auth Service and Backend

Create `server.js`:

```javascript
const http = require("node:http");

let authUnavailable = false;
let backendRequests = 0;

const authServer = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");

  if (url.pathname === "/admin/fail") {
    authUnavailable = url.searchParams.get("enabled") === "1";
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("authUnavailable=" + authUnavailable + "\n");
    return;
  }

  if (url.pathname !== "/verify") {
    res.writeHead(404, { "Cache-Control": "no-store" });
    res.end("not found\n");
    return;
  }

  if (authUnavailable) {
    res.writeHead(503, {
      "Content-Type": "text/plain",
      "Cache-Control": "no-store"
    });
    res.end("auth service unavailable\n");
    return;
  }

  const authorization = req.headers.authorization || "";
  const match = /^Bearer\s+(\S+)$/i.exec(authorization);

  if (!match) {
    res.writeHead(401, {
      "WWW-Authenticate": 'Bearer realm="private-area"',
      "Cache-Control": "no-store"
    });
    res.end();
    return;
  }

  const token = match[1];
  let user;
  let role;

  if (token === "reader-token") {
    user = "alice";
    role = "reader";
  } else if (token === "admin-token") {
    user = "root";
    role = "admin";
  } else {
    res.writeHead(401, {
      "WWW-Authenticate": 'Bearer realm="private-area"',
      "Cache-Control": "no-store"
    });
    res.end();
    return;
  }

  const originalUri = req.headers["x-original-uri"] || "/";

  if (originalUri.startsWith("/private/admin") && role !== "admin") {
    res.writeHead(403, { "Cache-Control": "no-store" });
    res.end();
    return;
  }

  res.writeHead(204, {
    "X-Auth-User": user,
    "X-Auth-Roles": role,
    "Cache-Control": "no-store"
  });
  res.end();
});

const appServer = http.createServer((req, res) => {
  backendRequests += 1;

  res.writeHead(200, {
    "Content-Type": "application/json",
    "Cache-Control": "no-store"
  });

  res.end(JSON.stringify({
    backendRequests,
    path: req.url,
    authenticatedUser: req.headers["x-authenticated-user"] || null,
    authenticatedRoles: req.headers["x-authenticated-roles"] || null,
    authorizationForwarded: Boolean(req.headers.authorization)
  }) + "\n");
});

authServer.listen(3204, "127.0.0.1", () => {
  console.log("auth service listening on 127.0.0.1:3204");
});

appServer.listen(3205, "127.0.0.1", () => {
  console.log("application backend listening on 127.0.0.1:3205");
});
```

Run:

```bash
node server.js
```

The lab uses mock tokens to verify the flow. Never use these tokens in real environments. In production, the auth service must verify signatures, issuer, audience, expiry, revocation/session, and policies against an identity provider.

### 10.3. Nginx Configuration

Create a file included in the HTTP context:

```nginx
upstream auth_lab_service {
    server 127.0.0.1:3204;
}

upstream auth_lab_app {
    server 127.0.0.1:3205;
}

server {
    listen 127.0.0.1:18084;
    server_name auth.lab.test;

    location /private/ {
        auth_request /_auth;

        auth_request_set $auth_user $upstream_http_x_auth_user;
        auth_request_set $auth_roles $upstream_http_x_auth_roles;
        auth_request_set $auth_status $upstream_status;

        proxy_set_header Host $host;
        proxy_set_header X-Authenticated-User $auth_user;
        proxy_set_header X-Authenticated-Roles $auth_roles;
        proxy_set_header Authorization "";

        proxy_pass http://auth_lab_app;
    }

    location = /_auth {
        internal;

        proxy_pass http://auth_lab_service/verify;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";

        proxy_set_header Host $host;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header Cookie $http_cookie;
        proxy_set_header X-Original-URI $request_uri;
        proxy_set_header X-Original-Method $request_method;
        proxy_set_header X-Real-IP $remote_addr;

        proxy_connect_timeout 1s;
        proxy_read_timeout 2s;
    }

    location / {
        return 404;
    }
}
```

If the file is already included inside an existing `http` block, do not add a nested `http` block. Upstreams and servers must be in the HTTP context. Confirm the `auth_request` module is present in the binary before reloading.

### 10.4. Validate and Reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
sudo ss -lntp
```

If the system does not use systemd, use the corresponding reload method. Reload only when `nginx -t` succeeds. Confirm Nginx binds `127.0.0.1:18084`, the auth service binds `127.0.0.1:3204`, and the backend binds `127.0.0.1:3205`.

### 10.5. Request Without Credentials

```bash
curl --noproxy '*' -i \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/hello
```

Expected:

- HTTP 401 Unauthorized.
- Header `WWW-Authenticate: Bearer realm="private-area"`.
- Backend is not called because the auth service rejects prior to `proxy_pass`.

You can verify the backend counter by sending a valid request in a later step and observing `backendRequests`.

### 10.6. Invalid Credentials

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer invalid-token' \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/hello
```

Expect 401. The auth service returns no identity headers for an invalid token, and the backend receives no request.

### 10.7. Reader Permitted on Regular Route

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer reader-token' \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/hello
```

Expect HTTP 200 from the backend with JSON similar to:

```json
{
  "path": "/private/hello",
  "authenticatedUser": "alice",
  "authenticatedRoles": "reader",
  "authorizationForwarded": false
}
```

The backend receives the verified identity. `authorizationForwarded` is `false` because Nginx strips `Authorization` before forwarding the request to the application.

### 10.8. Reader Denied on Admin Route

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer reader-token' \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/admin
```

Expect 403 Forbidden. The token is valid, yet the `reader` role is not allowed to access `/private/admin`. The backend does not receive the rejected request.

### 10.9. Admin Permitted on Admin Route

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer admin-token' \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/admin
```

Expect HTTP 200 with `authenticatedUser` as `root` and role `admin`.

### 10.10. Testing Spoofed Headers

Send spoofed identity headers alongside a reader token:

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer reader-token' \
  -H 'X-Authenticated-User: attacker' \
  -H 'X-Authenticated-Roles: admin' \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/hello
```

Expect the backend to still receive `alice` and `reader`, never `attacker` or `admin`. Nginx must overwrite client-supplied identity headers.

### 10.11. Testing the Internal Location

Call directly:

```bash
curl --noproxy '*' -i \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/_auth
```

Expect 404 due to `internal`. Clients cannot call the authentication endpoint directly through this URI.

### 10.12. Testing Auth Service Failure

Enable failure mode on the auth service over loopback:

```bash
curl --noproxy '*' 'http://127.0.0.1:3204/admin/fail?enabled=1'
```

Send a request with a valid token through Nginx:

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer admin-token' \
  --resolve 'auth.lab.test:18084:127.0.0.1' \
  http://auth.lab.test:18084/private/hello
```

The auth service returns 503. Nginx treats this as an auth subrequest error and prevents the request from reaching the backend. The client typically receives 500 because `auth_request` treats statuses outside 2xx/401/403 as errors.

Restore the auth service:

```bash
curl --noproxy '*' 'http://127.0.0.1:3204/admin/fail?enabled=0'
```

Retry a valid request to confirm normal flow resumes.

### 10.13. Correlating Backend Request Count and Logs

The backend increments `backendRequests` only for permitted requests. Cross-check:

- No credentials: 401, backend does not increment.
- Wrong token: 401, backend does not increment.
- Reader accessing admin route: 403, backend does not increment.
- Reader accessing regular route: 200, backend increments.
- Admin accessing admin route: 200, backend increments.
- Auth service 503: request blocked, backend does not increment.

This proves access checks occur before Nginx proxies the original request.

## 11. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `unknown directive auth_request` | Module not built into binary | `nginx -V`, build/package options |
| All requests return 401 | Auth service does not receive `Authorization`/`Cookie` or token validation fails | Internal location, header forwarding, auth logs |
| All requests return 403 | Wrong role/tenant/URI policy or wrong identity mapping | Auth decision log, original URI/method |
| Requests return 500 | Auth subrequest returned status outside 2xx/401/403 or internal error | Nginx error log and auth service status |
| Requests return 502/504 | Unable to connect to auth upstream or timeout | Upstream address, network, timeouts |
| Backend does not see valid requests | Auth service did not return 2xx or unexpected location match | Subrequest status, `nginx -T` |
| Backend receives spoofed identity headers | Nginx did not overwrite client headers or backend has bypass path | `proxy_set_header`, network ACL |
| Auth service does not see original URI | Missing `X-Original-URI` or wrong request variable | Internal location configuration |
| Auth service needs no body yet receives `Content-Length` | Request body proxying not disabled or `Content-Length` not cleared | `proxy_pass_request_body off`, `Content-Length ""` |
| Client calling `/_auth` receives 404 | `internal` location blocking direct access | This is expected behavior |
| 401 lacks challenge header | Auth service did not return `WWW-Authenticate` or response altered elsewhere | Auth service response and Nginx headers |
| Auth service overloaded | Every protected request generates an extra subrequest | RPS, latency, connection pool, scale auth |
| Backend unaware of tenant/user | Auth service did not return identity headers or Nginx did not capture | `auth_request_set`, header name mapping |

### 11.1. Configuration Verification Checklist

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -V
sudo tail -n 100 /var/log/nginx/error.log
```

Verify:

1. Module is built in.
2. `auth_request` is placed in the locations to protect.
3. Auth URI is handled by an exact `internal` location.
4. Auth service receives the proper credentials and request context.
5. Auth service returns status codes with proper semantics.
6. Identity headers are captured and overwritten.
7. Backend cannot be accessed directly by clients.
8. Timeouts and logs do not leak credentials.

## 12. Operations and Scaling

### 12.1. Scaling the Auth Service

```nginx
upstream auth_backend {
    least_conn;
    server 10.10.0.21:8080;
    server 10.10.0.22:8080;
    keepalive 32;
}
```

Use only illustrative addresses inside a real private network. If the auth service keeps session state in per-instance memory, a shared session store or verified stateless token mechanism is required.

### 12.2. Keepalive Connections

You can configure upstream keepalive to reuse connections to the auth service. When using HTTP proxy, configure the appropriate version/headers, for example:

```nginx
location = /_auth {
    internal;

    proxy_pass http://auth_backend/verify;
    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_pass_request_body off;
    proxy_set_header Content-Length "";
}
```

Upstream keepalive stores idle connections per worker; it is not a limit on total connections. Monitor connection counts and auth service capacity.

### 12.3. Avoid Uncontrolled Caching of Auth Decisions

Auth results depend on credentials, sessions, revocation, roles, and policies. If 2xx responses are cached too long, revoked tokens or newly locked users may retain access.

By default, check auth decisions per request, or cache only with an explicit design covering keys, TTL, revocation, and invalidation. Do not arbitrarily cache 401/403 or allow decisions at CDNs/proxies.

### 12.4. WebSocket and gRPC

For WebSocket, `auth_request` can protect the HTTP handshake before Nginx upgrades the connection. Once the handshake succeeds, `auth_request` does not inspect individual WebSocket frames. If permissions change mid-session, the application needs a mechanism to revoke/terminate connections or enforce permissions at the message layer.

For gRPC, Nginx has a separate gRPC proxy module. Test `auth_request` with the exact location/protocol/version; gRPC metadata and status mapping differ from standard HTTP responses. Check method/resource permissions inside the gRPC application if policy must inspect message contents or resource IDs.

### 12.5. Audit and Correlation IDs

You can pass a request ID to both the auth service and application:

```nginx
proxy_set_header X-Request-ID $request_id;
```

Place this header in both the internal auth location and the app location. If a load balancer sits in front of Nginx, decide whether to use an Nginx-generated request ID or accept an upstream ID according to trust policy; never trust an arbitrary client-sent ID as the sole audit identifier.

## 13. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| `auth_request` verifies JWTs itself | False: it calls another service to obtain a decision |
| All 2xx statuses except 200 are denied | False: any 2xx status permits access |
| 401 and 403 mean the same thing | False: 401 means unauthenticated/invalid credentials; 403 means identified yet unauthorized |
| If auth service returns 500, Nginx lets it through | False: statuses outside 2xx/401/403 are errors, not allowed by default |
| `internal` is an authentication mechanism | False: it only restricts the URI to internal calls |
| Auth subrequest must receive the entire body | Usually false; the body is typically disabled to avoid forwarding unnecessary data |
| Backends can trust any `X-Authenticated-User` | False: Nginx must overwrite the header and backends must trust only the gateway |
| `auth_request` automatically checks per-object permissions | False: object-level policy usually requires application checks |
| One successful auth protects an entire WebSocket session forever | False: the handshake is checked; subsequent frames require application controls if permissions change |
| Caching allow decisions is always safe | False: revocations and role changes may not take effect promptly |
| Auth service timeouts should fail-open to keep uptime | False: fail-closed by default, or use a specifically designed degraded mode |
| Nginx forwards the request body to the auth service by default | False: standard configs disable the body and clear `Content-Length` |

## 14. Practice Exercises

### Exercise 1 — Diagramming the auth_request Flow

Diagram `Client → Nginx → Auth service → Application`. Indicate when Nginx creates the subrequest and when the original request is permitted to proxy.

### Exercise 2 — Classifying Statuses

Have the auth service return 204, 401, 403, 429, and 503 sequentially. Explain the corresponding result at Nginx and why 429/503 are not treated as allow.

### Exercise 3 — Configuring an Internal Location

Write a `location = /_auth` block with `internal`, `proxy_pass`, disabled request body, and forwarding `Authorization`, `Cookie`, original URI, and original method.

### Exercise 4 — Capturing Identity

The auth service returns `X-Auth-User`, `X-Auth-Roles`, `X-Auth-Tenant`. Write `auth_request_set` and `proxy_set_header` directives to pass verified identity to the backend.

### Exercise 5 — Header Spoofing

Send `X-Authenticated-User: admin` from the client with curl without a valid token. Prove the backend does not receive the request. Then send a reader token with spoofed headers; the backend must receive the reader identity from the auth service.

### Exercise 6 — Distinguishing 401 and 403

Design a policy: anonymous gets 401, `reader` can view reports yet cannot enter admin, `admin` is allowed. Write a test request/response table.

### Exercise 7 — Auth Service Unavailable

Make the auth service return 503 or time out. Verify Nginx fails closed and confirm the backend receives no requests. Propose suitable alerts and timeouts.

### Exercise 8 — Resource-Level Authorization

A user is allowed into `/private/reports/` yet may only view reports belonging to their own tenant. Explain which part the auth service can check and which part the application must verify after querying the object.

### Exercise 9 — Auditing and Logging

Design a log containing request ID, request status, auth status, latency, and subject ID. Identify fields that must never be logged, such as bearer tokens or session cookies.

### Acceptance Criteria

- Correctly explain the module and status semantics of `auth_request`.
- Configure an internal auth location and auth service upstream.
- Disable request body when unnecessary and forward proper request context.
- Use `auth_request_set` to capture identity headers.
- Overwrite client headers before forwarding to the backend.
- Distinguish 401, 403, and auth service errors.
- Protect trust boundaries, credentials, and connections to the auth service.
- Design fail-closed behavior, timeouts, logging, and monitoring.
- Test allow, deny, internal URI, spoofed headers, and cold auth failure.
- Understand gateway authorization limitations regarding object-level policies, WebSocket, and gRPC.

## 15. Official References

- [NGINX HTTP Authentication Request Module](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html): `auth_request` syntax, status semantics, and `auth_request_set`.
- [NGINX HTTP Proxy Module — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): forwarding subrequests to the auth service.
- [NGINX HTTP Proxy Module — proxy_pass_request_body](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass_request_body): enabling/disabling request body forwarding.
- [NGINX Core Module — internal](https://nginx.org/en/docs/http/ngx_http_core_module.html#internal): restricting a URI to internal calls only.
- [NGINX Core Module — error_page](https://nginx.org/en/docs/http/ngx_http_core_module.html#error_page): handling status/error responses.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): meanings of 401, 403, and `WWW-Authenticate`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer tokens in the `Authorization` header.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): permission checking principles and deny by default.
