# Reducing Version and Internal Information Disclosure in Responses

## 1. Why Can Responses Reveal Too Much Information?

An HTTP response normally carries a status, headers, and a body. Beyond the data the client needs, responses can inadvertently disclose:

- Names and versions of web servers, runtimes, or frameworks.
- Internal hostnames, ports, service names, and upstream addresses.
- Filesystem paths, deployment directories, and filenames.
- Stack traces, query strings, table names, database names, or dependencies.
- Execution environments such as development, staging, or production.
- Cluster, pod, node, region, tenant, or backend instance names handling the request.
- Debug details, build numbers, commit hashes, or internal configurations.

These details help operators troubleshoot incidents, yet if returned publicly to every client, they assist fingerprinting and reconnaissance. For example, a `Server` header can reveal product and version; an error page can disclose application paths; an `X-Backend-Name` header can expose internal hostnames.

The goal of this lesson is reducing unnecessary information in responses while preserving headers needed for protocol and operations, as well as protecting diagnostic endpoints. Nginx can adjust certain headers and error responses, yet cannot automatically sanitize every sensitive piece of data inside application-generated bodies.

~~~mermaid
flowchart TD
    C["HTTP client"] --> N["Nginx"]
    N --> U["Upstream application"]
    U --> R["Upstream response"]
    R --> F{"Nginx response policy"}
    F --> H["Hide unnecessary technical headers"]
    F --> E["Replace error body with generic error page"]
    F --> P["Preserve required protocol headers"]
    H --> O["Controlled response"]
    E --> O
    P --> O
    O --> C
~~~

This lesson belongs to the **Access Controls** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

### Learning Objectives

After this lesson, you can:

1. Identify version and internal details exposed in HTTP responses.
2. Explain the exact effect and limitations of `server_tokens`.
3. Distinguish Nginx-generated headers from upstream-returned headers.
4. Use `proxy_hide_header` and corresponding `hide_header` directives.
5. Build generic error pages and intercept error responses from upstreams.
6. Disable directory listings and limit internal path exposure.
7. Protect status, metrics, debug, and health endpoints.
8. Avoid accidentally stripping headers needed for caching, authentication, cookies, and protocols.
9. Distinguish response headers from data inside response bodies.
10. Test before/after responses using curl and Nginx logs.

## 2. Common Places Where Information Leaks

### 2.1. Server Identification Headers

Common headers:

| Header | Information That May Leak | Where to Handle |
| --- | --- | --- |
| Server | Web server name and sometimes version | Nginx or edge proxy |
| X-Powered-By | Runtime or framework | Application config and Nginx |
| X-AspNet-Version / X-AspNetMvc-Version | Runtime/framework version | Application config and Nginx |
| X-Generator | CMS, site generator, or content tool | Application/CMS |
| X-Runtime | Runtime or internal processing time | Application |
| X-Backend / X-Upstream-Addr | Backend name, hostname, or upstream address | Application, Nginx, or gateway |
| X-Environment / X-Debug | Environment or debug status | Application config |
| Via | Intermediate proxy details | Proxy chain policy |
| Location | May contain internal hostname or port in redirects | Application and `proxy_redirect` |

Not all of these headers appear by default. Inspect real responses and identify which component emits each header before changing config.

### 2.2. Error Response Body

An error page might contain:

~~~text
Internal Server Error
at /srv/apps/payments/releases/2026-12-06/src/PaymentController.php:184
Database host: db-prod-03.internal
SQL: SELECT * FROM customer_payment WHERE account_id = ...
Framework: ExampleFramework 7.4.2
~~~

These details are unnecessary for end users. They reveal filesystem layout, service names, schemas, and implementation technologies.

Nginx can replace certain error responses with generic error pages when intercept is configured properly. However, the application itself must still disable debug mode and omit stack traces or secrets from successful responses. Never rely on a proxy to scrub bodies via ad-hoc string replacement.

### 2.3. Directory Listings and Auxiliary Files

When directory listing is enabled, responses can display:

- Backup filenames, archives, or config files.
- Release, version, or tenant directory names.
- File timestamps and sizes.
- Logs, dumps, or deployment artifacts.

Files can also be exposed by overly broad `root`/`alias` rules or a static file server serving an entire deployment directory. Disabling `autoindex` does not replace controlling which files are allowed in the web root.

### 2.4. Diagnostic and Debug Endpoints

Endpoints such as:

- `/nginx_status`
- `/metrics`
- `/debug`
- `/actuator`
- `/config`
- `/env`
- `/server-info`
- `/health/details`

can disclose connection counts, upstreams, versions, environment variables, dependencies, heap/thread states, or system configs. Classify them separately and expose them only to authorized callers.

## 3. server_tokens: Hiding the Nginx Version

The **server_tokens** directive belongs to the HTTP core module. It can be placed in:

- `http`
- `server`
- `location`

Basic configuration:

~~~nginx
http {
    server_tokens off;

    server {
        listen 80;
        server_name app.example.com;
    }
}
~~~

By default, `server_tokens` is **on**. When enabled, Nginx emits its version number in the `Server` header and in Nginx-generated error pages.

When set to:

~~~nginx
server_tokens off;
~~~

Nginx stops emitting its version number in the `Server` response header and error pages. On Nginx Open Source, the header still typically reads:

~~~http
Server: nginx
~~~

This is an important point: **server_tokens off does not completely remove the Server header in Nginx Open Source**. It hides the version number while keeping the product name.

### 3.1. Place It in the http Context

Placing `server_tokens off` in the `http` context lets all `server`/`location` blocks inherit the policy. It also covers error responses at the default server or errors occurring before Nginx selects a virtual host by `Host`.

If placed only inside one `server` block with a specific `server_name`, error requests arriving before virtual-server selection may be handled by the default server config. Therefore, set the policy in `http` or ensure every default listener carries matching settings.

### 3.2. server_tokens build and string

Nginx documentation describes these values:

| Value | Effect |
| --- | --- |
| `on` | Emits version |
| `off` | Hides version, still sends `Server: nginx` in Open Source |
| `build` | Also emits build name alongside version |
| `string` | Sets custom `Server` value per commercial subscription capabilities |

The **build** value appeared in Nginx 1.11.10 and increases fingerprinting details. Do not enable build identifiers on public listeners without a specific operational requirement.

The **string** option—setting a custom value or empty string to omit the `Server` field—belongs to NGINX commercial subscriptions per official docs. Do not copy commercial directives into Nginx Open Source expecting them to work.

The `string` option has been available in commercial NGINX since 1.9.13. Verify your actual edition and version before using it.

Example for environments with the corresponding commercial feature:

~~~nginx
server_tokens "";
~~~

If running Nginx Open Source under a policy requiring complete removal of the `Server` header, use a supported solution such as an edge proxy capable of stripping headers or a tested extension module. Never treat `server_tokens off` as header removal.

### 3.3. Version Detection Does Not Rely Solely on the Server Header

Even with version hidden, a system can still be fingerprinted via:

- TLS handshakes, cipher suites, and certificates.
- HTTP handling quirks, status codes, and header ordering.
- Module-specific behaviors or errors.
- Response bodies and redirects.
- Timing or behavior on malformed requests.
- DNS, certificate transparency, and other public metadata.

Reducing version disclosure removes only one signal. Patching, removing unneeded modules, secure configuration, and access controls remain the primary defenses.

## 4. Distinguishing Nginx-Generated Headers from Upstream-Generated Headers

Perform this step before choosing directives.

~~~mermaid
flowchart LR
    U["Upstream response\nServer: app-runtime\nX-Powered-By: Framework"] --> P["Nginx proxy"]
    P --> A["Nginx header filter"]
    A --> B["Hide upstream headers\nproxy_hide_header"]
    A --> C["Generate Nginx Server header\nserver_tokens"]
    B --> D["Client response"]
    C --> D
~~~

There are two distinct groups:

1. **Upstream headers:** emitted by the backend alongside its response, such as `X-Powered-By` or `X-Backend-Name`. Nginx proxy can hide these with `proxy_hide_header`.
2. **Nginx-generated headers:** such as Nginx's own `Server` header. `server_tokens` controls whether the version appears.

### 4.1. Nginx Hides Certain Upstream Headers by Default

Per HTTP proxy module docs, Nginx does not pass certain upstream headers by default, including:

- `Date`
- `Server`
- `X-Pad`
- Headers prefixed with `X-Accel-`

Hence, an upstream sending `Server: Apache` or `Server: Node.js` does not mean clients will see it. Nginx normally hides the upstream's `Server` header and generates its own `Server` header.

Do not enable `proxy_pass_header Server` unless specifically required. That directive forwards a header hidden by default.

### 4.2. proxy_hide_header

Use **proxy_hide_header** to hide additional headers from HTTP upstreams:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_hide_header X-Powered-By;
    proxy_hide_header X-AspNet-Version;
    proxy_hide_header X-AspNetMvc-Version;
    proxy_hide_header X-Generator;
    proxy_hide_header X-Runtime;
    proxy_hide_header X-Backend-Name;
    proxy_hide_header X-Environment;
    proxy_hide_header X-Debug-Trace;
}
~~~

This directive can be placed in `http`, `server`, or `location`. It applies to upstream responses handled by the HTTP proxy module.

Header names are case-insensitive per HTTP rules. Add only headers genuinely unneeded by clients whose origin has been verified.

### 4.3. proxy_hide_header Does Not Remove Nginx's Own Headers

Configuring:

~~~nginx
proxy_hide_header Server;
~~~

is not how you remove Nginx's own `Server` header. The upstream `Server` header is already hidden by default; `proxy_hide_header` operates on upstream responses. To hide Nginx's version, use `server_tokens off`. To suppress Nginx's `Server` header completely in Open Source, use another supported mechanism.

### 4.4. Other Proxy Modules Have Their Own Directives

If Nginx receives responses through another module, do not blindly use `proxy_hide_header`.

| Upstream Type | Header-Hiding Directive |
| --- | --- |
| HTTP `proxy_pass` | `proxy_hide_header` |
| FastCGI | `fastcgi_hide_header` |
| uWSGI | `uwsgi_hide_header` |
| SCGI | `scgi_hide_header` |
| gRPC | `grpc_hide_header` |

Check the exact module and version in use. `hide_header` directives govern responses only from their corresponding upstream module.

## 5. Disable Debug Details at the Application Before Filtering at Nginx

