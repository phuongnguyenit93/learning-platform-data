# Building a Matrix of Domains, Paths, Methods, and Protocols

## 1. Why Does Nginx Need a Testing Matrix?

Nginx selects how to handle a request based on multiple pieces of information: listener address, domain name, TLS SNI, URI, HTTP method, and connection protocol. A configuration may return the right content at one URL but route incorrectly when changing the Host header, adding a `/` character, using another method, or switching from HTTP/1.1 to HTTPS/HTTP/2.

For example, the same path `/api/orders` can go to different places depending on the virtual host. `app.example.test` serves the frontend, `api.example.test` forwards requests to the API upstream, while an unknown hostname may fall into the default server. Within each host, `location` selects handling based on the normalized URI. Methods may be allowed, denied, or forwarded to the application. Protocols can change the handshake, headers, long-lived connections, and how the client exchanges data.

A testing matrix explicitly records input combinations, expected routes, and observable results. It helps operations teams verify both the happy path and edge cases, avoiding testing only a home page and concluding the entire configuration works.

This lesson belongs to the **Testing** chapter of the `NETWORK_PROXY_NGINX` module. The module practices Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors before reaching backends.

### Learning Objectives

After this lesson, you will be able to:

1. Identify the testing dimensions: domain name, path, method, and protocol.
2. Design test cases covering virtual hosts, default server, and SNI.
3. Verify `location` matching precedence, URI normalization, and rewrites.
4. Test allowed or denied HTTP methods.
5. Test HTTP, HTTPS, HTTP/1.1, HTTP/2, and application protocols such as WebSocket/gRPC.
6. Create a test matrix with expected status, headers, body, and upstream.
7. Automate smoke tests using curl and protocol-appropriate tools.
8. Distinguish Nginx configuration errors from backend, DNS, TLS, or test fixture errors.

## 2. The Four Main Dimensions of the Matrix

A basic test case can be represented as follows:

```text
Test case = (Host, Path, Method, Protocol)
Expected  = (Virtual host, Location, Upstream, Status, Headers, Body)
```

The first four dimensions describe the incoming request. The Expected part describes which configuration Nginx must select and what the client must receive.

| Dimension | What to test | Examples |
|---|---|---|
| Domain (Host) | Virtual host, default server, SNI, and Host header | `app.example.test`, `api.example.test`, unknown hostname |
| Path | Exact/prefix/regex location, slash, query, rewrite | `/`, `/api/health`, `/assets/app.css`, `/admin` |
| Method | Allowed methods, denied methods, and application behavior | GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS |
| Protocol | HTTP scheme/version, TLS, ALPN, and application protocols | HTTP/1.1, HTTPS, HTTP/2, WebSocket, gRPC |

It is not necessary to generate the full Cartesian product of all values. If there are 5 hosts, 20 paths, 7 methods, and 4 protocols, that is already 2,800 combinations, not counting headers and backend states. Instead, group routes, pick representative combinations, test boundaries, and add pairwise tests for dimensions that can interact.

### 2.1. Every Test Case Must Have Concrete Expected Results

Do not write vague expectations such as "request succeeds". A good test case needs to specify:

- Host/SNI used by the client.
- Scheme and HTTP version.
- Method, path, and query string.
- Important headers such as `Content-Type`, `Origin`, `Upgrade`, `Authorization`.
- Expected virtual host, location, and upstream.
- HTTP status, response headers, and a portion of the body to verify.
- Which backend receives the request, if observable by the test.
- Logs or metrics needed when the test fails.

Example:

| Field | Value |
|---|---|
| Host/SNI | `api.example.test` |
| Request | `GET /api/health` |
| Protocol | HTTPS, HTTP/2 if supported by client |
| Expected route | API virtual host → `/api/` → `api_backend` |
| Result | HTTP 200, body contains `ok`, backend receives exact path |
| Additional checks | `Content-Type`, request ID, access log, and upstream status |

### 2.2. Categorizing Tests by Level

- **Positive test:** valid input must reach the right virtual host/location/upstream.
- **Negative test:** unknown hostnames, disallowed methods, or blocked routes must receive defined outcomes.
- **Boundary test:** `/api`, `/api/`, `/api/x`, paths with repeated slashes, query strings, and encoded URIs.
- **Precedence test:** exact location, prefix with `^~`, regex location, and default server.
- **Protocol test:** same route over HTTP/1.1, HTTPS/HTTP/2, or application protocols.
- **Regression test:** existing routes continue to work after adding new server blocks, rewrites, or snippets.

Each test should verify one primary hypothesis. If a single test simultaneously changes Host, path, method, protocol, and auth header, it will be difficult to tell which dimension caused a failure.

## 3. Cataloging Virtual Hosts and Domain Names

Nginx can serve multiple virtual hosts on the same IP/port address. Nginx selects a server block based on the listener address and server name. For HTTPS, TLS SNI participates in selecting the TLS/certificate configuration before the HTTP request is processed; the Host header afterward can also influence server selection for the request.

### 3.1. List of Hosts to Test

Start with a hostname mapping table:

| Hostname | Listener | TLS/SNI | Expected server block | Role |
|---|---|---|---|---|
| `app.example.test` | 80, 443 | Yes | `server_name app.example.test` | Frontend/static |
| `api.example.test` | 443 | Yes | `server_name api.example.test` | Reverse proxy API |
| `admin.example.test` | 443 | Yes | `server_name admin.example.test` | Admin area |
| Unknown host | 80, 443 | Depends on test | Default server | Reject or default page |

This table should be maintained alongside configuration changes. When adding a hostname, add tests for the new host and verify that it does not alter the default server or active server blocks.

### 3.2. Testing the Host Header and Default Server

With plain HTTP, you can send a request to an IP while specifying the Host header:

```bash
curl -i -H 'Host: app.example.test' http://127.0.0.1/
curl -i -H 'Host: api.example.test' http://127.0.0.1/api/health
curl -i -H 'Host: unknown.example.test' http://127.0.0.1/
```

These commands test how Nginx selects a virtual host by the Host header on an HTTP listener. The result for an unknown hostname must match the default server's policy, such as 404, 444, or default content. Do not assume Nginx will always return 404; the result depends on the `default_server` configuration.

There should be separate tests for requests without a valid Host and malformed Host headers if the listener accepts such requests. Define expected behavior based on the Nginx version and how clients send requests.

### 3.3. HTTPS Tests Must Preserve Proper SNI

With HTTPS, merely adding `-H 'Host: ...'` to a URL using an IP is insufficient to test SNI. The TLS handshake occurs before the HTTP Host header is sent. Use the hostname in the URL and map that hostname to the test IP using `--resolve`:

```bash
curl -i \
  --resolve app.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  https://app.example.test/

curl -i \
  --resolve api.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  https://api.example.test/api/health
```

`--resolve` lets curl connect to the test IP while still using the URL hostname for SNI, certificate hostname verification, and the HTTP Host header. Use a trusted test CA instead of skipping TLS verification. Do not add `-k` to certificate tests because that option hides certificate errors.

### 3.4. Testing SNI and Host Mismatch Cases

You can intentionally construct a request where SNI and the Host header differ to verify policy:

```bash
curl -i \
  --resolve app.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  -H 'Host: api.example.test' \
  https://app.example.test/
```

In this example, SNI and certificate verification use `app.example.test`, while the Host header is `api.example.test`. The outcome must be defined beforehand: the request might be handled by the server block matching Host after the handshake, or rejected by design. Also inspect the certificate the server sent during the handshake. This is an important test when multiple hostnames share a TLS listener.

## 4. Cataloging Paths and Location Rules

`location` selects how to process the URI within the already selected server block. Therefore, verify the hostname first, then verify the path. A route working on `app.example.test` does not prove the same path is configured properly on `api.example.test`.

### 4.1. Grouping Paths by Behavior

| Group | Example | Behavior to verify |
|---|---|---|
| Root | `/` | Default page or frontend application |
| Static | `/assets/app.css` | `root`/`alias`, MIME type, cache headers |
| API prefix | `/api/health` | Proxy to API upstream |
| Exact path | `/healthz` | Exact location, health response |
| Admin | `/admin/` | Authentication/IP allowlist |
| WebSocket | `/ws/chat` | Upgrade and long-lived connection |
| gRPC | `/inventory.Inventory/GetItem` | `grpc_pass`, HTTP/2, and gRPC status |
| Non-existent | `/missing/path` | 404 or defined fallback |

Add boundary variants for each prefix:

- `/api` and `/api/`.
- `/api/health` and `/api/health/`.
- `/assets` and `/assets/`.
- `/admin` and `/admin/`.
- Paths with query strings such as `/search?q=nginx`.
- Paths with percent-encoding such as `/files/a%20b.txt`.
- Paths with dots, repeated slashes, or `..` segments to test normalization and policy.

Query strings do not participate in `location` selection; Nginx matches against the normalized URI. However, query strings can be forwarded to the backend and affect application logic, so inspect `$args` and the URI received at the upstream separately.

### 4.2. Testing Location Matching Precedence

Main location types:

| Syntax | Meaning |
|---|---|
| `location = /path` | Exact URI match |
| `location ^~ /prefix/` | Priority prefix; when matched, regex is not evaluated |
| `location /prefix/` | Standard prefix; Nginx remembers the longest prefix and may then evaluate regex |
| `location ~ pattern` | Case-sensitive regex |
| `location ~* pattern` | Case-insensitive regex |

Nginx prioritizes exact match. If there is no exact match, it finds the longest prefix. For standard prefixes, regex locations are evaluated in order of appearance, and the first matching regex can be selected. A prefix with `^~` prevents the regex evaluation step once that prefix is chosen.