Nginx acts as a response protection layer, yet the application is the biggest source of sensitive data.

### 5.1. Production Mode Configuration

At the application layer:

- Set the runtime environment to production.
- Disable debug mode and detailed exception pages.
- Never return stack traces, source code, or filesystem paths.
- Never return SQL queries, connection strings, or secrets.
- Never return environment variables.
- Never include internal host info in error bodies.
- Omit build metadata or framework versions unless required by clients.
- Retain a correlation ID sufficient for log lookups without revealing topology.

Example of a cleaner error response:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json

{
  "error": "internal_error",
  "message": "The request could not be completed.",
  "request_id": "01JEXAMPLE8Q2"
}
~~~

A request ID is a correlation identifier for operators to look up logs. It should be hard to guess and must not contain usernames, emails, tokens, hostnames, or business data.

### 5.2. Disabling Framework Identification Headers

Many frameworks have a setting to omit `X-Powered-By` or `X-AspNet-Version`. Prefer disabling them in the application where supported, because:

- Headers are not emitted on non-Nginx response paths.
- Headers are not exposed if the app is reached via another gateway.
- Nginx does not have to maintain a list of every framework's headers.
- Policy stays enforced closer to the source.

Nginx can still apply `hide_header` as defense-in-depth across heterogeneous backends.

### 5.3. Nginx Cannot Sanitize Arbitrary Response Bodies

`proxy_hide_header` hides headers only. It does not search and strip strings such as:

- `/srv/apps/internal/`
- `db-prod.internal`
- Stack traces
- Secrets or access tokens
- SQL queries
- Pod or service names

Never use body-replacement regexes as a general security control. That can corrupt JSON, HTML, gzip, streaming, binary responses, or content signatures. Fix error handlers inside the application or replace entire error responses with generic error pages where appropriate.

## 6. Replacing Error Responses with Generic Error Pages

Nginx can generate its own error pages and can also intercept errors from upstreams.

### 6.1. Nginx-Generated Error Pages

The **server_tokens off** directive hides the version in Nginx-generated error pages. However, default error content still indicates Nginx or status text.

For uniform responses, define custom error pages:

~~~nginx
http {
    server_tokens off;

    server {
        listen 80;
        server_name app.example.com;

        error_page 404 /404.html;
        error_page 500 502 503 504 /50x.html;

        location = /404.html {
            internal;
            root /usr/share/nginx/html;
        }

        location = /50x.html {
            internal;
            root /usr/share/nginx/html;
        }

        location / {
            proxy_pass http://app_backend;
        }
    }
}
~~~

`404.html` and `50x.html` should hold generic content free of stack traces, backend hostnames, deployment paths, or internal config.

With URI-based `error_page` as shown above, Nginx performs an internal redirect and changes the request method to GET for methods other than GET/HEAD. Account for this on POST/PUT/PATCH APIs. To avoid changing URI and method during error handling, use a named location or let the application generate contract-compliant error responses.

The **internal** directive prevents clients from requesting error page URIs directly as public resources. Nginx can still reach them via internal redirects generated by `error_page`.

### 6.2. Intercepting Errors from HTTP Upstreams

By default, error responses returned by an HTTP upstream are forwarded directly to the client. To let Nginx handle upstream error responses via `error_page`, enable:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_intercept_errors on;
    error_page 500 502 503 504 /50x.html;
}
~~~

`proxy_intercept_errors on` allows Nginx to intercept upstream responses with status 300 or higher and process them with matching `error_page` directives.

List only statuses you intend to replace. Enabling intercept without clear `error_page` policies can alter redirects or business error handling unexpectedly.

### 6.3. Never Convert All Errors to HTTP 200

Avoid configurations like:

~~~nginx
error_page 500 502 503 504 =200 /50x.html;
~~~

Turning errors into 200 misleads clients, CDNs, monitoring, and search engines into thinking requests succeeded. Keeping proper status codes ensures:

- Clients retry according to policy.
- Monitoring detects outages.
- Caches do not store error responses as valid content.
- API clients handle failures properly.
- SLOs and error budgets reflect reality.

### 6.4. APIs Need a Stable Error Schema

If an API expects JSON error bodies, generic HTML pages break the contract. Use the application's error handler or an internal error endpoint returning the proper content type and schema.

Example:

~~~nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_intercept_errors on;
    error_page 500 502 503 504 = /_api_error;
}

location = /_api_error {
    internal;
    default_type application/json;
    return 503 '{"error":"service_unavailable","message":"Temporarily unable to process request."}';
}
~~~

This example normalizes the listed upstream errors to 503. To preserve distinct 500, 502, 503, and 504 statuses, use separate named locations or error endpoints and verify status codes. Do not rewrite statuses if client contracts or retry semantics require preserving the original code.

### 6.5. Error Pages Must Not Become Information Leaks

Generic error pages should contain:

- A short, clear message.
- A request ID/correlation ID if needed.
- Appropriate retry or support instructions.
- A stable status code or error code.

Never include:

- Upstream names or private IPs.
- Backend ports.
- Stack traces.
- File paths.
- SQL statements.
- Environment variables.
- Exception details.
- Admin/debug paths.

## 7. Redirects and Cookies Can Reveal Topology

### 7.1. Location Header

A backend might return:

~~~http
HTTP/1.1 302 Found
Location: http://orders-api.service.consul:8080/login
~~~

If Nginx passes this `Location` untouched, clients see internal hostnames and ports. The HTTP proxy module provides **proxy_redirect** to rewrite `Location` and `Refresh` headers:

~~~nginx
location /orders/ {
    proxy_pass http://orders_backend;

    proxy_redirect http://orders-api.service.consul:8080/ /orders/;
}
~~~

Rewrite rules must match the exact URL emitted by the upstream. Test absolute URLs, relative URLs, HTTPS, and redirects carrying ports. Avoid indiscriminate rewriting that can cause redirect loops or send users to the wrong host.

Better yet, configure the application to generate redirects from the actual public base URL used by clients.

### 7.2. Cookie Domain and Path

An upstream may issue:

~~~http
Set-Cookie: session=...; Domain=internal-app.local; Path=/private
~~~

This exposes internal hostnames or breaks cookies on the public domain. Nginx supports:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_cookie_domain internal-app.local app.example.com;
    proxy_cookie_path /private /;
}
~~~

Rewrite only when you understand cookie scope and routing. Never strip `Set-Cookie` entirely just to reduce info; that breaks sessions, authentication, and security flags.

You can use `proxy_cookie_flags` to attach flags like `Secure`, `HttpOnly`, and `SameSite` per policy. Test application and browser compatibility before enforcing.

## 8. Directory Listings, Filesystem Paths, and Static Files

### 8.1. Disable autoindex

The HTTP autoindex module defaults to **off**. Keep the default or declare it explicitly in file-serving scopes:

~~~nginx
server {
    root /srv/www/public;

    autoindex off;

    location /downloads/ {
        try_files $uri =404;
    }
}
~~~

When no index file exists in a directory, Nginx will not generate a listing if `autoindex off`; depending on configuration, clients receive 403 or another error page.

Never enable `autoindex` on release, upload, backup, log, or config directories merely for convenience.

### 8.2. Place Only Public Files in the Web Root

Never place the following under a public `root`/`alias`:

- `.env`, `.git`, `.svn`.
- Backups `.bak`, `.old`, `.orig`, `.sql`, `.dump`.
- Private keys, certificate keys, and credential files.
- Logs and crash dumps.
- Config files holding endpoints/secrets.
- Build artifacts and source maps not meant for public release.
- Uploaded files lacking access control checks.

Disabling `autoindex` does not stop clients from guessing known filenames. Proper filesystem permissions, deployment layouts, and location policies are required.

### 8.3. Do Not Expose Physical Paths in Error Pages

An error log may record a path like `/srv/www/app/releases/current/public/missing.css`. This helps operations, yet should not appear verbatim in client responses.

Keep logs internal with proper access permissions; clients receive only a status and generic message. You do not need to strip log paths to keep responses clean.

## 9. Protecting Status, Metrics, and Debug Endpoints

### 9.1. Stub Status

The `stub_status` module provides basic operational metrics such as active connections, accepts, handled, requests, reading, writing, and waiting. This endpoint aids monitoring, yet must not be exposed publicly.