Example configuration:

```nginx
server {
    server_name app.example.test;

    location = /healthz {
        return 200 "health\n";
    }

    location ^~ /assets/ {
        root /srv/www;
        expires 1h;
    }

    location ~* \.(css|js|png|jpg)$ {
        root /srv/www;
    }

    location /api/ {
        proxy_pass http://api_backend;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Tests must prove `/healthz` enters the exact location, `/assets/app.css` enters the `^~` prefix, `/other.js` matches the regex, and `/dashboard` falls through to the fallback. Do not verify status alone; use body/headers or route logs to know which location actually handled the request.

### 4.3. URI Normalization and Path Boundaries

Nginx performs URI normalization before location matching, including decoding `%XX` sequences, resolving `.`/`..` segments, and potentially merging consecutive slashes depending on `merge_slashes`. Therefore, the path sent by the client and `$uri` inside Nginx can differ.

Test the following variants with clear expected results:

| Request target | Point to verify |
|---|---|
| `/api/health` | Standard route |
| `/api//health` | Effect of `merge_slashes` |
| `/api/../admin` | Normalized URI may switch to another route |
| `/files/a%20b.txt` | Percent-encoding and filename |
| `/search?q=a%2Fb` | Query string preserved intact |
| `/api/health/` | Trailing slash policy |

Do not assume every unusual URI is rejected by Nginx. If a path normalizes into a sensitive route, verify ACL/auth after normalization as well as backend behavior. For file endpoints, avoid `alias`/rewrite designs that could allow access outside the intended directory.

### 4.4. Testing proxy_pass With or Without a URI

How `proxy_pass` is written affects the URI sent to the upstream:

```nginx
location /api/ {
    proxy_pass http://api_backend;
}

location /v2/ {
    proxy_pass http://api_backend/internal/;
}
```

In the first example, the request URI is usually forwarded intact according to the rule for `proxy_pass` without a URI. In the second example, the URI part matching the location is replaced by `/internal/`. The exact result also depends on rewrites and the normalized URI; inspect the actual path the backend receives via access logs or a fixture recording the request target.

Include `/api`, `/api/`, `/api/items/42`, and routes with query strings in the matrix. Check slash redirects if `proxy_pass` is in a location ending with `/` and `proxy_redirect`/rewrite is configured.
## 5. Building an HTTP Method Matrix

Nginx can forward many methods to upstreams. Whether a method is valid for a route is usually part of the application contract, though Nginx can also restrict methods via access policy or handle certain methods at the edge. The matrix must clearly state where responsibility lies for each decision.

### 5.1. Common Methods to Test

| Method | Common purpose | What to verify |
|---|---|---|
| GET | Read a resource | Status, body, cache policy, and upstream |
| HEAD | Fetch headers without body | Status/headers match GET, empty response body |
| POST | Create resource or submit action | Body forwarded, content type, auth, and retry policy |
| PUT | Replace a resource | Whether route allows it; body and status per API contract |
| PATCH | Partial update | Content type, body, and method handling |
| DELETE | Delete a resource | Auth/authorization and outcome per contract |
| OPTIONS | Method discovery or CORS preflight | Allow/CORS headers, status, and edge handling before proxy |
| Unknown method | Policy check | Rejected with expected status, does not fall into unintended route |

Do not assume every route must support every method. A static location might only allow GET/HEAD; an API collection might support GET/POST; a health endpoint might only allow GET. Derive the method list from each route's contract.

### 5.2. Testing Methods with curl

The following commands send multiple methods to the same path:

```bash
curl -i --request GET  https://api.example.test/api/orders
curl -I https://api.example.test/api/orders
curl -i --request POST \
  -H 'Content-Type: application/json' \
  --data '{"sku":"demo","quantity":1}' \
  https://api.example.test/api/orders
curl -i --request PUT \
  -H 'Content-Type: application/json' \
  --data '{"status":"held"}' \
  https://api.example.test/api/orders/42
curl -i --request PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"status":"shipped"}' \
  https://api.example.test/api/orders/42
curl -i --request DELETE https://api.example.test/api/orders/42
```

In CI, use fixture data that can be safely created and deleted. Do not run POST/PUT/PATCH/DELETE against production solely for testing without dedicated test accounts, test tenants, and a cleanup procedure.

For HEAD, use `curl -I` or `--head`. Check the status and headers, and verify no response body is sent. Do not use `-X HEAD` instead of curl's HEAD mode if the goal is to test proper client behavior.

### 5.3. Testing Restricted Methods

If Nginx restricts methods within a location:

```nginx
location /static/ {
    root /srv/www;

    limit_except GET {
        deny all;
    }
}
```

In this configuration, GET and HEAD are allowed; other methods are denied by access policy, typically returning 403. `limit_except` does not automatically turn every forbidden method into 405. If the API contract requires 405 Method Not Allowed, test the application or configure the edge response to return 405 with the appropriate `Allow` header.

You can run a quick check:

```bash
curl -i --request GET  https://app.example.test/static/app.css
curl -I https://app.example.test/static/app.css
curl -i --request POST https://app.example.test/static/app.css
```

The expected result in this example is GET/HEAD succeeding and POST being denied. The actual status must be recorded according to the deployed configuration.

### 5.4. Testing OPTIONS and CORS Preflight

A CORS preflight is typically an OPTIONS request carrying `Origin`, `Access-Control-Request-Method`, and possibly `Access-Control-Request-Headers`:

```bash
curl -i --request OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/api/orders
```

Verify:

- Status per policy, typically 204 or 200.
- `Access-Control-Allow-Origin` contains only allowed origins.
- `Access-Control-Allow-Methods` includes the method the client wants to invoke.
- `Access-Control-Allow-Headers` permits the required headers.
- `Vary: Origin` is present when the response varies by Origin.
- Unknown origins do not receive broader CORS permissions than policy allows.

CORS is a browser policy; curl does not enforce CORS like a browser. curl only helps inspect response headers. Browser/integration tests should be used when verifying actual frontend behavior.

### 5.5. Ensuring Methods Are Not Unintentionally Altered

If Nginx uses `rewrite`, `error_page`, internal redirects, or proxies to multiple applications, verify the method and body the backend actually receives. `proxy_method` can override the method sent upstream; `proxy_pass_request_body` and `proxy_pass_request_headers` also affect forwarded data.

A backend fixture can return or log the method, URI, and content length for testing. Avoid logging sensitive request body content in CI logs.
## 6. Building a Protocol and TLS Matrix

The same host/path/method may behave differently when changing the scheme or HTTP version. You must clearly identify which protocols the listener supports and which protocol the client actually negotiated.

### 6.1. HTTP and HTTPS

If the site redirects HTTP to HTTPS, test both ends:

```bash
curl -i --max-redirs 0 http://app.example.test/
curl -i --location --max-redirs 3 http://app.example.test/
curl -i --resolve app.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  https://app.example.test/
```

The first test verifies the redirect status and `Location` without following it. The second test verifies the final redirect chain and caps the number of redirects to avoid loops. The final test verifies HTTPS with the hostname/SNI and test CA.

Fields to check:

- Does HTTP redirect to the right scheme/host/path without creating a redirect loop?
- Does HTTPS have a certificate matching the hostname, unexpired, with a chain trusted by the client?
- Is `Strict-Transport-Security` sent only when the TLS policy is ready?
- Is sensitive content prevented from leaking over HTTP before redirecting if the route needs protection?
- Does the redirect preserve the query string and avoid unintentionally altering the path?

### 6.2. HTTP/1.1 and HTTP/2

Use `curl -V` to check whether the client supports HTTP/2. Then send the same request using each version:

```bash
curl --http1.1 -sS -o /dev/null \
  -w 'http_version=%{http_version} status=%{http_code}\n' \
  https://api.example.test/api/health

curl --http2 -sS -o /dev/null \
  -w 'http_version=%{http_version} status=%{http_code}\n' \
  https://api.example.test/api/health
```

Inspect the `http_version` value in the output to confirm the actual negotiated protocol. `--http2` requests HTTP/2 over TLS/ALPN in this usage; if the client does not support it or the server does not advertise h2, it may fall back to HTTP/1.1.

The Nginx syntax to enable HTTP/2 depends on the version. Since Nginx 1.25.1, `http2 on;` can be used in the server context alongside the TLS listener; older configurations commonly use the `http2` parameter on `listen`. Use the syntax matching the production version and test with that exact binary.

### 6.3. Testing the TLS Handshake and ALPN

`openssl s_client` lets you observe the certificate, SNI, and ALPN:

```bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername api.example.test \
  -alpn h2,http/1.1 \
  -CAfile ci/certs/test-ca.crt \
  -verify_return_error
```

Inspect the certificate sent, verification result, and selected ALPN protocol. If hostname verification is needed, also add `-verify_hostname api.example.test` on OpenSSL versions that support this option.

A successful TLS handshake does not prove the HTTP route works. After the handshake, still send requests with the corresponding Host/path/method. Conversely, curl succeeding with `-k` does not prove the certificate is valid.

### 6.4. WebSocket

WebSocket begins with an HTTP/1.1 Upgrade handshake and then maintains a long-lived bidirectional connection. Tests must verify both the handshake and the ability to exchange frames after the connection is upgraded.

Proxy configuration typically looks like:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

location /ws/ {
    proxy_pass http://ws_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;
}
```

You can use `websocat` to test the handshake and send/receive messages:

```bash
websocat -v ws://127.0.0.1:8080/ws/chat
```

With TLS:

```bash
websocat -v \
  wss://app.example.test:8443/ws/chat