~~~nginx
server {
    listen 127.0.0.1:8081;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

In production, bind to a private monitoring interface and allow only the monitoring system's CIDR. Verify `stub_status` is built/loaded in the running binary.

### 9.2. Application Debug Endpoints

Endpoints such as `/debug`, `/actuator/env`, `/config`, or `/server-info` should be:

- Disabled in production when unneeded.
- Bound to management/private listeners.
- Protected with strong authentication and authorization.
- Restricted by source network.
- Audited on sensitive actions.
- Configured to return minimal data.

Never rely solely on renaming paths to hide endpoints. Clients discover routes from source code, API docs, JavaScript bundles, or path brute-forcing.

### 9.3. Health Endpoints

Public health checks should return minimal status. A readiness endpoint does not need to list database hostnames, queue endpoints, dependency versions, or connection strings.

Separate:

- Liveness for orchestrators.
- Readiness for load balancers.
- Detailed diagnostics for internal monitoring.

Never share one detailed endpoint between Internet clients and operations teams when both audiences need different data.

## 10. Header Inheritance and Response Policy

### 10.1. add_header Is Not a Header-Removal Directive

The **add_header** directive appends a response header. It does not delete headers already produced by an upstream or Nginx.

Example:

~~~nginx
add_header X-Content-Type-Options nosniff always;
add_header Referrer-Policy strict-origin-when-cross-origin always;
~~~

These headers enforce security policies, not version hiding. Add only policies compatible with the application; for instance, `Content-Security-Policy` must be tested carefully so valid scripts/styles are not broken.

### 10.2. add_header Inheritance Rules

Under traditional rules, parent-level `add_header` directives are inherited only if the current level declares no `add_header` directives of its own.

Example:

~~~nginx
server {
    add_header X-Content-Type-Options nosniff always;
    add_header Referrer-Policy no-referrer always;

    location /assets/ {
        add_header Cache-Control "public, max-age=3600";
    }
}
~~~

In this config, `location /assets/` defines its own `add_header`, so under traditional rules it stops inheriting the two server-level `add_header` directives. To keep all three headers, declare all of them in the location or include a shared snippet.

The **add_header_inherit merge** option appeared in Nginx 1.29.3 to combine parent and current-level values. Do not use it if deploying on older binaries.

### 10.3. Add Headers Only with Clear Purpose

Never inject fake product or version headers such as:

~~~http
Server: GenericServer
X-Powered-By: None
~~~

Impersonating another product creates no real security and confuses operations. Manage Nginx-generated, upstream-generated, and edge-generated headers under clear policy.

## 11. Never Let Internal Logs Become Public Responses

Nginx error logs and access logs are operational data. They can contain:

- Request URIs and query strings.
- Client IPs.
- Host and upstream addresses.
- File paths.
- Error details.
- Request IDs.
- User agents and referers.

Never serve log files via static file servers or public debug endpoints. Restrict log read permissions to authorized operators, monitoring agents, and log collectors.

Avoid logging tokens, passwords, `Authorization` headers, session cookies, or sensitive personal data. When correlation is needed, log a random request ID and keep mappings internal.

Example log format recording request ID, status, and upstream timing without credentials:

~~~nginx
log_format safe_access
    '$time_iso8601 '
    'request_id=$request_id '
    'client=$remote_addr '
    'request="$request_method $uri $server_protocol" '
    'status=$status '
    'upstream=$upstream_addr '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time';

access_log /var/log/nginx/access.log safe_access;
~~~

Use `$uri` instead of `$request` or `$request_uri` when query strings may contain tokens or sensitive data. Even so, path segments might hold user identifiers; review real data and log policies.

## 12. Sample Configuration Reducing Information Disclosure

Example combining policies for a public HTTP reverse proxy:

~~~nginx
http {
    # Hide Nginx version across HTTP virtual hosts.
    server_tokens off;

    log_format safe_access
        '$time_iso8601 request_id=$request_id '
        'client=$remote_addr host=$host '
        'uri=$uri status=$status '
        'upstream=$upstream_addr '
        'request_time=$request_time';

    upstream app_backend {
        server 127.0.0.1:8080;
    }

    # Unmatched Hosts must not fall through to the application.
    server {
        listen 80 default_server;
        server_name _;
        return 444;
    }

    server {
        listen 80;
        server_name app.example.com;

        access_log /var/log/nginx/access.log safe_access;

        autoindex off;

        add_header X-Content-Type-Options nosniff always;
        add_header Referrer-Policy strict-origin-when-cross-origin always;

        error_page 404 /404.html;
        error_page 500 502 503 504 /50x.html;

        location = /404.html {
            internal;
            root /usr/share/nginx/html;
        }

        location = /50x.html {
            internal;
            root /usr/share/nginx/html;
        }

        location / {
            proxy_pass http://app_backend;

            proxy_hide_header X-Powered-By;
            proxy_hide_header X-AspNet-Version;
            proxy_hide_header X-Generator;
            proxy_hide_header X-Runtime;
            proxy_hide_header X-Backend-Name;
            proxy_hide_header X-Environment;
            proxy_hide_header X-Debug-Trace;

            proxy_intercept_errors on;
        }
    }
}
~~~

Key notes:

- `server_tokens off` hides the Nginx version yet Open Source still sends `Server: nginx`.
- The default server inherits `server_tokens` from `http`.
- `hide_header` directives apply to HTTP upstream responses.
- Nginx already hides upstream `Server` headers by default; do not enable `proxy_pass_header Server`.
- `proxy_intercept_errors` intercepts only error statuses declared with `error_page`.
- Error page files must exist and hold generic content.
- `X-Content-Type-Options` and `Referrer-Policy` are supplemental policies, not replacements for access control.
- This configuration does not scrub error bodies inside 2xx responses or un-intercepted statuses.

## 13. Lab: Observing Headers and Error Bodies Before/After

This lab creates a Node.js upstream intentionally emitting technical headers and errors containing internal paths, then uses Nginx to filter headers and replace error bodies.

**Prerequisites:** Linux or lab environment with Nginx HTTP proxy module, Node.js, curl, and permission to create temp directories. Ports 18090 and 18091 are unused. The lab binds only to loopback and does not alter production Nginx configuration.

### 13.1. Create Lab Directories

~~~bash
mkdir -p /tmp/nginx-response-lab/conf
mkdir -p /tmp/nginx-response-lab/html
mkdir -p /tmp/nginx-response-lab/logs
~~~

Create generic error pages:

~~~bash
printf 'Service temporarily unavailable. Reference: lab-error\n' > /tmp/nginx-response-lab/html/50x.html
printf 'Page not found.\n' > /tmp/nginx-response-lab/html/404.html
~~~

### 13.2. Create Node.js Upstream

Create **server.js** inside the lab directory:

~~~javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  if (req.url === "/fail") {
    res.writeHead(500, {
      "Content-Type": "text/plain",
      "X-Powered-By": "ExampleFramework/9.8",
      "X-Backend-Name": "payments-api.internal",
      "X-Debug-Trace": "/srv/apps/payments/src/controller.js:184"
    });

    res.end(
      "Internal error at /srv/apps/payments/releases/current/src/controller.js:184\n" +
      "Database: db-prod.internal\n"
    );
    return;
  }

  if (req.url === "/redirect") {
    res.writeHead(302, {
      "Location": "http://payments-api.internal:18091/login",
      "X-Powered-By": "ExampleFramework/9.8"
    });
    res.end();
    return;
  }

  res.writeHead(200, {
    "Content-Type": "application/json",
    "X-Powered-By": "ExampleFramework/9.8",
    "X-Generator": "ExampleCMS/4.2",
    "X-Backend-Name": "payments-api.internal",
    "X-Environment": "staging",
    "X-Debug-Trace": "worker-3"
  });

  res.end(JSON.stringify({
    ok: true,
    path: req.url
  }) + "\n");
});