```

Configure DNS or the runner's hosts file so `app.example.test` points to the test IP, and install the test CA into the runner's trust store. That way the URL uses the right hostname for HTTP Host and TLS SNI while the client still verifies the certificate. Do not use TLS verification bypass modes in certificate tests. Option syntax for websocat may vary by version; confirm with `websocat --help`. Expected results include a successful handshake (HTTP 101), messages sent by the client reaching the backend, and reply messages returning to the client. Also test auth, origin policy, idle timeouts, and connection closure.

### 6.5. gRPC

gRPC uses HTTP/2 and has its own status semantics. Nginx reverse-proxying gRPC uses `grpc_pass`, not `proxy_pass` as with standard HTTP APIs:

```nginx
location /inventory.Inventory/ {
    grpc_pass grpc://inventory_backend;
}
```

Test using `grpcurl` with a known service/method and appropriate descriptor/proto:

```bash
grpcurl -cacert ci/certs/test-ca.crt \
  -d '{"id":"42"}' \
  grpc.example.test:443 \
  inventory.Inventory/GetItem
```

Ensure `grpc.example.test` resolves to the test IP from the runner. Inspect the RPC status, message, and metadata. HTTP status 200 does not imply RPC success; you must inspect `grpc-status` and gRPC errors returned in trailers. For plaintext gRPC backends in a private network, the upstream configuration can use `grpc://`; if the backend uses TLS, configure `grpcs://` along with appropriate certificate verification.

### 6.6. HTTP/3 and TCP/UDP Streams Are Separate Tests

HTTP/3 uses QUIC over UDP and is only available when the Nginx binary, TLS library, listener, and client all support it. If the system enables HTTP/3, add a separate test using a curl build with HTTP/3 support and verify the negotiated version; do not assume `curl --http3-only` is present on every runner.

Nginx stream proxy for TCP/UDP operates at L4. It does not have HTTP Host/path/method like the HTTP matrix in this lesson. For stream, build a separate matrix by listener, source/destination address, TCP vs. UDP, TLS passthrough/termination, and payload. You can use `nc`, `socat`, or a dedicated protocol client to verify connectivity and data.
## 7. Combining the Four Dimensions into a Test Matrix

Once you have listed hosts, paths, methods, and protocols, choose combinations that are likely to change routing outcomes. The matrix below is an example for a system with frontend, API, admin, WebSocket, and gRPC.

| ID | Host/SNI | Path | Method | Protocol | Expected route/result |
|---|---|---|---|---|---|
| T01 | `app.example.test` | `/` | GET | HTTP/1.1 | Frontend; HTTPS redirect if policy requires |
| T02 | `app.example.test` | `/` | GET | HTTPS/HTTP2 | Frontend; 200 and certificate matching host |
| T03 | `api.example.test` | `/api/health` | GET | HTTPS/HTTP2 | `api_backend`; 200 and health body |
| T04 | `unknown.example.test` | `/` | GET | HTTP/1.1 | Default server; 404 or defined policy |
| T05 | `api.example.test` | `/api/orders` | POST | HTTPS/HTTP2 | API creates fixture; status per contract, body reaches right backend |
| T06 | `app.example.test` | `/assets/app.css` | GET | HTTPS/HTTP1.1 | Static location; CSS MIME type and cache headers |
| T07 | `app.example.test` | `/assets/app.css` | POST | HTTPS/HTTP1.1 | Method denied per policy |
| T08 | `api.example.test` | `/api` and `/api/` | GET | HTTPS/HTTP1.1 | Slash boundary/redirect matches design |
| T09 | `admin.example.test` | `/admin/` | GET | HTTPS/HTTP1.1 | Only allowed IPs/users receive content |
| T10 | `app.example.test` | `/ws/chat` | GET + Upgrade | HTTPS/HTTP1.1 | WebSocket handshake 101, bidirectional frame exchange |
| T11 | `grpc.example.test` | `/inventory.Inventory/GetItem` | POST | HTTPS/HTTP2 | gRPC method runs and `grpc-status` is correct |
| T12 | SNI app, Host API | `/` | GET | HTTPS/HTTP1.1 | Result per SNI/Host mismatch policy |
| T13 | `api.example.test` | `/api/../admin` | GET | HTTPS/HTTP1.1 | Normalized URI does not bypass ACL |
| T14 | `api.example.test` | `/api/health` | DELETE | HTTPS/HTTP1.1 | Disallowed method rejected per contract |

The statuses in the table are example expectations and must be replaced with the system's real contract. For example, T01 might return 200 if HTTP is served directly; T07 might be 403 or 405 depending on policy; T09 must clearly define allowed identities/IPs. Do not treat illustrative values as Nginx defaults.

### 7.1. Prioritizing Boundaries and Interactions

An effective matrix should include at minimum:

- Each hostname tested on the listeners and schemes it serves.
- Each key prefix tested with a boundary path, a child path, and a non-matching path.
- Each method tested on at least one allowed route and one denied route.
- Each protocol tested against a compatible route.
- SNI/Host mismatch and unknown hostnames tested against the default server.
- Selected cross-dimension combinations to uncover interaction bugs, such as POST over HTTP/2 to the API and OPTIONS over HTTPS with Origin.

If the test count grows large, use pairwise testing so every pair of values across dimensions appears at least once. However, high-risk combinations still need dedicated tests, especially TLS/SNI, admin ACLs, write methods, WebSocket, and gRPC.

### 7.2. Classifying Expectations by Layer

Expected results should be separated into layers so tests do not check status alone:

| Layer | What to verify |
|---|---|
| Virtual host | `$server_name`/hostname serves the right server block |
| Location | URI enters the right handler, static root, proxy, or rewrite |
| Method | Method is preserved or denied per policy |
| Protocol | HTTP version, TLS, ALPN, or upgrade is correct |
| Upstream | Right peer/service receives the request; status and timing are appropriate |
| Response | Status, headers, body, and redirects match the contract |
| Security | Auth, ACL, CORS, certificate, and no data leakage |
| Observability | Request ID, access log, error log, and metrics sufficient for investigation |

## 8. Logging to Verify Tests Hit the Right Route

When a test fails, a status code alone does not reveal which virtual host/location/upstream Nginx selected. In a test environment, you can use a detailed access log:

```nginx
http {
    log_format route_test
        '$time_iso8601 request_id=$request_id '
        'host=$host server=$server_name '
        'scheme=$scheme protocol=$server_protocol '
        'method=$request_method uri="$request_uri" '
        'normalized_uri="$uri" status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time"';

    access_log /var/log/nginx/route-test.log route_test;
}
```

Meaningful fields:

- `$host`: hostname from the request or host value inferred by Nginx.
- `$server_name`: name of the server block that handled the request.
- `$scheme` and `$server_protocol`: client-side scheme and protocol.
- `$request_uri`: original request target, including query string.
- `$uri`: current normalized URI; can change via internal redirects/rewrites.
- `$request_method`: method received from the client.
- `$upstream_addr`, `$upstream_status`, `$upstream_response_time`: peer and backend communication results.

You can log `$ssl_server_name` when SNI correlation is needed, if the version/module supports that variable. Logging SNI alongside Host helps spot requests where TLS and HTTP hostnames differ.

In production, do not enable verbose logging solely for testing without evaluating volume and access permissions. Do not log Authorization, cookies, tokens, or sensitive request bodies. Route test logs can reveal backend names and internal topology; enable them only in test environments or restrict read permissions.

### 8.1. Using Response Markers in Test Environments

Another approach is adding headers only in test configurations to identify the server block or route that processed the request:

```nginx
server {
    server_name api.example.test;

    add_header X-Test-Vhost api always;

    location /api/ {
        add_header X-Test-Route api-proxy always;
        proxy_pass http://api_backend;
    }
}
```

Tests can verify `X-Test-Vhost` and `X-Test-Route`. Note that `add_header` follows context inheritance rules; when a location declares its own `add_header`, headers at the parent level may no longer be inherited as expected. Inspect actual responses and remove debug headers before releasing to production.

### 8.2. Correlating Access Logs with Backend Fixtures

A test backend can record the method, path, Host, and request ID it receives. When testing POST to an API, verify:

- Nginx selects the right upstream.
- Backend receives the right method and path after `proxy_pass`/rewrite.
- Query string is preserved or transformed per design.
- Request ID header is forwarded.
- Body has the expected content type and size.
- Client receives status/body per the API contract.

You do not need to log the entire request body to verify this. You can have the fixture return the method/path/request ID or log a body checksum/length.
## 9. Automating the Test Matrix in CI

The matrix should be stored as a version-controlled table or manifest. Each test case has a stable ID so CI results can be correlated with pull requests and releases.

### 9.1. Test Case Manifest

Abbreviated YAML manifest example:

```yaml
tests:
  - id: app-home-http-redirect
    host: app.example.test
    path: /
    method: GET
    scheme: http
    version: "1.1"
    expected_status: 301
    expected_location: "https://app.example.test/"

  - id: api-health-h2
    host: api.example.test
    path: /api/health
    method: GET
    scheme: https
    version: "2"
    expected_status: 200
    expected_body: "ok"

  - id: static-post-denied
    host: app.example.test
    path: /assets/app.css
    method: POST
    scheme: https
    version: "1.1"
    expected_status: 403
```

The manifest is an example of describing tests; the runner must know how to map each field to requests and assertions. Keep expected statuses aligned with the actual contract. If the default server closes connections via Nginx `return 444`, the test runner must check for connection closure/no HTTP response rather than expecting status 444.

### 9.2. Status Assertion Function with curl

Simple shell script example:

```bash
#!/usr/bin/env bash
set -euo pipefail

body="$(mktemp)"
trap 'rm -f "$body"' EXIT

assert_status() {
    expected="$1"
    shift

    actual="$(curl -sS -o "$body" -w '%{http_code}' "$@")"

    if [ "$actual" != "$expected" ]; then
        printf 'expected=%s actual=%s\n' "$expected" "$actual" >&2
        cat "$body" >&2
        return 1
    fi
}

assert_status 200 \
  --resolve api.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  https://api.example.test/api/health

grep -q 'ok' "$body"

assert_status 404 \
  -H 'Host: unknown.example.test' \
  http://127.0.0.1/
```

Do not use `curl --fail` in this function if the test needs to verify 4xx/5xx statuses; `--fail` can make curl exit non-zero before the script compares statuses. If a test expects connection closure such as Nginx 444, write a dedicated assertion for the transport error.

### 9.3. Testing Methods and Response Bodies

To test methods, include the method and body in the request:

```bash
assert_status 201 \
  --resolve api.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  --request POST \
  -H 'Content-Type: application/json' \
  --data '{"sku":"fixture-1","quantity":1}' \
  https://api.example.test/api/orders

grep -q '"id"' "$body"
```

Ensure the backend fixture returns deterministic data. If the API generates random IDs, verify the structure or required fields rather than comparing the entire body against a fixed string. Clean up test data after each run or use a separate namespace per pipeline.

### 9.4. Separating Config Tests and Integration Tests

A pipeline can be organized as:

1. Render the configuration.
2. Run `nginx -t` using the Nginx image matching production.
3. Start Nginx and backend fixtures in an isolated network.
4. Run the test matrix for Host/path/method/protocol.
5. Collect access/error logs when tests fail.
6. Clean up containers, networks, and fixture data.
7. Produce the release artifact only if all mandatory gates pass.

If tests run in parallel, each job needs its own ports/networks/containers to avoid listener collisions or shared backend state. Use the exact same tested configuration artifact for subsequent steps; do not re-render with different values and skip testing.

## 10. Diagnosing Test Failures

| Symptom | Possible cause | How to check |
|---|---|---|
| App host returns API content | Server name/default server or Host header incorrect | Log `$host`, `$server_name`; check listeners and `server_name` |
| HTTPS returns wrong certificate | SNI mismatch, missing SAN, or default TLS server block selected | `openssl s_client -servername`; inspect certificates and `listen` |
| HTTP works but HTTPS fails | TLS listener/certificate/ALPN or port 443 server block differs from port 80 | Test scheme, SNI, and HTTP version separately |
| `/api` differs from `/api/` | Prefix, slash redirect, or `proxy_pass` URI differs | Check `location`, rewrites, and path received by backend |
| `/assets/x.js` hits API | Regex/prefix location precedence | Check longest prefix, `^~`, and regex order |
| GET succeeds but POST gets 403 | `limit_except`, ACL, or auth policy | Check method policy and access log |
| OPTIONS lacks CORS headers | Preflight proxied to backend or edge response missing headers | Check Origin, Access-Control-Request-* and response |
| HTTP/2 test still reports version 1.1 | Client lacks h2 support or ALPN did not negotiate h2 | `curl -V`, `http_version` output, `openssl s_client -alpn` |
| WebSocket returns 400/426 or closes immediately | Missing Upgrade/Connection headers, wrong HTTP version, or backend lacks support | Use websocat, inspect headers and error log |
| gRPC returns HTTP 200 but RPC fails | Non-zero `grpc-status` or trailer reports error | Use grpcurl and read status/message/metadata |
| Backend receives wrong path | `proxy_pass` with URI, rewrite, or slash boundary | Log request target at backend fixture |
| CI passes but production fails | Test image, DNS, modules, secrets, or artifact differs from production | Compare image digest, `nginx -V`, rendered files, and test on target host |

### 10.1. Investigation Workflow

1. Confirm the actual request sent: Host, SNI, path, query, method, and protocol.
2. Inspect status, redirects, response headers, and body.
3. Inspect access logs with `$server_name`, `$request_uri`, `$uri`, and `$server_protocol`.
4. Inspect `$upstream_addr`, `$upstream_status`, and `$upstream_response_time` if proxied.
5. Check error logs to identify TLS, DNS, connect, timeout, or upstream response errors.
6. Run `nginx -T` in a protected environment to confirm the loaded configuration.
7. Repeat the test changing one dimension at a time to isolate the cause.

A failing test does not automatically mean Nginx is at fault. DNS, certificates, client capabilities, backend fixtures, and test data can also cause incorrect results.
## 11. Self-Check Exercises

1. **Host:** Why is an HTTP request to an IP with a Host header insufficient to test an HTTPS virtual host?  
   **Answer:** The TLS handshake occurs before the HTTP request. You must send the proper SNI using the hostname in the URL or the corresponding client option.