server.listen(18091, "127.0.0.1", () => {
  console.log("lab upstream listening on 127.0.0.1:18091");
});
~~~

Run:

~~~bash
cd /tmp/nginx-response-lab
node server.js
~~~

The backend intentionally sends diagnostic headers and uses synthetic data only. Never use real production hostnames or paths in labs.

### 13.3. Inspect Upstream Directly

In another terminal:

~~~bash
curl -i http://127.0.0.1:18091/
curl -i http://127.0.0.1:18091/fail
curl -i http://127.0.0.1:18091/redirect
~~~

Observe `X-Powered-By`, `X-Generator`, `X-Backend-Name`, `X-Environment`, `X-Debug-Trace`, and the error body. Calling the upstream directly exposes these headers/bodies because traffic has not passed through Nginx policy.

### 13.4. Create Standalone nginx.conf

Create **/tmp/nginx-response-lab/conf/nginx.conf**:

~~~nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log notice;

events {
    worker_connections 512;
}

http {
    server_tokens off;

    upstream response_lab_backend {
        server 127.0.0.1:18091;
    }

    server {
        listen 127.0.0.1:18090 default_server;
        server_name _;
        return 444;
    }

    server {
        listen 127.0.0.1:18090;
        server_name response.lab.test;

        access_log logs/access.log;

        autoindex off;

        error_page 404 /404.html;
        error_page 500 502 503 504 /50x.html;

        location = /404.html {
            internal;
            root /tmp/nginx-response-lab/html;
        }

        location = /50x.html {
            internal;
            root /tmp/nginx-response-lab/html;
        }

        location / {
            proxy_pass http://response_lab_backend;

            proxy_hide_header X-Powered-By;
            proxy_hide_header X-Generator;
            proxy_hide_header X-Backend-Name;
            proxy_hide_header X-Environment;
            proxy_hide_header X-Debug-Trace;

            proxy_redirect http://payments-api.internal:18091/ /;

            proxy_intercept_errors on;
        }
    }
}
~~~

This is a complete config for a lab instance. It uses loopback and a dedicated directory isolated from production Nginx.

### 13.5. Validate and Start Lab Nginx

~~~bash
nginx -p /tmp/nginx-response-lab/ -c conf/nginx.conf -t
nginx -p /tmp/nginx-response-lab/ -c conf/nginx.conf
~~~

Check listeners:

~~~bash
ss -lntp
~~~

Confirm lab Nginx listens on `127.0.0.1:18090` and Node upstream listens on `127.0.0.1:18091`.

### 13.6. Compare Successful Responses

Call through Nginx:

~~~bash
curl -i -H 'Host: response.lab.test' http://127.0.0.1:18090/
~~~

Expected:

- HTTP 200.
- `X-Powered-By`, `X-Generator`, `X-Backend-Name`, `X-Environment`, and `X-Debug-Trace` are gone.
- JSON body remains intact.
- Nginx's `Server` header may still appear as `Server: nginx`, without a version number.

This illustrates hiding technical headers without altering successful response bodies.

### 13.7. Compare Error Bodies

Call upstream directly:

~~~bash
curl -i http://127.0.0.1:18091/fail
~~~

Upstream returns 500 with simulated source paths and database name.

Call through Nginx:

~~~bash
curl -i -H 'Host: response.lab.test' http://127.0.0.1:18090/fail
~~~

Expected:

- Nginx intercepts status 500.
- Response body is the generic content in `50x.html`.
- Stack trace, filesystem path, and database hostname do not appear in the body.
- Status remains 500.

### 13.8. Check Redirects

Call directly:

~~~bash
curl -i http://127.0.0.1:18091/redirect
~~~

Backend returns `Location` containing `payments-api.internal:18091`.

Call through Nginx:

~~~bash
curl -i -H 'Host: response.lab.test' http://127.0.0.1:18090/redirect
~~~

Expect `Location` to be rewritten by `proxy_redirect` into the corresponding public path. `X-Powered-By` is also hidden.

Test real redirects before deploying because upstream URLs can vary by environment or scheme.

### 13.9. Check Unknown Host and Server Header

~~~bash
curl -i -H 'Host: unknown.lab.test' http://127.0.0.1:18090/
~~~

Expect the default server to close the connection per 444 behavior. This tests virtual host fallback, not a replacement for firewalls.

Call a valid Host and inspect the `Server` header:

~~~bash
curl -sSI -H 'Host: response.lab.test' http://127.0.0.1:18090/
~~~

On Nginx Open Source, expect `Server: nginx` without a version number. If policy mandates removing the `Server` header altogether, use a different supported mechanism; this lab does not perform complete header removal.

### 13.10. Cleanup

~~~bash
nginx -p /tmp/nginx-response-lab/ -c conf/nginx.conf -s quit
~~~

After confirming lab Nginx has stopped:

- Stop the Node.js server.
- Remove `/tmp/nginx-response-lab` per lab host policy.
- Verify no listeners remain on 18090 or 18091.
- Never send stop commands to production Nginx.

## 14. Troubleshooting by Symptom

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `Server` header still appears after `server_tokens off` | Nginx Open Source still emits `Server: nginx` | Inspect header; distinguish hiding version from total removal |
| Error page still leaks version | `server_tokens` set only on named server, error occurred before vhost selection | Place in `http` context and check default server |
| `X-Powered-By` still appears | Different upstream, FastCGI, or app adds header after Nginx | Identify module and emitter; use matching `hide_header` |
| `Server: Apache` appears in response | `proxy_pass_header Server` enabled or response bypassed HTTP proxy module | Check `proxy_pass_header`, FastCGI/edge, and response path |
| `proxy_hide_header` does not remove header | Header created by Nginx or another module, or request hit a different location | Test upstream directly and inspect final response |
| `Cache-Control` header disappeared | Hid cache-control header or app policy overwritten | Restore needed headers and verify cache semantics |
| Error response still contains stack trace | `proxy_intercept_errors` disabled or status lacks matching `error_page` | Check status, `error_page`, and error log |
| API receives HTML instead of JSON on error | HTML error page applied to API endpoint | Create error handler returning right content type/schema |
| Redirect leaks internal hostname | Upstream `Location` unrewritten or app emits internal absolute URL | Check `Location` and `proxy_redirect`/public base URL |
| Directory listing still visible | `autoindex` enabled in another context or app-generated response | Check location and upstream response |
| Backup files still downloadable | Files inside web root or overly broad static location | Strip files from deploy artifacts and narrow `root`/`alias` |
| `/metrics` or `/debug` public | Listener/path lacks ACL or authentication | Check network routes, binds, `allow`/`deny`, and auth |
| Security headers vanish in one location | `add_header` in location breaks traditional inheritance | Declare all headers or use `add_header_inherit` if supported |
| Cookies stop working after filtering | Hid `Set-Cookie` or miswrote domain/path | Restore cookie and test browser/session |
| Clients lack request ID for error reports | Generic error page omits correlation ID | Design safe request ID tied to internal logs |

### 14.1. Investigating a Suspicious Header

1. Use curl to call the upstream directly inside a lab network or authorized environment.
2. Send the same request through Nginx.
3. Compare status, response headers, and body.
4. Identify whether the header was created by the upstream, Nginx, or an edge proxy.
5. Check which server/location handled the request.
6. Check `proxy_hide_header` or the matching `hide_header`.
7. Check `proxy_pass_header` and modules capable of adding headers.
8. Inspect headers on the final response from the CDN/load balancer.
9. Test success, 3xx, 4xx, and 5xx responses.
10. Verify cookies, caching, CORS, content types, and API contracts remain intact.

### 14.2. Distinguishing Misconfigurations from Information Leaks

A technical header name is not automatically a vulnerability. Evaluate with these questions:

- What information does it disclose?
- Is that information public by design?
- Does it help determine internal versions or topology?
- Can a client leverage that info to bypass any control?
- Is the header needed for caching, authentication, browsers, or debugging?
- Can a safe request ID replace hostnames/stack traces?

Never delete headers wholesale without understanding their impact.

## 15. Pre-Deployment Checklist

### Server Identity and Response Headers

1. Set `server_tokens off` in the `http` context.
2. Check the default server and errors occurring before virtual host selection.
3. Verify Open Source still emits `Server: nginx`.
4. Do not enable `server_tokens build` on public listeners unnecessarily.
5. Distinguish Nginx-generated headers from upstream-generated headers.
6. Hide `X-Powered-By`, `X-Generator`, and unnecessary debug headers using the right module's directive.
7. Never enable `proxy_pass_header Server` without explicit justification.
8. Never use `add_header` expecting it to remove existing headers.

### Error Responses and Filesystem

9. Disable debug mode in the application.
10. Never return stack traces, SQL, secrets, or filesystem paths.
11. Intercept only error statuses covered by an explicit policy.
12. Preserve status codes matching API/client semantics.
13. Use generic error pages and `internal` locations.
14. Keep `autoindex off`.
15. Never put backups, configs, keys, logs, or dumps inside the web root.
16. Verify `Location` redirects do not expose internal hostnames/ports.

### Endpoints and Observability

17. Protect status, metrics, debug, and health endpoints.
18. Bind internal endpoints on private/management interfaces.
19. Restrict source access and require proper authentication.
20. Never return log contents or configs through public endpoints.
21. Never log `Authorization`, cookies, or secrets.
22. Use a safe request ID to correlate error responses with logs.

### Testing

23. Test 200, 302, 403, 404, 500, 502, and 504 responses.
24. Test valid Hosts and invalid Hosts.
25. Test direct upstream vs. through Nginx.
26. Test HTTP/1.1 and HTTP/2 if supported in deployment.
27. Verify cookies, caching, CORS, and content types after changing headers.
28. Run `nginx -t` before reloading.
29. Monitor logs and error rates post-rollout.
30. Keep a rollback ready if response contracts change.