2. **SNI and Host:** SNI is `app.example.test` while the Host header is `api.example.test`. What must be checked?  
   **Answer:** Which certificate is selected during the handshake, which server block handles the HTTP request afterward, and the policy for mismatched hostnames.

3. **Location:** When both `location /api/` and `location ~* \.js$` can match a URI, what determines the outcome?  
   **Answer:** Nginx selects the longest prefix and then evaluates regexes in order if the prefix does not have `^~`; exact match has higher priority.

4. **Query string:** Do `/search?q=one` and `/search?q=two` select two different locations?  
   **Answer:** No. Query strings do not participate in location matching, though they can be forwarded to the backend and change application results.

5. **Method:** What status does `limit_except GET { deny all; }` typically return for POST?  
   **Answer:** Typically 403 per access policy. If the API contract requires 405 and an `Allow` header, configure and test that behavior separately.

6. **HEAD:** Why test HEAD instead of testing only GET?  
   **Answer:** HEAD must return appropriate status/headers without sending a response body; proxies and applications can mishandle it if only GET is tested.

7. **HTTP/2:** How do you know curl actually used HTTP/2?  
   **Answer:** Check that `curl -V` supports HTTP/2 and read `%{http_version}` after the request; do not rely solely on `--http2` not throwing an error.

8. **WebSocket:** Is HTTP status 101 enough to prove WebSocket works?  
   **Answer:** No. You must send and receive frames after the handshake, and test timeouts, auth, and connection closure.

9. **gRPC:** Can HTTP status 200 occur alongside an RPC error?  
   **Answer:** Yes. You must read `grpc-status`, the message, and trailers, not just look at the HTTP status.

10. **Matrix:** Why not generate every Host × Path × Method × Protocol combination?  
    **Answer:** The Cartesian product can become too large. Choose boundaries, high-risk combinations, and pairwise testing to cover interactions effectively.

## 12. Checklist and References

Before accepting Nginx configuration changes, verify:

- [ ] You have a list of hostnames, listeners, TLS/SNI, and server blocks.
- [ ] You have tests for unknown hostnames, default server, and SNI/Host mismatch.
- [ ] Each virtual host has representative paths for root, static, API, admin, and special routes.
- [ ] Exact, prefix, `^~`, regex, and location precedence have been tested.
- [ ] Path boundaries, trailing slashes, query strings, and encoded URIs have been tested.
- [ ] The URI received by the backend after `proxy_pass` and rewrites has been verified.
- [ ] Each route has a list of allowed and denied methods.
- [ ] GET/HEAD and write methods have been tested against safe fixtures.
- [ ] OPTIONS/CORS is tested if the frontend calls the API from another origin.
- [ ] HTTP redirects, HTTPS certificates, hostname verification, and ALPN have been tested.
- [ ] Actual HTTP version has been confirmed from the client, not inferred from config.
- [ ] WebSocket has been tested for both handshake and bidirectional frames.
- [ ] gRPC has been tested via RPC status/trailers, not just HTTP status.
- [ ] HTTP/3 or TCP/UDP streams have their own matrices if used by the system.
- [ ] Expected results specify virtual host, location, upstream, status, headers, and body.
- [ ] Access/error logs contain enough info to identify the route and backend.
- [ ] Test fixtures, test accounts, and data are isolated and cleaned up after tests.
- [ ] CI runs tests on the artifact and Nginx version matching the deployment environment.
- [ ] Negative tests are not skipped because `curl --fail` aborts the script before assertions.
- [ ] Regression tests have been run for existing hostnames/routes.

References:

- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html): server selection and request processing.
- [Nginx — Server names](https://nginx.org/en/docs/http/server_names.html): virtual hosts and server names.
- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `location`, URIs, `limit_except`, and core directives.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, methods, headers, and proxy behavior.
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS certificates and HTTPS listeners.
- [Nginx — HTTP/2](https://nginx.org/en/docs/http/ngx_http_v2_module.html): HTTP/2 support.
- [Nginx — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): Upgrade and WebSocket proxying.
- [Websocat — WebSocket client documentation](https://github.com/vi/websocat/blob/master/doc.md): client usage and TLS options.
- [Nginx — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): gRPC reverse proxy configuration.
- [curl — Command line options](https://curl.se/docs/manpage.html): HTTP methods, resolve, HTTP versions, and output formats.
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): inspecting TLS, SNI, and ALPN.

**Key takeaway:** Test Nginx across combinations of Host/SNI, path, method, and protocol. Verify both internal routing and client responses: virtual host, location, upstream, status, headers, body, and logs. Prioritize boundaries, SNI/Host mismatches, method policies, HTTP versions, WebSocket/gRPC, and high-risk routes; use safe fixtures and automate the matrix in CI.