~~~mermaid
flowchart TD
    A["Identify information in response"] --> B{"Source?"}
    B -->|"Nginx"| C["server_tokens / default server"]
    B -->|"HTTP upstream"| D["proxy_hide_header"]
    B -->|"FastCGI or other module"| E["Module-specific hide_header"]
    B -->|"Application body"| F["Disable debug / error handler"]
    B -->|"Redirect"| G["Public base URL / proxy_redirect"]
    C --> H["Test response"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I{"Data leaked or contract broken?"}
    I -->|"Yes"| J["Adjust policy and retest"]
    I -->|"No"| K["Roll out and monitor"]
~~~

## 16. Self-Check Questions

**Question 1.** What does `server_tokens off` hide?

**Question 2.** Why does `Server: nginx` still appear after setting `server_tokens off` on Nginx Open Source?

**Question 3.** Where should `server_tokens` be placed so the policy also covers errors prior to virtual host selection?

**Question 4.** What additional info can `server_tokens build` disclose?

**Question 5.** Why can `proxy_hide_header` not remove Nginx's own `Server` header?

**Question 6.** Which upstream headers does the Nginx HTTP proxy module omit by default?

**Question 7.** When is `proxy_hide_header` appropriate for `X-Powered-By`?

**Question 8.** If responses come from FastCGI, which directive should be used?

**Question 9.** Why disable framework debug mode in the application rather than solely swapping error pages in Nginx?

**Question 10.** What does `proxy_intercept_errors on` do?

**Question 11.** Why should 500/502/503/504 errors not be converted to HTTP 200?

**Question 12.** How does an `internal` location protect error pages?

**Question 13.** Why should an API not receive an HTML error page when its contract expects JSON?

**Question 14.** Which headers can `proxy_redirect` process?

**Question 15.** Why should `Set-Cookie` not be stripped merely to reduce information?

**Question 16.** Does `autoindex off` stop all backup files from being downloaded?

**Question 17.** Why do status/metrics/debug endpoints require private binds or ACLs?

**Question 18.** Does `add_header` remove existing headers?

**Question 19.** How does traditional `add_header` inheritance work?

**Question 20.** When is `add_header_inherit merge` supported?

**Question 21.** Why can a request ID be more useful than returning a stack trace?

**Question 22.** How do you determine whether a header was generated by the upstream or by Nginx?

### Reference Answers

1. Hides the Nginx version number from the `Server` header and Nginx-generated error pages.
2. Nginx Open Source still sends the product name; `off` hides only the version.
3. Place it in the `http` context or ensure the default server has the matching policy.
4. The build name alongside the version, increasing fingerprinting exposure.
5. `proxy_hide_header` hides only upstream headers; Nginx's `Server` header is generated in a separate response header filter.
6. `Date`, `Server`, `X-Pad`, and `X-Accel-` headers by HTTP proxy module default.
7. When an HTTP upstream emits `X-Powered-By` and clients do not need that header.
8. `fastcgi_hide_header`.
9. Because the application can still leak stack traces or secrets inside bodies, even when Nginx headers/error pages are filtered.
10. Lets Nginx process upstream error responses via `error_page` for configured statuses.
11. Because clients, monitoring, caches, and retry policies will falsely assume the request succeeded.
12. Clients requesting the error page URI directly receive 404; Nginx can still internally redirect to that URI.
13. Because it breaks the API response schema and client parsing.
14. `Location` and `Refresh` response headers from upstreams.
15. Because `Set-Cookie` may be essential for sessions, authentication, and security attributes.
16. No. Clients can still guess and download files if they sit inside the web root with read permissions.
17. Because they can reveal state, topology, versions, and operational info.
18. No. `add_header` only adds headers.
19. Parent-level headers are inherited if the current level declares no `add_header` of its own.
20. Starting in Nginx 1.29.3.
21. A request ID lets operators look up internal logs without sending sensitive technical details to clients.
22. Compare direct upstream responses against responses through Nginx, then check the processing module and location.

## 17. References

- [Nginx HTTP core module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — `server_tokens`, `error_page`, and autoindex-related core behavior.
- [Nginx HTTP proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_hide_header`, `proxy_pass_header`, `proxy_intercept_errors`, `proxy_redirect`, and proxy cookie directives.
- [Nginx HTTP headers module](https://nginx.org/en/docs/http/ngx_http_headers_module.html) — `add_header`, `add_header_inherit`, and `expires`.
- [Nginx HTTP autoindex module](https://nginx.org/en/docs/http/ngx_http_autoindex_module.html) — directory listings.
- [Nginx HTTP log module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — `log_format` and `access_log`.
- [Nginx FastCGI module](https://nginx.org/en/docs/http/ngx_http_fastcgi_module.html) — `fastcgi_hide_header`.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — avoiding returning debug info and internal exceptions to users.
- [OWASP Information Exposure](https://owasp.org/www-community/vulnerabilities/Information_exposure) — types of technical information that can leak.

**Conclusion:** Reducing information disclosure requires addressing the actual source. `server_tokens off` hides the Nginx version yet does not remove the `Server` header on Open Source builds; `proxy_hide_header` handles HTTP upstream headers; `error_page` and `proxy_intercept_errors` standardize certain errors; applications must disable debug mode and strip sensitive data from response bodies. Keep headers needed for cookies, caching, and API contracts, protect diagnostic endpoints, and verify real responses at the upstream, Nginx, and edge before rolling out.
